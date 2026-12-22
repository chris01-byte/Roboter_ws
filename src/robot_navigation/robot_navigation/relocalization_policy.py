"""ROS-freier Ablauf "im Stand neu suchen" und Regel "Bewegung ohne Befehl".

Paket Wiederfinden, Stufe b (Entwurf Wiederfinden 2.5 und Abschnitt 3,
Entscheidungen des Integrators 3.2, 3.3, 3.5, 3.11 und 3.12 a). Der
Lokalisierungswaechter haelt spaeter je eine Instanz, fuettert sie je Takt
und fuehrt ihre Aktionen aus (eigene Aenderung). Dieses Modul sendet nichts
und bewegt nichts; es entscheidet nur:

- ob nach einem Verlust ein neuer Suchauftrag beginnt (``start_order``),
- wann ein Umsehen-Fenster offen ist (``window_id``),
- in welcher Phase der Ablauf steht und mit welchem Grund,
- ob die Freigabe zusaetzlich gehalten werden muss (``hold``).

Gezaehlt werden nur gescheiterte Suchauftraege; ein Fall (Episode) beginnt
neu nach 1,0 m Fahrt mit Freigabe, nach Bewegung ohne Befehl, nach einem
Verlust im Stand bei laenger gehaltener Freigabe, nach Kartenwechsel und
Neustart. Nach dem Wiederfinden bleibt die Fahrt beendet (Entscheidung
3.2); vor der ersten Freigabe dreht nichts (3.3).

Nach K-6k zusaetzlich: Spricht nichts fuer ein Versetzen, meldet der Ablauf
nicht "verloren", wenn etwas Neues dicht vor dem Laser die Suche scheitern
laesst, und wartet vor der ersten Suche, bis die Sicht frei ist (3.12 a). An
einer Stelle, die die Suche nicht zulaesst (Freiraum unter der Grenze der
Suche), sagt er "hier kann ich nicht suchen", statt Versuche zu
verbrauchen (3.11).

Beharrlich (``persistent``, KONZEPT 10.42, Vorgabe aus): Der Projektinhaber
will nach K-6v, dass Amadeus einen verlorenen Standort selbst sucht, auch mit
kurzen Bewegungen, statt um Hilfe zu bitten. Dann gilt:

- Nach jeder erfolglosen Suche folgt ein Schritt (Fenster fuer den
  Umsehen-Knoten), auch vor der ersten Freigabe und auch, wenn die Lage
  "nicht zulaessig" oder die Sicht verdeckt scheint. Ob ein Schritt moeglich
  ist, entscheiden Umsehen-Knoten und Fahrtor, jeder fuer sich.
- Ein abgelehnter Schritt (jemand steht zu nah) sperrt nicht fuer immer; er
  wird nach einer Pause wiederholt.
- "Braucht Hilfe" ist kein Ende: Amadeus sucht im Stand weiter und bewegt
  sich nur noch, solange Schritte uebrig sind.
"""

from dataclasses import dataclass
import math
from typing import Optional, Tuple

from robot_navigation.localization_contract import (
    POSE_CHECK_TIMEOUT_S,
    POSE_CHECK_VERDICTS,
    angular_distance,
)


# ---------------------------------------------------------------------------
# Vorgaben (spaeter Parameter des Waechters, eigene Aenderung). Jede Zahl ist
# hergeleitet aus Grenzen des Starts, Robotermassen, Antrieb oder Takt.
# ---------------------------------------------------------------------------

# Aus derselben Lage sieht ein zweiter Auftrag dasselbe Bild; eine
# Wiederholung nur fuer Fluechtiges (Mensch im Bild).
ORDERS_WITHOUT_TURN = 2
# Drei Schritte zu 90 Grad: danach war jede Richtung einmal vorn.
LOOK_AROUND_STEPS = 3
# Vorhandene Statusfrist des Waechters (status_timeout_s); in der Pause
# bewegt sich nichts.
PAUSE_S = 5.0
# Ein Auftrag dauert hoechstens fuenf Versuche zu je hoechstens 4,6 s
# Rechenzeit am Jetson (K-6a) plus die Abstaende von 2,0 s; reichlich doppelt.
ORDER_TIMEOUT_S = 60.0
# Halt aus 0,12 m/s: Glaetter 0,4 s, Verzug der Raeder 0,15 s, Bremsen 0,1 s.
STANDSTILL_TIME_S = 1.0
# Rueckfall: ein Verlust binnen der Frist der Lagepruefung nach der Freigabe.
RELAPSE_TIME_S = POSE_CHECK_TIMEOUT_S
# Mehr als das Dreifache der Starttoleranz (0,30 m), rund zwei
# Roboterlaengen: erst danach gilt ein Verlust ohne aeusseren Anlass als
# neuer Fall.
EPISODE_RESET_DISTANCE_M = 1.0
# Budget des Fahrtors je Fenster (20 s) plus Beruhigen.
LOOK_AROUND_TIMEOUT_S = 30.0

# Beharrlich (persistent): Schritte je Verlust. Drei Vierteldrehungen, danach
# war jede Richtung einmal vorn, und kurze Stuecke vorwaerts; der
# Umsehen-Knoten waehlt, das Fahrtor zaehlt selbst mit.
PERSISTENT_STEPS = 6
# Das Kontingent fuellt sich erst wieder auf, wenn die Lage so lange am Stueck
# freigegeben war (wie LOOK_AROUND_REFILL_S im Fahrtor; ein Test haelt beide
# gleich). Eine kurze, falsche Freigabe gibt keine neuen Bewegungen.
STEPS_REFILL_S = 30.0
# So lange wartet "Sicht verdeckt" im Stand auf freie Sicht; dann wird
# trotzdem gesucht (der letzte bestaetigte Ort kann als Beleg reichen).
VIEW_WAIT_S = 10.0
# So viele Schritte in Folge duerfen misslingen (abgelehnt, abgebrochen, ohne
# Antwort), bevor Amadeus um Hilfe bittet; nach einem abgelehnten diese Pause,
# damit etwa jemand aus dem Drehbereich gehen kann.
STEP_REFUSALS_MAX = 3
REFUSAL_PAUSE_S = 10.0
# So oft sucht er in "braucht Hilfe" im Stand weiter.
HELP_RETRY_S = 30.0

# Bewegung ohne Befehl: ab der Bewegung, ab der AMCL selbst neu rechnet
# (update_min_d, update_min_a in nav2_params_real.yaml).
UNBIDDEN_MOTION_M = 0.02
UNBIDDEN_MOTION_RAD = 0.05
# Nach dem letzten Befehl ungleich null gilt Bewegung so lange als befohlen:
# Glaetter bremst bis 0,42 s, Raeder folgen mit Verzug (K-6j meist 0,15 s,
# einmal 1,25 s), Bremszeit 0,1 s; zusammen bis 1,8 s. Der Halt mit 100 ms
# Bremszeit ist am Roboter nicht gemessen.
UNBIDDEN_QUIET_S = 2.0
# Totband der Odometrie wie raumfahrt_messung (STEHEN_V, STEHEN_W).
STANDSTILL_LINEAR_MPS = 0.005
STANDSTILL_ANGULAR_RADPS = 0.01
# Kommt so lange keine Odometrie (30 Hz) an, stockte der Rechner: Die
# aufgelaufenen Befehle liest der Waechter oft erst nach der aufgelaufenen
# Odometrie. Bewegung gilt dann ``quiet_s`` lang als befohlen. Kuerzere Staus
# deckt schon die Ruhezeit nach dem letzten Befehl; eine kleinere Grenze
# machte den Waechter bei haeufigem Stau blind fuer Schieben (0,35 s alle 2 s:
# nie bemerkt; Gegenpruefung 22.12.2026).
ODOM_GAP_S = 1.5

LOSS_KINDS = ('none', 'refuted', 'unconfirmed', 'unbidden', 'occluded', 'other')
# Verluste, die eine neue Suche ausloesen. Verdeckte Sicht allein nicht: Die
# Lage ist nicht widerlegt, eine globale Suche saehe dasselbe Bild.
SEARCH_LOSSES = ('refuted', 'unconfirmed', 'unbidden')
ORDER_STATES = ('none', 'running', 'accepted', 'refuted_after_accept', 'exhausted')
LOOK_AROUND_RESULTS = ('turned', 'declined', 'aborted')
PHASES = (
    'start', 'localized', 'unchecked', 'occluded', 'lost', 'view_blocked',
    'searching', 'pausing', 'looking_around', 'needs_help')
# In diesen Phasen haelt der Ablauf die Freigabe zusaetzlich (der Waechter
# verknuepft ``hold`` mit seiner Freigabe): Eine spaete Annahme eines
# verworfenen Auftrags gibt nicht frei.
HOLD_PHASES = ('lost', 'view_blocked', 'pausing', 'looking_around', 'needs_help')
_FLOW_PHASES = HOLD_PHASES + ('searching',)
# Urteile der Lagepruefung, die "Sicht verdeckt" heissen: Strahlen enden an
# etwas Neuem im kartierten Freiraum, nichts widerspricht der Lage.
VIEW_BLOCKED_VERDICTS = ('supported', 'occluded')

HELP_TEXTS = {
    'no_unique_place': 'keine eindeutige Stelle',
    'no_fit': 'der Scan passt nirgends gut genug zur Karte',
    'view_blocked': (
        'Sicht verdeckt: der Scan passt nirgends gut genug zur Karte, '
        'vermutlich steht etwas Neues dicht vor dem Laser'),
    'cannot_search_here': (
        'hier kann ich nicht suchen: der Freiraum ist kleiner, als die Suche '
        'verlangt'),
    'found_then_lost': 'Standort gefunden, aber gleich wieder widerlegt',
    'order_timeout': 'Suche ohne Ergebnis in der Frist',
    'turn_budget_used': 'Drehbudget verbraucht',
    'look_around_unavailable': 'Umsehen nicht verfuegbar',
    'look_around_timeout': 'Umsehen ohne Rueckmeldung in der Frist',
    'steps_used': 'auch nach dem Umsehen keine eindeutige Stelle',
}
_CAUSE_TEXTS = {
    'start': 'Standort beim Start noch nicht gefunden',
    'refuted': 'Standort verloren: Laser passt nicht mehr zur Karte',
    'unconfirmed': 'Standort nicht mehr streng bestaetigt (Neues im Blick)',
    'unbidden': 'Standort verloren: Amadeus wurde ohne Fahrbefehl bewegt',
}


def _finite(value, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f'{label} muss eine Zahl sein')
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f'{label} muss endlich sein')
    return number


def _positive(value, label: str) -> float:
    number = _finite(value, label)
    if number <= 0.0:
        raise ValueError(f'{label} muss positiv sein')
    return number


def _count(value, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f'{label} muss eine ganze Zahl >= 1 sein')
    return value


def _flag(value, label: str) -> bool:
    if not isinstance(value, bool):
        raise ValueError(f'{label} muss ein Wahrheitswert sein')
    return value


class UnbiddenMotion:
    """Bewegung ohne Befehl laut Odometrie (Entwurf 2.5).

    Summiert Weg und Drehung der Odometrie ueber dem Totband, solange kein
    Befehl anliegt, und loest bei ``motion_m`` oder ``motion_rad`` aus. Ein
    Befehl liegt an, solange hoechstens ``quiet_s`` seit dem letzten Befehl
    ungleich null vergangen sind (auch wenn das Fahrtor danach verstummt: Der
    Glaetter laeuft nach) oder ``allow`` hoechstens ``quiet_s`` her ist
    (Verlust eben eingetreten, Umsehen-Fenster offen, Luecke in der Odometrie
    ueber ODOM_GAP_S). Reines Verschieben mit stehenden Raedern und ohne
    Drehung sieht die Odometrie nie.
    """

    def __init__(self, *, motion_m: float = UNBIDDEN_MOTION_M,
                 motion_rad: float = UNBIDDEN_MOTION_RAD,
                 quiet_s: float = UNBIDDEN_QUIET_S,
                 standstill_linear_mps: float = STANDSTILL_LINEAR_MPS,
                 standstill_angular_radps: float = STANDSTILL_ANGULAR_RADPS):
        self.motion_m = _positive(motion_m, 'Schwelle Weg')
        self.motion_rad = _positive(motion_rad, 'Schwelle Drehung')
        self.quiet_s = _positive(quiet_s, 'Ruhezeit nach einem Befehl')
        self.standstill_linear_mps = _positive(
            standstill_linear_mps, 'Totband Weg')
        self.standstill_angular_radps = _positive(
            standstill_angular_radps, 'Totband Drehung')
        self.triggers = 0
        self.last_trigger: Optional[Tuple[float, float, float]] = None
        self._nonzero_at: Optional[float] = None
        self._allowed_at: Optional[float] = None
        self._previous: Optional[Tuple[float, float, float]] = None
        self._odom_at: Optional[float] = None
        self._distance = 0.0
        self._rotation = 0.0

    @property
    def accumulated(self) -> Tuple[float, float]:
        """(Weg, Drehung) ohne Befehl seit der letzten Ausloesung."""
        return self._distance, self._rotation

    def command(self, *, now: float, nonzero: bool) -> None:
        """Eine Nachricht vom Ausgang des Fahrtors (auch Nullen)."""
        now = _finite(now, 'Zeit')
        if _flag(nonzero, 'nonzero'):
            self._nonzero_at = now

    def allow(self, *, now: float) -> None:
        """Bewegung gilt bis ``quiet_s`` nach jetzt als befohlen."""
        self._allowed_at = _finite(now, 'Zeit')

    def commanded(self, now: float) -> bool:
        now = _finite(now, 'Zeit')
        if (
                self._allowed_at is not None
                and 0.0 <= now - self._allowed_at <= self.quiet_s):
            return True
        return (
            self._nonzero_at is not None
            and 0.0 <= now - self._nonzero_at <= self.quiet_s)

    def odom(self, *, now: float, x: float, y: float, yaw: float, v: float,
             w: float) -> Optional[Tuple[float, float]]:
        """Je Odometrie-Nachricht; (Weg, Drehung) bei Ausloesung, sonst None."""
        now = _finite(now, 'Zeit')
        values = (x, y, yaw, v, w)
        if not all(
                not isinstance(value, bool) and isinstance(value, (int, float))
                and math.isfinite(value) for value in values):
            # Nicht messbar: Bezug verwerfen, nichts aufsummieren.
            self._previous = None
            return None
        if self._odom_at is not None and now - self._odom_at > ODOM_GAP_S:
            self.allow(now=now)
        self._odom_at = now
        previous = self._previous
        self._previous = (float(x), float(y), float(yaw))
        if previous is None:
            return None
        if self.commanded(now):
            self._distance = 0.0
            self._rotation = 0.0
            return None
        if abs(v) >= self.standstill_linear_mps:
            self._distance += math.hypot(x - previous[0], y - previous[1])
        if abs(w) >= self.standstill_angular_radps:
            self._rotation += angular_distance(yaw, previous[2])
        if self._distance >= self.motion_m or self._rotation >= self.motion_rad:
            result = (self._distance, self._rotation)
            self.triggers += 1
            self.last_trigger = (now, *result)
            self._distance = 0.0
            self._rotation = 0.0
            return result
        return None


@dataclass(frozen=True)
class PolicyInputs:
    """Was der Waechter je Takt weiss. Vorgaben sind die sichere Seite.

    ``loss``: Art der Sperre jetzt ('none' bei Freigabe; 'refuted' und
    'unconfirmed' aus der Halteregel, 'unbidden' nur mit dem Zusatz
    "Bewegung scharf", 'occluded', sonst 'other').
    ``initial_start``: noch nie freigegeben seit Start oder Kartenwechsel.
    ``order``: Zustand des Suchauftrags der aktuellen Generation.
    ``order_no_fit``: Der erschoepfte Auftrag verfehlte Score oder
    Wandtrefferquote des Starts (localization_contract.global_scan_exhaustion
    'no_fit'): Der Scan passt nirgends gut genug zur Karte.
    ``check_verdict``: Urteil der juengsten frischen Probe der Lagepruefung
    zum aktuellen Auftrag, sonst None.
    ``search_possible_here``: Die Suche liesse die geglaubte Lage zu (Freiraum
    der Karte mindestens die Grenze der Suche); None, wenn unbekannt.
    ``standing``: |v| < 0,005 m/s und |w| < 0,01 rad/s.
    ``odom_path_m``: aufsummierter Weg ueber dem Totband (waechst nur).
    ``commanded_motion``: seit der letzten Freigabe mit Befehl gefahren.
    ``unbidden``: Bewegung ohne Befehl seit dem vorigen Takt erkannt.
    ``look_around_result``: Ergebnis des Umsehen-Knotens fuer das Fenster
    ``look_around_result_window``, mit Grund ``look_around_reason``.
    """
    now: float
    ready: bool
    loss: str = 'other'
    initial_start: bool = False
    order: str = 'none'
    order_no_fit: bool = False
    check_verdict: Optional[str] = None
    search_possible_here: Optional[bool] = None
    odom_fresh: bool = False
    standing: bool = False
    odom_path_m: float = 0.0
    commanded_motion: bool = False
    unbidden: bool = False
    look_around_enabled: bool = False
    look_around_available: bool = False
    look_around_locked: str = ''
    look_around_result: Optional[str] = None
    look_around_result_window: int = 0
    look_around_reason: str = ''


@dataclass(frozen=True)
class PolicyOutput:
    phase: str                    # eine aus PHASES
    start_order: bool             # Waechter startet jetzt einen Suchauftrag
    window_id: int                # 0 = kein Umsehen-Fenster
    episode: int
    failed_orders: int
    orders_max: int
    look_around_step: int         # Umsehen-Schritte in diesem Verlust
    reason: str
    hold: bool                    # Freigabe zusaetzlich halten
    cause: str                    # '' | 'start' | 'refuted' | 'unconfirmed' | 'unbidden'
    displacement_suspected: bool  # spricht etwas fuer ein Versetzen?
    help_reason: str              # Kennwort, nur in needs_help
    loss_detected: bool           # in diesem Takt neu verloren
    step_follows: bool = False    # nur beharrlich: gleich bewegt er sich


class RelocalizationPolicy:
    """Ablauf "im Stand neu suchen" (Entwurf 2.5, Abschnitt 3.2 und 3.3)."""

    def __init__(self, *, orders_without_turn: int = ORDERS_WITHOUT_TURN,
                 look_around_steps: int = LOOK_AROUND_STEPS,
                 pause_s: float = PAUSE_S,
                 order_timeout_s: float = ORDER_TIMEOUT_S,
                 standstill_time_s: float = STANDSTILL_TIME_S,
                 relapse_time_s: float = RELAPSE_TIME_S,
                 episode_reset_distance_m: float = EPISODE_RESET_DISTANCE_M,
                 look_around_timeout_s: float = LOOK_AROUND_TIMEOUT_S,
                 persistent: bool = False):
        self.persistent = _flag(persistent, 'persistent')
        self.orders_without_turn = _count(
            orders_without_turn, 'orders_without_turn')
        self.look_around_steps = _count(look_around_steps, 'look_around_steps')
        self.pause_s = _positive(pause_s, 'pause_s')
        self.order_timeout_s = _positive(order_timeout_s, 'order_timeout_s')
        self.standstill_time_s = _positive(standstill_time_s, 'standstill_time_s')
        self.relapse_time_s = _positive(relapse_time_s, 'relapse_time_s')
        self.episode_reset_distance_m = _positive(
            episode_reset_distance_m, 'episode_reset_distance_m')
        self.look_around_timeout_s = _positive(
            look_around_timeout_s, 'look_around_timeout_s')
        self._episode = 1
        self._window_counter = 0
        self._ever_ready = False
        self._last_now: Optional[float] = None
        self._standing_since: Optional[float] = None
        self._step_announced = False
        self._clear_flow()
        self._phase = 'start'
        self._cause = 'start'

    # ------------------------------------------------------------------
    # Zustand
    # ------------------------------------------------------------------
    def _clear_flow(self) -> None:
        self._failed = 0
        self._phase = 'start'
        self._cause = ''
        self._moved = False
        # Zeit einer Bewegung ohne Befehl bei Freigabe oder in den Phasen
        # unchecked/occluded, die noch keine spaetere Probe bestaetigt hat.
        self._moved_at: Optional[float] = None
        self._contradicted = False
        self._order_active = False
        self._order_accepted = False
        self._order_started_at: Optional[float] = None
        self._orders_in_loss = 0
        self._last_failure: Optional[str] = None
        self._last_failure_no_fit = False
        self._pause_until: Optional[float] = None
        self._steps_used = 0
        self._ready_since: Optional[float] = None
        self._turn_lock_code = ''
        self._turn_lock_text = ''
        self._episode_turns = False
        self._window_id = 0
        self._window_opened_at: Optional[float] = None
        self._released_from_order = False
        self._released_at: Optional[float] = None
        self._path_at_release: Optional[float] = None
        self._recovered = False
        self._help_code = ''
        self._help_text = ''
        self._wait_text = ''
        self._start_order = False
        self._loss_detected = False
        # Nur beharrlich: misslungene Schritte in Folge mit dem letzten Grund,
        # nach der Pause erst suchen (statt des naechsten Schritts), Beginn
        # von "Sicht verdeckt" im Stand und von "braucht Hilfe".
        self._refusals = 0
        self._refusal = ('', '')
        self._search_next = False
        self._view_since: Optional[float] = None
        self._help_since: Optional[float] = None

    def reset(self) -> None:
        """Kartenwechsel: neuer Fall, Ablauf wie nach dem Start.

        Fenster-Nummern laufen weiter (jede nur einmal); ob Amadeus in diesem
        Lauf schon einmal freigegeben war, bleibt erhalten.
        """
        self._clear_flow()
        self._episode += 1
        self._phase = 'start'
        self._cause = 'start'

    @property
    def phase(self) -> str:
        return self._phase

    def _new_episode(self) -> None:
        self._episode += 1
        self._failed = 0
        self._released_from_order = False
        self._last_failure = None
        self._last_failure_no_fit = False

    def _turns_possible(self, i: PolicyInputs) -> bool:
        if self.persistent:
            return (
                i.look_around_enabled and not i.look_around_locked
                and self._steps_used < self.look_around_steps
                and self._refusals < STEP_REFUSALS_MAX)
        return (
            i.look_around_enabled and self._ever_ready and not i.initial_start
            and not self._turn_lock_code
            and self._steps_used < self.look_around_steps)

    def _step_follows(self, i: PolicyInputs) -> bool:
        """Beharrlich: Folgt auf die Pause ein Schritt statt einer Suche?

        Nur nach einer Suche, die im Stand nichts Haltbares fand. Nach einem
        Rueckfall sucht er erst im Stand; nach einer Suche ohne Ergebnis in
        der Frist fehlt nicht die Sicht, sondern die Suche selbst.
        """
        return (
            self.persistent and not self._search_next
            and self._last_failure in ('exhausted', 'refuted_after_accept')
            and self._turns_possible(i))

    def _searching_in_help(self) -> bool:
        """Beharrlich: In "braucht Hilfe" laeuft gerade eine Suche im Stand."""
        return (
            self.persistent and self._phase == 'needs_help'
            and self._order_active)

    def _orders_max(self) -> int:
        if self.persistent:
            # In "braucht Hilfe" laufen weitere Suchen: Die Zahl waechst mit.
            return max(1 + self.look_around_steps, self._failed + 1)
        if self._episode_turns:
            return max(self.orders_without_turn, 1 + self.look_around_steps)
        return self.orders_without_turn

    def _displacement_suspected(self) -> bool:
        return self._moved or self._contradicted

    def _stood_still(self, i: PolicyInputs) -> bool:
        return (
            self._standing_since is not None
            and i.now - self._standing_since >= self.standstill_time_s)

    # ------------------------------------------------------------------
    # Takt
    # ------------------------------------------------------------------
    def step(self, inputs: PolicyInputs) -> PolicyOutput:
        i = self._checked(inputs)
        if self._last_now is not None and i.now < self._last_now:
            raise ValueError('Zeit des Ablaufs laeuft rueckwaerts')
        self._last_now = i.now
        self._advance(i)
        # Angekuendigt, bevor er sich bewegt: Wer daneben steht, soll es
        # vorher lesen koennen.
        self._step_announced = (
            self._phase == 'pausing' and self._step_follows(i))
        return self._output()

    def _advance(self, i: PolicyInputs) -> None:
        self._start_order = False
        self._loss_detected = False
        if i.odom_fresh and i.standing:
            if self._standing_since is None:
                self._standing_since = i.now
        else:
            self._standing_since = None
        if i.unbidden:
            self._on_unbidden(i)
        if i.ready:
            # Freigabe gegen den Ablauf (etwa die spaete Annahme eines
            # verworfenen Auftrags): kein Erfolg, hold bleibt gesetzt.
            if self._phase not in HOLD_PHASES or self._searching_in_help():
                self._on_ready(i)
            return
        self._release_over(i)
        if self._phase in ('localized', 'unchecked', 'occluded'):
            if i.loss in SEARCH_LOSSES:
                self._begin_loss(i)
            elif i.loss == 'occluded':
                self._phase = 'occluded'
            else:
                self._phase = 'unchecked'
        if self._phase in ('start', 'searching'):
            self._watch_order(i)
        if self._phase == 'pausing':
            self._after_pause(i)
        if self._phase == 'looking_around':
            self._watch_window(i)
        if self._phase == 'needs_help':
            self._in_needs_help(i)
        if self._phase in ('lost', 'view_blocked'):
            self._before_order(i)

    def _release_over(self, i: PolicyInputs) -> None:
        """Freigabe weg: Beharrlich fuellt nur eine lange die Schritte auf."""
        if (
                self._ready_since is not None
                and i.now - self._ready_since >= STEPS_REFILL_S):
            self._steps_used = 0
        self._ready_since = None

    def _on_unbidden(self, i: PolicyInputs) -> None:
        if self._phase == 'start':
            return  # die erste Suche nach dem Start laeuft wie heute
        self._new_episode()
        if self._phase in _FLOW_PHASES:
            # Jemand hat Amadeus bewegt: laufender Auftrag zaehlt nicht,
            # neuer Fall, neue Suche nach Stillstand.
            self._order_active = False
            self._order_accepted = False
            self._order_started_at = None
            self._window_id = 0
            self._moved = True
            if self._cause != 'start':
                # Ab jetzt steht ein Mensch an ihm: Eine wartende Raumfahrt
                # darf danach nicht von selbst weiter (loss_may_resume liest
                # die Ursache), egal, warum die Lage vorher fehlte.
                self._cause = 'unbidden'
            self._refusals = 0
            self._episode_turns = self._turns_possible(i)
            self._help_code = ''
            self._help_text = ''
            self._phase = 'lost'
            self._wait_text = 'Amadeus wurde bewegt; neue Suche nach Stillstand'
        else:
            # localized, unchecked, occluded: Die Freigabe bleibt (Entwurf
            # 2.5), die Bewegung wird bis zum naechsten Verlust gemerkt. Nach
            # dem Schieben setzen die Proben oft erst aus (AMCL rechnet neu),
            # der Verlust kommt dann Takte spaeter; an der geglaubten Lage
            # steht Amadeus dann nicht mehr (Gegenpruefung W1).
            self._moved_at = i.now

    def _on_ready(self, i: PolicyInputs) -> None:
        if self._phase != 'localized':
            if self._phase in ('start', 'searching', 'needs_help'):
                # Freigabe nach einem Suchauftrag (auch der ersten Suche;
                # aus needs_help nur beharrlich, nach der Suche im Stand).
                self._released_from_order = True
                self._released_at = i.now
                self._path_at_release = i.odom_path_m
                # "wiedergefunden" nur nach einem Verlust: Der erste Start
                # (auch nach gescheitertem erstem Auftrag) findet zum ersten
                # Mal (Gegenpruefung, Erststart).
                self._recovered = (
                    self._phase != 'start' and self._cause != 'start')
            # Budget des Umsehens gilt je Verlust: zurueck erst mit Freigabe.
            self._order_active = False
            self._order_accepted = False
            self._order_started_at = None
            self._orders_in_loss = 0
            self._ready_since = i.now
            if not self.persistent:
                self._steps_used = 0
            self._turn_lock_code = ''
            self._turn_lock_text = ''
            self._episode_turns = False
            self._window_id = 0
            self._pause_until = None
            self._help_code = ''
            self._help_text = ''
            self._cause = ''
            self._moved = False
            self._contradicted = False
            self._refusals = 0
        self._ever_ready = True
        self._phase = 'localized'
        if (
                self._moved_at is not None
                and i.check_verdict == 'confirmed'
                and i.now - self._moved_at > self.relapse_time_s):
            # Eine Probe nach der Bewegung bestaetigt die Lage bei Freigabe:
            # Das Urteil ist hoechstens die Frist der Lagepruefung alt, und die
            # Rueckfallzeit ist diese Frist (Entwurf 2.5); nach ihr stammt es
            # sicher von einer Probe nach der Bewegung.
            self._moved_at = None
        if (
                self._released_from_order
                and i.odom_path_m - self._path_at_release
                >= self.episode_reset_distance_m):
            self._new_episode()  # mit Freigabe weit genug gefahren

    def _begin_loss(self, i: PolicyInputs) -> None:
        self._loss_detected = True
        relapse = False
        if self._released_from_order:
            held_s = i.now - self._released_at
            if not i.commanded_motion and held_s > self.relapse_time_s:
                # Verlust im Stand, nachdem die Freigabe laenger hielt: Die
                # Pruefung haette eine falsche Annahme laengst widerlegt; es
                # hat sich etwas geaendert.
                self._new_episode()
            elif i.loss == 'refuted':
                # Rueckfall: binnen der Rueckfallzeit oder nach einer Fahrt
                # mit Befehl unter 1,0 m widerlegt. Nur eine widerlegte Lage
                # spricht gegen die Annahme; Neues im Blick nicht (3.12 a).
                relapse = (
                    held_s <= self.relapse_time_s
                    or i.odom_path_m - self._path_at_release
                    < self.episode_reset_distance_m)
        self._released_from_order = False
        self._recovered = False
        self._moved = (
            i.loss == 'unbidden' or i.unbidden or self._moved_at is not None)
        # Kurz vor dem Verlust geschoben: Das ist die Ursache, nicht die Probe,
        # die danach widerspricht.
        self._cause = 'unbidden' if self._moved else i.loss
        self._moved_at = None
        self._contradicted = i.loss == 'refuted'
        self._orders_in_loss = 0
        if not self.persistent:
            self._steps_used = 0
        self._turn_lock_code = ''
        self._turn_lock_text = ''
        self._view_since = None
        self._episode_turns = self._turns_possible(i)
        self._help_code = ''
        self._help_text = ''
        self._wait_text = ''
        self._phase = 'lost'
        if relapse:
            self._fail(i, 'relapse')

    def _watch_order(self, i: PolicyInputs) -> None:
        if self._phase == 'start' and self._order_started_at is None:
            if i.order == 'none':
                self._wait_text = 'erste Suche wartet auf ihre Voraussetzungen'
                return
            self._order_active = True
            self._order_started_at = i.now
        if i.order == 'exhausted':
            self._fail(i, 'exhausted', no_fit=i.order_no_fit)
            return
        if i.order == 'refuted_after_accept' or (
                i.order == 'accepted' and i.loss in SEARCH_LOSSES):
            self._fail(i, 'refuted_after_accept')
            return
        if i.order == 'accepted':
            self._order_accepted = True
        if (
                not self._order_accepted
                and i.now - self._order_started_at > self.order_timeout_s):
            self._fail(i, 'timeout')
            return
        self._wait_text = (
            'Suchtreffer angenommen, warte auf Bestaetigung'
            if self._order_accepted else 'Suche laeuft')

    def _fail(self, i: PolicyInputs, kind: str, *, no_fit: bool = False) -> None:
        self._failed += 1
        self._last_failure = kind
        self._last_failure_no_fit = bool(no_fit) and kind == 'exhausted'
        self._order_active = False
        self._order_accepted = False
        self._order_started_at = None
        self._search_next = False
        if self.persistent:
            # Weiter nach einem Rueckfall (in diesem Verlust lief noch keine
            # Suche) und solange ein Schritt moeglich ist; sonst wie ohne
            # Umsehen: eine Wiederholung nur fuer Fluechtiges.
            done = not (
                kind == 'relapse' or self._step_follows(i)
                or self._failed < self.orders_without_turn)
        else:
            done = self._failed >= self._orders_max()
        if done:
            self._enter_needs_help(*self._exhausted_help(i))
        else:
            self._phase = 'pausing'
            self._pause_until = i.now + self.pause_s

    def _exhausted_help(self, i: PolicyInputs) -> Tuple[str, str]:
        if self.persistent and i.look_around_locked:
            return 'look_around_locked', i.look_around_locked
        if self.persistent and self._refusals >= STEP_REFUSALS_MAX:
            return self._refusal
        if self._last_failure_no_fit:
            code = 'no_fit' if self._displacement_suspected() else 'view_blocked'
            return code, HELP_TEXTS[code]
        if self._turn_lock_code:
            return self._turn_lock_code, self._turn_lock_text
        if self.persistent and self._steps_used >= self.look_around_steps:
            return 'steps_used', HELP_TEXTS['steps_used']
        if (
                not self.persistent
                and i.look_around_enabled and self._ever_ready
                and not i.initial_start and not self._episode_turns
                and self._steps_used >= self.look_around_steps):
            return 'turn_budget_used', HELP_TEXTS['turn_budget_used']
        if self._last_failure in ('relapse', 'refuted_after_accept'):
            return 'found_then_lost', HELP_TEXTS['found_then_lost']
        if self._last_failure == 'timeout':
            return 'order_timeout', HELP_TEXTS['order_timeout']
        return 'no_unique_place', HELP_TEXTS['no_unique_place']

    def _enter_needs_help(self, code: str, text: str) -> None:
        self._phase = 'needs_help'
        self._help_code = code
        self._help_text = text
        self._window_id = 0
        self._pause_until = None
        self._help_since = self._last_now
        # Beharrlich: je Runde in "braucht Hilfe" hoechstens ein Schritt.
        self._refusals = min(self._refusals, STEP_REFUSALS_MAX - 1)

    def _step_failed(self, i: PolicyInputs, code: str, text: str, *,
                     moved: bool) -> None:
        """Beharrlich: Ein Schritt kam nicht zustande oder brach ab."""
        self._refusals += 1
        self._refusal = (code, text)
        if moved:
            # Die Blickrichtung kann sich geaendert haben: gleich suchen.
            self._phase = 'lost'
            self._wait_text = 'Umsehen abgebrochen; Suche nach Stillstand'
        elif self._refusals >= STEP_REFUSALS_MAX:
            self._enter_needs_help(code, text)
        else:
            self._search_next = True
            self._phase = 'pausing'
            self._pause_until = i.now + REFUSAL_PAUSE_S

    def _open_window(self, i: PolicyInputs) -> None:
        self._window_counter += 1
        self._window_id = self._window_counter
        self._steps_used += 1
        self._window_opened_at = i.now
        self._phase = 'looking_around'

    def _lock_turn(self, code: str, text: str) -> None:
        self._turn_lock_code = code
        self._turn_lock_text = text
        self._episode_turns = False

    def _after_pause(self, i: PolicyInputs) -> None:
        if i.now < self._pause_until:
            self._wait_text = 'Pause vor der naechsten Suche'
            return
        if self.persistent:
            if not self._step_follows(i):
                self._phase = 'lost'
            elif not i.look_around_available:
                self._step_failed(
                    i, 'look_around_unavailable',
                    HELP_TEXTS['look_around_unavailable'], moved=False)
            elif self._stood_still(i):
                self._open_window(i)
            return
        if (
                self._last_failure == 'exhausted' and self._episode_turns
                and self._turns_possible(i)):
            if not i.look_around_available:
                self._lock_turn(
                    'look_around_unavailable',
                    HELP_TEXTS['look_around_unavailable'])
                if self._failed >= self._orders_max():
                    self._enter_needs_help(*self._exhausted_help(i))
                else:
                    self._phase = 'lost'
                return
            if not self._stood_still(i):
                self._wait_text = 'wartet auf Stillstand vor dem Umsehen'
                return
            self._open_window(i)
            return
        self._phase = 'lost'

    def _watch_window(self, i: PolicyInputs) -> None:
        if (
                i.look_around_result is not None
                and i.look_around_result_window == self._window_id):
            result = i.look_around_result
            self._window_id = 0
            if result == 'turned':
                self._refusals = 0
                self._phase = 'lost'
                self._wait_text = 'Umsehen beendet; Suche nach Stillstand'
                return
            default = (
                'Umsehen abgelehnt' if result == 'declined'
                else 'Umsehen abgebrochen')
            text = i.look_around_reason.strip() or default
            if self.persistent:
                if result == 'declined':
                    self._steps_used -= 1  # nichts bewegt: zaehlt nicht
                self._step_failed(
                    i, f'look_around_{result}', text,
                    moved=result == 'aborted')
                return
            self._after_turn_failure(i, f'look_around_{result}', text)
            return
        if i.now - self._window_opened_at > self.look_around_timeout_s:
            self._window_id = 0
            if self.persistent:
                self._step_failed(
                    i, 'look_around_timeout',
                    HELP_TEXTS['look_around_timeout'], moved=True)
                return
            self._after_turn_failure(
                i, 'look_around_timeout', HELP_TEXTS['look_around_timeout'])
            return
        self._wait_text = 'Umsehen laeuft'

    def _after_turn_failure(self, i: PolicyInputs, code: str, text: str) -> None:
        # In diesem Verlust kein Umsehen mehr; lief erst ein Auftrag, folgt
        # noch die eine Wiederholung ohne Drehen.
        self._lock_turn(code, text)
        if self._failed >= self._orders_max():
            self._enter_needs_help(*self._exhausted_help(i))
        else:
            self._phase = 'lost'

    def _in_needs_help(self, i: PolicyInputs) -> None:
        if self.persistent:
            # Kein Ende: im Stand weitersuchen; die Phase bleibt, damit die
            # Bitte um Hilfe stehen bleibt.
            if self._order_active:
                self._watch_order(i)
            elif (
                    i.now - self._help_since >= HELP_RETRY_S
                    and self._stood_still(i)):
                self._start_search(i)
            return
        # Nur ein ausdrueckliches "die Suche liesse die Lage zu" hebt "hier
        # kann ich nicht suchen" auf; "unbekannt" nicht.
        if self._help_code == 'cannot_search_here' and (
                i.search_possible_here is True):
            self._help_code = ''
            self._help_text = ''
            self._phase = 'lost'

    def _before_order(self, i: PolicyInputs) -> None:
        if i.check_verdict == 'refuted':
            self._contradicted = True  # die Pruefung widerlegt die Lage
        # Etwas Neues verdeckt die Sicht, nichts spricht fuer ein Versetzen:
        # erst suchen, wenn die Sicht frei ist (3.12 a). Gilt vom Verlust an,
        # auch waehrend Amadeus noch ausrollt, damit Status und Meldung nie
        # "verloren" zeigen (Gegenpruefung W2).
        view_blocked = (
            not self._moved and self._cause == 'unconfirmed'
            and not self._contradicted and self._orders_in_loss == 0
            and i.check_verdict in VIEW_BLOCKED_VERDICTS)
        if self.persistent and view_blocked and self._stood_still(i):
            if self._view_since is None:
                self._view_since = i.now
            view_blocked = i.now - self._view_since < VIEW_WAIT_S
        waiting = 'view_blocked' if view_blocked else 'lost'
        if not i.odom_fresh:
            self._phase = waiting
            self._wait_text = 'Odometrie fehlt; keine Suche'
            return
        if not self._stood_still(i):
            self._phase = waiting
            self._wait_text = 'wartet auf Stillstand'
            return
        if not self._moved and self._cause in ('refuted', 'unconfirmed'):
            # Ohne Bewegung ohne Befehl steht Amadeus nahe der geglaubten
            # Lage. Laesst die Suche dort keine Lage zu, waere jeder Treffer
            # falsch: keine Versuche verbrauchen (Entscheidung 3.11).
            if i.search_possible_here is False and not self.persistent:
                self._enter_needs_help(
                    'cannot_search_here', HELP_TEXTS['cannot_search_here'])
                return
            if view_blocked:
                self._phase = 'view_blocked'
                return
        self._phase = 'searching'
        self._start_search(i)

    def _start_search(self, i: PolicyInputs) -> None:
        self._start_order = True
        self._order_active = True
        self._order_accepted = False
        self._order_started_at = i.now
        self._orders_in_loss += 1
        self._wait_text = 'Suche laeuft'

    # ------------------------------------------------------------------
    # Ausgabe
    # ------------------------------------------------------------------
    def _reason(self) -> str:
        phase = self._phase
        if phase == 'localized':
            return 'Standort wiedergefunden' if self._recovered else ''
        if phase == 'unchecked':
            return 'Standort nicht bestaetigt; keine neue Suche'
        if phase == 'occluded':
            return 'Standort nicht pruefbar: Sicht verdeckt; Amadeus wartet ohne Suche'
        if phase == 'needs_help':
            return 'Braucht Hilfe: ' + self._help_text
        prefix = _CAUSE_TEXTS.get(self._cause, 'Standort nicht bestaetigt')
        if self._moved and self._cause != 'unbidden':
            prefix += '; Amadeus wurde bewegt'
        orders = self._orders_max()
        if self.persistent and phase in ('searching', 'start', 'pausing'):
            detail = self._persistent_detail()
        elif phase == 'view_blocked':
            detail = (
                'Sicht verdeckt: etwas Neues steht dicht vor dem Laser, nichts '
                'spricht fuer ein Versetzen; Amadeus wartet auf freie Sicht '
                'und sucht dann neu')
        elif phase in ('searching', 'start'):
            detail = f'Suche {self._failed + 1} von {orders}: {self._wait_text}'
        elif phase == 'pausing':
            detail = f'Suche {self._failed} von {orders} gescheitert'
            if self._last_failure_no_fit:
                detail += ' (der Scan passt nirgends gut genug zur Karte)'
            detail += '; Pause'
        elif phase == 'looking_around':
            detail = (
                f'Amadeus sieht sich um: Schritt {self._steps_used} von '
                f'{self.look_around_steps}')
        else:
            detail = self._wait_text
        return f'{prefix}. {detail}' if detail else prefix

    def _persistent_detail(self) -> str:
        """Beharrlich: Was tut Amadeus gerade, und bewegt er sich gleich?"""
        if self._phase != 'pausing':
            return f'Suche {self._failed + 1}: {self._wait_text}'
        if self._step_announced:
            return (
                f'Suche {self._failed} ohne eindeutige Stelle; gleich bewegt '
                'sich Amadeus von selbst ein kleines Stueck, um sich '
                f'umzusehen (Schritt {self._steps_used + 1} von '
                f'{self.look_around_steps})')
        if self._search_next:
            return (
                f'Umsehen ging gerade nicht ({self._refusal[1]}); gleich '
                'neuer Versuch')
        return f'Suche {self._failed} gescheitert; Pause'

    def _output(self) -> PolicyOutput:
        phase = self._phase
        return PolicyOutput(
            phase=phase,
            start_order=self._start_order,
            window_id=self._window_id if phase == 'looking_around' else 0,
            episode=self._episode,
            failed_orders=self._failed,
            orders_max=self._orders_max(),
            look_around_step=self._steps_used,
            reason=self._reason(),
            hold=phase in HOLD_PHASES and not self._searching_in_help(),
            cause='' if phase == 'localized' else self._cause,
            displacement_suspected=self._displacement_suspected(),
            help_reason=self._help_code if phase == 'needs_help' else '',
            loss_detected=self._loss_detected,
            step_follows=self._step_announced)

    @staticmethod
    def _checked(i: PolicyInputs) -> PolicyInputs:
        if not isinstance(i, PolicyInputs):
            raise ValueError('Eingaenge muessen PolicyInputs sein')
        _finite(i.now, 'now')
        _finite(i.odom_path_m, 'odom_path_m')
        for name in (
                'ready', 'initial_start', 'order_no_fit', 'odom_fresh',
                'standing', 'commanded_motion', 'unbidden',
                'look_around_enabled', 'look_around_available'):
            _flag(getattr(i, name), name)
        if not isinstance(i.look_around_locked, str):
            raise ValueError('look_around_locked muss Text sein')
        if i.loss not in LOSS_KINDS:
            raise ValueError(f'loss ist ungueltig: {i.loss!r}')
        if i.order not in ORDER_STATES:
            raise ValueError(f'order ist ungueltig: {i.order!r}')
        if i.check_verdict is not None and i.check_verdict not in (
                *POSE_CHECK_VERDICTS, 'skipped'):
            raise ValueError(f'check_verdict ist ungueltig: {i.check_verdict!r}')
        if i.search_possible_here is not None:
            _flag(i.search_possible_here, 'search_possible_here')
        if (
                i.look_around_result is not None
                and i.look_around_result not in LOOK_AROUND_RESULTS):
            raise ValueError(
                f'look_around_result ist ungueltig: {i.look_around_result!r}')
        if (
                isinstance(i.look_around_result_window, bool)
                or not isinstance(i.look_around_result_window, int)
                or i.look_around_result_window < 0):
            raise ValueError('look_around_result_window ist ungueltig')
        if not isinstance(i.look_around_reason, str):
            raise ValueError('look_around_reason muss Text sein')
        return i

"""Side-effect-free mission execution policy."""

import json
import math
from typing import Any, Iterable, Optional, Set, Tuple


GO_TO_ROOM_SIMULATION_STATUS = 'simulation_only_no_navigation'
GO_TO_ROOM_NAV2_STATUS = 'nav2_explicit_opt_in'

# ---------------------------------------------------------------------------
# Paket Wiederfinden, Stufe pruefen (report_localization_state): Standort-
# zustand des localization_guard melden (Entwurf Wiederfinden 2.9,
# Entscheidung 3.10). Die Texte stehen woertlich hier, damit Auftraege sie
# mit grep finden; der Missionsdienst bildet sie nur ueber die Funktionen
# unten.
# ---------------------------------------------------------------------------
# Phasen im Status des Waechters (gleich relocalization_policy.PHASES; ein
# Test haelt die Gleichheit fest). Stufe a sendet start, localized,
# unchecked, occluded und lost; die uebrigen kommen mit Stufe b und c.
LOCALIZATION_PHASES = (
    'start', 'localized', 'unchecked', 'occluded', 'lost', 'view_blocked',
    'searching', 'pausing', 'looking_around', 'needs_help')
# Phasen nach einem Verlust: Danach heisst eine Freigabe "wiedergefunden".
LOCALIZATION_LOSS_PHASES = (
    'lost', 'view_blocked', 'searching', 'pausing', 'looking_around',
    'needs_help')
# Arten eines Verlusts (loss.kind im Status des Waechters), nach denen die
# Lage widerlegt ist oder Amadeus ohne Fahrbefehl bewegt wurde: "verloren".
LOCALIZATION_LOST_KINDS = ('refuted', 'unbidden')
# Neues im Blick, die Lage ist nicht widerlegt (Entscheidung 3.12 a): nicht
# "verloren", eigener Text.
LOCALIZATION_UNCONFIRMED_KIND = 'unconfirmed'
# Amadeus wurde ohne Fahrbefehl bewegt (nur mit dem Zusatz bewegung_scharf
# des Waechters, unbidden_motion_loss): "verloren" mit diesem Grund, nicht
# "Der Laser passt nicht mehr zur Karte".
LOCALIZATION_UNBIDDEN_KIND = 'unbidden'
# Arten einer Freigabe (pose_check.kind bei ready true).
LOCALIZATION_RELEASE_KINDS = ('confirmed', 'supported')
# Wie das Missionskommando: groessere Status sind kein Status des Waechters.
LOCALIZATION_REPORT_MAX_BYTES = 64 * 1024

LOCALIZATION_TEXT_LOST_NO_SEARCH = (
    'Standort verloren: Der Laser passt nicht mehr zur Karte. '
    'Start beenden und neu starten.')
LOCALIZATION_TEXT_SEARCHING = 'Standort verloren. Amadeus sucht sich neu'
# Nach K-6k (Entscheidung 3.12 a): Verlust "unconfirmed" heisst nicht
# "verloren" und nicht "Der Laser passt nicht mehr zur Karte".
LOCALIZATION_TEXT_UNCONFIRMED_NO_SEARCH = (
    'Standort nicht mehr bestätigt: Neues im Blick, der Laser widerspricht '
    'der Karte nicht. Start beenden und neu starten.')
LOCALIZATION_TEXT_SEARCHING_UNCONFIRMED = (
    'Standort nicht mehr bestätigt (Neues im Blick). Amadeus sucht sich neu')
# Zusatz bewegung_scharf: ohne Stufe suchen fuehrt nur der Neustart aus dem
# Verlust, mit Stufe suchen sucht der Waechter nach Stillstand neu.
LOCALIZATION_TEXT_UNBIDDEN_NO_SEARCH = (
    'Standort verloren: Amadeus wurde ohne Fahrbefehl bewegt. '
    'Start beenden und neu starten.')
LOCALIZATION_TEXT_SEARCHING_UNBIDDEN = (
    'Standort verloren: Amadeus wurde ohne Fahrbefehl bewegt. Amadeus sucht '
    'sich neu')
# Erster Start mit Stufe b, erster Suchauftrag gescheitert: nichts verloren.
LOCALIZATION_START_CAUSE = 'start'
LOCALIZATION_TEXT_SEARCHING_START = (
    'Standort beim Start noch nicht gefunden. Amadeus sucht')
LOCALIZATION_TEXT_OCCLUDED = (
    'Standort nicht prüfbar: Der Laser sieht fast nur Neues. Amadeus wartet.')
# Nach K-6k (Entscheidung 3.12 a): Etwas Neues dicht vor dem Laser und nichts
# spricht fuer ein Versetzen; das heisst nicht "verloren".
LOCALIZATION_TEXT_VIEW_BLOCKED = (
    'Standort nicht prüfbar: Etwas Neues steht dicht vor dem Laser. '
    'Amadeus wartet auf freie Sicht und sucht dann neu.')
LOCALIZATION_TEXT_UNCHECKED = 'Standort nicht bestätigt: '
LOCALIZATION_TEXT_LOOKING_AROUND = 'Amadeus sieht sich um: dreht auf der Stelle'
# "Braucht Hilfe" gibt es nur mit Stufe suchen. Dort darf Amadeus bei
# laufendem Start geschoben werden (Entscheidung des Projektinhabers vom
# 12.12.2026, KONZEPT 10.17, AGENTS.md): Der Waechter beginnt bei Bewegung
# ohne Befehl einen neuen Fall und sucht nach dem Stillstand neu. Die
# Odometrie sieht beim Schieben nur die Drehung (K-6k), daher "dabei etwas
# drehen"; bleibt die neue Suche aus, ist der Neustart der Rueckfall (wie
# raumfahrt_pruefen WIEDERFINDEN_HILFE_RAT).
LOCALIZATION_TEXT_NEEDS_HELP = (
    'Amadeus findet seinen Standort nicht und braucht Hilfe: an eine freie '
    'Stelle schieben (etwa in die Mitte des Raums) und dabei etwas drehen, '
    'dann sucht er von selbst neu. Sucht er nicht neu: Start beenden und neu '
    'starten.')
# Beharrliche Suche (Waechter mit persistent_search, KONZEPT 10.42): Nach
# jeder erfolglosen Suche bewegt sich Amadeus von selbst ein kleines Stueck.
# Das steht in der App, bevor er es tut. "Braucht Hilfe" ist dort kein Ende.
LOCALIZATION_TEXT_STEP_FOLLOWS = (
    'Gleich dreht er sich oder fährt ein kurzes Stück vor, um sich '
    'umzusehen. Bitte etwas Platz lassen.')
LOCALIZATION_TEXT_STEPPING = (
    'Amadeus sieht sich um: dreht sich oder fährt ein kurzes Stück vor')
LOCALIZATION_TEXT_NEEDS_HELP_PERSISTENT = (
    'Amadeus findet seinen Standort noch nicht. Er sucht von selbst weiter, '
    'etwa alle 30 Sekunden. Schneller geht es, wenn du ihn an eine freie '
    'Stelle schiebst (etwa in die Mitte des Raums) und dabei etwas drehst.')
LOCALIZATION_TEXT_RECOVERED = 'Standort wiedergefunden. Fahrt neu beauftragen.'
LOCALIZATION_TEXT_SUPPORTED = (
    'Standort nur gestützt: etwas Neues verdeckt die Sicht.')
LOCALIZATION_TEXT_UNKNOWN = 'Standort unbekannt: keine Meldung des Wächters.'
# Freigabe der Art confirmed, aber die juengste Probe bestaetigt nicht
# (widerlegt oder ohne Urteil): kein neuer Auftrag (Gegenpruefung W4).
LOCALIZATION_TEXT_NOT_CONFIRMED_NOW = (
    'Standort nicht bestätigt: Die jüngste Lageprüfung bestätigt die Lage '
    'nicht.')
LOCALIZATION_NO_REASON = 'kein Grund gemeldet'
LOCALIZATION_NO_REPORT = 'keine Meldung des Wächters'

# Ende einer Raumfahrt, die der Missionsdienst wegen fehlender
# Standortfreigabe abgebrochen hat (nach dem Grund des Waechters).
LOSS_END_LOST = 'Raumfahrt beendet: Standort verloren.'
LOSS_END_UNCONFIRMED = (
    'Raumfahrt beendet: Standort nicht mehr bestätigt (Neues im Blick).')
# Zusatz bewegung_scharf: ehrlich, warum (ohne Fahrbefehl bewegt), und mit
# Stufe suchen, dass Amadeus neu sucht. Die Fahrt bleibt beendet.
LOSS_END_UNBIDDEN = (
    'Raumfahrt beendet: Standort verloren, Amadeus wurde ohne Fahrbefehl '
    'bewegt.')
LOSS_END_UNBIDDEN_SEARCHING = (
    'Raumfahrt beendet: Standort verloren, Amadeus wurde ohne Fahrbefehl '
    'bewegt; er sucht sich neu.')
LOSS_END_OCCLUDED = 'Raumfahrt beendet: Standort nicht prüfbar (Sicht verdeckt).'
LOSS_END_STALE = 'Raumfahrt beendet: Lageprüfung ausgefallen.'
LOSS_END_MISSING = 'Raumfahrt beendet: Standortfreigabe fehlt ('
# Ablehnung eines neuen Auftrags ohne streng bestaetigte Lage.
ORDER_REJECT_PREFIX = 'Raumfahrt gesperrt: '


def go_to_room_execution_status(real_navigation_enabled: bool) -> str:
    """Expose whether the separately guarded Nav2 path is enabled."""
    return (
        GO_TO_ROOM_NAV2_STATUS
        if real_navigation_enabled
        else GO_TO_ROOM_SIMULATION_STATUS
    )


def effective_real_types(
        configured_types: Iterable[str], *, enable_real_explore: bool = False
        ) -> Set[str]:
    """Return action-backed types with navigation types fail-closed."""
    blocked = {'go_to_room'}
    if enable_real_explore is not True:
        blocked.add('explore')
    return {str(value) for value in configured_types if str(value) not in blocked}


def execution_mode(command_type: str, real_types: Iterable[str]) -> str:
    """Select ``real`` or ``sim`` without ever activating go_to_room."""
    if command_type == 'go_to_room':
        return 'sim'
    return 'real' if command_type in set(real_types) else 'sim'


def pick_and_place_room_allowed(
        requested_room: Any,
        configured_rooms: Iterable[str]) -> bool:
    """Keep user-declared rooms out of the existing real BT allowlist.

    The current pick-and-place tree ignores ``goal.room`` and drives to a
    separately configured placement pose. A newly drawn semantic room must
    therefore not unlock that real action until a later reviewed BT contract
    explicitly consumes the room binding.
    """
    return isinstance(requested_room, str) and requested_room in set(configured_rooms)


def localization_loss_state(
        ready: bool,
        *,
        now: float,
        loss_started: Optional[float],
        grace_s: float) -> Tuple[Optional[float], bool]:
    """Qualify a localization loss before canceling a running Nav2 action.

    The independent velocity gate still stops motion as soon as ``ready`` is
    false. This state machine only prevents a single short status glitch from
    turning that immediate stop into an irreversible mission cancellation.
    """
    if not math.isfinite(now):
        raise ValueError('now muss endlich sein')
    if not math.isfinite(grace_s) or grace_s <= 0.0:
        raise ValueError('grace_s muss endlich und > 0 sein')
    if ready is True:
        return None, False
    if loss_started is None or not math.isfinite(loss_started) or loss_started > now:
        return now, False
    return loss_started, now - loss_started >= grace_s


# ---------------------------------------------------------------------------
# Paket Wiederfinden, Stufe pruefen: Status des Waechters lesen und melden
# ---------------------------------------------------------------------------
def _optional_text(value: Any) -> Tuple[bool, Optional[str]]:
    """(gueltig, Text oder None); leerer Text gilt als None."""
    if value is None:
        return True, None
    if not isinstance(value, str):
        return False, None
    value = value.strip()
    return True, value or None


def _count(value: Any, minimum: int) -> Optional[int]:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        return None
    return value


def _decode_relocalization(block: Any) -> Optional[dict]:
    """Block ``relocalization`` der Stufe b; None bei jedem Formfehler."""
    if not isinstance(block, dict):
        return None
    failed = _count(block.get('failed_orders'), 0)
    orders_max = _count(block.get('orders_max'), 1)
    step = _count(block.get('look_around_step', 0), 0)
    steps = block.get('look_around_steps')
    if steps is not None:
        steps = _count(steps, 1)
        if steps is None:
            return None
    valid_help, help_text = _optional_text(block.get('help_text'))
    valid_cause, cause = _optional_text(block.get('cause'))
    if None in (failed, orders_max, step) or not (valid_help and valid_cause):
        return None
    displaced = block.get('displacement_suspected')
    # Nur die beharrliche Suche sendet diese beiden Felder.
    persistent = block.get('persistent', False)
    step_follows = block.get('step_follows', False)
    if (
            (displaced is not None and not isinstance(displaced, bool))
            or not isinstance(persistent, bool)
            or not isinstance(step_follows, bool)):
        return None
    return {
        'failed_orders': failed,
        'orders_max': orders_max,
        'look_around_step': step,
        'look_around_steps': steps,
        'help_text': help_text,
        'cause': cause,
        'displaced': displaced is True,
        'persistent': persistent,
        'step_follows': step_follows,
    }


def _unconfirmed_only(relocalization: Optional[dict]) -> bool:
    """Ursache "Neues im Blick" und nichts spricht fuer ein Versetzen.

    Merkt sich der Ablauf eine Bewegung ohne Befehl (Schieben) oder hat die
    Lagepruefung die Lage im Fall widerlegt (``displacement_suspected``),
    heisst der Verlust "verloren", nicht "Neues im Blick" (Entscheidung
    3.12 a gilt nur, solange nichts fuer ein Versetzen spricht;
    Gegenpruefung der Nachbesserungen, Befund B)."""
    return (
        relocalization is not None
        and relocalization['cause'] == LOCALIZATION_UNCONFIRMED_KIND
        and not relocalization['displaced'])


def decode_localization_report(data: Any) -> Optional[dict]:
    """Status des localization_guard (/localization/status_json) lesen.

    Gelesen wird nur ein Status der Stufe pruefen (continuous_pose_check):
    ``schema_version`` 1, ``ready`` als Wahrheitswert, ``phase`` aus
    LOCALIZATION_PHASES, ``reasons`` als Textliste, ``loss`` mit ``kind`` und
    ``reason``, ``pose_check`` mit ``kind`` (Art der Freigabe). ``phase``
    ``localized`` gilt genau mit ``ready`` true und nur mit der Art
    ``confirmed`` oder ``supported``. Ab Stufe b liefert der Waechter dazu den
    Block ``relocalization``: ``failed_orders`` (>= 0), ``orders_max`` (>= 1),
    ``look_around_step`` (>= 0), wahlweise ``look_around_steps`` (>= 1),
    ``help_text`` (Grund in ``needs_help``) und ``cause`` (Ursache des Falls:
    start, refuted, unconfirmed, unbidden); mit beharrlicher Suche dazu
    ``persistent`` und ``step_follows`` (Wahrheitswerte).

    Rueckgabe: dict mit ``phase``, ``ready``, ``loss`` (Art), ``reason``
    (Grund des Waechters: loss.reason, sonst der erste aus reasons),
    ``release_kind``, ``verdict`` (Urteil der juengsten gewerteten Probe,
    pose_check.verdict, oder None), ``newest_verdict`` (Urteil der
    juengsten Probe ueberhaupt, auch "skipped", pose_check.newest_verdict,
    oder None), ``reasons``, ``relocalization`` (dict
    oder None). Bei jedem Formfehler None (fail-closed: "Standort
    unbekannt", keine Annahme).
    """
    if not isinstance(data, str) or len(data.encode('utf-8', 'replace')) > (
            LOCALIZATION_REPORT_MAX_BYTES):
        return None
    try:
        payload = json.loads(data)
    except (ValueError, TypeError, RecursionError):
        return None
    if not isinstance(payload, dict):
        return None
    version = payload.get('schema_version')
    if isinstance(version, bool) or version != 1:
        return None
    ready = payload.get('ready')
    phase = payload.get('phase')
    reasons = payload.get('reasons')
    loss = payload.get('loss')
    pose_check = payload.get('pose_check', {})
    if (
            not isinstance(ready, bool)
            or not isinstance(phase, str) or phase not in LOCALIZATION_PHASES
            or not isinstance(reasons, list)
            or not all(isinstance(item, str) for item in reasons)
            or not isinstance(loss, dict)
            or not isinstance(pose_check, dict)):
        return None
    valid_kind, loss_kind = _optional_text(loss.get('kind'))
    valid_reason, loss_reason = _optional_text(loss.get('reason'))
    valid_release, release_kind = _optional_text(pose_check.get('kind'))
    valid_verdict, verdict = _optional_text(pose_check.get('verdict'))
    valid_newest, newest_verdict = _optional_text(
        pose_check.get('newest_verdict'))
    if not (valid_kind and valid_reason and valid_release and valid_verdict
            and valid_newest):
        return None
    if (phase == 'localized') != ready:
        return None
    if ready and release_kind not in LOCALIZATION_RELEASE_KINDS:
        return None
    relocalization = None
    if payload.get('relocalization') is not None:
        relocalization = _decode_relocalization(payload['relocalization'])
        if relocalization is None:
            return None
    first_reason = next(
        (item.strip() for item in reasons if item.strip()), None)
    return {
        'phase': phase,
        'ready': ready,
        'loss': loss_kind,
        'reason': loss_reason or first_reason,
        'release_kind': release_kind,
        'verdict': verdict,
        'newest_verdict': newest_verdict,
        'reasons': tuple(reasons),
        'relocalization': relocalization,
    }


def _searching_text(report: dict) -> str:
    relocalization = report['relocalization']
    if relocalization is None:
        return f'{LOCALIZATION_TEXT_SEARCHING}.'
    text = LOCALIZATION_TEXT_SEARCHING
    if _unconfirmed_only(relocalization):
        text = LOCALIZATION_TEXT_SEARCHING_UNCONFIRMED
    elif relocalization['cause'] == LOCALIZATION_START_CAUSE:
        text = LOCALIZATION_TEXT_SEARCHING_START
    elif _loss_kind(report) == LOCALIZATION_UNBIDDEN_KIND:
        # Zusatz bewegung_scharf; auch im Status direkt nach der Ausloesung,
        # in dem der Ablauf die Ursache noch nicht nennt (loss.kind unbidden).
        text = LOCALIZATION_TEXT_SEARCHING_UNBIDDEN
    orders_max = relocalization['orders_max']
    current = min(relocalization['failed_orders'] + 1, orders_max)
    if relocalization['step_follows']:
        return f'{text}. {LOCALIZATION_TEXT_STEP_FOLLOWS}'
    if relocalization['persistent']:
        # Wie viele Suchen es werden, haengt von den Schritten ab.
        return f'{text} (Suche {current}).'
    return f'{text} (Suche {current} von {orders_max}).'


def _looking_around_text(relocalization: Optional[dict]) -> str:
    if relocalization is None:
        return f'{LOCALIZATION_TEXT_LOOKING_AROUND}.'
    text = (
        LOCALIZATION_TEXT_STEPPING if relocalization['persistent']
        else LOCALIZATION_TEXT_LOOKING_AROUND)
    step = relocalization['look_around_step']
    steps = relocalization['look_around_steps']
    if steps is None:
        return f'{text} (Schritt {step}).'
    return f'{text} (Schritt {step} von {steps}).'


def _needs_help_text(relocalization: Optional[dict]) -> str:
    help_text = None if relocalization is None else relocalization['help_text']
    text = LOCALIZATION_TEXT_NEEDS_HELP
    if relocalization is not None and relocalization['persistent']:
        text = LOCALIZATION_TEXT_NEEDS_HELP_PERSISTENT
    if not help_text:
        return text
    return f'{text} Grund: {help_text.rstrip(".")}.'


def localization_loss_phase(report: Optional[dict]) -> bool:
    """Zeigt der Status einen Verlust (danach heisst eine Freigabe
    "wiedergefunden")? Phase aus LOCALIZATION_LOSS_PHASES, aber nicht der
    erste Start der Stufe b (Ursache start): Dort war nie eine Lage."""
    if report is None or report['phase'] not in LOCALIZATION_LOSS_PHASES:
        return False
    relocalization = report['relocalization']
    return (
        relocalization is None
        or relocalization['cause'] != LOCALIZATION_START_CAUSE)


def localization_user_text(
        report: Optional[dict], *, fresh: bool,
        recovered: bool = False) -> Optional[str]:
    """Klartext zum Standortzustand; None bei streng bestaetigter Lage.

    ``recovered``: Der Missionsdienst hat seit dem letzten Auftrag einen
    Verlust gesehen (localization_loss_phase), und jetzt ist die Lage
    wieder freigegeben.
    """
    if fresh is not True or report is None:
        return LOCALIZATION_TEXT_UNKNOWN
    phase = report['phase']
    relocalization = report['relocalization']
    if phase == 'localized':
        if report['release_kind'] == 'supported':
            return LOCALIZATION_TEXT_SUPPORTED
        return LOCALIZATION_TEXT_RECOVERED if recovered is True else None
    if phase == 'occluded':
        return LOCALIZATION_TEXT_OCCLUDED
    if phase == 'view_blocked':
        return LOCALIZATION_TEXT_VIEW_BLOCKED
    if phase == 'needs_help':
        return _needs_help_text(relocalization)
    if phase == 'looking_around':
        return _looking_around_text(relocalization)
    if phase in ('searching', 'pausing'):
        return _searching_text(report)
    if phase == 'lost':
        # Ohne Stufe b (kein Block relocalization) fuehrt nur der Neustart
        # aus dem Verlust; der Text sagt das. "Der Laser passt nicht mehr
        # zur Karte" nur, wenn die Lage widerlegt ist (Entscheidung 3.12 a);
        # ohne Fahrbefehl bewegt (Zusatz bewegung_scharf) sagt das.
        if relocalization is None:
            if report['loss'] == LOCALIZATION_UNCONFIRMED_KIND:
                return LOCALIZATION_TEXT_UNCONFIRMED_NO_SEARCH
            if report['loss'] == LOCALIZATION_UNBIDDEN_KIND:
                return LOCALIZATION_TEXT_UNBIDDEN_NO_SEARCH
            return LOCALIZATION_TEXT_LOST_NO_SEARCH
        return _searching_text(report)
    # start, unchecked: Lage nicht widerlegt, aber nicht bestaetigt.
    return LOCALIZATION_TEXT_UNCHECKED + (report['reason'] or LOCALIZATION_NO_REASON)


def _loss_kind(report: dict) -> Optional[str]:
    """Art des Verlusts; in einer Verlustphase der Stufe b die Ursache des Falls.

    Startet der Ablauf im Verlusttakt schon den Suchauftrag (Amadeus stand
    bereits), setzt der Waechter die Halteregel zurueck; danach meldet
    ``loss`` nur noch den technischen Grund des laufenden Auftrags (Art
    other). Die Ursache des Verlusts steht dann nur in
    ``relocalization.cause`` (Gegenpruefung W3).
    """
    relocalization = report['relocalization']
    cause = None if relocalization is None else relocalization['cause']
    if report['phase'] in LOCALIZATION_LOSS_PHASES and cause in (
            *LOCALIZATION_LOST_KINDS, LOCALIZATION_UNCONFIRMED_KIND):
        return cause
    return report['loss']


def loss_end_message(
        report: Optional[dict], *, fresh: bool,
        default_reason: str = LOCALIZATION_NO_REASON) -> str:
    """Endtext einer Raumfahrt, die wegen fehlender Freigabe abgebrochen wurde.

    ``report`` ist der Status des Waechters beim Abbruch. Ohne frischen
    Status heisst der Grund "keine Meldung des Waechters"; meldet der Waechter
    keinen Grund, gilt ``default_reason``. In einer Verlustphase der Stufe b
    gilt die Ursache des Falls (_loss_kind).
    """
    if fresh is not True or report is None:
        return f'{LOSS_END_MISSING}{LOCALIZATION_NO_REPORT}).'
    kind = _loss_kind(report)
    if kind == LOCALIZATION_UNBIDDEN_KIND:
        # Zusatz bewegung_scharf: mit Stufe b (Block relocalization) sucht
        # der Waechter neu, ohne sie hilft nur der Neustart.
        if report['relocalization'] is not None:
            return LOSS_END_UNBIDDEN_SEARCHING
        return LOSS_END_UNBIDDEN
    if kind in LOCALIZATION_LOST_KINDS:
        return LOSS_END_LOST
    if kind == LOCALIZATION_UNCONFIRMED_KIND:
        relocalization = report['relocalization']
        if (
                relocalization is not None
                and relocalization['cause'] == LOCALIZATION_UNCONFIRMED_KIND
                and relocalization['displaced']):
            return LOSS_END_LOST  # bewegt oder widerlegt (Befund B)
        return LOSS_END_UNCONFIRMED
    if kind == 'occluded':
        return LOSS_END_OCCLUDED
    if kind == 'stale':
        return LOSS_END_STALE
    reason = (report['reason'] or default_reason).rstrip('.')
    return f'{LOSS_END_MISSING}{reason}).'


def loss_may_resume(report: Optional[dict], *, fresh: bool) -> bool:
    """Darf eine laufende Raumfahrt nach dem Wiederfinden von selbst weiter?

    Nur mit weiterfahren (KONZEPT 10.42). Nein, wenn Amadeus ohne Fahrbefehl
    bewegt wurde (dann ist jemand an ihm), wenn er Hilfe braucht oder wenn nur
    ein Neustart aus dem Verlust fuehrt (Waechter ohne Stufe suchen). Ohne
    frischen Status ist der Grund unbekannt: warten; losgeschickt wird erst,
    wenn order_allowed zustimmt.
    """
    if fresh is not True or report is None:
        return True
    if report['phase'] == 'needs_help':
        return False
    if (
            report['relocalization'] is None
            and report['phase'] in LOCALIZATION_LOSS_PHASES):
        return False
    return _loss_kind(report) != LOCALIZATION_UNBIDDEN_KIND


def _not_confirmed_now_text(verdict: Optional[str]) -> str:
    if verdict == 'supported':
        return LOCALIZATION_TEXT_SUPPORTED
    if verdict == 'occluded':
        return LOCALIZATION_TEXT_OCCLUDED
    return LOCALIZATION_TEXT_NOT_CONFIRMED_NOW


def order_allowed(report: Optional[dict], *, fresh: bool) -> Tuple[bool, str]:
    """Neuer Auftrag nur bei frischem Status, Phase localized, Art confirmed
    und juengster Probe confirmed (gewertet und ueberhaupt).

    Nur gestuetzt ueberbrueckt eine laufende Fahrt; aus dem Stand faehrt
    Amadeus damit nicht los. Die Art confirmed gilt im Waechter bis zur Frist
    nach der letzten bestaetigten Probe, auch wenn die juengste schon
    widerlegt, gestuetzt oder verdeckt ist (Halteregel); fuer einen neuen
    Auftrag muss deshalb auch die juengste Probe bestaetigen (Gegenpruefung
    W4). Auch eine ausgesetzte Probe (skipped) zaehlt als juengste: Nach dem
    Schieben setzen die Proben oft erst aus, die gewertete bleibt dann die
    Bestaetigung von vorher (Gegenpruefung der Nachbesserungen, Befund A).
    Fehlt newest_verdict (Waechter ohne das Feld), keine Annahme
    (fail-closed). Rueckgabe (erlaubt, Text fuer die Ablehnung). Diese
    Bedingung kommt zu allen anderen hinzu; sie erlaubt nie etwas, das eine
    andere verweigert.
    """
    if (
            fresh is True and report is not None
            and report['ready'] is True
            and report['phase'] == 'localized'
            and report['release_kind'] == 'confirmed'):
        newest = report.get('newest_verdict')
        if report['verdict'] == 'confirmed' and newest == 'confirmed':
            return True, ''
        if newest in (None, 'skipped', 'confirmed'):
            return False, _not_confirmed_now_text(report['verdict'])
        return False, _not_confirmed_now_text(newest)
    text = localization_user_text(report, fresh=fresh)
    return False, text or LOCALIZATION_TEXT_UNCHECKED + LOCALIZATION_NO_REASON

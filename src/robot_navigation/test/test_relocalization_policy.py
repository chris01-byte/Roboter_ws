"""Ablauf "im Stand neu suchen" und "Bewegung ohne Befehl" (Commit 5).

ROS-frei, mit gespielter Zeit. Die Eingaenge spielen, was der Waechter
spaeter je Takt liefert (Entwurf Wiederfinden 2.5, Abschnitt 3.2 und 3.3,
Entscheidungen 3.2, 3.3, 3.11, 3.12 a). Kein Knoten nutzt das Modul noch.
"""

import json
import math
from pathlib import Path
import re

import pytest
import yaml

from robot_navigation import relocalization_policy as policy_module
from robot_navigation.localization_contract import POSE_CHECK_TIMEOUT_S
from robot_navigation.relocalization_policy import (
    EPISODE_RESET_DISTANCE_M,
    ODOM_GAP_S,
    HOLD_PHASES,
    LOOK_AROUND_STEPS,
    LOOK_AROUND_TIMEOUT_S,
    ORDER_TIMEOUT_S,
    ORDERS_WITHOUT_TURN,
    PAUSE_S,
    PHASES,
    RELAPSE_TIME_S,
    STANDSTILL_ANGULAR_RADPS,
    STANDSTILL_LINEAR_MPS,
    STANDSTILL_TIME_S,
    UNBIDDEN_MOTION_M,
    UNBIDDEN_MOTION_RAD,
    UNBIDDEN_QUIET_S,
    PolicyInputs,
    RelocalizationPolicy,
    UnbiddenMotion,
)

PAKET = Path(__file__).resolve().parents[1]
REPO = PAKET.parents[1]
TAKT_S = 0.2


class Ablauf:
    """Ablauf mit gespielter Zeit; jeder Takt prueft Grundregeln der Ausgabe."""

    def __init__(self, **parameter):
        self.policy = RelocalizationPolicy(**parameter)
        self.now = 0.0
        self.path = 0.0
        self.ausgaben = []
        self.fenster = []

    def takt(self, dt=TAKT_S, **eingaenge):
        self.now += dt
        werte = {
            'ready': False, 'odom_fresh': True, 'standing': True,
            'odom_path_m': self.path, **eingaenge}
        out = self.policy.step(PolicyInputs(now=self.now, **werte))
        assert out.phase in PHASES
        self.halt_und_auftrag(out)
        assert out.help_reason == '' or out.phase == 'needs_help'
        assert out.window_id == 0 or out.phase == 'looking_around'
        # Entscheidung 3.12 a: "verloren" nur, wenn etwas fuer ein Versetzen
        # spricht.
        assert 'verloren' not in out.reason or out.displacement_suspected, out
        if out.window_id and out.window_id not in self.fenster:
            assert all(out.window_id > alt for alt in self.fenster)
            self.fenster.append(out.window_id)
        self.ausgaben.append(out)
        return out

    @staticmethod
    def halt_und_auftrag(out):
        assert out.hold == (out.phase in HOLD_PHASES)
        assert not (out.start_order and out.phase != 'searching')
        assert out.step_follows is False

    def bis(self, bedingung, *, max_s=300.0, **eingaenge):
        ende = self.now + max_s
        while self.now < ende:
            out = self.takt(**eingaenge)
            if bedingung(out):
                return out
        raise AssertionError(f'Bedingung nicht erreicht: {self.ausgaben[-1]}')

    def auftraege(self):
        return sum(out.start_order for out in self.ausgaben)

    # Bausteine ---------------------------------------------------------
    def erster_start_frei(self):
        self.takt(order='running')
        self.takt(order='accepted')
        out = self.takt(ready=True, loss='none', order='accepted')
        assert out.phase == 'localized' and not out.hold
        return out

    def verlieren(self, loss='refuted', **eingaenge):
        # Verloren wird in der Regel bei oder kurz nach einer Bewegung; die
        # Suche wartet dann auf Stillstand.
        eingaenge.setdefault('standing', False)
        out = self.takt(loss=loss, **eingaenge)
        assert out.loss_detected and out.phase in (
            'lost', 'view_blocked', 'pausing', 'needs_help')
        assert not out.start_order
        return out

    def bis_auftrag(self, out=None, **eingaenge):
        """Der naechste Suchauftrag; ``out``: er begann vielleicht schon."""
        if out is not None and out.start_order:
            return out
        return self.bis(lambda out: out.start_order, **eingaenge)

    def erschoepfen(self, *, no_fit=False, **eingaenge):
        self.takt(order='running', **eingaenge)
        return self.takt(order='exhausted', order_no_fit=no_fit, **eingaenge)

    def finden(self, **eingaenge):
        self.takt(order='running', **eingaenge)
        self.takt(order='accepted', **eingaenge)
        out = self.takt(ready=True, loss='none', order='accepted', **eingaenge)
        assert out.phase == 'localized', out
        return out

    def fahren(self, meter, *, schritt=0.024):
        """Mit Befehl fahren, Freigabe gegeben (0,12 m/s)."""
        gefahren = 0.0
        while gefahren < meter - 1e-9:
            self.path += schritt
            gefahren += schritt
            self.takt(ready=True, loss='none', standing=False,
                      commanded_motion=True)


UMSEHEN = {'look_around_enabled': True, 'look_around_available': True}


# ---------------------------------------------------------------------------
# Vorgaben
# ---------------------------------------------------------------------------
def _referenz(knoten):
    daten = json.loads(
        (PAKET / 'test' / 'referenz' / 'knoten_schnittstellen.json')
        .read_text(encoding='utf-8'))
    return {name: eintrag['wert']
            for name, eintrag in daten[f'{knoten}/vorgabe']['parameter'].items()}


def test_vorgaben_aus_grenzen_des_starts_amcl_und_messwerkzeug():
    amcl = yaml.safe_load(
        (PAKET / 'config' / 'nav2_params_real.yaml').read_text(encoding='utf-8')
    )['amcl']['ros__parameters']
    assert UNBIDDEN_MOTION_M == amcl['update_min_d']
    assert UNBIDDEN_MOTION_RAD == amcl['update_min_a']
    messung = (REPO / 'tools' / 'kartierung' / 'raumfahrt_messung.py').read_text(
        encoding='utf-8')
    treffer = re.search(
        r'^STEHEN_V, STEHEN_W = ([0-9.]+), ([0-9.]+)$', messung, re.MULTILINE)
    assert (STANDSTILL_LINEAR_MPS, STANDSTILL_ANGULAR_RADPS) == (
        float(treffer.group(1)), float(treffer.group(2)))
    waechter = _referenz('localization_guard')
    lokalisierer = _referenz('global_scan_localizer')
    assert RELAPSE_TIME_S == POSE_CHECK_TIMEOUT_S
    assert PAUSE_S == waechter['status_timeout_s']
    assert EPISODE_RESET_DISTANCE_M > 3 * waechter['global_scan_maximum_seed_error_m']
    # Ein Auftrag: fuenf Versuche zu hoechstens 4,6 s Rechenzeit (K-6a) mit
    # den Abstaenden des Lokalisierers.
    attempts = lokalisierer['maximum_attempts_per_reset']
    assert ORDER_TIMEOUT_S >= attempts * (4.6 + lokalisierer['retry_interval_s'])
    assert ORDERS_WITHOUT_TURN == 2 and LOOK_AROUND_STEPS == 3
    assert UNBIDDEN_QUIET_S >= 1.8 and STANDSTILL_TIME_S == 1.0
    assert LOOK_AROUND_TIMEOUT_S == 30.0
    standard = RelocalizationPolicy()
    assert (standard.orders_without_turn, standard.look_around_steps,
            standard.pause_s, standard.order_timeout_s,
            standard.standstill_time_s, standard.relapse_time_s,
            standard.episode_reset_distance_m,
            standard.look_around_timeout_s) == (
        ORDERS_WITHOUT_TURN, LOOK_AROUND_STEPS, PAUSE_S, ORDER_TIMEOUT_S,
        STANDSTILL_TIME_S, RELAPSE_TIME_S, EPISODE_RESET_DISTANCE_M,
        LOOK_AROUND_TIMEOUT_S)


def test_modul_ist_ros_frei_sendet_nichts_und_nennt_keine_startlage():
    quelle = Path(policy_module.__file__).read_text(encoding='utf-8')
    for verboten in ('rclpy', 'initialpose', 'create_publisher', 'cmd_vel'):
        assert verboten not in quelle, verboten


# ---------------------------------------------------------------------------
# Zaehlen und Faelle
# ---------------------------------------------------------------------------
def test_nur_gescheiterte_auftraege_zaehlen_dreimal_versetzt_dreimal_gefunden():
    ablauf = Ablauf()
    ablauf.erster_start_frei()
    for runde in range(3):
        # Mit Zusatz "Bewegung scharf": versetzt, verloren, gesucht, gefunden.
        out = ablauf.verlieren('unbidden', unbidden=True)
        assert out.displacement_suspected and out.cause == 'unbidden'
        ablauf.takt(dt=10.0)                          # Stand weit ueber 2 s
        ablauf.bis_auftrag()
        out = ablauf.finden()
        assert out.failed_orders == 0
        assert out.reason == 'Standort wiedergefunden'
        ablauf.takt(dt=3.0, ready=True, loss='none')
    assert not any(out.phase == 'needs_help' for out in ablauf.ausgaben)
    assert ablauf.auftraege() == 3
    # Ohne Zusatz (Stufe suchen): Bewegung ohne Befehl bei Freigabe beginnt nur
    # einen neuen Fall, die Freigabe bleibt.
    vorher = ablauf.ausgaben[-1].episode
    out = ablauf.takt(ready=True, loss='none', unbidden=True)
    assert (out.phase, out.episode, out.hold) == ('localized', vorher + 1, False)


def test_gefunden_unter_einem_meter_gefahren_wieder_verloren_ist_begrenzt():
    ablauf = Ablauf()
    ablauf.erster_start_frei()
    ablauf.fahren(0.3)
    out = ablauf.verlieren('refuted', commanded_motion=True)
    assert (out.phase, out.failed_orders) == ('pausing', 1)   # Rueckfall
    ablauf.bis_auftrag()
    ablauf.finden()
    ablauf.fahren(0.3)
    out = ablauf.verlieren('refuted', commanded_motion=True)
    assert (out.phase, out.help_reason, out.failed_orders) == (
        'needs_help', 'found_then_lost', 2)
    zahl = ablauf.auftraege()
    ablauf.takt(dt=120.0)
    assert ablauf.auftraege() == zahl and ablauf.ausgaben[-1].phase == 'needs_help'
    # Verlust binnen der Rueckfallzeit im Stand ist ebenso ein Rueckfall.
    ablauf = Ablauf()
    ablauf.erster_start_frei()
    ablauf.takt(dt=1.0, ready=True, loss='none')
    assert ablauf.verlieren('refuted').failed_orders == 1


def test_angenommen_und_gleich_widerlegt_zaehlt_als_gescheitert():
    ablauf = Ablauf()
    ablauf.erster_start_frei()
    ablauf.takt(dt=3.0, ready=True, loss='none')
    ablauf.verlieren('refuted')
    for anzahl in (1, 2):
        ablauf.bis_auftrag()
        ablauf.takt(order='accepted')
        out = ablauf.takt(order='accepted', loss='refuted')
        assert out.failed_orders == anzahl
    assert (out.phase, out.help_reason) == ('needs_help', 'found_then_lost')
    # Auch ausdruecklich gemeldet.
    ablauf = Ablauf()
    ablauf.erster_start_frei()
    ablauf.takt(dt=3.0, ready=True, loss='none')
    ablauf.verlieren('refuted')
    ablauf.bis_auftrag()
    assert ablauf.takt(order='refuted_after_accept').failed_orders == 1


def test_neuer_fall_nach_einem_meter_mit_freigabe():
    ablauf = Ablauf()
    ablauf.erster_start_frei()
    ablauf.takt(dt=1.0, ready=True, loss='none')
    ablauf.verlieren('refuted')                      # Rueckfall: 1 gescheitert
    ablauf.bis_auftrag()
    out = ablauf.finden()
    assert out.failed_orders == 1
    episode = out.episode
    ablauf.fahren(1.0)
    out = ablauf.ausgaben[-1]
    assert (out.episode, out.failed_orders) == (episode + 1, 0)
    out = ablauf.verlieren('refuted', commanded_motion=True)
    assert (out.phase, out.failed_orders) == ('lost', 0)


def test_neuer_fall_bei_verlust_im_stand_nach_laengerer_freigabe():
    ablauf = Ablauf()
    ablauf.erster_start_frei()
    ablauf.takt(dt=1.0, ready=True, loss='none')
    ablauf.verlieren('refuted')
    ablauf.bis_auftrag()
    out = ablauf.finden()
    episode = out.episode
    ablauf.takt(dt=RELAPSE_TIME_S + 0.5, ready=True, loss='none')
    out = ablauf.verlieren('refuted')
    assert (out.episode, out.failed_orders, out.phase) == (episode + 1, 0, 'lost')


def test_aus_lost_fuehrt_nur_ein_angenommener_auftrag():
    ablauf = Ablauf()
    ablauf.erster_start_frei()
    ablauf.takt(dt=3.0, ready=True, loss='none')
    ablauf.verlieren('refuted', standing=False)
    # Freigabe des Waechters gegen den Ablauf (verknuepft er hold nicht):
    # zaehlt nicht als wiedergefunden, hold bleibt.
    out = ablauf.takt(ready=True, loss='none', standing=False)
    assert (out.phase, out.hold) == ('lost', True)
    out = ablauf.bis_auftrag()
    out = ablauf.takt(order='accepted')
    assert (out.phase, out.hold) == ('searching', False)
    out = ablauf.takt(ready=True, loss='none', order='accepted')
    assert (out.phase, out.reason) == ('localized', 'Standort wiedergefunden')


def test_verdeckt_und_unsichere_amcl_lage_starten_keine_suche():
    ablauf = Ablauf()
    ablauf.erster_start_frei()
    ablauf.takt(dt=3.0, ready=True, loss='none')
    for loss, phase in (('occluded', 'occluded'), ('other', 'unchecked')):
        for _ in range(600):
            out = ablauf.takt(loss=loss)
            assert (out.phase, out.start_order, out.hold) == (phase, False, False)
            assert not out.loss_detected
        out = ablauf.takt(ready=True, loss='none')
        assert out.phase == 'localized'
    # Aus "nicht pruefbar" heraus widerlegt: dann ein Verlust.
    ablauf.takt(loss='occluded')
    assert ablauf.verlieren('refuted').phase == 'lost'


def test_suche_erst_nach_stillstand_mit_frischer_odometrie():
    ablauf = Ablauf()
    ablauf.erster_start_frei()
    ablauf.takt(dt=3.0, ready=True, loss='none')
    ablauf.verlieren('refuted', standing=False)
    for _ in range(50):
        out = ablauf.takt(odom_fresh=False)
        assert not out.start_order and out.reason.endswith('Odometrie fehlt; keine Suche')
    for _ in range(50):
        out = ablauf.takt(standing=False)
        assert not out.start_order and out.reason.endswith('wartet auf Stillstand')
    stand_ab = ablauf.now + TAKT_S
    out = ablauf.bis_auftrag()
    assert ablauf.now - stand_ab >= STANDSTILL_TIME_S - 1e-9
    assert ablauf.now - stand_ab < STANDSTILL_TIME_S + TAKT_S + 1e-9
    assert ablauf.auftraege() == 1
    for _ in range(20):
        assert not ablauf.takt(order='running').start_order


def test_frist_ohne_ergebnis_zaehlt_nach_der_annahme_nicht():
    ablauf = Ablauf()
    ablauf.erster_start_frei()
    ablauf.takt(dt=3.0, ready=True, loss='none')
    ablauf.verlieren('refuted')
    ablauf.bis_auftrag()
    beginn = ablauf.now
    out = ablauf.bis(lambda out: out.failed_orders == 1, order='running')
    assert ablauf.now - beginn > ORDER_TIMEOUT_S - 1e-9
    assert ablauf.now - beginn <= ORDER_TIMEOUT_S + TAKT_S + 1e-9
    assert out.phase == 'pausing'
    ablauf.bis_auftrag()
    for _ in range(int(200 / TAKT_S)):
        out = ablauf.takt(order='accepted')
        assert out.failed_orders == 1 and out.phase == 'searching'


def test_spaete_annahme_eines_verworfenen_auftrags_gibt_nicht_frei():
    ablauf = Ablauf()
    ablauf.erster_start_frei()
    ablauf.takt(dt=3.0, ready=True, loss='none')
    ablauf.verlieren('refuted')
    ablauf.bis_auftrag()
    ablauf.bis(lambda out: out.phase == 'pausing', order='running')
    out = ablauf.takt(ready=True, loss='none', order='accepted')
    assert (out.phase, out.hold) == ('pausing', True)


def test_hoechstens_zwei_gescheiterte_auftraege_ohne_umsehen():
    ablauf = Ablauf()
    ablauf.erster_start_frei()
    ablauf.takt(dt=3.0, ready=True, loss='none')
    ablauf.verlieren('refuted')
    ablauf.bis_auftrag()
    out = ablauf.erschoepfen()
    assert (out.phase, out.failed_orders, out.orders_max) == ('pausing', 1, 2)
    beginn = ablauf.now
    ablauf.bis_auftrag()
    assert ablauf.now - beginn >= PAUSE_S
    out = ablauf.erschoepfen()
    assert (out.phase, out.help_reason, out.failed_orders) == (
        'needs_help', 'no_unique_place', 2)
    assert out.reason == 'Braucht Hilfe: keine eindeutige Stelle'
    ablauf.takt(dt=300.0)
    assert ablauf.auftraege() == 2 and ablauf.ausgaben[-1].phase == 'needs_help'


def test_hoechstens_vier_auftraege_mit_umsehen_und_drei_schritte_je_verlust():
    ablauf = Ablauf()
    ablauf.erster_start_frei()
    ablauf.takt(dt=3.0, ready=True, loss='none')
    out = ablauf.verlieren('refuted', **UMSEHEN)
    assert out.orders_max == 4
    for schritt in (1, 2, 3):
        ablauf.bis_auftrag(**UMSEHEN)
        assert ablauf.erschoepfen(**UMSEHEN).phase == 'pausing'
        out = ablauf.bis(lambda out: out.phase == 'looking_around', **UMSEHEN)
        assert (out.window_id, out.look_around_step) == (schritt, schritt)
        assert 'Schritt' in out.reason
        # Ein Ergebnis fuer ein anderes Fenster zaehlt nicht.
        out = ablauf.takt(look_around_result='turned',
                          look_around_result_window=schritt + 7, **UMSEHEN)
        assert out.phase == 'looking_around'
        # Nach dem Drehen wartet die Suche auf Stillstand.
        out = ablauf.takt(look_around_result='turned', standing=False,
                          look_around_result_window=schritt, **UMSEHEN)
        assert (out.phase, out.window_id, out.start_order) == ('lost', 0, False)
    ablauf.bis_auftrag(**UMSEHEN)
    out = ablauf.erschoepfen(**UMSEHEN)
    assert (out.phase, out.failed_orders, out.look_around_step) == (
        'needs_help', 4, 3)
    assert out.help_reason == 'no_unique_place'
    assert ablauf.fenster == [1, 2, 3] and ablauf.auftraege() == 4


@pytest.mark.parametrize('ergebnis,grund', [
    ('declined', 'Drehbereich nicht frei'),
    ('declined', 'Bereich hinter Amadeus nicht einsehbar'),
    ('aborted', 'Drehen blockiert')])
def test_abgelehnt_oder_abgebrochen_sperrt_das_umsehen_in_diesem_verlust(
        ergebnis, grund):
    ablauf = Ablauf()
    ablauf.erster_start_frei()
    ablauf.takt(dt=3.0, ready=True, loss='none')
    ablauf.verlieren('refuted', **UMSEHEN)
    ablauf.bis_auftrag(**UMSEHEN)
    ablauf.erschoepfen(**UMSEHEN)
    out = ablauf.bis(lambda out: out.phase == 'looking_around', **UMSEHEN)
    out = ablauf.takt(look_around_result=ergebnis, look_around_result_window=1,
                      look_around_reason=grund, **UMSEHEN)
    assert out.orders_max == 2
    # Lief erst ein Auftrag: noch die eine Wiederholung ohne Drehen (Amadeus
    # stand schon still, sie beginnt sofort).
    assert out.start_order
    out = ablauf.erschoepfen(**UMSEHEN)
    assert (out.phase, out.help_reason) == ('needs_help', f'look_around_{ergebnis}')
    assert out.reason == f'Braucht Hilfe: {grund}'
    assert ablauf.fenster == [1]


def test_umsehen_nur_nach_einem_erschoepften_auftrag():
    ablauf = Ablauf()
    ablauf.erster_start_frei()
    ablauf.takt(dt=3.0, ready=True, loss='none')
    ablauf.verlieren('refuted', **UMSEHEN)
    ablauf.bis_auftrag(**UMSEHEN)
    out = ablauf.bis(lambda out: out.failed_orders == 1, order='running',
                     **UMSEHEN)                      # Frist, nicht erschoepft
    assert out.phase == 'pausing'
    out = ablauf.bis_auftrag(**UMSEHEN)
    assert ablauf.fenster == [] and out.failed_orders == 1
    # Nach einem erschoepften Auftrag dann doch.
    ablauf.erschoepfen(**UMSEHEN)
    out = ablauf.bis(lambda out: out.phase == 'looking_around', **UMSEHEN)
    assert out.window_id == 1


def test_sperre_des_umsehens_gilt_bis_zur_naechsten_freigabe():
    ablauf = Ablauf()
    ablauf.erster_start_frei()
    ablauf.takt(dt=3.0, ready=True, loss='none')
    ablauf.verlieren('refuted', **UMSEHEN)
    ablauf.bis_auftrag(**UMSEHEN)
    ablauf.erschoepfen(**UMSEHEN)
    ablauf.bis(lambda out: out.phase == 'looking_around', **UMSEHEN)
    out = ablauf.takt(look_around_result='declined', look_around_result_window=1,
                      look_around_reason='Drehbereich nicht frei', **UMSEHEN)
    # Geschoben im selben Verlust: neue Suche, aber kein Umsehen.
    ablauf.takt(unbidden=True, standing=False, **UMSEHEN)
    assert ablauf.ausgaben[-1].orders_max == 2
    ablauf.bis_auftrag(**UMSEHEN)
    ablauf.finden(**UMSEHEN)
    ablauf.takt(dt=3.0, ready=True, loss='none', **UMSEHEN)
    out = ablauf.verlieren('refuted', **UMSEHEN)
    assert out.orders_max == 4
    ablauf.bis_auftrag(**UMSEHEN)
    ablauf.erschoepfen(**UMSEHEN)
    out = ablauf.bis(lambda out: out.phase == 'looking_around', **UMSEHEN)
    assert out.window_id == 2


def test_umsehen_ohne_rueckmeldung_oder_nicht_verfuegbar():
    ablauf = Ablauf()
    ablauf.erster_start_frei()
    ablauf.takt(dt=3.0, ready=True, loss='none')
    ablauf.verlieren('refuted', **UMSEHEN)
    ablauf.bis_auftrag(**UMSEHEN)
    ablauf.erschoepfen(**UMSEHEN)
    out = ablauf.bis(lambda out: out.phase == 'looking_around', **UMSEHEN)
    offen = ablauf.now
    out = ablauf.bis(lambda out: out.phase != 'looking_around', **UMSEHEN)
    assert ablauf.now - offen > LOOK_AROUND_TIMEOUT_S - 1e-9
    ablauf.bis_auftrag(out, **UMSEHEN)
    out = ablauf.erschoepfen(**UMSEHEN)
    assert out.help_reason == 'look_around_timeout'
    # Umsehen-Knoten nicht verfuegbar: Ablauf wie ohne Stufe c.
    ablauf = Ablauf()
    ablauf.erster_start_frei()
    ablauf.takt(dt=3.0, ready=True, loss='none')
    nicht_da = {'look_around_enabled': True, 'look_around_available': False}
    ablauf.verlieren('refuted', **nicht_da)
    ablauf.bis_auftrag(**nicht_da)
    ablauf.erschoepfen(**nicht_da)
    ablauf.bis_auftrag(**nicht_da)
    out = ablauf.erschoepfen(**nicht_da)
    assert out.orders_max == 2
    assert (out.phase, out.help_reason) == ('needs_help', 'look_around_unavailable')
    assert ablauf.fenster == []


def test_kein_umsehen_vor_der_ersten_freigabe():
    ablauf = Ablauf()
    out = ablauf.takt(order='running', **UMSEHEN)
    assert (out.phase, out.cause, out.orders_max) == ('start', 'start', 2)
    out = ablauf.takt(order='exhausted', **UMSEHEN)
    assert (out.phase, out.failed_orders) == ('pausing', 1)
    ablauf.bis_auftrag(**UMSEHEN)
    out = ablauf.erschoepfen(**UMSEHEN)
    assert (out.phase, out.failed_orders) == ('needs_help', 2)
    assert ablauf.fenster == []
    # Nach einem Kartenwechsel meldet der Waechter wieder "erster Start".
    ablauf = Ablauf()
    ablauf.erster_start_frei()
    ablauf.policy.reset()
    ablauf.takt(order='running', initial_start=True, **UMSEHEN)
    ablauf.takt(order='exhausted', initial_start=True, **UMSEHEN)
    ablauf.bis_auftrag(initial_start=True, **UMSEHEN)
    out = ablauf.erschoepfen(initial_start=True, **UMSEHEN)
    assert out.phase == 'needs_help' and ablauf.fenster == []


def test_drehbudget_verbraucht_bis_zur_naechsten_freigabe():
    ablauf = Ablauf()
    ablauf.erster_start_frei()
    ablauf.takt(dt=3.0, ready=True, loss='none')
    ablauf.verlieren('refuted', **UMSEHEN)
    for schritt in (1, 2, 3):
        ablauf.bis_auftrag(**UMSEHEN)
        ablauf.erschoepfen(**UMSEHEN)
        ablauf.bis(lambda out: out.phase == 'looking_around', **UMSEHEN)
        ablauf.takt(look_around_result='turned', standing=False,
                    look_around_result_window=schritt, **UMSEHEN)
    ablauf.bis_auftrag(**UMSEHEN)
    assert ablauf.erschoepfen(**UMSEHEN).phase == 'needs_help'
    # Geschoben: neue Suche, aber kein Drehen mehr in diesem Verlust.
    out = ablauf.takt(unbidden=True, standing=False, **UMSEHEN)
    assert (out.phase, out.failed_orders, out.orders_max) == ('lost', 0, 2)
    ablauf.bis_auftrag(**UMSEHEN)
    ablauf.erschoepfen(**UMSEHEN)
    ablauf.bis_auftrag(**UMSEHEN)
    out = ablauf.erschoepfen(**UMSEHEN)
    assert (out.phase, out.help_reason) == ('needs_help', 'turn_budget_used')
    assert ablauf.fenster == [1, 2, 3]
    # Geschoben, gefunden, freigegeben: im naechsten Verlust wieder Umsehen.
    ablauf.takt(unbidden=True, standing=False, **UMSEHEN)
    ablauf.bis_auftrag(**UMSEHEN)
    ablauf.finden(**UMSEHEN)
    ablauf.takt(dt=3.0, ready=True, loss='none', **UMSEHEN)
    out = ablauf.verlieren('refuted', **UMSEHEN)
    assert out.orders_max == 4 and out.look_around_step == 0
    ablauf.bis_auftrag(**UMSEHEN)
    ablauf.erschoepfen(**UMSEHEN)
    out = ablauf.bis(lambda out: out.phase == 'looking_around', **UMSEHEN)
    assert out.window_id == 4


def test_bewegung_ohne_befehl_verwirft_den_auftrag_und_beginnt_neuen_fall():
    ablauf = Ablauf()
    ablauf.erster_start_frei()
    ablauf.takt(dt=3.0, ready=True, loss='none')
    ablauf.verlieren('unconfirmed')
    ablauf.bis_auftrag()
    out = ablauf.erschoepfen()
    assert out.failed_orders == 1
    ablauf.bis_auftrag()
    episode = ablauf.ausgaben[-1].episode
    out = ablauf.takt(order='running', unbidden=True, standing=False)
    assert (out.phase, out.failed_orders, out.episode) == ('lost', 0, episode + 1)
    assert out.displacement_suspected
    # Ab jetzt ist das Schieben die Ursache: Eine wartende Raumfahrt geht danach
    # nicht von selbst weiter (Gegenpruefung 22.12.2026, mission_manager
    # loss_may_resume).
    assert out.cause == 'unbidden'
    assert out.reason.startswith('Standort verloren: Amadeus wurde ohne Fahrbefehl bewegt')
    # Der verworfene Auftrag zaehlt auch spaeter nicht.
    ablauf.bis_auftrag()
    assert ablauf.takt(order='running').failed_orders == 0
    # Aus "braucht Hilfe" fuehrt Schieben in einen neuen Fall.
    ablauf.takt(order='exhausted')
    ablauf.bis_auftrag()
    out = ablauf.erschoepfen()
    assert out.phase == 'needs_help'
    out = ablauf.takt(unbidden=True, standing=False)
    assert (out.phase, out.failed_orders) == ('lost', 0)
    assert ablauf.bis_auftrag().phase == 'searching'


def test_erster_start_zaehlt_wie_ein_auftrag_schieben_sucht_neu():
    ablauf = Ablauf()
    out = ablauf.takt()
    assert (out.phase, out.hold, out.cause) == ('start', False, 'start')
    ablauf.takt(order='running')
    # Bewegung waehrend der ersten Suche: laeuft wie heute weiter.
    out = ablauf.takt(order='running', unbidden=True)
    assert (out.phase, out.episode) == ('start', 1)
    out = ablauf.takt(order='exhausted', order_no_fit=True)
    assert (out.phase, out.failed_orders) == ('pausing', 1)
    ablauf.bis_auftrag()
    out = ablauf.erschoepfen(no_fit=True)
    assert (out.phase, out.help_reason) == ('needs_help', 'view_blocked')
    assert 'verloren' not in out.reason and not out.displacement_suspected
    out = ablauf.takt(unbidden=True, standing=False)
    assert out.phase == 'lost'
    ablauf.bis_auftrag()
    out = ablauf.finden()
    # Gegenpruefung (Erststart): zum ersten Mal gefunden, nicht "wieder".
    assert (out.reason, out.cause) == ('', '')


def test_erster_start_nach_gescheitertem_auftrag_ist_nicht_wiedergefunden():
    """Gegenpruefung (Erststart): Der erste Suchauftrag des Starts scheitert,
    der zweite findet. Das ist kein Wiederfinden (kein Verlust davor); erst
    nach einem Verlust heisst eine Freigabe "Standort wiedergefunden"."""
    ablauf = Ablauf()
    ablauf.takt(order='running')
    out = ablauf.takt(order='exhausted')
    assert (out.phase, out.cause) == ('pausing', 'start')
    out = ablauf.bis_auftrag()
    assert out.cause == 'start'
    out = ablauf.finden()
    assert (out.phase, out.reason) == ('localized', '')
    ablauf.takt(dt=3.0, ready=True, loss='none')
    ablauf.verlieren('refuted')
    ablauf.bis_auftrag()
    out = ablauf.finden()
    assert out.reason == 'Standort wiedergefunden'


def test_erste_suche_ohne_ergebnis_laeuft_in_die_frist():
    ablauf = Ablauf()
    for _ in range(int(120 / TAKT_S)):
        out = ablauf.takt(order='none')
        assert out.phase == 'start'          # Voraussetzungen fehlen noch
    out = ablauf.bis(lambda out: out.failed_orders == 1, order='running')
    assert out.phase == 'pausing'


# ---------------------------------------------------------------------------
# Entscheidung 3.11: hier kann ich nicht suchen
# ---------------------------------------------------------------------------
@pytest.mark.parametrize('loss', ['refuted', 'unconfirmed'])
def test_hier_kann_ich_nicht_suchen_ohne_versuche_zu_verbrauchen(loss):
    ablauf = Ablauf()
    ablauf.erster_start_frei()
    ablauf.takt(dt=3.0, ready=True, loss='none')
    ablauf.verlieren(loss, search_possible_here=False)
    ablauf.bis(lambda out: out.phase == 'needs_help', search_possible_here=False)
    for _ in range(int(120 / TAKT_S)):
        out = ablauf.takt(search_possible_here=False)
        assert (out.phase, out.help_reason, out.failed_orders) == (
            'needs_help', 'cannot_search_here', 0)
        assert out.reason.startswith('Braucht Hilfe: hier kann ich nicht suchen')
    assert ablauf.auftraege() == 0
    # "Unbekannt" hebt es nicht auf, eine zulaessige Lage schon.
    assert ablauf.takt(search_possible_here=None).phase == 'needs_help'
    out = ablauf.bis_auftrag(search_possible_here=True)
    assert out.failed_orders == 0


def test_nach_bewegung_ohne_befehl_wird_trotz_enger_stelle_gesucht():
    ablauf = Ablauf()
    ablauf.erster_start_frei()
    ablauf.takt(dt=3.0, ready=True, loss='none')
    ablauf.verlieren('refuted', search_possible_here=False)
    out = ablauf.takt(unbidden=True, standing=False, search_possible_here=False)
    assert out.phase == 'lost'
    assert ablauf.bis_auftrag(search_possible_here=False).phase == 'searching'
    # Beim Start gibt es keine geglaubte Lage: die Regel gilt dort nicht.
    ablauf = Ablauf()
    ablauf.takt(order='running', search_possible_here=False)
    ablauf.takt(order='exhausted', search_possible_here=False)
    assert ablauf.bis_auftrag(search_possible_here=False).phase == 'searching'


@pytest.mark.parametrize('vorher', ['localized', 'unchecked', 'occluded'])
def test_bewegung_ohne_befehl_gilt_bis_zum_spaeteren_verlust(vorher):
    """Gegenpruefung W1: Schieben mit Drehung, die Proben setzen aus, solange
    AMCL neu rechnet; der Verlust kommt Takte spaeter. An der geglaubten
    (engen) Lage steht Amadeus dann nicht mehr: suchen, nicht "hier kann ich
    nicht suchen"."""
    eingaenge = {
        'localized': {'ready': True, 'loss': 'none'},
        'unchecked': {'loss': 'other'},
        'occluded': {'loss': 'occluded'},
    }[vorher]
    ablauf = Ablauf()
    ablauf.erster_start_frei()
    ablauf.takt(dt=3.0, ready=True, loss='none', check_verdict='confirmed')
    assert ablauf.takt(**eingaenge).phase == vorher
    episode = ablauf.ausgaben[-1].episode
    out = ablauf.takt(unbidden=True, standing=False, check_verdict='confirmed',
                      **eingaenge)
    assert (out.phase, out.episode) == (vorher, episode + 1)
    assert not out.displacement_suspected      # die Freigabe bleibt
    # Proben setzen aus; ein (altes) Urteil "bestaetigt" innerhalb der Frist
    # stammt vielleicht von vor der Bewegung und hebt sie nicht auf.
    for _ in range(int(1.0 / TAKT_S)):
        ablauf.takt(standing=False, check_verdict='confirmed', **eingaenge)
    for _ in range(int(1.0 / TAKT_S)):
        ablauf.takt(standing=False, check_verdict='skipped', **eingaenge)
    out = ablauf.verlieren('refuted', search_possible_here=False)
    assert out.displacement_suspected and out.cause == 'unbidden'
    assert 'Amadeus wurde ohne Fahrbefehl bewegt' in out.reason
    out = ablauf.bis_auftrag(search_possible_here=False)
    assert (out.phase, out.failed_orders) == ('searching', 0)
    # Gemerkt nur bis zu diesem Verlust: der naechste Verlust nach dem
    # Wiederfinden ist wieder ohne Bewegung.
    ablauf.finden()
    ablauf.takt(dt=3.0, ready=True, loss='none', check_verdict='confirmed')
    ablauf.verlieren('refuted', search_possible_here=False)
    out = ablauf.bis(lambda out: out.phase == 'needs_help',
                     search_possible_here=False)
    assert out.help_reason == 'cannot_search_here'


def test_bestaetigte_probe_nach_der_bewegung_hebt_sie_auf():
    """AMCL hat das Schieben mitgerechnet: eine Probe "bestaetigt" mehr als die
    Frist der Lagepruefung nach der Bewegung. Ein spaeterer Verlust an enger
    Stelle heisst dann wieder "hier kann ich nicht suchen"."""
    ablauf = Ablauf()
    ablauf.erster_start_frei()
    ablauf.takt(dt=3.0, ready=True, loss='none', check_verdict='confirmed')
    ablauf.takt(ready=True, loss='none', unbidden=True, standing=False,
                check_verdict='confirmed')
    ende = ablauf.now + RELAPSE_TIME_S + 0.5
    while ablauf.now < ende:
        ablauf.takt(ready=True, loss='none', check_verdict='confirmed')
    out = ablauf.verlieren('refuted', search_possible_here=False)
    assert out.cause == 'refuted' and 'bewegt' not in out.reason
    out = ablauf.bis(lambda out: out.phase == 'needs_help',
                     search_possible_here=False)
    assert out.help_reason == 'cannot_search_here'
    assert ablauf.auftraege() == 0
    # Ohne Freigabe (Phase unchecked) hebt eine Probe die Bewegung nicht auf.
    ablauf = Ablauf()
    ablauf.erster_start_frei()
    ablauf.takt(dt=3.0, ready=True, loss='none', check_verdict='confirmed')
    ablauf.takt(loss='other', unbidden=True, standing=False)
    ende = ablauf.now + RELAPSE_TIME_S + 0.5
    while ablauf.now < ende:
        ablauf.takt(loss='other', check_verdict='confirmed')
    out = ablauf.verlieren('refuted', search_possible_here=False)
    assert out.displacement_suspected
    assert ablauf.bis_auftrag(search_possible_here=False).phase == 'searching'


def test_kartenwechsel_vergisst_die_bewegung():
    ablauf = Ablauf()
    ablauf.erster_start_frei()
    ablauf.takt(dt=3.0, ready=True, loss='none')
    ablauf.takt(ready=True, loss='none', unbidden=True, standing=False)
    ablauf.policy.reset()
    ablauf.erster_start_frei()
    ablauf.takt(dt=3.0, ready=True, loss='none')
    out = ablauf.verlieren('refuted', search_possible_here=False)
    assert out.cause == 'refuted' and 'bewegt' not in out.reason
    out = ablauf.bis(lambda out: out.phase == 'needs_help',
                     search_possible_here=False)
    assert out.help_reason == 'cannot_search_here'


# ---------------------------------------------------------------------------
# Entscheidung 3.12 a: Neues dicht vor dem Laser ist kein Verlust
# ---------------------------------------------------------------------------
@pytest.mark.parametrize('urteil', ['supported', 'occluded'])
def test_neues_dicht_vor_dem_laser_wartet_auf_freie_sicht_ohne_verloren(urteil):
    ablauf = Ablauf()
    ablauf.erster_start_frei()
    ablauf.fahren(0.5)
    out = ablauf.verlieren('unconfirmed', commanded_motion=True,
                           check_verdict=urteil)
    assert not out.displacement_suspected and out.cause == 'unconfirmed'
    # Neues im Blick nach kurzer Fahrt widerlegt die Annahme nicht: kein
    # Rueckfall, nichts gezaehlt. Gegenpruefung W2: vom Verlust an
    # view_blocked, auch solange Amadeus noch ausrollt, nie "lost".
    assert (out.phase, out.failed_orders) == ('view_blocked', 0)
    for _ in range(int(STANDSTILL_TIME_S / TAKT_S) + 2):
        out = ablauf.takt(check_verdict=urteil, standing=False)
        assert (out.phase, out.hold, out.start_order) == ('view_blocked', True, False)
    out = ablauf.takt(check_verdict=urteil, odom_fresh=False)
    assert out.phase == 'view_blocked'
    for _ in range(int(120 / TAKT_S)):
        out = ablauf.takt(check_verdict=urteil)
        assert (out.phase, out.hold, out.start_order) == ('view_blocked', True, False)
        assert 'verloren' not in out.reason
        assert 'Sicht verdeckt' in out.reason
    out = ablauf.takt(check_verdict='confirmed')
    assert out.start_order and not out.displacement_suspected


def test_neues_im_blick_ohne_verdeckte_sicht_wartet_als_lost():
    """Ist die Sicht beim Verlust "Neues im Blick" schon wieder frei (Urteil
    bestaetigt oder keines), wartet der Ablauf wie bisher als lost auf
    Stillstand und sucht dann."""
    for urteil in ('confirmed', None):
        ablauf = Ablauf()
        ablauf.erster_start_frei()
        ablauf.fahren(0.5)
        out = ablauf.verlieren('unconfirmed', commanded_motion=True,
                               check_verdict=urteil)
        assert out.phase == 'lost'
        assert ablauf.bis_auftrag(check_verdict=urteil).failed_orders == 0


def test_neues_im_blick_nach_bewegung_ohne_befehl_wartet_nicht_auf_sicht():
    ablauf = Ablauf()
    ablauf.erster_start_frei()
    ablauf.takt(dt=3.0, ready=True, loss='none')
    ablauf.takt(ready=True, loss='none', unbidden=True, standing=False)
    out = ablauf.verlieren('unconfirmed', check_verdict='supported')
    assert out.phase == 'lost' and out.displacement_suspected
    assert ablauf.bis_auftrag(check_verdict='supported').phase == 'searching'


def test_widerlegte_probe_beim_warten_spricht_fuer_versetzen():
    ablauf = Ablauf()
    ablauf.erster_start_frei()
    ablauf.takt(dt=3.0, ready=True, loss='none')
    ablauf.verlieren('unconfirmed', check_verdict='supported')
    for _ in range(int(STANDSTILL_TIME_S / TAKT_S) + 1):   # steht, Sicht verdeckt
        out = ablauf.takt(check_verdict='supported')
        assert out.phase == 'view_blocked'
    out = ablauf.takt(check_verdict='refuted')
    assert out.start_order and out.displacement_suspected


def test_warten_auf_freie_sicht_nur_vor_dem_ersten_auftrag():
    ablauf = Ablauf()
    ablauf.erster_start_frei()
    ablauf.takt(dt=3.0, ready=True, loss='none')
    ablauf.verlieren('unconfirmed', check_verdict='supported')
    ablauf.bis(lambda out: out.phase == 'view_blocked', check_verdict='supported')
    ablauf.bis_auftrag(check_verdict='confirmed')
    ablauf.erschoepfen()
    seit = len(ablauf.ausgaben)
    # Ein (veraltetes) Urteil "gestuetzt" haelt den naechsten Auftrag nicht auf.
    out = ablauf.bis_auftrag(check_verdict='supported')
    assert out.failed_orders == 1
    assert not any(o.phase == 'view_blocked' for o in ablauf.ausgaben[seit:])


def test_an_neuem_gescheiterte_suche_meldet_nicht_verloren():
    ablauf = Ablauf()
    ablauf.erster_start_frei()
    ablauf.takt(dt=3.0, ready=True, loss='none')
    ablauf.verlieren('unconfirmed')
    ablauf.bis_auftrag()
    out = ablauf.erschoepfen(no_fit=True)
    assert out.phase == 'pausing'
    assert 'der Scan passt nirgends gut genug zur Karte' in out.reason
    ablauf.bis_auftrag()
    out = ablauf.erschoepfen(no_fit=True)
    assert (out.phase, out.help_reason) == ('needs_help', 'view_blocked')
    assert 'verloren' not in out.reason and 'Sicht verdeckt' in out.reason
    # Spricht etwas fuer ein Versetzen (widerlegt), heisst es ehrlich anders.
    ablauf = Ablauf()
    ablauf.erster_start_frei()
    ablauf.takt(dt=3.0, ready=True, loss='none')
    out = ablauf.verlieren('refuted', check_verdict='supported')
    assert out.displacement_suspected and 'verloren' in out.reason
    ablauf.bis_auftrag(check_verdict='supported')   # kein Warten auf Sicht
    ablauf.erschoepfen(no_fit=True)
    ablauf.bis_auftrag()
    out = ablauf.erschoepfen(no_fit=True)
    assert out.help_reason == 'no_fit'


def test_reset_beim_kartenwechsel_und_fensternummern_steigen_weiter():
    ablauf = Ablauf()
    ablauf.erster_start_frei()
    ablauf.takt(dt=3.0, ready=True, loss='none')
    ablauf.verlieren('refuted', **UMSEHEN)
    ablauf.bis_auftrag(**UMSEHEN)
    ablauf.erschoepfen(**UMSEHEN)
    ablauf.bis(lambda out: out.phase == 'looking_around', **UMSEHEN)
    episode = ablauf.ausgaben[-1].episode
    ablauf.policy.reset()
    out = ablauf.takt(**UMSEHEN)
    assert (out.phase, out.episode, out.failed_orders, out.window_id) == (
        'start', episode + 1, 0, 0)
    ablauf.finden(**UMSEHEN)
    ablauf.takt(dt=3.0, ready=True, loss='none', **UMSEHEN)
    ablauf.verlieren('refuted', **UMSEHEN)
    ablauf.bis_auftrag(**UMSEHEN)
    ablauf.erschoepfen(**UMSEHEN)
    out = ablauf.bis(lambda out: out.phase == 'looking_around', **UMSEHEN)
    assert out.window_id == 2 and ablauf.fenster == [1, 2]


def test_eingaenge_und_parameter_werden_geprueft():
    policy = RelocalizationPolicy()
    gueltig = {'now': 1.0, 'ready': False}
    for changed in (
            {'loss': 'weg'}, {'order': 'fertig'}, {'check_verdict': 'gut'},
            {'ready': 1}, {'standing': None}, {'unbidden': 'ja'},
            {'search_possible_here': 0}, {'now': float('nan')},
            {'odom_path_m': float('inf')}, {'look_around_result': 'ok'},
            {'look_around_result_window': -1},
            {'look_around_result_window': True},
            {'look_around_reason': None}, {'look_around_locked': None}):
        with pytest.raises(ValueError):
            policy.step(PolicyInputs(**{**gueltig, **changed}))
    with pytest.raises(ValueError):
        policy.step({'now': 1.0, 'ready': False})
    policy.step(PolicyInputs(now=5.0, ready=False))
    with pytest.raises(ValueError):
        policy.step(PolicyInputs(now=4.0, ready=False))
    for changed in (
            {'orders_without_turn': 0}, {'look_around_steps': True},
            {'pause_s': 0.0}, {'order_timeout_s': float('nan')},
            {'standstill_time_s': -1.0}, {'relapse_time_s': 'zwei'},
            {'episode_reset_distance_m': 0.0}, {'look_around_timeout_s': 0}):
        with pytest.raises(ValueError):
            RelocalizationPolicy(**changed)


# ---------------------------------------------------------------------------
# Bewegung ohne Befehl
# ---------------------------------------------------------------------------
class Odometrie:
    def __init__(self, regel, now=100.0):
        self.regel = regel
        self.now = now
        self.x = self.y = self.yaw = 0.0

    def schritt(self, *, dx=0.0, dyaw=0.0, dt=0.05):
        self.now += dt
        self.x += dx
        self.yaw += dyaw
        return self.regel.odom(now=self.now, x=self.x, y=self.y, yaw=self.yaw,
                               v=dx / dt, w=dyaw / dt)

    def tor(self, nonzero=False):
        self.regel.command(now=self.now, nonzero=nonzero)


def _summe(odometrie, *, dx=0.0, dyaw=0.0, schritte, tor=True):
    ausloesungen = []
    for _ in range(schritte):
        if tor:
            odometrie.tor(False)
        ergebnis = odometrie.schritt(dx=dx, dyaw=dyaw)
        if ergebnis is not None:
            ausloesungen.append(ergebnis)
    return ausloesungen


def test_bewegung_ohne_befehl_schwellen_wie_amcl():
    odometrie = Odometrie(UnbiddenMotion())
    odometrie.schritt()
    assert _summe(odometrie, dyaw=0.0049, schritte=10) == []          # 0,049 rad
    ausloesung = _summe(odometrie, dyaw=0.0049, schritte=1)
    assert len(ausloesung) == 1 and ausloesung[0][1] == pytest.approx(0.0539)
    odometrie = Odometrie(UnbiddenMotion())
    odometrie.schritt()
    assert _summe(odometrie, dx=0.0019, schritte=10) == []            # 1,9 cm
    ausloesung = _summe(odometrie, dx=0.0019, schritte=1)
    assert ausloesung[0][0] == pytest.approx(0.0209)
    assert odometrie.regel.triggers == 1
    assert odometrie.regel.last_trigger[0] == pytest.approx(odometrie.now)
    assert odometrie.regel.accumulated == (0.0, 0.0)


def test_bewegung_im_totband_zaehlt_nie():
    odometrie = Odometrie(UnbiddenMotion())
    odometrie.schritt()
    # Rauschen und Kreiseldrift: unter 0,005 m/s und 0,01 rad/s, zehn Minuten.
    assert _summe(odometrie, dx=0.0002, dyaw=0.0004, schritte=12000) == []
    assert odometrie.regel.accumulated == (0.0, 0.0)


def test_versetzen_mit_stehenden_raedern_aber_drehung_loest_aus():
    # Wie K-6k: die Odometrie zaehlt nur die Drehung (Kreisel), 0,00 m Weg.
    odometrie = Odometrie(UnbiddenMotion())
    odometrie.schritt()
    ausloesungen = _summe(odometrie, dyaw=math.radians(36.0) / 40, schritte=40)
    assert ausloesungen and all(weg == 0.0 for weg, _ in ausloesungen)
    # Reines Verschieben ohne Drehung bei stehenden Raedern sieht sie nie.
    odometrie = Odometrie(UnbiddenMotion())
    odometrie.schritt()
    for _ in range(40):
        odometrie.tor(False)
        odometrie.regel.odom(now=odometrie.now + 0.05, x=0.0, y=0.0, yaw=0.0,
                             v=0.0, w=0.0)
        odometrie.now += 0.05
    assert odometrie.regel.triggers == 0


def test_ruhezeit_nach_einem_befehl_und_umsehen_fenster():
    regel = UnbiddenMotion()
    odometrie = Odometrie(regel)
    odometrie.schritt()
    odometrie.tor(True)                               # letzter Befehl ungleich null
    befehl = odometrie.now
    # Nachlauf bis kurz vor der Ruhezeit: befohlen, zaehlt nicht.
    while odometrie.now + 0.05 <= befehl + UNBIDDEN_QUIET_S - 0.01:
        odometrie.tor(False)
        assert odometrie.schritt(dyaw=0.01) is None
    assert regel.accumulated == (0.0, 0.0)
    odometrie.now = befehl + UNBIDDEN_QUIET_S + 0.05
    assert _summe(odometrie, dyaw=0.01, schritte=6)   # danach: ohne Befehl
    # Umsehen-Fenster offen: der Waechter erlaubt die Drehung.
    regel = UnbiddenMotion()
    odometrie = Odometrie(regel)
    odometrie.schritt()
    for _ in range(100):
        regel.allow(now=odometrie.now)
        odometrie.tor(True)
        assert odometrie.schritt(dyaw=0.0075) is None
    assert regel.triggers == 0


def test_verstummt_das_fahrtor_gilt_sein_letzter_befehl_noch_die_ruhezeit():
    """Der Glaetter faehrt ohne neuen Befehl 0,5 s weiter und bremst dann; die Raeder folgen
    mit Verzug. Danach zaehlt jede Bewegung (Fahrtor tot, jemand schiebt)."""
    regel = UnbiddenMotion()
    odometrie = Odometrie(regel)
    odometrie.schritt()
    odometrie.tor(True)
    schritte = int(UNBIDDEN_QUIET_S / 0.05) - 1
    assert _summe(odometrie, dx=0.005, dyaw=0.01, schritte=schritte, tor=False) == []
    assert _summe(odometrie, dyaw=0.01, schritte=8, tor=False)
    # Nie ein Ausgang: jede Bewegung zaehlt sofort.
    odometrie = Odometrie(UnbiddenMotion())
    odometrie.schritt()
    assert _summe(odometrie, dx=0.003, schritte=8, tor=False)


def test_stockt_der_rechner_zaehlt_der_sprung_nicht():
    """Gegenpruefung 22.12.2026: Der Waechter bekam mitten in der Fahrt 0,9 bis 3 s keine
    Rechenzeit; danach liest er zuerst die Odometrie, dann die Befehle von davor."""
    for stau in (0.4, 0.9, ODOM_GAP_S + 0.05, 3.15):
        regel = UnbiddenMotion()
        odometrie = Odometrie(regel)
        odometrie.schritt()
        odometrie.tor(True)
        odometrie.schritt(dx=0.005)
        odometrie.now += stau
        assert odometrie.schritt(dx=0.10 * stau, dyaw=0.2) is None, stau
        odometrie.tor(True)                       # der aufgelaufene Befehl
        assert _summe(odometrie, dx=0.005, schritte=20) == [], stau
        # wird er nach der Ruhezeit geschoben, zaehlt es wieder
        assert _summe(odometrie, schritte=int(UNBIDDEN_QUIET_S / 0.05) + 1) == []
        assert _summe(odometrie, dyaw=0.01, schritte=8), stau


def test_langer_stau_mit_aufgelaufener_odometrie():
    """3 s ohne Rechenzeit: Der letzte bekannte Befehl ist aelter als die Ruhezeit, zwanzig
    Nachrichten der Odometrie (Tiefe 20) kommen auf einmal, erst danach die Befehle."""
    regel = UnbiddenMotion()
    odometrie = Odometrie(regel)
    odometrie.schritt()
    odometrie.tor(True)
    odometrie.schritt(dx=0.005)
    odometrie.now += 3.0
    for _ in range(20):
        odometrie.x += 0.0033
        assert regel.odom(now=odometrie.now, x=odometrie.x, y=0.0, yaw=0.0,
                          v=0.10, w=0.0) is None


@pytest.mark.parametrize('abstand', [1.0, 2.2, 3.0])
def test_haeufiger_kurzer_stau_macht_nicht_blind(abstand):
    """Amadeus steht, jemand dreht ihn; dabei stockt der Waechter immer wieder 0,35 s."""
    odometrie = Odometrie(UnbiddenMotion())
    ausgeloest, beginn, naechster = [], None, abstand
    while odometrie.now < 107.0:
        if odometrie.now >= 100.0 + naechster:
            odometrie.now += 0.35
            naechster += abstand
        odometrie.tor(False)
        dreht = odometrie.now >= 102.0
        beginn = odometrie.now if dreht and beginn is None else beginn
        if odometrie.schritt(dyaw=0.015 if dreht else 0.0):
            ausgeloest.append(odometrie.now)
    assert ausgeloest and ausgeloest[0] - beginn < 0.7


def test_kurze_pause_der_odometrie_ist_kein_stau():
    regel = UnbiddenMotion()
    odometrie = Odometrie(regel)
    odometrie.schritt()
    odometrie.now += ODOM_GAP_S - 0.1
    assert odometrie.schritt(dx=0.05) is not None


def test_bewegung_mit_befehl_setzt_die_summe_zurueck_ungueltiges_wird_verworfen():
    regel = UnbiddenMotion()
    odometrie = Odometrie(regel)
    odometrie.schritt()
    _summe(odometrie, dyaw=0.004, schritte=10)        # 0,04 rad ohne Befehl
    assert regel.accumulated[1] == pytest.approx(0.04)
    odometrie.tor(True)
    odometrie.schritt(dyaw=0.004)
    assert regel.accumulated == (0.0, 0.0)
    assert regel.odom(now=odometrie.now + 0.05, x=float('nan'), y=0.0, yaw=0.0,
                      v=0.0, w=0.0) is None
    # Nach einer ungueltigen Nachricht gilt der naechste Wert nur als Bezug.
    assert regel.odom(now=odometrie.now + 3.0, x=5.0, y=0.0, yaw=3.0, v=1.0,
                      w=1.0) is None
    for changed in (
            {'motion_m': 0.0}, {'motion_rad': float('nan')}, {'quiet_s': -1.0},
            {'standstill_linear_mps': 0}, {'standstill_angular_radps': True},
            {'quiet_s': 'kurz'}):
        with pytest.raises(ValueError):
            UnbiddenMotion(**changed)
    with pytest.raises(ValueError):
        regel.command(now=1.0, nonzero=1)

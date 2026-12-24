"""Beharrliche Standortsuche (persistent, KONZEPT 10.42).

Anlass K-6v: Amadeus fand seinen Standort beim Start nicht und bat um Hilfe.
Projektinhaber: Er soll sich nicht melden, sondern mit kurzen Bewegungen
selbst weitersuchen. ROS-frei, mit gespielter Zeit wie
test_relocalization_policy.
"""

import random

import pytest

from robot_navigation.relocalization_policy import (
    HELP_RETRY_S,
    HELP_TEXTS,
    HOLD_PHASES,
    LOOK_AROUND_TIMEOUT_S,
    ORDER_TIMEOUT_S,
    PAUSE_S,
    PERSISTENT_STEPS,
    REFUSAL_PAUSE_S,
    STANDSTILL_TIME_S,
    STEP_REFUSALS_MAX,
    STEPS_REFILL_S,
    VIEW_WAIT_S,
    PolicyInputs,
    RelocalizationPolicy,
)

from test_relocalization_policy import TAKT_S, UMSEHEN, Ablauf


class Beharrlich(Ablauf):
    """Wie Ablauf, mit beharrlicher Suche und Umsehen-Knoten."""

    def __init__(self, **parameter):
        super().__init__(**{
            'persistent': True, 'look_around_steps': PERSISTENT_STEPS,
            **parameter})

    @staticmethod
    def halt_und_auftrag(out):
        # Freigeben darf der Ablauf in "braucht Hilfe" nur, solange dort eine
        # Suche laeuft; sonst haelt er in denselben Phasen wie bisher.
        if out.phase != 'needs_help':
            assert out.hold == (out.phase in HOLD_PHASES)
        assert not (
            out.start_order and out.phase not in ('searching', 'needs_help'))
        assert not out.step_follows or out.phase == 'pausing'

    def takt(self, dt=TAKT_S, **eingaenge):
        return super().takt(dt, **{**UMSEHEN, **eingaenge})

    def bis_fenster(self):
        out = self.bis(lambda out: out.window_id, max_s=PAUSE_S + 5.0)
        assert out.phase == 'looking_around'
        return out

    def ergebnis(self, wert, grund=''):
        return self.takt(
            look_around_result=wert, look_around_reason=grund,
            look_around_result_window=self.policy._window_id)

    def unterwegs(self):
        """Freigegeben und weiter als einen Meter gefahren."""
        self.erster_start_frei()
        self.fahren(1.2)

    def lange_frei(self, dauer=STEPS_REFILL_S + 1.0):
        ende = self.now + dauer
        while self.now < ende:
            self.takt(ready=True, loss='none', check_verdict='confirmed')

    def verlieren_und_nichts_finden(self):
        self.bis_auftrag(self.verlieren())
        return self.erschoepfen()


def test_vorgabe_aus_und_nur_wahrheitswert():
    assert RelocalizationPolicy().persistent is False
    for wert in (1, 'true', None):
        with pytest.raises(ValueError):
            RelocalizationPolicy(persistent=wert)


def test_gleich_nach_dem_start_sucht_er_mit_bewegung_weiter():
    """K-6v Lauf 4: fuenf Treffer knapp nicht eindeutig, dann Hilferuf."""
    a = Beharrlich()
    a.takt(order='none')
    out = a.erschoepfen()
    # Angekuendigt, bevor er sich bewegt.
    assert out.phase == 'pausing' and out.step_follows and out.hold
    assert 'gleich bewegt sich Amadeus von selbst' in out.reason
    assert 'Schritt 1 von 6' in out.reason
    angekuendigt = a.now
    out = a.bis_fenster()
    assert a.now - angekuendigt >= PAUSE_S - 1e-6
    assert (out.window_id, out.look_around_step) == (1, 1)
    out = a.ergebnis('turned')
    assert out.window_id == 0
    a.bis_auftrag(out)
    out = a.finden()
    # Beim Start wird nichts "wieder"gefunden.
    assert out.reason == ''
    assert (out.failed_orders, out.look_around_step) == (1, 1)


def test_ohne_die_neue_stufe_bleibt_es_beim_start_bei_der_bitte_um_hilfe():
    a = Ablauf(look_around_steps=PERSISTENT_STEPS)
    a.takt(order='none', **UMSEHEN)
    a.erschoepfen(**UMSEHEN)
    a.bis_auftrag(**UMSEHEN)
    out = a.erschoepfen(**UMSEHEN)
    assert out.phase == 'needs_help' and a.fenster == []


def test_sechs_schritte_dann_hilfe_ohne_ende_der_suche():
    a = Beharrlich()
    a.unterwegs()
    out = a.verlieren_und_nichts_finden()
    for schritt in range(1, PERSISTENT_STEPS + 1):
        assert out.phase == 'pausing' and out.step_follows
        assert a.bis_fenster().look_around_step == schritt
        a.bis_auftrag(a.ergebnis('turned'))
        out = a.erschoepfen()
    assert out.phase == 'needs_help' and out.hold
    assert out.help_reason == 'steps_used'
    assert out.failed_orders == 1 + PERSISTENT_STEPS
    assert a.fenster == list(range(1, PERSISTENT_STEPS + 1))
    # Ab hier sucht er nur noch im Stand, etwa alle 30 Sekunden.
    for _ in range(4):
        beginn = a.now
        out = a.bis_auftrag(max_s=HELP_RETRY_S + 1.0)
        assert a.now - beginn >= HELP_RETRY_S - 1e-6
        assert out.phase == 'needs_help' and not out.hold
        assert out.orders_max > out.failed_orders
        out = a.erschoepfen()
        assert out.phase == 'needs_help' and out.hold
        assert out.help_reason == 'steps_used'
    assert a.fenster == list(range(1, PERSISTENT_STEPS + 1))
    # Findet er sich dabei, ist alles wie nach jedem Wiederfinden.
    a.bis_auftrag(max_s=HELP_RETRY_S + 1.0)
    out = a.finden()
    assert out.reason == 'Standort wiedergefunden' and out.help_reason == ''
    a.lange_frei()
    out = a.verlieren_und_nichts_finden()
    assert out.phase == 'pausing' and out.step_follows
    assert a.bis_fenster().look_around_step == 1


def test_kurze_freigaben_geben_keine_neuen_bewegungen():
    """Gegenprüfung 22.12.2026: Findet er sich falsch oder nur kurz, wanderte er sonst
    ohne Standort weiter, sechs Bewegungen je Verlust."""
    a = Beharrlich()
    a.unterwegs()
    for schritt in range(1, PERSISTENT_STEPS + 1):
        out = a.verlieren_und_nichts_finden()
        assert out.phase == 'pausing' and out.step_follows, schritt
        assert a.bis_fenster().look_around_step == schritt
        a.bis_auftrag(a.ergebnis('turned'))
        a.finden()
        a.fahren(1.2)                       # 12 s mit Freigabe
    out = a.verlieren_und_nichts_finden()             # nur noch Suchen im Stand
    assert out.phase == 'pausing' and not out.step_follows
    a.bis_auftrag(out)
    out = a.erschoepfen()
    assert (out.phase, out.help_reason) == ('needs_help', 'steps_used')
    assert len(a.fenster) == PERSISTENT_STEPS
    # Er sucht im Stand weiter; fuellt sich das Kontingent, geht es wieder
    a.bis_auftrag(max_s=HELP_RETRY_S + 1.0)
    a.finden()
    a.lange_frei()
    out = a.verlieren_und_nichts_finden()
    assert out.step_follows and a.bis_fenster().look_around_step == 1


def test_auffuellen_nur_am_stueck():
    """Zweimal 20 s mit einer Lücke dazwischen sind keine 30 s."""
    a = Beharrlich()
    a.unterwegs()
    a.verlieren_und_nichts_finden()
    a.bis_fenster()
    a.bis_auftrag(a.ergebnis('turned'))
    a.finden()
    for _ in range(2):
        a.lange_frei(20.0)
        a.takt(ready=False, loss='occluded')
    a.lange_frei(STEPS_REFILL_S - 1.0)
    assert a.verlieren().look_around_step == 1


def test_in_braucht_hilfe_gibt_nur_die_laufende_suche_frei():
    a = Beharrlich(look_around_steps=1)
    a.unterwegs()
    a.verlieren_und_nichts_finden()
    a.bis_fenster()
    a.bis_auftrag(a.ergebnis('turned'))
    assert a.erschoepfen().phase == 'needs_help'
    # Spaete Annahme eines alten Auftrags: keine Freigabe.
    out = a.takt(ready=True, loss='none', order='accepted')
    assert out.phase == 'needs_help' and out.hold
    # Nicht im Stand: keine Suche, auch nach langer Zeit nicht.
    for _ in range(int(2 * HELP_RETRY_S / TAKT_S)):
        assert not a.takt(standing=False).start_order
    beginn = a.now
    a.bis_auftrag(max_s=5.0)
    assert a.now - beginn >= STANDSTILL_TIME_S - 1e-6
    assert a.finden().phase == 'localized'


def test_abgelehnter_schritt_sperrt_nicht_fuer_immer():
    """Jemand steht zu nah: warten, neu suchen, dann noch einmal versuchen."""
    a = Beharrlich()
    a.unterwegs()
    a.verlieren_und_nichts_finden()
    grund = 'jemand steht im Drehbereich'
    a.bis_fenster()
    out = a.ergebnis('declined', grund)
    assert out.phase == 'pausing' and not out.step_follows
    assert grund in out.reason and 'neuer Versuch' in out.reason
    assert out.look_around_step == 0        # nichts bewegt, nichts verbraucht
    beginn = a.now
    a.bis_auftrag(max_s=REFUSAL_PAUSE_S + 1.0)
    assert a.now - beginn >= REFUSAL_PAUSE_S - 1e-6
    out = a.erschoepfen()
    assert out.phase == 'pausing' and out.step_follows
    assert a.bis_fenster().window_id == 2
    a.bis_auftrag(a.ergebnis('turned'))
    assert a.finden().phase == 'localized'


def test_dreimal_abgelehnt_hilfe_mit_grund_danach_je_runde_ein_versuch():
    a = Beharrlich()
    a.unterwegs()
    a.verlieren_und_nichts_finden()
    grund = 'Drehbereich nicht frei'
    for versuch in range(1, STEP_REFUSALS_MAX + 1):
        a.bis_fenster()
        out = a.ergebnis('declined', grund)
        if versuch < STEP_REFUSALS_MAX:
            a.bis_auftrag(out, max_s=REFUSAL_PAUSE_S + 1.0)
            out = a.erschoepfen()
    assert out.phase == 'needs_help'
    assert out.help_reason == 'look_around_declined'
    assert out.reason == f'Braucht Hilfe: {grund}'
    for _ in range(3):
        vorher = len(a.fenster)
        a.bis_auftrag(max_s=HELP_RETRY_S + 1.0)
        assert a.erschoepfen().step_follows
        a.bis_fenster()
        out = a.ergebnis('declined', grund)
        assert out.phase == 'needs_help'
        assert len(a.fenster) == vorher + 1
    # Ist der Bereich wieder frei, geht es mit vollem Mut weiter.
    a.bis_auftrag(max_s=HELP_RETRY_S + 1.0)
    a.erschoepfen()
    a.bis_fenster()
    a.bis_auftrag(a.ergebnis('turned'))
    assert a.erschoepfen().step_follows


@pytest.mark.parametrize('dazwischen', ['turned', 'geschoben', 'gefunden'])
def test_ablehnungen_zaehlen_nur_in_folge(dazwischen):
    a = Beharrlich()
    a.unterwegs()
    a.verlieren_und_nichts_finden()

    def abgelehnt():
        a.bis_fenster()
        out = a.ergebnis('declined', 'Drehbereich nicht frei')
        assert out.phase == 'pausing', out
        a.bis_auftrag(out, max_s=REFUSAL_PAUSE_S + 1.0)
        assert a.erschoepfen().step_follows

    abgelehnt()
    abgelehnt()
    if dazwischen == 'turned':
        a.bis_fenster()
        a.bis_auftrag(a.ergebnis('turned'))
        a.erschoepfen()
    elif dazwischen == 'geschoben':
        a.takt(unbidden=True, standing=False)
        a.bis_auftrag(max_s=5.0)
        a.erschoepfen()
    else:
        a.bis_fenster()
        a.bis_auftrag(a.ergebnis('aborted'))
        a.finden()
        a.fahren(1.2)
        a.verlieren_und_nichts_finden()
    abgelehnt()
    abgelehnt()


@pytest.mark.parametrize('ergebnis', ['aborted', None])
def test_abgebrochener_schritt_zaehlt_und_wird_begrenzt(ergebnis):
    a = Beharrlich()
    a.unterwegs()
    out = a.verlieren_und_nichts_finden()
    for versuch in range(1, STEP_REFUSALS_MAX + 1):
        assert out.step_follows
        assert a.bis_fenster().look_around_step == versuch
        if ergebnis is None:                # keine Antwort des Knotens
            out = a.bis(lambda out: out.phase != 'looking_around',
                        max_s=LOOK_AROUND_TIMEOUT_S + 1.0)
        else:
            out = a.ergebnis(ergebnis, 'ein Rad haengt')
        a.bis_auftrag(out, max_s=5.0)       # sofort neu suchen, ohne Pause
        out = a.erschoepfen()
    assert out.phase == 'needs_help' and out.look_around_step == 3
    assert out.reason == 'Braucht Hilfe: ' + (
        'ein Rad haengt' if ergebnis else HELP_TEXTS['look_around_timeout'])


def test_umsehen_knoten_fehlt_suche_im_stand_geht_weiter():
    a = Beharrlich()
    a.unterwegs()
    ohne = {'look_around_available': False}
    a.bis_auftrag(a.verlieren(**ohne), **ohne)
    out = a.erschoepfen(**ohne)
    out = a.bis(lambda out: out.phase == 'needs_help', order='exhausted', **ohne)
    assert out.help_reason == 'look_around_unavailable'
    assert a.fenster == []
    suchen = a.auftraege()
    for _ in range(int(3 * HELP_RETRY_S / TAKT_S)):
        a.takt(order='running', **ohne)
    assert a.auftraege() == suchen + 1      # laeuft noch
    assert a.fenster == []


def test_gesperrt_kuendigt_er_keine_bewegung_an():
    """Nach NOT-AUS bis zum naechsten Auftrag: nur im Stand suchen. Die App sagte vorher
    „Gleich dreht er sich“, und nichts geschah (Gegenpruefung 22.12.2026)."""
    a = Beharrlich()
    a.unterwegs()
    grund = 'nach NOT-AUS keine eigene Bewegung bis zum nächsten Auftrag'
    zu = {'look_around_locked': grund}
    a.bis_auftrag(a.verlieren(**zu), **zu)
    a.erschoepfen(**zu)

    def takt(bis, max_s):
        ende = a.now + max_s
        while a.now < ende:
            out = a.takt(order='exhausted' if a.policy._order_active else 'none', **zu)
            assert not out.step_follows and out.window_id == 0
            if bis(out):
                return out
        raise AssertionError('Bedingung nicht erreicht')
    out = takt(lambda out: out.phase == 'needs_help', 60.0)
    assert out.help_reason == 'look_around_locked'
    assert out.reason == f'Braucht Hilfe: {grund}'
    suchen = a.auftraege()
    takt(lambda out: a.auftraege() >= suchen + 3, 4 * HELP_RETRY_S)
    assert a.fenster == []
    # Hebt das Tor die Sperre auf, fuehrt der naechste Fehlschlag zum Schritt
    assert a.erschoepfen().step_follows
    assert a.bis_fenster().window_id == 1


def test_sperre_waehrend_der_ankuendigung_nimmt_sie_zurueck():
    a = Beharrlich()
    a.unterwegs()
    assert a.verlieren_und_nichts_finden().step_follows
    out = a.takt(look_around_locked='gesperrt')
    assert not out.step_follows and out.window_id == 0
    a.bis_auftrag(max_s=PAUSE_S + 1.0, look_around_locked='gesperrt')
    assert a.fenster == []


def test_verdeckte_sicht_wartet_hoechstens_zehn_sekunden():
    a = Beharrlich()
    a.unterwegs()
    out = a.verlieren('unconfirmed', check_verdict='occluded')
    assert out.phase == 'view_blocked'
    a.takt(check_verdict='occluded')
    beginn = a.now
    out = a.bis_auftrag(check_verdict='occluded', max_s=VIEW_WAIT_S + 5.0)
    dauer = a.now - beginn
    assert VIEW_WAIT_S <= dauer <= VIEW_WAIT_S + STANDSTILL_TIME_S + 2 * TAKT_S
    # Freie Sicht: gleich suchen.
    a.finden()
    a.fahren(1.2)
    a.verlieren('unconfirmed', check_verdict='occluded')
    beginn = a.now
    a.bis_auftrag(check_verdict='confirmed', max_s=5.0)
    assert a.now - beginn < STANDSTILL_TIME_S + 3 * TAKT_S


def test_ohne_beharrlich_wartet_verdeckte_sicht_weiter():
    a = Ablauf()
    a.erster_start_frei()
    a.verlieren('unconfirmed', check_verdict='occluded')
    for _ in range(int(3 * VIEW_WAIT_S / TAKT_S)):
        assert not a.takt(check_verdict='occluded').start_order


def test_enge_stelle_wird_trotzdem_gesucht():
    """Die geglaubte Lage kann falsch sein; ein Verbot hilft niemandem."""
    a = Beharrlich()
    a.unterwegs()
    out = a.verlieren(search_possible_here=False)
    a.bis_auftrag(out, search_possible_here=False, max_s=5.0)
    assert a.erschoepfen().step_follows


def test_wer_ihn_schiebt_beginnt_einen_neuen_fall_ohne_neue_schritte():
    a = Beharrlich(look_around_steps=2)
    a.unterwegs()
    a.verlieren_und_nichts_finden()
    for _ in range(2):
        a.bis_fenster()
        a.bis_auftrag(a.ergebnis('turned'))
        out = a.erschoepfen()
    assert out.phase == 'needs_help'
    fall = out.episode
    out = a.takt(unbidden=True, standing=False)
    assert out.phase == 'lost' and out.episode == fall + 1
    assert out.failed_orders == 0
    a.bis_auftrag(max_s=5.0)                # sofort, nicht erst nach 30 s
    # Das Budget der Schritte gilt je Verlust (wie im Fahrtor): Er sucht
    # weiter, dreht sich aber nicht neben dem, der ihn gerade schiebt.
    out = a.erschoepfen()
    assert not out.step_follows
    fenster = list(a.fenster)
    for _ in range(3):
        a.bis_auftrag(max_s=HELP_RETRY_S + 1.0)
        a.erschoepfen()
    assert a.fenster == fenster


def test_suche_ohne_ergebnis_in_der_frist_bewegt_nichts():
    """Rechnet der Suchknoten nicht, hilft auch eine andere Ansicht nicht."""
    a = Beharrlich()
    a.unterwegs()
    a.bis_auftrag(a.verlieren())
    for _ in range(2):
        out = a.bis(lambda out: out.phase != 'searching', order='running',
                    max_s=ORDER_TIMEOUT_S + 1.0)
        assert not out.step_follows
        if out.phase == 'pausing':
            a.bis_auftrag(max_s=PAUSE_S + 1.0)
    assert out.phase == 'needs_help' and out.help_reason == 'order_timeout'
    assert a.fenster == []
    a.bis_auftrag(max_s=HELP_RETRY_S + 1.0)
    assert a.finden().phase == 'localized'


def test_gefunden_und_gleich_widerlegt_fuehrt_zum_naechsten_schritt():
    a = Beharrlich()
    a.unterwegs()
    a.bis_auftrag(a.verlieren())
    a.finden()
    # Rueckfall: erst noch einmal im Stand suchen, dann erst bewegen.
    out = a.verlieren()
    assert out.phase == 'pausing' and not out.step_follows
    a.bis_auftrag(max_s=PAUSE_S + 2.0)
    out = a.erschoepfen()
    assert out.phase == 'pausing' and out.step_follows
    a.bis_fenster()


def test_rueckfall_nach_vielen_suchen_sucht_sofort_weiter():
    a = Beharrlich()
    a.unterwegs()
    a.verlieren_und_nichts_finden()
    for _ in range(3):
        a.bis_fenster()
        a.bis_auftrag(a.ergebnis('turned'))
        a.erschoepfen()
    a.bis_fenster()
    a.bis_auftrag(a.ergebnis('turned'))
    a.finden()
    assert a.verlieren().phase == 'pausing'     # nicht gleich "Hilfe"
    a.bis_auftrag(max_s=PAUSE_S + 2.0)


def test_nur_ein_echter_verlust_fuehrt_zu_einer_bewegung():
    """Menschen um ihn herum (verdeckt, ungeprueft) bewegen Amadeus nie."""
    a = Beharrlich()
    a.unterwegs()
    for loss in ('occluded', 'other') * 5:
        for _ in range(300):
            out = a.takt(loss=loss, check_verdict='occluded')
            assert not out.start_order and not out.step_follows
    assert a.fenster == []


@pytest.mark.parametrize('saat', range(40))
def test_zufaellige_ablaeufe_halten_die_grenzen(saat):
    """Budget, Pause und Stillstand vor jeder Bewegung, in jedem Verlauf."""
    rng = random.Random(saat)
    p = RelocalizationPolicy(
        persistent=True, look_around_steps=PERSISTENT_STEPS)
    now, still, order = 0.0, 0.0, 'running'
    fenster_zu = -100.0
    offen, bewegt, letztes, war_frei = 0, 0, 0, False
    for _ in range(4000):
        now += TAKT_S
        standing = rng.random() < 0.97 and not (offen and rng.random() < 0.5)
        frisch = rng.random() < 0.995
        still = still + TAKT_S if standing and frisch else 0.0
        wuerfel = rng.random()
        if order == 'running' and wuerfel < 0.05:
            order = rng.choice(['exhausted', 'accepted', 'exhausted'])
        elif order == 'accepted' and wuerfel < 0.1:
            order = 'refuted_after_accept'
        gehalten = p.phase in HOLD_PHASES and not p._searching_in_help()
        ready = order == 'accepted' and not gehalten and rng.random() < 0.3
        if war_frei and not ready and rng.random() < 0.97:
            ready = True                       # Freigabe haelt meist
        ergebnis = {}
        if offen and rng.random() < 0.05:
            wert = rng.choice(['turned', 'turned', 'declined', 'aborted'])
            ergebnis = {'look_around_result': wert,
                        'look_around_result_window': offen,
                        'look_around_reason': 'Grund'}
        out = p.step(PolicyInputs(
            now=now, ready=ready,
            loss='none' if ready else rng.choice(
                ['refuted', 'unconfirmed', 'unbidden', 'other']),
            order=order, order_no_fit=rng.random() < 0.3,
            check_verdict=rng.choice([None, 'occluded', 'refuted']),
            search_possible_here=rng.choice([None, True, False]),
            odom_fresh=frisch, standing=standing,
            unbidden=rng.random() < 0.002,
            look_around_enabled=True,
            look_around_available=rng.random() < 0.98, **ergebnis))
        if out.phase == 'localized':
            bewegt = 0
        war_frei = out.phase == 'localized'
        if offen and out.window_id != offen:
            fenster_zu = now
            if ergebnis.get('look_around_result') != 'declined':
                bewegt += 1
        if out.window_id and out.window_id != offen:
            assert out.window_id > letztes
            assert still >= STANDSTILL_TIME_S - 1e-6
            assert now - fenster_zu >= PAUSE_S - 1e-6
            assert bewegt < PERSISTENT_STEPS
            letztes = out.window_id
        offen = out.window_id
        if out.start_order:
            assert still >= STANDSTILL_TIME_S - 1e-6
            assert out.phase in ('searching', 'needs_help') and not out.hold
            order = 'running'
        assert out.failed_orders < out.orders_max or out.phase == 'localized'
    assert letztes > 0

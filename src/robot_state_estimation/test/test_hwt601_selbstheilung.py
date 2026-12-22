"""Selbstheilung der HWT-Pruefung (KONZEPT 10.42, self_healing).

K-6v (21.12.2026): Drei kurze Aussetzer der Radsensoren verriegelten die
Pruefung bis zum Neustart (wheel_recovery_attempt_limit), 13 von 27
gescheiterten Fahrten gingen darauf zurueck. Mit self_healing haelt jede
fehlende oder alte Messung weiter sofort an, aber keine sperrt fuer immer.
"""
import copy

import pytest

from robot_state_estimation import hwt601_fusion_health as pruefung
from robot_state_estimation.hwt601_fusion_health import Hwt601FusionHealth
from test_hwt601_fusion_health import ready_health

TAKT = 0.05


def nutzlasten(active=True):
    return {name: copy.deepcopy(entry[0])
            for name, entry in ready_health(active).statuses.items()}


class Lauf:
    """Quellen im Takt von 50 ms; einzelne lassen sich auslassen oder aendern."""

    def __init__(self, active=True, heilend=True, t=10.0):
        self.health = Hwt601FusionHealth(active, self_healing=heilend)
        self.t = t
        self.status = nutzlasten(active)

    def takt(self, ohne=(), ohne_status=(), status=None):
        self.t = round(self.t + TAKT, 6)
        for name in ('raw', 'yaw', 'wheel'):
            if name not in ohne:
                self.health.sample(name, self.t, self.t, self.t)
            if name not in ohne_status:
                daten = dict(self.status[name], **(status or {}).get(name, {}))
                self.health.status(name, daten, self.t)
        return self.health.motion_failure(self.t)

    def bis_gesund(self, frist=20.0):
        ende = self.t + frist
        while self.t < ende:
            if self.takt() is None:
                return True
        return False

    def aussetzer(self, dauer, quelle='wheel'):
        """Quelle fehlt so lange; jeder Takt, in dem sie alt ist, sperrt."""
        start, gesperrt = self.t, False
        while self.t - start < dauer:
            gesperrt = (self.takt(ohne=(quelle,)) is not None) or gesperrt
        return gesperrt


def test_ohne_schalter_verriegelt_der_dritte_aussetzer_wie_vorher():
    # Der Treiber meldet die laufende Erholung nicht: heute nach einem
    # Aussetzer der Radmessung sofort TERMINAL_FAULT.
    lauf = Lauf(heilend=False)
    assert lauf.takt() is None
    assert lauf.aussetzer(0.5)
    assert lauf.health.recovery_state == 'TERMINAL_FAULT'
    assert not lauf.bis_gesund()


@pytest.mark.parametrize('quelle', ['raw', 'yaw', 'wheel'])
def test_zwoelf_aussetzer_halten_an_und_heilen_jedes_mal(quelle):
    lauf = Lauf()
    assert lauf.takt() is None
    for nummer in range(1, 13):
        assert lauf.aussetzer(0.6, quelle), nummer
        assert lauf.health.recovery_state == 'HOLD'
        assert lauf.bis_gesund(), nummer
        assert lauf.health.latched_fault is None
        assert lauf.health.healings == nummer
    zaehler = (lauf.health.wheel_recovery_attempts if quelle == 'wheel'
               else lauf.health.recovery_attempts)
    assert zaehler == 12


@pytest.mark.parametrize('quelle,grenze', [('raw', 0.20), ('yaw', 0.35), ('wheel', 0.30)])
def test_die_altersgrenzen_bleiben(quelle, grenze):
    lauf = Lauf()
    assert lauf.takt() is None
    letzte = lauf.t

    def andere_frisch(t):
        for name in ('raw', 'yaw', 'wheel'):
            if name != quelle:
                lauf.health.sample(name, t, t, t)
        return lauf.health.motion_failure(t)

    assert andere_frisch(letzte + grenze - 0.001) is None
    assert andere_frisch(letzte + grenze + 0.001) == quelle + '_missing_stale_or_invalid'


def test_mit_der_erholung_des_treibers_gelten_180_ms():
    lauf = Lauf()
    lauf.status['wheel']['encoder_timing_recovery'] = {'fault_latched': False}
    assert lauf.takt() is None
    letzte = lauf.t
    for name in ('raw', 'yaw'):
        lauf.health.sample(name, letzte + 0.18, letzte + 0.18, letzte + 0.18)
    assert lauf.health.motion_failure(letzte + 0.18) is None
    assert lauf.health.motion_failure(letzte + 0.181) == 'wheel_missing_stale_or_invalid'


def test_keine_gesamtfrist_eine_minute_pause_heilt_auch():
    lauf = Lauf()
    assert lauf.takt() is None
    assert lauf.aussetzer(60.0)
    assert lauf.health.recovery_state == 'HOLD' and lauf.health.latched_fault is None
    beginn = lauf.t
    assert lauf.bis_gesund()
    assert lauf.t - beginn == pytest.approx(1.05, abs=0.11)    # wieder 1 s gesund
    assert lauf.health.longest_hold_duration_s > 60.0


def test_die_pause_der_radmessung_wird_je_halt_gemessen():
    """radluecke_s: Das Fahrtor unterscheidet damit kurz und lang geschwiegen."""
    lauf = Lauf()
    assert lauf.takt() is None

    def luecke():
        return lauf.health.healing_state(lauf.t)['radluecke_s']

    assert luecke() == 0.0
    assert lauf.aussetzer(4.0)
    assert luecke() == pytest.approx(4.0, abs=0.06)            # waehrend des Halts
    assert lauf.bis_gesund()
    assert luecke() == pytest.approx(4.05, abs=0.06)           # bleibt danach stehen
    assert lauf.aussetzer(0.6)
    assert luecke() == pytest.approx(0.6, abs=0.06)            # neuer Halt zaehlt neu
    assert lauf.bis_gesund()
    # Halt wegen des Kreisels, die Radmessung lief weiter: keine Pause.
    assert lauf.aussetzer(5.0, 'raw')
    assert luecke() == pytest.approx(0.05, abs=0.01)
    # Faellt sie erst waehrend dieses Halts aus, zaehlt es auch.
    assert lauf.aussetzer(5.0, 'wheel')
    assert lauf.bis_gesund()
    assert luecke() == pytest.approx(5.05, abs=0.06)


def antrieb_sucht(seit, laeuft=True):
    """Status von base_hardware, waehrend seine Motoren nicht antworten."""
    return {'wheel': {'encoder_feedback_ok': not laeuft, 'encoder_timing_recovery': {
        'selbstheilung': True, 'fault_latched': laeuft,
        'heilung': {'laeuft': laeuft, 'seit_s': seit}}}}


def test_schweigen_die_motoren_schon_beim_start_zaehlt_es_wie_im_halt():
    """Not-Halt am Geraet beim Start noch gedrueckt (Gegenpruefung 22.12.2026): Bis
    zur ersten gesunden Messung gab es keinen Halt, also auch keine Pause."""
    lauf = Lauf()

    def luecke():
        return lauf.health.healing_state(lauf.t)['radluecke_s']

    seit = 0.0
    while seit < 12.0:
        seit += TAKT
        assert lauf.takt(ohne=('wheel',), status=antrieb_sucht(seit)) is not None
        assert lauf.health.recovery_state == 'STARTUP'
        assert luecke() == pytest.approx(seit)
    # geloest: gesund, aber die Pause bleibt sichtbar, bis der naechste Halt beginnt
    assert lauf.takt(status=antrieb_sucht(None, laeuft=False)) is None
    assert lauf.health.recovery_state == 'HEALTHY'
    assert luecke() == pytest.approx(12.0)
    assert lauf.aussetzer(0.6)
    assert luecke() == pytest.approx(0.6, abs=0.06)


@pytest.mark.parametrize('seit', [None, 'lang', float('nan'), -1.0, True])
def test_unlesbare_dauer_beim_start_gilt_als_zu_lang(seit):
    lauf = Lauf()
    lauf.takt(ohne=('wheel',), status=antrieb_sucht(seit))
    stand = lauf.health.healing_state(lauf.t)['radluecke_s']
    assert not (isinstance(stand, float) and stand <= 3.0)


@pytest.mark.parametrize('status', [
    {}, {'encoder_timing_recovery': None}, {'encoder_timing_recovery': {'heilung': None}},
    {'encoder_timing_recovery': {'heilung': {'laeuft': False, 'seit_s': 50.0}}}])
def test_ein_gewoehnlicher_start_ist_kein_schweigen(status):
    """Der Antrieb startet nach dem Fahrtor; bis dahin kommt nur keine Messung."""
    lauf = Lauf()
    for _ in range(300):                                       # 15 s ohne Radmessung
        lauf.takt(ohne=('wheel',), status={'wheel': status})
    assert lauf.health.healing_state(lauf.t)['radluecke_s'] == 0.0
    assert lauf.takt() is None


def test_waehrend_der_pruefung_ist_noch_gesperrt_und_ein_rueckfall_beginnt_neu():
    lauf = Lauf()
    assert lauf.takt() is None
    assert lauf.aussetzer(0.6)
    for _ in range(10):
        assert lauf.takt() == 'wheel_missing_stale_or_invalid'
    assert lauf.health.recovery_state == 'RECOVERY_VALIDATION'
    assert lauf.aussetzer(0.5)
    assert lauf.health.recovery_state == 'HOLD'
    assert lauf.health.wheel_recovery_attempts == 1            # derselbe Halt
    beginn = lauf.t
    assert lauf.bis_gesund()
    assert lauf.t - beginn >= 0.99


def test_haeufige_aussetzer_werden_laenger_geprueft_und_wieder_kurz():
    lauf = Lauf()
    assert lauf.takt() is None

    def dauer():
        assert lauf.aussetzer(0.5)
        beginn = lauf.t
        assert lauf.bis_gesund()
        return lauf.t - beginn

    erste, zweite, dritte = dauer(), dauer(), dauer()
    assert erste < 1.2 and zweite < 1.2
    assert 4.9 <= dritte <= 5.3
    stand = lauf.health.healing_state(lauf.t)
    assert stand['halte_im_fenster'] == 3 and stand['pruefzeit_s'] == 5.0
    while lauf.t - 10.0 < 90.0:                                 # ruhige Minute
        assert lauf.takt() is None
    assert lauf.health.healing_state(lauf.t)['pruefzeit_s'] == 1.0
    assert dauer() < 1.2


def test_vom_treiber_gemeldeter_aussetzer_heilt():
    """start2 in K-6v: encoder_feedback_ok false und encoder_stale true."""
    lauf = Lauf()
    assert lauf.takt() is None
    alt = {'wheel': {'encoder_feedback_ok': False, 'encoder_stale': True,
                     'rs485_ready': False, 'encoder_feedback_age_s': 1.4}}
    for _ in range(8):
        grund = lauf.takt(status=alt)
    assert grund == 'wheel_not_real_or_not_ready'
    assert lauf.health.recovery_state == 'HOLD'
    assert lauf.bis_gesund() and lauf.health.latched_fault is None


def test_ein_lesefehler_im_kreiselstatus_haelt_nicht_an_solange_die_messung_frisch_ist():
    """K-6v: raw_driver_not_ready, consecutive_errors 1, Messungen frisch."""
    fehler = {'raw': {'ready': False, 'raw_data_ready': False, 'state': 'degradiert',
                      'consecutive_errors': 1, 'age_s': 0.02}}
    streng = Lauf(heilend=False)
    assert streng.takt() is None and streng.takt(status=fehler) == 'raw_driver_not_ready'
    lauf = Lauf()
    assert lauf.takt() is None and lauf.takt(status=fehler) is None
    # dieselbe Meldung mit alter Messung haelt an
    assert lauf.aussetzer(0.4, 'raw')


def test_offene_luecke_im_drehratenstatus_haelt_nicht_an_solange_die_messung_frisch_ist():
    luecke = {'yaw': {'ready': False, 'data_continuity_pending': True, 'age_s': 0.12}}
    lauf = Lauf()
    assert lauf.takt() is None and lauf.takt(status=luecke) is None


@pytest.mark.parametrize('quelle,feld,wert,grund', [
    ('raw', 'port', '/dev/ttyUSB_BASE', 'raw_identity_or_configuration_fault'),
    ('raw', 'sensor_write_commands', True, 'raw_identity_or_configuration_fault'),
    ('raw', 'terminal_fault', 'hwt_sensor_output_process_lost', 'raw_terminal_fault'),
    ('yaw', 'latched_fault', 'imu_zeitfehler_neustart_noetig', 'yaw_latched_fault'),
    ('yaw', 'operator_stationary_confirmed', False, 'yaw_calibration_or_identity_fault'),
    ('yaw', 'bias_frozen_after_startup', False, 'yaw_calibration_or_identity_fault'),
    ('yaw', 'bias', {'calibrated': False, 'stable': True, 'adaptation_samples': 0},
     'yaw_calibration_or_identity_fault'),
    ('yaw', 'bias', {'calibrated': True, 'stable': True, 'adaptation_samples': 3},
     'yaw_calibration_or_identity_fault'),
    ('wheel', 'dry_run', True, 'wheel_identity_or_configuration_fault'),
    ('wheel', 'allow_rs485', False, 'wheel_identity_or_configuration_fault'),
    ('wheel', 'odometry_source', 'speed', 'wheel_identity_or_configuration_fault'),
    ('wheel', 'encoder_config_fault_latched', True, 'wheel_identity_or_configuration_fault'),
    ('wheel', 'feedback_output_fault_latched', True, 'wheel_identity_or_configuration_fault'),
    ('wheel', 'encoder_timing_recovery', {'fault_latched': True},
     'wheel_driver_fault_latched'),
])
def test_was_keine_pause_heilt_bleibt_gesperrt(quelle, feld, wert, grund):
    lauf = Lauf()
    assert lauf.takt() is None
    assert lauf.takt(status={quelle: {feld: wert}}) == grund
    assert lauf.health.recovery_state == 'TERMINAL_FAULT'
    assert not lauf.bis_gesund(5.0)
    assert lauf.health.latched_fault == grund
    assert lauf.health.first_fault_snapshot()['aggregate_reason'] == grund


def test_heilt_der_treiber_selbst_wird_gewartet_statt_verriegelt():
    lauf = Lauf()
    lauf.status['wheel']['encoder_timing_recovery'] = {
        'fault_latched': False, 'selbstheilung': True}
    assert lauf.takt() is None
    stoerung = {'wheel': {'encoder_feedback_ok': False, 'encoder_stale': True,
                          'encoder_timing_recovery': {
                              'fault_latched': True, 'selbstheilung': True}}}
    for _ in range(5):
        assert lauf.takt(status=stoerung) is not None
    assert lauf.health.recovery_state == 'HOLD'
    assert lauf.bis_gesund()


def test_unlesbarer_status_haelt_an_und_heilt():
    lauf = Lauf()
    assert lauf.takt() is None
    for name in ('raw', 'yaw', 'wheel'):
        lauf.t = round(lauf.t + 0.01, 6)
        lauf.health.status(name, {}, lauf.t)
        assert lauf.health.motion_failure(lauf.t) is not None, name
        assert lauf.health.recovery_state == 'HOLD', name
        assert lauf.bis_gesund(), name


def test_neu_verbundener_kreisel_haelt_einmal_an():
    lauf = Lauf()
    assert lauf.takt() is None
    lauf.status['raw']['reconnects'] = 1
    assert lauf.takt() == 'raw_reconnected'
    assert lauf.bis_gesund()
    for _ in range(20):
        assert lauf.takt() is None


def test_der_start_bleibt_streng():
    lauf = Lauf()
    nicht_bereit = {'raw': {'ready': False, 'raw_data_ready': False,
                            'consecutive_errors': 1}}
    assert lauf.takt(status=nicht_bereit) == 'raw_driver_not_ready'
    assert lauf.health.recovery_state == 'STARTUP'
    assert lauf.takt() is None


def test_ungueltige_messung_haelt_an():
    lauf = Lauf()
    assert lauf.takt() is None
    lauf.t += 0.01
    lauf.health.sample('wheel', lauf.t, lauf.t, lauf.t, valid=False)
    assert lauf.health.motion_failure(lauf.t) == 'wheel_missing_stale_or_invalid'
    assert lauf.bis_gesund()


def test_ohne_antrieb_faehrt_auch_mit_selbstheilung_nichts():
    lauf = Lauf(active=False)
    assert lauf.takt() == 'readonly_preflight_no_motion'
    assert lauf.health.source_failure(lauf.t) is None
    assert lauf.aussetzer(0.5)
    assert lauf.health.recovery_state == 'HOLD'
    for _ in range(40):
        lauf.takt()
    assert lauf.health.recovery_state == 'HEALTHY'
    lauf.takt(status={'wheel': {'fault_latched': True}})
    assert lauf.health.latched_fault == 'wheel_driver_fault_latched'


def test_nicht_zusammen_mit_dem_entwicklungsvertrag():
    with pytest.raises(ValueError, match='schliessen sich aus'):
        Hwt601FusionHealth(True, development_contract=True, self_healing=True)


def test_grenzen_der_haeufung():
    assert pruefung.HEALING_WINDOW_S == 60.0
    assert pruefung.HEALING_FREQUENT_FROM == 3
    assert pruefung.HEALING_FREQUENT_VALIDATION_S == 5.0

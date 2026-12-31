"""Regeln fuer „von selbst weiterfahren“ (KONZEPT 10.42), ohne ROS."""

import json
import math

import pytest

from mission_manager import weiterfahrt as W


def sensoren(zustand='HEALTHY', bereit=True, quellen=True, bleibend=None,
             grund='raw_sources_ready', heilung=True, neuer_auftrag=False,
             halt_seit_s=None):
    """Wie cmd_vel_mission_gate._publish auf /fusion/hwt601/status_json."""
    stand = {
        'sources_ready': quellen, 'latched_fault': bleibend,
        'recovery_state': zustand, 'hwt_motion_ready': bereit, 'reason': grund}
    if heilung:
        stand['selbstheilung'] = {
            'aktiv': True, 'halt_seit_s': halt_seit_s,
            'neuer_auftrag_noetig': neuer_auftrag}
    return json.dumps(stand)


def halt(seit=1.0, grund='wheel_missing_stale_or_invalid', **extra):
    return sensoren(zustand='HOLD', bereit=False, quellen=False, grund=grund,
                    halt_seit_s=seit, **extra)


# --- Sensorstand -----------------------------------------------------------
def test_gesunder_sensorstand():
    stand = W.sensorstand_lesen(sensoren())
    assert stand.gesund and stand.bleibend is None and stand.neuer_auftrag is None
    assert W.sensor_hindernis(stand) is None
    assert W.laufend_text(stand) is None
    assert W.fahrt_beenden(stand) is None and W.auftrag_ablehnen(stand) is None


@pytest.mark.parametrize('daten', [
    None, 7, '', 'kein json', '[]', '{}',
    json.dumps({'recovery_state': 'HEALTHY'}),
    json.dumps({'recovery_state': 'HEALTHY', 'sources_ready': 1,
                'hwt_motion_ready': True, 'latched_fault': None}),
    json.dumps({'recovery_state': 'HEALTHY', 'sources_ready': True,
                'hwt_motion_ready': True}),
    json.dumps({'recovery_state': 'HEALTHY', 'sources_ready': True,
                'hwt_motion_ready': True, 'latched_fault': None,
                'selbstheilung': 'ja'}),
    '{"a": "' + 'x' * W.SENSORSTAND_MAX_BYTES + '"}'])
def test_unlesbarer_sensorstand(daten):
    assert W.sensorstand_lesen(daten) is None


def test_ohne_sensorstand_wird_gewartet_aber_nichts_beendet():
    hindernis = W.sensor_hindernis(None)
    assert hindernis.art == W.GRUND_SENSOR and not hindernis.uhr_steht
    assert W.fahrt_beenden(None) is None
    assert W.auftrag_ablehnen(None) is None
    assert W.laufend_text(None) is None


def test_kurzer_aussetzer_der_radsensoren():
    stand = W.sensorstand_lesen(halt(1.2))
    assert not stand.gesund and stand.radsensoren
    text = 'Kurzer Aussetzer der Radsensoren: Amadeus wartet und fährt gleich von selbst weiter.'
    assert W.laufend_text(stand) == text
    assert W.sensor_hindernis(stand).text == text
    assert W.fahrt_beenden(stand) is None


def test_ganz_kurzer_aussetzer_aendert_den_text_nicht():
    assert W.laufend_text(W.sensorstand_lesen(halt(0.3))) is None
    assert W.sensor_hindernis(W.sensorstand_lesen(halt(0.3))) is not None


def test_langer_aussetzer_nennt_kabel_und_strom():
    text = W.aussetzer_text(W.sensorstand_lesen(halt(34.4)))
    assert text == ('Die Radsensoren antworten seit 34 s nicht richtig. Amadeus wartet. '
                    'Bitte Strom und Kabel der Motoren prüfen.')
    text = W.aussetzer_text(W.sensorstand_lesen(halt(40.0, grund='raw_missing')))
    assert text == ('Die Sensoren antworten seit 40 s nicht richtig. Amadeus wartet. '
                    'Bitte Strom und Kabel prüfen.')


def test_bleibende_sperre_beendet_und_verhindert_die_fahrt():
    stand = W.sensorstand_lesen(sensoren(
        zustand='TERMINAL_FAULT', bereit=False, quellen=False, bleibend='raw_wrong_port'))
    assert W.fahrt_beenden(stand) == (
        'Raumfahrt beendet: Sensoren bleibend gesperrt (raw_wrong_port). Start beenden '
        'und neu starten.')
    assert W.auftrag_ablehnen(stand) == (
        'Sensoren bleibend gesperrt (raw_wrong_port). Start beenden und neu starten.')
    assert W.laufend_text(stand) is None


def test_vor_der_ersten_gesunden_messung_kein_auftrag():
    """Start mit gedruecktem Not-Halt: Sonst wartete die Fahrt, bis ihn jemand loest,
    und Amadeus fuehre los (Gegenpruefung 22.12.2026)."""
    def ablehnung(grund):
        stand = W.sensorstand_lesen(sensoren(
            zustand='STARTUP', bereit=False, quellen=False, grund=grund))
        assert stand.nie_bereit and not stand.gesund
        return W.auftrag_ablehnen(stand)
    assert ablehnung('wheel_missing_stale_or_invalid') == W.SPERRE_RADSENSOREN_START
    assert 'Not-Halt am Gerät' in W.SPERRE_RADSENSOREN_START
    # Der Kreisel rechnet sich nur ein: nicht nach dem Not-Halt fragen
    assert ablehnung('yaw_uncalibrated_or_faulted') == W.SPERRE_SENSOREN_START
    assert 'Not-Halt' not in W.SPERRE_SENSOREN_START
    # ein kurzer Aussetzer danach verhindert keinen Auftrag
    assert W.auftrag_ablehnen(W.sensorstand_lesen(halt(1.0))) is None


@pytest.mark.parametrize('wert', [True, None, 'nein'])
def test_motoren_zu_lange_stumm(wert):
    stand = W.sensorstand_lesen(halt(4.0, neuer_auftrag=wert))
    assert W.fahrt_beenden(stand) == W.ENDE_MOTOREN_STUMM
    assert W.auftrag_ablehnen(stand) == W.SPERRE_MOTOREN_STUMM


def test_ohne_selbstheilung_hilft_nach_einem_halt_nur_ein_neuer_auftrag():
    gesperrt = W.sensorstand_lesen(sensoren(bereit=False, heilung=False))
    assert W.fahrt_beenden(gesperrt) == W.ENDE_FAHRTOR_WARTET
    # waehrend des Halts noch nicht, und gesund und frei gar nicht
    assert W.fahrt_beenden(W.sensorstand_lesen(
        halt(None, heilung=False))) is None
    assert W.fahrt_beenden(W.sensorstand_lesen(sensoren(heilung=False))) is None


# --- Fortschritt und Raeder --------------------------------------------------
def fahren(fahrt, von, bis, tempo, wirklich, drehrate=0.0, gedreht=0.0, takt=0.05):
    """Befehle und Lage im Takt; wirklich/gedreht: tatsaechliches Tempo."""
    n = int(round((bis - von) / takt))
    x = gier = 0.0
    for i in range(n + 1):
        t = von + i * takt
        fahrt.befehl(t, tempo, drehrate)
        fahrt.lage(t, x, 0.0, gier)
        x += wirklich * takt
        gier += gedreht * takt
    return x


def test_fortschritt_ab_30_cm():
    fahrt = W.Weiterfahrt(100.0)
    fahrt.lage(101.0, 0.0, 0.0, 0.0)
    fahrt.lage(102.0, 0.29, 0.0, 0.0)
    assert fahrt.fortschritt_seit == 100.0
    fahrt.lage(103.0, 0.0, 0.31, 0.0)
    assert fahrt.fortschritt_seit == 103.0
    # jetzt zaehlt der neue Ort: Zurueck am alten ist wieder ein Schritt
    fahrt.lage(104.0, 0.0, 0.31, 1.0)
    assert fahrt.fortschritt_seit == 103.0
    fahrt.lage(105.0, float('nan'), 5.0, 0.0)
    assert fahrt.fortschritt_seit == 103.0


def test_raeder_stehen_trotz_fahrbefehl():
    fahrt = W.Weiterfahrt(0.0)
    fahren(fahrt, 0.0, 10.0, tempo=0.10, wirklich=0.0)
    assert fahrt.steht_trotz_befehl(10.2)


def test_raeder_stehen_trotz_drehbefehl():
    fahrt = W.Weiterfahrt(0.0)
    fahren(fahrt, 0.0, 10.0, tempo=0.0, wirklich=0.0, drehrate=0.25)
    assert fahrt.steht_trotz_befehl(10.0)


@pytest.mark.parametrize('art', ['faehrt', 'dreht', 'tor_zu', 'ohne_befehl', 'zu_kurz'])
def test_kein_fehlalarm(art):
    fahrt = W.Weiterfahrt(0.0)
    if art == 'faehrt':
        fahren(fahrt, 0.0, 10.0, tempo=0.10, wirklich=0.09)
    elif art == 'dreht':
        # ueber den Sprung bei 180 Grad hinweg
        fahren(fahrt, 0.0, 20.0, tempo=0.0, wirklich=0.0, drehrate=0.25, gedreht=0.24)
    elif art == 'tor_zu':
        fahren(fahrt, 0.0, 10.0, tempo=0.0, wirklich=0.0)
    elif art == 'ohne_befehl':
        for i in range(100):
            fahrt.lage(i * 0.1, 0.0, 0.0, 0.0)
    else:
        fahren(fahrt, 0.0, 0.8, tempo=0.10, wirklich=0.0)
    assert not fahrt.steht_trotz_befehl(20.0 if art == 'dreht' else 10.0)


def test_alte_befehle_zaehlen_nicht():
    fahrt = W.Weiterfahrt(0.0)
    fahren(fahrt, 0.0, 10.0, tempo=0.10, wirklich=0.0)
    assert not fahrt.steht_trotz_befehl(10.0 + W.BEFEHL_FENSTER_S + 0.1)


# --- Warten und naechster Versuch --------------------------------------------
def ablauf(fahrt, von, bis, hindernis=None, takt=0.2, raeumen_nach=0.05):
    """Takte von ``von`` bis ``bis``: Liste (t, Schritt) ohne ``warten``."""
    folge, t, fertig = [], von, None
    while t <= bis + 1e-9:
        if fertig is not None and t >= fertig:
            fahrt.geraeumt(fertig)
            fertig = None
        jetzt = hindernis(t) if callable(hindernis) else hindernis
        schritt, text = fahrt.entscheiden(t, jetzt)
        assert isinstance(text, str) and text
        if schritt != 'warten':
            folge.append((round(t - von, 1), schritt))
        if schritt == 'raeumen' and raeumen_nach is not None:
            fertig = t + raeumen_nach
        if schritt in ('senden', 'beenden'):
            if schritt == 'senden':
                fahrt.gesendet(t)
            return folge
        t += takt
    return folge


def test_weg_versperrt_erst_raeumen_dann_senden():
    fahrt = W.Weiterfahrt(0.0)
    fahrt.warten(10.0, W.GRUND_WEG, versperrt=True)
    assert fahrt.wartet
    assert fahrt.entscheiden(10.0) == ('warten', W.TEXT_WEG)
    folge = ablauf(fahrt, 10.0, 60.0)
    assert [schritt for _t, schritt in folge] == ['raeumen', 'senden']
    assert folge[0][0] == pytest.approx(W.PAUSEN_S[0], abs=0.21)
    assert folge[1][0] - folge[0][0] >= W.RAEUMEN_RUHE_S
    assert not fahrt.wartet and fahrt.versuche == 2


def test_ohne_antwort_des_dienstes_geht_es_trotzdem_weiter():
    fahrt = W.Weiterfahrt(0.0)
    fahrt.warten(10.0, W.GRUND_WEG)
    folge = ablauf(fahrt, 10.0, 60.0, raeumen_nach=None)
    assert [schritt for _t, schritt in folge] == ['raeumen', 'senden']
    assert folge[1][0] - folge[0][0] == pytest.approx(W.RAEUMEN_ANTWORT_S, abs=0.21)


def test_pausen_werden_laenger_und_beginnen_nach_fortschritt_neu():
    fahrt = W.Weiterfahrt(0.0)
    fahrt.lage(0.0, 0.0, 0.0, 0.0)
    t, pausen = 10.0, []
    for _ in range(7):
        fahrt.warten(t, W.GRUND_WEG)
        folge = ablauf(fahrt, t, t + 60.0)
        pausen.append(folge[0][0])
        t += folge[-1][0] + 2.0
    assert pausen == pytest.approx([2, 4, 6, 8, 10, 10, 10], abs=0.21)
    fahrt.lage(t, 1.0, 0.0, 0.0)
    fahrt.warten(t + 1.0, W.GRUND_WEG)
    assert ablauf(fahrt, t + 1.0, t + 60.0)[0][0] == pytest.approx(2, abs=0.21)


def test_sensoraussetzer_wartet_bis_gesund_dann_sofort():
    fahrt = W.Weiterfahrt(0.0)
    fahrt.warten(10.0, W.GRUND_SENSOR)
    krank = W.sensor_hindernis(W.sensorstand_lesen(halt(12.0)))
    folge = ablauf(fahrt, 10.0, 60.0,
                   hindernis=lambda t: krank if t < 25.0 else None)
    assert [schritt for _t, schritt in folge] == ['raeumen', 'senden']
    assert folge[0][0] == pytest.approx(15.0, abs=0.21)


def test_hindernis_nach_dem_raeumen_beginnt_den_versuch_neu():
    fahrt = W.Weiterfahrt(0.0)
    fahrt.warten(10.0, W.GRUND_WEG)
    krank = W.sensor_hindernis(W.sensorstand_lesen(halt()))
    folge = ablauf(fahrt, 10.0, 60.0,
                   hindernis=lambda t: krank if 12.3 < t < 20.0 else None)
    assert [schritt for _t, schritt in folge] == ['raeumen', 'raeumen', 'senden']


def test_nach_drei_minuten_ohne_fortschritt_ist_schluss():
    fahrt = W.Weiterfahrt(0.0)
    fahrt.lage(1.0, 0.0, 0.0, 0.0)
    fahrt.lage(5.0, 0.5, 0.0, 0.0)          # letzter Fortschritt bei 5 s
    t, letzter = 15.0, None
    while letzter != 'beenden':
        fahrt.warten(t, W.GRUND_WEG, versperrt=True)
        folge = ablauf(fahrt, t, t + 300.0)
        letzter = folge[-1][1]
        t += folge[-1][0] + 2.0
        assert t < 400.0
    assert t - 2.0 == pytest.approx(5.0 + W.OHNE_FORTSCHRITT_HOECHSTENS_S, abs=0.5)


@pytest.mark.parametrize('art, anfang', [
    (W.GRUND_SENSOR, 'Raumfahrt beendet: Die Sensoren haben 3 Minuten'),
    (W.GRUND_STANDORT, 'Raumfahrt beendet: Amadeus hat seinen Standort 3 Minuten'),
    (W.GRUND_NAVIGATION, 'Raumfahrt beendet: Die Navigation war 3 Minuten')])
def test_endtext_nennt_den_letzten_grund(art, anfang):
    fahrt = W.Weiterfahrt(0.0)
    fahrt.warten(10.0, W.GRUND_WEG)
    schritt, text = fahrt.entscheiden(181.0, W.Hindernis(art, 'x'))
    assert schritt == 'beenden' and text.startswith(anfang)


def test_waehrend_der_suche_steht_die_uhr():
    fahrt = W.Weiterfahrt(0.0)
    fahrt.warten(10.0, W.GRUND_STANDORT)
    sucht = W.standort_hindernis('Amadeus sucht sich neu.', sucht=True)
    assert sucht.text == 'Amadeus sucht sich neu. Danach fährt er von selbst weiter.'
    folge = ablauf(fahrt, 10.0, 400.0,
                   hindernis=lambda t: sucht if t < 300.0 else None)
    assert [schritt for _t, schritt in folge] == ['raeumen', 'senden']
    assert fahrt.fortschritt_seit <= 302.0


def test_auch_die_suche_endet_nach_der_gesamtdauer():
    fahrt = W.Weiterfahrt(0.0)
    fahrt.warten(10.0, W.GRUND_STANDORT)
    sucht = W.standort_hindernis('Amadeus sucht sich neu.', sucht=True)
    folge = ablauf(fahrt, 10.0, 2000.0, hindernis=sucht, takt=1.0)
    assert folge == [(pytest.approx(W.FAHRT_HOECHSTENS_S - 10.0, abs=1.1), 'beenden')]


def test_vierter_standortverlust_beendet():
    fahrt = W.Weiterfahrt(0.0)
    for nummer in range(1, 5):
        t = 20.0 * nummer
        fahrt.lage(t, float(nummer), 0.0, 0.0)
        fahrt.warten(t, W.GRUND_STANDORT)
        folge = ablauf(fahrt, t, t + 15.0)
        assert folge[-1][1] == ('senden' if nummer <= 3 else 'beenden')
    assert fahrt.standort_verluste == 4


def test_hoechstens_vierzig_versuche():
    fahrt = W.Weiterfahrt(0.0)
    t = 1.0
    for nummer in range(1, 60):
        fahrt.lage(t, float(nummer), 0.0, 0.0)      # immer Fortschritt
        fahrt.warten(t, W.GRUND_WEG)
        folge = ablauf(fahrt, t, t + 20.0)
        t += folge[-1][0] + 1.0
        if folge[-1][1] == 'beenden':
            break
    assert fahrt.versuche == W.VERSUCHE_HOECHSTENS
    assert W.ende_zu_lange(t, 40).endswith('40 Anläufen nicht angekommen.')


def test_stand_fuer_den_status():
    fahrt = W.Weiterfahrt(100.0)
    assert fahrt.stand(103.04) == {
        'wartet': False, 'grund': None, 'wartet_seit_s': None, 'versuche': 1,
        'ohne_fortschritt_s': 3.0, 'hoechstens_s': 180.0, 'standort_verluste': 0}
    fahrt.warten(110.0, W.GRUND_WEG)
    stand = fahrt.stand(112.0)
    assert stand['wartet'] and stand['grund'] == 'weg' and stand['wartet_seit_s'] == 2.0
    json.dumps(stand)


def test_phase_steht_nicht_in_den_fahrphasen_des_fahrtors():
    """In dieser Phase laesst das Fahrtor nichts durch."""
    from pathlib import Path
    import ast
    tor = (Path(__file__).resolve().parents[2] / 'robot_navigation'
           / 'robot_navigation' / 'cmd_vel_mission_gate.py')
    if not tor.exists():
        pytest.skip('Fahrtor nicht im Quellbaum')
    for knoten in ast.parse(tor.read_text(encoding='utf-8')).body:
        if isinstance(knoten, ast.Assign) and any(
                getattr(ziel, 'id', None) == 'AUTHORIZED_PHASES' for ziel in knoten.targets):
            phasen = ast.literal_eval(knoten.value)
            break
    else:
        pytest.fail('AUTHORIZED_PHASES nicht gefunden')
    assert W.PHASE_WARTET not in phasen


# --- Nav2 faehrt, Amadeus bleibt auf der Stelle ------------------------------
def test_pendeln_auf_der_stelle_endet_nach_drei_minuten():
    """Simulation 22.12.2026: 16 cm vor dem Ziel pendelte er 5 min um die Zielrichtung.
    Nav2 zaehlt jede Drehung um 0,05 rad als Fortschritt und gibt nicht auf."""
    f = W.Weiterfahrt(100.0)
    t = 100.0
    while t < 100.0 + W.OHNE_FORTSCHRITT_HOECHSTENS_S:
        f.lage(t, 1.0, 2.0, 0.1 * math.sin(t))
        assert f.kommt_nicht_voran(t) is None
        t += 0.2
    assert f.kommt_nicht_voran(t + 0.2) == W.ENDE_AUF_DER_STELLE


def test_wer_vorankommt_faehrt_beliebig_lange():
    f = W.Weiterfahrt(0.0)
    for i in range(6000):                        # 20 min, je 2 min ein Stueck
        t = i * 0.2
        f.lage(t, 0.35 * int(t / 120.0), 0.0, 0.0)
        assert f.kommt_nicht_voran(t) is None


def test_nach_dem_warten_zaehlt_die_zeit_ab_dem_losschicken():
    """Fast 3 min vor einer Tuer gewartet: Beim Anfahren darf die Fahrt nicht enden."""
    f = W.Weiterfahrt(0.0)
    f.lage(1.0, 0.0, 0.0, 0.0)
    f.warten(5.0, W.GRUND_WEG)
    assert f.kommt_nicht_voran(400.0) is None    # wartend entscheidet entscheiden()
    f.gesendet(175.0)
    assert f.kommt_nicht_voran(190.0) is None
    assert f.kommt_nicht_voran(175.0 + W.OHNE_FORTSCHRITT_HOECHSTENS_S + 0.1) == (
        W.ENDE_AUF_DER_STELLE)

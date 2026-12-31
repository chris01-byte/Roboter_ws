"""Selbstheilung der Radsensoren im Antrieb (KONZEPT 10.42, encoder_selbstheilung)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from antrieb_werkzeug import antrieb_bauen, knotenmodul  # noqa: E402, F401

HEILEND = 'encoder_selbstheilung:=true'
STILLSTAND = 'stillstand_topic:=/fusion/hwt601/stillstand'


def fahrend(antrieb_bauen, *parameter):  # noqa: F811
    a = antrieb_bauen(*(parameter or (HEILEND,)))
    a.takt(1.5, v=0.1)
    assert a.bus.dreht() and a.zustand['encoder_feedback_ok'] is True
    return a


def kern(a):
    return a.zustand['encoder_timing_recovery']


def einmal(art, adresse=None):
    """Genau ein Zugriff dieser Art bleibt ohne Antwort."""
    offen = [True]

    def stoerung(_motor, a, adr, _wert):
        if offen[0] and a == art and adresse in (None, adr):
            offen[0] = False
            return 'verloren'
        return None
    return stoerung


def test_ohne_schalter_bleibt_ein_lesefehler_bis_zum_neustart(antrieb_bauen):  # noqa: F811
    a = fahrend(antrieb_bauen, 'encoder_selbstheilung:=false')
    a.bus.stoerung = einmal('r', 0x000A)
    a.takt(20.0, v=0.1)
    assert not a.bus.dreht()
    assert kern(a)['fault_latched'] is True
    assert 'selbstheilung' not in kern(a)
    assert len(a.bus.clients) == 1


@pytest.mark.parametrize('art,adresse', [
    ('r', 0x000A),      # Messung ohne Antwort
    ('w', 0x001D),      # Sollwert ohne Antwort
])
def test_ein_fehlender_zugriff_haelt_kurz_an_und_heilt(antrieb_bauen, art, adresse):  # noqa: F811
    a = fahrend(antrieb_bauen)
    a.bus.stoerung = einmal(art, adresse)
    ab = a.uhr.t
    # v wechselt, damit auch wirklich Sollwerte geschrieben werden
    assert a.takt(0.5, v=0.12, bis=lambda: a.zustand['encoder_feedback_ok'] is False)
    assert not a.bus.dreht()                          # Halt noch im selben Takt
    a.takt(0.02, v=0.12)
    assert kern(a)['heilung']['laeuft'] is True and kern(a)['selbstheilung'] is True
    assert a.zustand['encoder_feedback_ok'] is False
    assert a.takt(3.0, v=0.12, bis=a.bus.dreht)
    assert a.uhr.t - ab < 1.2
    heilung = kern(a)['heilung']
    assert heilung['heilungen'] == 1 and heilung['laeuft'] is False
    assert heilung['letzter_grund'].startswith('basisport_nicht_sicher:')
    assert a.zustand['encoder_feedback_ok'] is True
    # Rampen stehen nach dem neuen Port wieder in beiden Motoren.
    assert a.bus.motoren[1].rampen == a.bus.motoren[2].rampen == {
        0x001E: 100, 0x001F: 100, 0x0020: 5}


def test_startbefehl_ohne_antwort_wie_in_k6v(antrieb_bauen):  # noqa: F811
    """K-6v Lauf 2: Motor 1, Register 0x0027, No response."""
    a = antrieb_bauen(HEILEND)
    a.takt(0.5)
    a.bus.stoerung = einmal('w', 0x0027)
    a.takt(0.3, v=0.1)
    assert a.takt(3.0, v=0.1, bis=lambda: a.bus.motoren[1].laeuft and a.bus.motoren[2].laeuft)
    assert kern(a)['heilung']['heilungen'] == 1


def test_verspaetete_messungen_heilen_am_offenen_port(antrieb_bauen):  # noqa: F811
    """Der Rechner stockt: Luecke in den Messungen, der Bus ist gesund."""
    a = fahrend(antrieb_bauen)
    for nummer in range(1, 9):                        # frueher hoechstens zwei
        a.uhr.vor(0.4)
        assert a.takt(4.0, v=0.1, bis=lambda n=nummer: (
            kern(a)['heilung']['heilungen'] == n and a.bus.dreht())), nummer
        a.takt(1.5, v=0.1)
    assert len(a.bus.clients) == 1                    # Port blieb offen
    assert kern(a)['fault_latched'] is False


def test_waehrend_der_heilung_dreht_kein_motor(antrieb_bauen):  # noqa: F811
    a = fahrend(antrieb_bauen)
    a.bus.stoerung = einmal('r', 0x000A)
    assert a.takt(0.5, v=0.12, bis=lambda: kern(a)['heilung']['laeuft'])
    while kern(a)['heilung']['laeuft']:
        assert not a.bus.dreht()
        a.takt(0.02, v=0.12)
    a.takt(0.1, v=0.12)
    assert a.bus.dreht()


def test_ohne_frischen_befehl_faehrt_er_danach_nicht(antrieb_bauen):  # noqa: F811
    a = fahrend(antrieb_bauen)
    a.bus.stoerung = einmal('r', 0x000A)
    a.takt(3.0, befehl=False)
    assert kern(a)['heilung']['heilungen'] == 1
    assert not a.bus.dreht()


def test_motoren_lange_ohne_strom_dann_wieder_da(antrieb_bauen):  # noqa: F811
    a = fahrend(antrieb_bauen)
    a.bus.stoerung = lambda *_: 'verloren'
    a.takt(12.0, v=0.1)
    assert a.zustand['rs485_ready'] is False
    assert kern(a)['heilung']['versuche'] >= 5
    # Stromlos: beide Motoren stehen, Zaehler beginnen neu.
    for motor in a.bus.motoren.values():
        motor.laeuft, motor.position, motor.rampen = False, 0.0, {}
    odometrie = a.knoten.x
    a.bus.stoerung = None
    assert a.takt(5.0, bis=lambda: a.zustand['encoder_feedback_ok'] is True)
    assert a.knoten.x == odometrie                    # kein Sprung in /odom
    assert a.bus.motoren[1].rampen[0x001F] == 100
    assert not a.bus.dreht()


def test_offener_stopp_hat_vorrang_und_heilt_dann(antrieb_bauen):  # noqa: F811
    a = fahrend(antrieb_bauen)
    a.bus.stoerung = lambda *_: 'verloren'
    a.takt(1.0, v=0.1)
    assert a.bus.dreht()                              # hoert nichts, dreht weiter
    assert kern(a)['heilung']['stopp_offen'] is True
    a.bus.stoerung = None
    ab = a.uhr.t
    assert a.takt(1.0, bis=lambda: not a.bus.dreht())
    assert a.uhr.t - ab < 0.6


def test_falscher_adapter_bekommt_nichts_geschrieben(antrieb_bauen):  # noqa: F811
    a = fahrend(antrieb_bauen)
    a.bus.stoerung = einmal('r', 0x000A)
    a.adapter_ok = False
    a.takt(0.5, v=0.1)
    anzahl = len(a.bus.schreiben)
    a.takt(6.0, v=0.1)
    assert len(a.bus.schreiben) == anzahl
    a.adapter_ok = True                               # derselbe Adapter wieder da
    assert a.takt(5.0, v=0.1, bis=a.bus.dreht)


def test_falsche_einstellung_bleibt_gesperrt(antrieb_bauen):  # noqa: F811
    a = fahrend(antrieb_bauen)
    a.bus.register[0x0011] = 800                      # anderer Antrieb getauscht
    a.bus.stoerung = einmal('r', 0x000A)
    a.takt(10.0, v=0.1)
    assert not a.bus.dreht()
    assert a.zustand['encoder_config_fault_latched'] is True


def test_verlorener_ausgabeprozess_bleibt_gesperrt(antrieb_bauen):  # noqa: F811
    from types import SimpleNamespace
    a = fahrend(antrieb_bauen)
    a.knoten.feedback_output = SimpleNamespace(alive=False, pid=1, close=lambda: None)
    a.takt(5.0, v=0.1)
    assert not a.bus.dreht()
    assert a.zustand['feedback_output_fault_latched'] is True


def test_zaehler_laufen_ueber_die_heilung_weiter(antrieb_bauen):  # noqa: F811
    a = fahrend(antrieb_bauen)
    vorher = kern(a)['published_count']
    a.bus.stoerung = einmal('r', 0x000A)
    a.takt(3.0, v=0.1)
    assert kern(a)['published_count'] > vorher


def mit_stillstand(antrieb_bauen, *mehr):  # noqa: F811
    """Antrieb in Fahrt; die Stillstand-Meldungen landen mit ihrer Zeit in einer Liste."""
    a = fahrend(antrieb_bauen, HEILEND, STILLSTAND, *mehr)
    meldungen = []
    a.knoten.stillstand_pub.publish = lambda m: meldungen.append((a.uhr.t, m))
    return a, meldungen


def test_stillstand_nur_solange_die_messung_fehlt(antrieb_bauen):  # noqa: F811
    """Der EKF rechnet sonst mit dem letzten Tempo weiter (gemessen: 60 cm in 6 s)."""
    a, meldungen = mit_stillstand(antrieb_bauen)
    a.takt(2.0, v=0.1)
    assert meldungen == []                            # gesund: nichts
    a.bus.stoerung = lambda *_: 'verloren'            # Not-Halt am Geraet
    ab = a.uhr.t
    a.takt(4.0, v=0.1)
    zeiten = [t for t, _ in meldungen]
    assert zeiten[0] - ab < 0.4                       # hoechstens 4 cm bei 0,10 m/s
    # Mit neu geoeffnetem Port alle 2 s; dazwischen dicht genug fuer den Filter
    assert max(b - a_ for a_, b in zip(zeiten, zeiten[1:])) < 0.35
    assert min(b - a_ for a_, b in zip(zeiten, zeiten[1:])) >= knotenmodul.STILLSTAND_PAUSE_S
    for motor in a.bus.motoren.values():
        motor.laeuft, motor.position, motor.rampen = False, 0.0, {}
    a.bus.stoerung = None
    assert a.takt(5.0, bis=lambda: kern(a)['heilung']['laeuft'] is False)
    letzte = a.knoten.encoder_last_success
    assert zeiten[-1] <= letzte
    anzahl = len(meldungen)
    a.takt(3.0, v=0.1)
    assert len(meldungen) == anzahl                   # Messung wieder da: nichts


def test_stillstand_schweigt_sobald_die_messung_wieder_kommt(antrieb_bauen):  # noqa: F811
    """Fuer HEILUNG_GUTE_PAARE Messungen haelt der Antrieb noch; gemessen wird aber schon."""
    a, _ = mit_stillstand(antrieb_bauen)
    alter = []
    a.knoten.stillstand_pub.publish = lambda m: alter.append(a.knoten._encoder_feedback_age())
    a.bus.stoerung = einmal('r', 0x000A)
    assert a.takt(3.0, v=0.1, bis=lambda: kern(a)['heilung']['heilungen'] == 1)
    assert alter and all(x is None or x >= knotenmodul.STILLSTAND_AB_S for x in alter)
    assert len(alter) <= 6                            # nicht bis zum Ende der Heilung


def test_stillstand_auch_zwischen_zwei_seltenen_versuchen(antrieb_bauen):  # noqa: F811
    """Adapter weg, Stopp bestaetigt: Der naechste Versuch kommt erst nach 2 s. Eine
    einzelne Meldung braechte den Filter nicht auf null."""
    a, meldungen = mit_stillstand(antrieb_bauen)
    a.bus.stoerung = einmal('r', 0x000A)
    a.adapter_ok = False
    a.takt(0.6, v=0.1)
    anzahl = len(meldungen)
    a.takt(1.0, v=0.1)
    assert len(meldungen) - anzahl >= 10


def test_langsame_aber_gueltige_messung_ist_kein_stillstand(antrieb_bauen):  # noqa: F811
    """Ohne laufende Heilung faehrt Amadeus: nie Stillstand melden, auch wenn eine Messung
    fast so lange dauert wie erlaubt."""
    a, meldungen = mit_stillstand(antrieb_bauen)

    def langsam(_motor, art, adresse, _wert):
        if art == 'r' and adresse == 0x000A:
            a.uhr.vor(0.05)
        return None
    a.bus.stoerung = langsam
    for _ in range(40):
        a.takt(0.02, v=0.1)
        assert a.zustand['encoder_feedback_ok'] is True and a.bus.dreht()
    assert a.zustand['encoder_timing_recovery']['maximum_pair_duration_s'] > 0.1
    assert meldungen == []


def test_ohne_heilung_kein_stillstand_auch_ohne_jede_messung(antrieb_bauen):  # noqa: F811
    """Trockenlauf: Es gibt nie eine Messung, /odom folgt dem Fahrbefehl."""
    a = antrieb_bauen(HEILEND, STILLSTAND, 'dry_run:=true')
    meldungen = []
    a.knoten.stillstand_pub.publish = meldungen.append
    a.takt(1.0, v=0.1)
    assert a.knoten.encoder_last_success is None and a.knoten.heilung is None
    assert a.knoten.x > 0.0 and meldungen == []       # /odom rechnet in echter Zeit


@pytest.mark.parametrize('stau', [0.2, 0.4, 0.9])
def test_kurzer_stau_im_rechner_haelt_nur_kurz(antrieb_bauen, stau):  # noqa: F811
    """Gegenpruefung 22.12.2026: Der Kern las nach jedem Stau noch 2 s zur Diagnose mit,
    bevor die Heilung begann. 0,2 s Stau hielten Amadeus gut 2,3 s an, /odom lief derweil
    mit dem letzten Tempo weiter."""
    a, meldungen = mit_stillstand(antrieb_bauen)
    messungen = []
    a.knoten.odom_pub.publish = lambda m: messungen.append(a.uhr.t)
    a.takt(0.3, v=0.1)
    letzte = messungen[-1]
    a.uhr.vor(stau)
    assert a.takt(3.0, v=0.1, bis=lambda: messungen[-1] > letzte)
    assert messungen[-1] - letzte < stau + 0.2
    assert meldungen and letzte < meldungen[0][0] < messungen[-1]
    assert a.takt(2.0, v=0.1, bis=a.bus.dreht) and a.uhr.t - letzte < stau + 0.8
    heilung = kern(a)['heilung']
    assert (heilung['heilungen'], heilung['letzter_grund']) == (
        1, 'encoder_timing_continuity_unproven')


def test_eine_langsame_messung_haelt_nur_kurz(antrieb_bauen):  # noqa: F811
    """Dauert das Lesen ueber 0,12 s, kommt auch die naechste Messung zu spaet (0,18 s)."""
    a, meldungen = mit_stillstand(antrieb_bauen)
    a.takt(0.5, v=0.1)

    def einmal_langsam(_motor, art, adresse, _wert):
        if art == 'r' and adresse == 0x000A:
            a.bus.stoerung = None
            a.uhr.vor(0.13)
        return None
    a.bus.stoerung = einmal_langsam
    beginn = a.uhr.t
    assert a.takt(1.0, v=0.1, bis=lambda: not a.bus.dreht())
    assert a.takt(1.0, v=0.1, bis=lambda: kern(a)['heilung']['heilungen'] == 1 and a.bus.dreht())
    assert a.uhr.t - beginn < 0.8
    assert kern(a)['heilung']['letzter_grund'] == 'encoder_timing_continuity_unproven'


def test_stau_ohne_schalter_wie_bisher(antrieb_bauen):  # noqa: F811
    a = fahrend(antrieb_bauen, 'encoder_selbstheilung:=false')
    a.uhr.vor(0.4)
    a.takt(1.8, v=0.1)                                # 2 s Diagnose, dann verriegelt
    assert kern(a)['timing_recovery_pending'] is True and not kern(a)['fault_latched']
    assert not a.bus.dreht()
    a.takt(1.0, v=0.1)
    assert kern(a)['fault_latched'] is True and not a.bus.dreht()


def test_inhalt_der_stillstand_meldung(antrieb_bauen):  # noqa: F811
    a, meldungen = mit_stillstand(antrieb_bauen)
    a.bus.stoerung = lambda *_: 'verloren'
    a.takt(1.0, v=0.1)
    m = meldungen[0][1]
    assert (m.header.frame_id, m.child_frame_id) == ('odom', 'base_link')
    assert m.twist.twist.linear.x == 0.0 and m.twist.twist.angular.z == 0.0
    # Tempo so sicher wie eine gewoehnliche Messung, alles andere unbekannt
    assert m.twist.covariance[0] == a.knoten.odom_twist_linear_variance > 0.0
    for i in range(0, 36, 7):
        assert m.pose.covariance[i] == 1e6
        assert i == 0 or m.twist.covariance[i] == 1e6
    assert m.header.stamp.sec > 0


def test_ohne_thema_keine_meldung(antrieb_bauen):  # noqa: F811
    a = fahrend(antrieb_bauen)
    a.bus.stoerung = lambda *_: 'verloren'
    a.takt(1.0, v=0.1)
    assert a.knoten.stillstand_pub is None
    assert not a.knoten.get_publishers_info_by_topic('/fusion/hwt601/stillstand')


@pytest.mark.parametrize('parameter', [
    (STILLSTAND,), ('encoder_selbstheilung:=false', STILLSTAND),
    (HEILEND, 'stillstand_topic:=/fusion/hwt601/wheel_odom_raw'),
])
def test_stillstand_ist_keine_messung(antrieb_bauen, parameter):  # noqa: F811
    """Nur mit der Selbstheilung und nie auf dem Thema der Radmessung."""
    with pytest.raises(ValueError, match='stillstand_topic verlangt'):
        antrieb_bauen('odom_topic:=/fusion/hwt601/wheel_odom_raw', *parameter)


@pytest.mark.parametrize('parameter', [
    (HEILEND, 'encoder_timing_recovery_enabled:=false'),
    (HEILEND, 'odometry_source:=speed'),
])
def test_schalter_verlangt_die_erholung(antrieb_bauen, parameter):  # noqa: F811
    with pytest.raises(ValueError, match='encoder_selbstheilung'):
        antrieb_bauen(*parameter)


def test_schalter_ist_waehrend_des_laufs_fest(antrieb_bauen):  # noqa: F811
    a = antrieb_bauen(HEILEND)
    assert a.knoten.describe_parameter('encoder_selbstheilung').read_only is True
    assert knotenmodul.HEILUNG_GUTE_PAARE == 5

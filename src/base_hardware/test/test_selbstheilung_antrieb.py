"""Selbstheilung der Radsensoren im Antrieb (KONZEPT 10.42, encoder_selbstheilung)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from antrieb_werkzeug import antrieb_bauen, knotenmodul  # noqa: E402, F401

HEILEND = 'encoder_selbstheilung:=true'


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

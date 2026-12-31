"""Ein nicht bestaetigter Stopp wird wiederholt, bis beide Motoren antworten.

Befund bei der Auswertung von K-6v (21.12.2026): Mit encoder_timing_recovery
blieb es nach EINEM unbeantworteten Stopp bis zum Neustart dabei.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from antrieb_werkzeug import STOPP, antrieb_bauen  # noqa: E402, F401


def nur_stopps(_motor, art, adresse, wert):
    return 'verloren' if art == 'w' and adresse == 0x0027 and wert == STOPP else None


def test_normalbetrieb_schreibt_nach_dem_stopp_nichts_mehr(antrieb_bauen):  # noqa: F811
    a = antrieb_bauen()
    a.takt(1.0, v=0.1)
    assert a.bus.dreht()
    a.takt(0.1)
    assert not a.bus.dreht()
    anzahl = len(a.bus.schreiben)
    a.takt(2.0)
    assert len(a.bus.schreiben) == anzahl
    a.takt(1.0, v=0.1)
    assert a.bus.dreht()


def test_verlorener_stopp_wird_nachgeholt(antrieb_bauen):  # noqa: F811
    a = antrieb_bauen()
    a.takt(1.0, v=0.1)
    a.bus.stoerung = nur_stopps
    a.takt(1.0)
    assert a.bus.dreht()                              # der Motor hoert nichts
    a.bus.stoerung = None
    ab = a.uhr.t
    assert a.takt(1.0, bis=lambda: not a.bus.dreht())
    assert a.uhr.t - ab < 0.45                        # Pause 0,3 s
    # Fahren bleibt gesperrt (ohne Selbstheilung wie vorher).
    a.takt(2.0, v=0.1)
    assert not a.bus.dreht()
    assert a.zustand['encoder_timing_recovery']['fault_latched'] is True
    anzahl = len(a.bus.schreiben)
    a.takt(2.0, v=0.1)
    assert len(a.bus.schreiben) == anzahl


def test_verlorener_stopp_wird_auch_ohne_neuen_befehl_nachgeholt(antrieb_bauen):  # noqa: F811
    a = antrieb_bauen()
    a.takt(1.0, v=0.1)
    a.bus.stoerung = nur_stopps
    a.takt(1.0, befehl=False)                         # Befehle bleiben aus
    assert a.bus.dreht()
    a.bus.stoerung = None
    assert a.takt(0.5, befehl=False, bis=lambda: not a.bus.dreht())


def test_ein_einzelner_motor_laeuft_nicht_weiter(antrieb_bauen):  # noqa: F811
    """Startbefehl rechts und danach alle Stopps verloren: last_sent war 0."""
    a = antrieb_bauen()
    a.takt(0.5)
    a.bus.stoerung = lambda motor, art, adresse, wert: (
        'verloren' if art == 'w' and adresse == 0x0027 and (motor == 2 or wert == STOPP)
        else None)
    a.takt(0.5, v=0.1)
    assert a.bus.motoren[1].laeuft and not a.bus.motoren[2].laeuft
    a.bus.stoerung = None
    assert a.takt(0.5, v=0.1, bis=lambda: not a.bus.dreht())


def test_neuer_port_nach_drei_fehlschlaegen_nur_am_richtigen_adapter(antrieb_bauen):  # noqa: F811
    a = antrieb_bauen()
    a.takt(1.0, v=0.1)
    a.bus.stoerung = nur_stopps
    a.takt(3.0)
    assert len(a.bus.clients) >= 3                    # erster plus neu geoeffnete
    a.bus.stoerung = None
    a.adapter_ok = False
    a.bus.clients[-1].close()
    a.knoten.modbus_client = None
    anzahl = len(a.bus.schreiben)
    a.takt(2.0)
    assert len(a.bus.schreiben) == anzahl and a.bus.dreht()
    a.adapter_ok = True
    assert a.takt(0.5, bis=lambda: not a.bus.dreht())


def test_beenden_schickt_den_offenen_stopp(antrieb_bauen):  # noqa: F811
    a = antrieb_bauen()
    a.takt(1.0, v=0.1)
    a.bus.stoerung = nur_stopps
    a.takt(0.2)
    a.bus.stoerung = None
    assert a.bus.dreht() and a.knoten.rs485_ready is False
    a.knoten.destroy_node()
    assert not a.bus.dreht()

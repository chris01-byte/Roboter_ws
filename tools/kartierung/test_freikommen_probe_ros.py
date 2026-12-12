"""Antriebsprobe rückwärts: ``ros_lauf`` gegen ein nachgebildetes rclpy.

Ohne ROS und ohne Antrieb. Seit der Gegenprüfung des Pakets Freikommen
(Befund: FK-L prüfte die Odometrie nicht; ohne /odom befahl es 0,59 m
rückwärts statt 0,40 m, und ``ros_lauf`` war von keinem Test erfasst).

Die nachgebildete Welt: base_hardware meldet einen gesunden Zustand mit
Antrieb (stehende Encoder), der Kreisel ruht, der Glätter hat min_velocity
-0,05, außer dem Werkzeug sendet niemand. Amadeus folgt dem letzten Befehl
ideal. /odom kommt je nach Fall immer, nie, bricht ab, friert bei frischen
Zeitstempeln ein, springt oder läuft seitlich weg. Gezählt wird, was das
Werkzeug auf /cmd_vel_nav sendet.
"""
import json
import sys
import types
from types import SimpleNamespace as N

import pytest

import freikommen_probe as fp

TAKT = 0.05             # Zustand, Kreisel, NOT-AUS, /odom: je 20 Hz


class Uhr:
    def __init__(self):
        self.t = 1000.0

    def monotonic(self):
        return self.t

    def strftime(self, _fmt):
        return '2026-12-12T00:00:00'

    def sleep(self, sekunden):
        self.t += sekunden


class Welt:
    """Amadeus, base_hardware, Kreisel und /odom; alles über rclpy-Attrappen."""

    def __init__(self, uhr, odom='immer', odom_aus_nach_rueck_s=None,
                 sprung_nach_rueck_s=None, sprung_m=0.0, quer=0.0):
        self.uhr = uhr
        self.odom = odom                  # 'immer', 'nie', 'einfrieren'
        self.odom_aus_nach_rueck_s = odom_aus_nach_rueck_s
        self.sprung_nach_rueck_s = sprung_nach_rueck_s
        self.sprung_m = sprung_m
        self.quer = quer                  # /odom: seitlich je m längs
        self.x = 0.0                      # wahre Lage längs (rückwärts negativ)
        self.v = 0.0
        self.gesendet = []                # (t, v, w, Rest gleich null)
        self.subs = {}
        self.erster_rueck = None
        self.naechste = uhr.t
        self.eingefroren = None

    # -- Befehle des Werkzeugs -------------------------------------------
    def senden(self, msg):
        rest = (msg.linear.y, msg.linear.z, msg.angular.x, msg.angular.y)
        self.gesendet.append((self.uhr.t, msg.linear.x, msg.angular.z,
                              all(w == 0.0 for w in rest)))
        self.v = msg.linear.x
        if msg.linear.x < 0.0 and self.erster_rueck is None:
            self.erster_rueck = self.uhr.t
        eigen = self.subs.get(fp.BEFEHL_TOPIC)
        if eigen is not None:             # eigene Nachricht kommt zurück (wie DDS)
            eigen(msg)

    # -- Zeit und Eingänge ------------------------------------------------
    def schritt(self, timeout_sec):
        dt = max(float(timeout_sec or 0.0), 0.001)
        self.uhr.t += dt
        self.x += self.v * dt
        while self.uhr.t >= self.naechste:
            self.naechste += TAKT
            self._eingaenge()

    def _zustand(self):
        return {'dry_run': False, 'allow_rs485': True, 'rs485_ready': True,
                'encoder_feedback_ok': True, 'encoder_position_left_u32': 1000,
                'encoder_position_right_u32': 5000,
                'encoder_counts_per_motor_revolution': 4096,
                'motor_rpm_left': 0.0, 'motor_rpm_right': 0.0,
                'meas_motor_rpm_left': 0.0, 'meas_motor_rpm_right': 0.0,
                'cmd_v_mps': self.v, 'cmd_w_radps': 0.0, 'timed_out': False}

    def _odom_lage(self):
        if self.odom == 'nie':
            return None
        seit = None if self.erster_rueck is None else self.uhr.t - self.erster_rueck
        if (self.odom_aus_nach_rueck_s is not None and seit is not None
                and seit > self.odom_aus_nach_rueck_s):
            return None
        x = self.x
        if self.odom == 'einfrieren':
            if self.eingefroren is None and self.erster_rueck is not None:
                self.eingefroren = x
            x = x if self.eingefroren is None else self.eingefroren
        if (self.sprung_nach_rueck_s is not None and seit is not None
                and seit > self.sprung_nach_rueck_s):
            x += self.sprung_m
        return x, self.quer * abs(x)

    def _eingaenge(self):
        basis = fp.basis
        self.subs[basis.ZUSTAND_TOPIC](N(data=json.dumps(self._zustand())))
        self.subs[basis.KREISEL_TOPIC](N(angular_velocity=N(x=0.0, y=0.0, z=0.0)))
        self.subs[basis.NOTAUS_TOPIC](N(data=False))
        lage = self._odom_lage()
        if lage is not None:
            pose = N(position=N(x=lage[0], y=lage[1], z=0.0),
                     orientation=N(x=0.0, y=0.0, z=0.0, w=1.0))
            self.subs[fp.ODOM_TOPIC](N(pose=N(pose=pose)))

    # -- Auswertung -------------------------------------------------------
    @property
    def rueckwaerts(self):
        return [g for g in self.gesendet if g[1] < 0.0]

    @property
    def befohlen_m(self):
        return sum(-g[1] for g in self.rueckwaerts) / fp.RATE_HZ


class _Vec:
    def __init__(self):
        self.x = self.y = self.z = 0.0


class _Twist:
    def __init__(self):
        self.linear = _Vec()
        self.angular = _Vec()


PARAMETER = {'accel_ms': N(type=2, integer_value=100),
             'decel_ms': N(type=2, integer_value=100),
             'gear_ratio': N(type=3, double_value=10.0),
             'wheel_radius_m': N(type=3, double_value=0.08),
             'min_velocity': N(type=8, double_array_value=[-0.05, 0.0, -0.25])}


def _rclpy_attrappe(welt):
    """Module rclpy, Nachrichten und Dienste, wie ros_lauf sie importiert."""
    class Knoten:
        def create_subscription(self, _typ, thema, rueckruf, _qos):
            welt.subs[thema] = rueckruf

        def create_publisher(self, _typ, thema, _qos):
            assert thema == fp.BEFEHL_TOPIC
            return N(publish=welt.senden)

        def create_client(self, _typ, _name):
            return N(wait_for_service=lambda timeout_sec=None: True,
                     call_async=lambda anfrage: N(
                         done=lambda: True,
                         result=lambda: N(values=[PARAMETER[anfrage.names[0]]])))

        def get_subscriptions_info_by_topic(self, _thema):
            return [N(node_name=fp.GLAETTER), N(node_name=fp.KNOTEN)]

        def get_publishers_info_by_topic(self, _thema):
            return [N(node_name=fp.KNOTEN)]

        def destroy_node(self):
            return None

    rclpy = types.ModuleType('rclpy')
    rclpy.init = lambda **_kw: None
    rclpy.create_node = lambda _name, **_kw: Knoten()
    rclpy.spin_once = lambda _node, timeout_sec=None: welt.schritt(timeout_sec)
    rclpy.spin_until_future_complete = lambda *_a, **_kw: None
    rclpy.try_shutdown = lambda: None
    signale = types.ModuleType('rclpy.signals')
    signale.SignalHandlerOptions = N(NO=0)
    qos = types.ModuleType('rclpy.qos')
    qos.DurabilityPolicy = N(TRANSIENT_LOCAL=1)
    qos.ReliabilityPolicy = N(RELIABLE=1)
    qos.QoSProfile = lambda **_kw: None
    qos.qos_profile_sensor_data = None

    class Anfrage:
        def __init__(self):
            self.names = []

    module = {'rclpy': rclpy, 'rclpy.signals': signale, 'rclpy.qos': qos}
    for paket, inhalt in (('geometry_msgs', {'Twist': _Twist}),
                          ('nav_msgs', {'Odometry': object}),
                          ('sensor_msgs', {'Imu': object, 'LaserScan': object}),
                          ('std_msgs', {'Bool': object, 'String': object})):
        modul = types.ModuleType(f'{paket}.msg')
        for name, wert in inhalt.items():
            setattr(modul, name, wert)
        module[paket] = types.ModuleType(paket)
        module[f'{paket}.msg'] = modul
    dienste = types.ModuleType('rcl_interfaces.srv')
    dienste.GetParameters = N(Request=Anfrage)
    module['rcl_interfaces'] = types.ModuleType('rcl_interfaces')
    module['rcl_interfaces.srv'] = dienste
    return module


@pytest.fixture
def lauf(monkeypatch):
    """lauf(stufe, **welt) -> (Ergebnis von ros_lauf, Welt)."""
    def starten(stufe='FK-L', nur_vorpruefung=False, **kwargs):
        uhr = Uhr()
        welt = Welt(uhr, **kwargs)
        for name, modul in _rclpy_attrappe(welt).items():
            monkeypatch.setitem(sys.modules, name, modul)
        monkeypatch.setattr(fp, 'time', uhr)
        monkeypatch.setattr(fp, 'signal', N(signal=lambda *_a: None, SIGINT=2, SIGTERM=15))
        args = N(stufe=stufe, freigabe=stufe, aufgebockt=stufe == 'FK-P',
                 freies_labor=stufe == 'FK-L',
                 wiederholungen=1, json='nie_geschrieben.json')
        assert fp.freigabe_gruende(args) == []
        ergebnis = fp.ros_lauf(args, fp.PROGRAMME[stufe], nur_vorpruefung=nur_vorpruefung)
        return ergebnis, welt
    return starten


def _nur_gerade(welt):
    assert all(w == 0.0 and rest for _t, _v, w, rest in welt.gesendet)
    assert all(v >= fp.V_RUECK - 1e-12 for _t, v, _w, _r in welt.gesendet)


def test_fk_l_mit_odometrie_wie_gewollt(lauf):
    ergebnis, welt = lauf('FK-L')
    assert ergebnis['vorpruefung'] == [] and ergebnis['abbruch'] is None
    ziel = fp.L_STRECKE_M - fp.freikommen_spur.ANHALTEWEG_M
    assert ziel - 0.01 <= -welt.x <= fp.L_STRECKE_M
    assert welt.gesendet[-1][1] == 0.0
    _nur_gerade(welt)


def test_fk_l_ohne_odometrie_sendet_nichts(lauf):
    """Befund: ohne /odom war die Vorprüfung frei und es kamen 240
    Rückwärtsbefehle (0,59 m). Jetzt: Vorprüfung nicht frei, kein Befehl."""
    ergebnis, welt = lauf('FK-L', odom='nie')
    assert any('Odometrie' in g for g in ergebnis['vorpruefung'])
    assert ergebnis['abbruch'].startswith('vor dem Start')
    assert welt.gesendet == []


def test_fk_p_vorpruefung_verlangt_odometrie(lauf):
    ergebnis, welt = lauf('FK-P', odom='nie')
    assert any('Odometrie' in g for g in ergebnis['vorpruefung'])
    assert welt.gesendet == []


def test_nur_vorpruefung_meldet_fehlende_odometrie(lauf):
    ergebnis, welt = lauf('FK-L', nur_vorpruefung=True, odom='nie')
    assert any('Odometrie' in g for g in ergebnis['vorpruefung'])
    assert welt.gesendet == []


def test_fk_l_odometrie_bricht_ab(lauf):
    """Befund: brach /odom in Phase L ab, blieb die letzte Lage stehen und
    niemand prüfte ihr Alter (240 Befehle). Jetzt Abbruch binnen der Frist."""
    ergebnis, welt = lauf('FK-L', odom_aus_nach_rueck_s=2.0)
    assert 'Odometrie' in (ergebnis['abbruch'] or '')
    ende_odom = welt.erster_rueck + 2.0
    spaet = [g for g in welt.rueckwaerts if g[0] > ende_odom]
    assert len(spaet) <= fp.ODOM_MAX_ALTER_S * fp.RATE_HZ + 1
    assert welt.befohlen_m <= (2.0 + fp.ODOM_MAX_ALTER_S + 2 * TAKT) * abs(fp.V_RUECK)
    assert welt.gesendet[-1][1] == 0.0
    _nur_gerade(welt)


def test_fk_l_eingefrorene_odometrie_befohlen_nie_ueber_abbruchgrenze(lauf):
    """/odom kommt frisch, zählt aber keinen Weg (Radsensor steht, Amadeus
    rollt): Dann begrenzt nur die Dauer. Befohlen höchstens L_ABBRUCH_M."""
    ergebnis, welt = lauf('FK-L', odom='einfrieren')
    assert ergebnis['abbruch'] is None
    assert welt.befohlen_m <= fp.L_ABBRUCH_M + 1e-9
    assert len(welt.rueckwaerts) == round(fp.L_ZEIT_S * fp.RATE_HZ)
    assert abs(fp.V_RUECK) * fp.L_ZEIT_S <= fp.L_ABBRUCH_M + 1e-9


def test_fk_l_strecke_ueber_abbruchgrenze(lauf):
    ergebnis, welt = lauf('FK-L', sprung_nach_rueck_s=6.0, sprung_m=-0.20)
    assert 'Strecke über' in (ergebnis['abbruch'] or '')
    nach = [g for g in welt.gesendet if g[0] > welt.erster_rueck + 6.0 + 2 * TAKT]
    assert nach and all(g[1] == 0.0 for g in nach)


def test_fk_l_seitlich_mehr_als_5_cm(lauf):
    ergebnis, welt = lauf('FK-L', quer=0.25)
    assert 'seitlich' in (ergebnis['abbruch'] or '')
    # bei 0,20 m längs sind es 5 cm seitlich: früh abgebrochen
    assert -welt.x <= fp.L_SEITE_M / 0.25 + 2 * TAKT * abs(fp.V_RUECK)
    assert welt.gesendet[-1][1] == 0.0

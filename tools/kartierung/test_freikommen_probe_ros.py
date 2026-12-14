"""Antriebsprobe rückwärts: ``ros_lauf`` gegen ein nachgebildetes rclpy.

Ohne ROS und ohne Antrieb. Seit der Gegenprüfung des Pakets Freikommen
(Befund: FK-L prüfte die Odometrie nicht; ohne /odom befahl es 0,59 m
rückwärts statt 0,40 m, und ``ros_lauf`` war von keinem Test erfasst).

Die nachgebildete Welt: base_hardware meldet einen gesunden Zustand mit
Antrieb (stehende Encoder), der Kreisel ruht, der Glätter hat min_velocity
-0,05, außer dem Werkzeug sendet niemand. Amadeus folgt dem letzten Befehl
ideal. /odom kommt je nach Fall immer, nie, bricht ab, friert bei frischen
Zeitstempeln ein, springt oder läuft seitlich weg. Der Laser (/scan_normiert,
2160 Strahlen, Mastschatten wie am Roboter, Rauschen 1 cm) sieht einen Raum
mit vier Wänden; aufgebockt bleibt er stehen, während die Räder drehen (die
Odometrie zählt trotzdem Weg), am Boden fährt er mit. Gezählt wird, was das
Werkzeug auf /cmd_vel_nav sendet.
"""
import json
import math
import random
import sys
import types
from types import SimpleNamespace as N

import pytest

import freikommen_probe as fp

TAKT = 0.05             # Zustand, Kreisel, NOT-AUS, /odom: je 20 Hz
SCAN_TAKT = 0.1         # Laser: 10 Hz
STRAHLEN = 2160
MAST = range(876, 1284)  # Strahlen im Mastschatten (ungültig)
RAUM = (-3.0, 2.0, -1.4, 1.7)   # Wände x_min, x_max, y_min, y_max um den Start
FLUR = (-50.0, 50.0, -0.6, 0.6)  # nur zwei Wände in Reichweite (Ende jenseits 12 m)
WINKEL = (-math.pi, 2.0 * math.pi / STRAHLEN)   # angle_min, angle_increment
GRENZEN = (0.05, 12.0) + WINKEL


def scan_im_raum(x, y=0.0, rauschen=None, raum=RAUM):
    """Abstände je Strahl (Laser in (x, y), Blick +x) zu vier Wänden."""
    x_min, x_max, y_min, y_max = raum
    werte = []
    for i in range(STRAHLEN):
        if i in MAST:
            werte.append(math.inf)
            continue
        winkel = -math.pi + 2.0 * math.pi * i / STRAHLEN
        c, s = math.cos(winkel), math.sin(winkel)
        kandidaten = []
        if c > 1e-9:
            kandidaten.append((x_max - x) / c)
        if c < -1e-9:
            kandidaten.append((x_min - x) / c)
        if s > 1e-9:
            kandidaten.append((y_max - y) / s)
        if s < -1e-9:
            kandidaten.append((y_min - y) / s)
        r = min(kandidaten)
        if r > GRENZEN[1]:
            r = math.inf
        if rauschen is not None and math.isfinite(r):
            r += rauschen.gauss(0.0, 0.01)
        werte.append(r)
    return werte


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
                 sprung_nach_rueck_s=None, sprung_m=0.0, quer=0.0, laser=True,
                 aufgebockt=True, raum=RAUM, laser_aus_nach_rueck_s=None):
        self.uhr = uhr
        self.raum = raum
        self.laser_aus_nach_rueck_s = laser_aus_nach_rueck_s
        self.laser = laser
        self.aufgebockt = aufgebockt      # Laser bleibt stehen, Räder drehen
        self.rauschen = random.Random(7)
        self.naechster_scan = uhr.t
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
        while self.uhr.t >= self.naechster_scan:
            self.naechster_scan += SCAN_TAKT
            if (self.laser_aus_nach_rueck_s is not None and self.erster_rueck is not None
                    and self.uhr.t - self.erster_rueck > self.laser_aus_nach_rueck_s):
                continue
            if self.laser and fp.SCAN_TOPIC in self.subs:
                x_laser = 0.0 if self.aufgebockt else self.x
                ranges = scan_im_raum(x_laser, rauschen=self.rauschen, raum=self.raum)
                self.subs[fp.SCAN_TOPIC](N(ranges=ranges,
                                           range_min=GRENZEN[0], range_max=GRENZEN[1],
                                           angle_min=WINKEL[0], angle_increment=WINKEL[1]))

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


# ---------------------------------------------------------------------------
# FK-P: „nicht aufgebockt“ erkennt der Laser (Befund der Gegenprüfung: der
# Kreisel misst bei gerader Fahrt nichts; am Boden befahl FK-P 2,7 m rückwärts)
# ---------------------------------------------------------------------------
def test_scan_versatz_reine_funktion():
    ruhe = scan_im_raum(0.0)
    assert fp.scan_versatz_m(ruhe, ruhe, *GRENZEN) == pytest.approx(0.0, abs=1e-9)
    rng = random.Random(3)
    rauschen = fp.scan_versatz_m(scan_im_raum(0.0, rauschen=rng),
                                 scan_im_raum(0.0, rauschen=rng), *GRENZEN)
    assert rauschen < fp.SCAN_BEWEGT_M / 3
    # gerade längs (wie FK-P) und quer: der Versatz ist der gefahrene Weg
    for x, y in ((-0.05, 0.0), (0.05, 0.0), (-0.10, 0.0), (0.0, 0.05), (-0.03, 0.04)):
        versatz = fp.scan_versatz_m(ruhe, scan_im_raum(x, y), *GRENZEN)
        assert versatz == pytest.approx(math.hypot(x, y), abs=0.005), (x, y)
    mit_rauschen = fp.scan_versatz_m(ruhe, scan_im_raum(-0.04, rauschen=rng), *GRENZEN)
    assert mit_rauschen > fp.SCAN_BEWEGT_M
    # ein Mensch verdeckt ein Viertel der Strahlen (vorn): kein Fehlalarm
    mensch = list(ruhe)
    for i in range(3 * STRAHLEN // 8, 5 * STRAHLEN // 8):
        mensch[i] = 0.5 + 0.1 * math.sin(i)
    assert fp.scan_versatz_m(ruhe, mensch, *GRENZEN) < fp.SCAN_BEWEGT_M / 3
    # Flur ohne Ende in Reichweite: Bewegung längs nicht erkennbar -> None
    flur = scan_im_raum(0.0, raum=FLUR)
    assert fp.scan_versatz_m(flur, scan_im_raum(-0.10, raum=FLUR), *GRENZEN) is None
    # nicht beurteilbar
    leer = [math.inf] * STRAHLEN
    assert fp.scan_versatz_m(ruhe, leer, *GRENZEN) is None
    assert fp.scan_versatz_m(ruhe, ruhe[:-1], *GRENZEN) is None
    assert fp.scan_versatz_m(None, ruhe, *GRENZEN) is None
    assert fp.scan_versatz_m(ruhe, ruhe, 0.05, 12.0, math.nan, WINKEL[1]) is None


def test_fk_p_auf_dem_bock_laeuft_durch(lauf):
    ergebnis, welt = lauf('FK-P')
    assert ergebnis['vorpruefung'] == [] and ergebnis['abbruch'] is None
    assert [lauf_['phase'] for lauf_ in ergebnis['laeufe']] == list(fp.PROGRAMME['FK-P'])
    # die Räder drehten: Odometrie zählte Weg, der Laser stand
    assert welt.befohlen_m > 0.3
    assert welt.gesendet[-1][1] == 0.0
    _nur_gerade(welt)


def test_fk_p_am_boden_bricht_ab(lauf):
    """Befund: am Boden lief FK-P mit --aufgebockt ohne Abbruch durch (1100
    Rückwärtsbefehle, 2,7 m). Jetzt bricht es nach wenigen cm ab."""
    ergebnis, welt = lauf('FK-P', aufgebockt=False)
    assert 'nicht aufgebockt' in (ergebnis['abbruch'] or '')
    assert 'Laser' in ergebnis['abbruch']
    assert ergebnis['abbruch'].startswith('Phase S')
    assert -welt.x < 0.10
    assert welt.gesendet[-1][1] == 0.0


def test_fk_p_ohne_laser_sendet_nichts(lauf):
    ergebnis, welt = lauf('FK-P', laser=False)
    assert any('Laser' in g for g in ergebnis['vorpruefung'])
    assert welt.gesendet == []


def test_fk_p_laser_faellt_aus_abbruch(lauf):
    ergebnis, welt = lauf('FK-P', laser_aus_nach_rueck_s=1.0)
    assert 'Laser' in (ergebnis['abbruch'] or '') and 'veraltet' in ergebnis['abbruch']
    spaet = [g for g in welt.rueckwaerts if g[0] > welt.erster_rueck + 1.0]
    assert len(spaet) <= (fp.SCAN_MAX_ALTER_S + SCAN_TAKT) * fp.RATE_HZ + 1
    assert welt.gesendet[-1][1] == 0.0


def test_fk_p_im_flur_ohne_tragende_flaechen_startet_nicht(lauf):
    ergebnis, welt = lauf('FK-P', raum=FLUR)
    assert any('nicht beurteilbar' in g for g in ergebnis['vorpruefung'])
    assert welt.gesendet == []


def test_fk_l_braucht_keinen_laser(lauf):
    ergebnis, welt = lauf('FK-L', laser=False, aufgebockt=False)
    assert ergebnis['abbruch'] is None and welt.rueckwaerts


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
    # nach 8 s gut 0,29 m, mit dem Sprung 0,49 m: über L_ABBRUCH_M
    ergebnis, welt = lauf('FK-L', sprung_nach_rueck_s=8.0, sprung_m=-0.20)
    assert 'Strecke über' in (ergebnis['abbruch'] or '')
    nach = [g for g in welt.gesendet if g[0] > welt.erster_rueck + 8.0 + 2 * TAKT]
    assert nach and all(g[1] == 0.0 for g in nach)


def test_fk_l_seitlich_mehr_als_5_cm(lauf):
    ergebnis, welt = lauf('FK-L', quer=0.25)
    assert 'seitlich' in (ergebnis['abbruch'] or '')
    # bei 0,20 m längs sind es 5 cm seitlich: früh abgebrochen
    assert -welt.x <= fp.L_SEITE_M / 0.25 + 2 * TAKT * abs(fp.V_RUECK)
    assert welt.gesendet[-1][1] == 0.0

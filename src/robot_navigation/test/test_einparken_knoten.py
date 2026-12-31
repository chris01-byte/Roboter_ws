"""Knoten tuerweg_planer in der Betriebsart einparken (KONZEPT 10.32).

Gegen einen nachgestellten Planer (Aktion und Dienst is_path_valid unter
planer/...) und eine nachgestellte Lage (TF map -> base_link). Grundriss wie in
test_einparken.py: Flur mit enger Tür nach Norden, erfunden."""
import json
import math
import sys
import threading
import time
import types
from pathlib import Path as Pfad

import pytest

sys.path.insert(0, str(Pfad(__file__).resolve().parents[1]))
sys.path.insert(0, str(Pfad(__file__).resolve().parent))

rclpy = pytest.importorskip('rclpy')
pytest.importorskip('nav2_msgs')
tf2_ros = pytest.importorskip('tf2_ros')

from action_msgs.msg import GoalStatus  # noqa: E402
from geometry_msgs.msg import TransformStamped, Twist  # noqa: E402
from nav2_msgs.action import ComputePathToPose  # noqa: E402
from nav2_msgs.srv import IsPathValid  # noqa: E402
from nav_msgs.msg import OccupancyGrid, Odometry, Path  # noqa: E402
import numpy as np  # noqa: E402
from rclpy.action import ActionClient, ActionServer, CancelResponse  # noqa: E402
from rclpy.callback_groups import ReentrantCallbackGroup  # noqa: E402
from rclpy.executors import MultiThreadedExecutor  # noqa: E402
from rclpy.node import Node  # noqa: E402
from rclpy.parameter import Parameter  # noqa: E402
from rclpy.qos import qos_profile_sensor_data  # noqa: E402
from sensor_msgs.msg import LaserScan  # noqa: E402
from std_msgs.msg import String  # noqa: E402

from robot_navigation import einparken as ep  # noqa: E402
from robot_navigation import tuerweg as tw  # noqa: E402
from robot_navigation import tuerweg_planer as tp  # noqa: E402
from test_einparken import START, TUER_X, ZIEL, flur, setze, weg_um_die_ecke  # noqa: E402
from test_tuerweg_planer import FEST, raster_nachricht  # noqa: E402


class PlanerNachgestellt(Node):
    """Planer: vom Start (sonst der jetzigen Lage) zum Ziel; der volle Weg aus
    START schneidet die Ecke (wie ein Planer), jeder andere ist gerade. Dazu
    der Dienst is_path_valid mit fester Antwort."""

    def __init__(self):
        super().__init__('planer_nachgestellt')
        self.jetzt = START
        self.versperrt = lambda start, ziel: False    # dann scheitert der Planer
        self.um_die_ecke = None       # von -> Punkte: voller Weg aus dem Flur zum ZIEL
        self.aufrufe = []
        self.kennungen = []           # planner_id je Aufruf
        self.kennungen_zu = set()     # dieser Rechenweg findet nichts
        self.gueltig = True
        self.pruefungen = 0
        gruppe = ReentrantCallbackGroup()
        ActionServer(self, ComputePathToPose, tp.PLANER_AKTION, execute_callback=self._planen,
                     callback_group=gruppe, cancel_callback=lambda _g: CancelResponse.ACCEPT)
        self.dienst = self.create_service(IsPathValid, tp.PLANER_PFAD_GUELTIG, self._pruefen,
                                          callback_group=gruppe)

    def _planen(self, auftrag):
        a = auftrag.request
        start = (a.start.pose.position.x, a.start.pose.position.y) if a.use_start else None
        ziel = (a.goal.pose.position.x, a.goal.pose.position.y)
        self.aufrufe.append((start, ziel))
        self.kennungen.append(a.planner_id)
        if a.planner_id in self.kennungen_zu or self.versperrt(start, ziel):
            auftrag.abort()
            return ComputePathToPose.Result()
        von = start or self.jetzt
        if von == START and ziel == ZIEL:
            punkte = weg_um_die_ecke()
        elif self.um_die_ecke is not None and ziel == ZIEL and von[1] < 2.0:
            punkte = self.um_die_ecke(von)
        else:
            punkte = tw.gerade(von, ziel)
        pfad = Path()
        pfad.header.frame_id = 'map'
        for xy in punkte:
            pfad.poses.append(tp.lage(xy, 'map', pfad.header.stamp))
        auftrag.succeed()
        return ComputePathToPose.Result(path=pfad)

    def _pruefen(self, _anfrage, antwort):
        self.pruefungen += 1
        antwort.is_valid = self.gueltig
        return antwort


class Anlage:
    def __init__(self, art='einparken', mit_tf=True, toleranz_xy=0.15, haltepunkte_ordner='',
                 durchfahrten_ordner='', annaeherung=None, zuruecksetzen=None):
        mehr = [Parameter(name, value=wert) for name, wert in (
            ('annaeherung', annaeherung), ('zuruecksetzen', zuruecksetzen)) if wert is not None]
        self.knoten = tp.TuerwegPlaner(parameter_overrides=[
            Parameter('art', value=art), Parameter('ziel_toleranz_xy', value=toleranz_xy),
            Parameter('ziel_toleranz_gier', value=0.15),
            Parameter('haltepunkte_ordner', value=haltepunkte_ordner),
            Parameter('durchfahrten_ordner', value=durchfahrten_ordner)] + mehr)
        self.planer = PlanerNachgestellt()
        self.hilfe = Node('pruefer')
        self.karte_pub = self.hilfe.create_publisher(OccupancyGrid, tp.KARTE_THEMA, FEST)
        self.kosten_pub = self.hilfe.create_publisher(OccupancyGrid, tp.KOSTENKARTE_THEMA, FEST)
        # Lage laufend auf /tf (20 Hz), wie die Lokalisierung
        self.tf = tf2_ros.TransformBroadcaster(self.hilfe) if mit_tf else None
        self._lage = None
        self.drehen_bis = 0.0             # bis dahin dreht der Roboter (monotone Zeit)
        self.drehrate = 0.0               # rad/s
        if mit_tf:
            self.hilfe.create_timer(0.05, self._lage_senden)
        self.stand = []
        self.hilfe.create_subscription(String, tp.STAND_THEMA,
                                       lambda m: self.stand.append(json.loads(m.data)), FEST)
        # Laser: der letzte gesetzte Scan, 10-mal je Sekunde mit frischem Stempel
        self.scan_pub = self.hilfe.create_publisher(LaserScan, tp.SCAN_THEMA_VORGABE,
                                                    qos_profile_sensor_data)
        self._scan = None
        self.hilfe.create_timer(0.1, self._scan_senden)
        self.rueckzug = []                # Erlaubnis zum Zurücksetzen (für freikommen)
        self.hilfe.create_subscription(String, tp.RUECKZUG_THEMA,
                                       lambda m: self.rueckzug.append(json.loads(m.data)), 10)
        self.regler = []                  # Wahl des Reglers (wie der Baum sie liest)
        self.hilfe.create_subscription(String, tp.REGLER_WAHL_THEMA,
                                       lambda m: self.regler.append(m.data), FEST)
        self.kunde = ActionClient(self.hilfe, ComputePathToPose, tp.AKTION)
        self.pruef_kunde = self.hilfe.create_client(IsPathValid, tp.PFAD_GUELTIG)
        self.ausf = MultiThreadedExecutor(num_threads=8)
        for n in (self.knoten, self.planer, self.hilfe):
            self.ausf.add_node(n)
        self.faden = threading.Thread(target=self.ausf.spin, daemon=True)
        self.faden.start()

    def verbunden(self):
        """Haben sich Kunde, Knoten und Planer gefunden (DDS)? Unter hoher Last manchmal
        nicht. Danach gelten sie als da: Reste der vorigen Tests zählen bei DDS noch einige
        Sekunden mit, und während sie verschwinden, gilt auch der echte Planer zwischendurch
        als nicht da, obwohl er antwortet."""
        einparken = self.knoten.art == 'einparken'
        warten = [(self.kunde, 'wait_for_server'), (self.knoten._planer, 'wait_for_server')]
        if einparken:
            warten += [(self.pruef_kunde, 'wait_for_service'),
                       (self.knoten._pruefer, 'wait_for_service')]
        if not all(getattr(k, name)(timeout_sec=10.0) for k, name in warten):
            return False
        for k, name in warten:
            setattr(k, name, lambda timeout_sec=None: True)
        return True

    def warte(self, bedingung, frist_s=10.0):
        ende = time.monotonic() + frist_s
        while time.monotonic() < ende:
            if bedingung():
                return True
            time.sleep(0.02)
        return False

    def karten(self, d_karte, d_kosten=None, aufl=None):
        mehr = {} if aufl is None else {'aufl': aufl}
        self.karte_pub.publish(raster_nachricht(d_karte, **mehr))
        assert self.warte(lambda: self.knoten._karte is not None)
        vorher = self.knoten._kosten_zeit
        self.kosten_pub.publish(raster_nachricht(d_kosten if d_kosten is not None else d_karte,
                                                 **mehr))
        assert self.warte(lambda: self.knoten._kosten_zeit not in (None, vorher))

    def _lage_senden(self):
        if self._lage is None:
            return
        if time.monotonic() < self.drehen_bis:
            x, y, g = self._lage
            self._lage = (x, y, g + self.drehrate * 0.05)
        x, y, gier = self._lage
        t = TransformStamped()
        t.header.frame_id, t.child_frame_id = 'map', 'base_link'
        t.header.stamp = self.hilfe.get_clock().now().to_msg()
        t.transform.translation.x, t.transform.translation.y = float(x), float(y)
        t.transform.rotation.z, t.transform.rotation.w = math.sin(gier / 2), math.cos(gier / 2)
        self.tf.sendTransform(t)

    def _scan_senden(self):
        if self._scan is not None:
            self._scan.header.stamp = self.hilfe.get_clock().now().to_msg()
            self.scan_pub.publish(self._scan)

    def scan(self, lage_wahr, punkte_welt, strahlen=1440):
        """Der Laser (im Rahmen base_link) sieht die Punkte von der wahren Lage aus: je
        Strahl der nächste Punkt. Wartet, bis der Knoten diesen Scan hat."""
        p = np.asarray(punkte_welt, dtype=float) - np.array(lage_wahr[:2])
        c, s = math.cos(-lage_wahr[2]), math.sin(-lage_wahr[2])
        x, y = c * p[:, 0] - s * p[:, 1], s * p[:, 0] + c * p[:, 1]
        m = LaserScan()
        m.header.frame_id = 'base_link'
        m.angle_min, m.angle_increment = -math.pi, 2 * math.pi / strahlen
        m.angle_max = math.pi - m.angle_increment
        m.range_min, m.range_max = 0.05, 12.0
        r = np.full(strahlen, np.inf)
        fach = ((np.arctan2(y, x) + math.pi) / m.angle_increment).astype(int) % strahlen
        np.minimum.at(r, fach, np.hypot(x, y))
        m.ranges = [float(v) for v in r]
        self._scan = m
        kennung = float(np.nansum(r[np.isfinite(r)]))
        assert self.warte(lambda: self.knoten._scan is not None and abs(float(np.nansum(
            np.asarray(self.knoten._scan[1].ranges)[np.isfinite(self.knoten._scan[1].ranges)]))
            - kennung) < 1e-3)

    def lage(self, x, y, gier):
        """Roboter an (x, y, gier); der nachgestellte Planer startet dort."""
        self._lage = (x, y, gier)
        self.planer.jetzt = (x, y)
        assert self.warte(lambda: self.knoten._roboterlage('map') is not None
                          and math.hypot(self.knoten._roboterlage('map')[0] - x,
                                         self.knoten._roboterlage('map')[1] - y) < 1e-6
                          and abs(self.knoten._roboterlage('map')[2] - gier) < 1e-6)

    def plane(self, ziel=ZIEL, gier_ziel=0.7):
        g = ComputePathToPose.Goal()
        g.goal = tp.lage(ziel, 'map', self.hilfe.get_clock().now().to_msg(), gier_ziel)
        g.planner_id = 'GridBased'
        senden = self.kunde.send_goal_async(g)
        assert self.warte(senden.done)
        griff = senden.result()
        assert griff.accepted
        ergebnis = griff.get_result_async()
        assert self.warte(ergebnis.done, 20.0)
        return ergebnis.result()

    def gueltig(self, pfad):
        assert self.pruef_kunde.wait_for_service(timeout_sec=5.0)
        z = self.pruef_kunde.call_async(IsPathValid.Request(path=pfad))
        assert self.warte(z.done)
        return z.result().is_valid

    def ende(self):
        self.ausf.shutdown()
        for n in (self.knoten, self.planer, self.hilfe):
            n.destroy_node()


@pytest.fixture(autouse=True)
def fristen(monkeypatch):
    """Ohne Laser wartet der Knoten am Parkpunkt LINIE_FRIST_S auf eine Messung; hier kurz.
    Die Kostenkarte der Tests kommt nur einmal: Sie veraltet hier nicht."""
    monkeypatch.setattr(tp, 'LINIE_FRIST_S', 0.3)
    monkeypatch.setattr(tp, 'KOSTENKARTE_ALTER_MAX_S', 120.0)


@pytest.fixture
def anlage(request):
    # Unter hoher Last finden sich Kunde und Knoten manchmal nicht; das ist nicht, was hier
    # geprüft wird: dann neu aufbauen, höchstens dreimal. Aufgeräumt wird immer, sonst
    # scheiterte jeder folgende Test an rclpy.init().
    for versuch in range(3):
        rclpy.init()
        a = None
        try:
            a = Anlage(**getattr(request, 'param', {}))
            if a.verbunden():
                yield a
                return
        finally:
            if a is not None:
                a.ende()
            rclpy.shutdown()
    pytest.fail('Knoten des Tests finden sich nicht (DDS), dreimal je 10 s gewartet')


def punkte(antwort):
    return [(q.pose.position.x, q.pose.position.y) for q in antwort.result.path.poses]


def gier(pose):
    return tp.gier_aus(pose.pose.orientation)


def test_unbekannte_art_startet_nicht():
    rclpy.init()
    try:
        with pytest.raises(ValueError, match='art'):
            tp.TuerwegPlaner(parameter_overrides=[Parameter('art', value='quer')])
    finally:
        rclpy.shutdown()


@pytest.mark.parametrize('anlage', [{'art': 'gerade', 'mit_tf': False}], indirect=True)
def test_art_gerade_bietet_den_dienst_nicht_an(anlage):
    assert not anlage.pruef_kunde.wait_for_service(timeout_sec=1.0)
    assert anlage.knoten.art == 'gerade'


def _etappe_zum_parkpunkt(anlage):
    d = flur()
    anlage.karten(d)
    anlage.lage(*START, 0.0)
    antwort = anlage.plane()
    return d, antwort


def test_etappe_endet_am_parkpunkt_und_zeigt_zur_tuer(anlage):
    _d, antwort = _etappe_zum_parkpunkt(anlage)
    p = punkte(antwort)
    etappe = anlage.knoten._etappe
    assert etappe is not None
    park = etappe['park']['park']
    # letzter Wegpunkt: um die Zieltoleranz hinter dem Parkpunkt, in Ankunftsrichtung
    # (den Flur entlang nach Osten), Blick zur Tür (Norden)
    assert p[-1] == pytest.approx((park[0] + 0.15, park[1]), abs=0.01)
    assert park[0] == pytest.approx(TUER_X, abs=0.03)
    assert gier(antwort.result.path.poses[-1]) == pytest.approx(math.pi / 2, abs=1e-6)
    # Weg: vom Start den Flur entlang, nirgends durch die Tür
    assert p[0] == pytest.approx(START) and max(y for _x, y in p) < 2.0
    # Planer: einmal der volle Weg, einmal bis zum Parkpunkt
    assert anlage.planer.aufrufe[-1][1] == pytest.approx(park)
    assert anlage.warte(lambda: anlage.stand and anlage.stand[-1]['etappen_parkpunkt'] == 1)
    assert anlage.stand[-1]['art'] == 'einparken'
    assert anlage.stand[-1]['letzter']['ergebnis'] == 'einparken'


def test_beendete_etappe_gilt_als_erledigt_sonst_fragt_er_den_planer(anlage):
    _d, antwort = _etappe_zum_parkpunkt(anlage)
    pfad = antwort.result.path
    # unterwegs: der Planer entscheidet
    assert anlage.gueltig(pfad) is True
    anlage.planer.gueltig = False
    assert anlage.gueltig(pfad) is False
    anlage.planer.gueltig = True
    vorher = anlage.planer.pruefungen
    # am Parkpunkt, aber noch nicht zur Tür gedreht: der Planer entscheidet
    park = anlage.knoten._etappe['park']['park']
    anlage.lage(park[0], park[1], 0.0)
    assert anlage.gueltig(pfad) is True
    assert anlage.planer.pruefungen == vorher + 1
    # zur Tür gedreht: erledigt, ohne den Planer zu fragen
    anlage.lage(park[0], park[1], math.pi / 2 - 0.1)
    assert anlage.gueltig(pfad) is False
    assert anlage.planer.pruefungen == vorher + 1
    assert anlage.warte(lambda: anlage.knoten._zaehler['etappe_erledigt'] == 1)
    # ein anderer Weg bleibt Sache des Planers: ein Punkt weniger (anderes Ende) ...
    anders = Path(header=pfad.header, poses=list(pfad.poses)[:-1])
    assert anlage.gueltig(anders) is True
    # ... gleich viele Punkte, aber ein anderes Ende ...
    anders = Path(header=pfad.header, poses=list(pfad.poses)[:-1] + [pfad.poses[-2]])
    assert anlage.gueltig(anders) is True
    # ... dasselbe Ende, aber ein Punkt weniger davor
    anders = Path(header=pfad.header, poses=list(pfad.poses)[1:])
    assert anlage.gueltig(anders) is True


def test_nach_dem_parken_gerade_hindurch_und_weiter_zum_ziel(anlage):
    _d, _a = _etappe_zum_parkpunkt(anlage)
    park = anlage.knoten._etappe['park']
    anlage.lage(park['park'][0], park['park'][1], math.pi / 2)
    antwort = anlage.plane(gier_ziel=0.7)
    p = punkte(antwort)
    # gerade vom Parkpunkt auf der Achse bis hinter die Tür, dann zum Ziel
    hinter = park['hinter']
    k = min(range(len(p)), key=lambda i: math.hypot(p[i][0] - hinter[0], p[i][1] - hinter[1]))
    assert math.hypot(p[k][0] - hinter[0], p[k][1] - hinter[1]) < 1e-6
    assert all(abs(x - TUER_X) < 0.03 for x, _y in p[:k + 1])
    assert p[-1] == pytest.approx(ZIEL)
    assert gier(antwort.result.path.poses[-1]) == pytest.approx(0.7, abs=1e-6)
    # gemerkt wird nur die Tür, durch die er fährt (kein Parkpunkt mehr)
    etappe = anlage.knoten._etappe
    assert etappe['park'] is None and etappe['hindurch_von']['mitte'] == park['mitte']
    assert anlage.warte(lambda: anlage.stand and anlage.stand[-1]['etappen_hindurch'] == 1)
    assert anlage.stand[-1]['letzter']['hindurch'] is True


def test_neu_geplant_beim_hindurchfahren_gerade_weiter(anlage):
    """Plant der Baum neu, während Amadeus nach dem Parken gerade durch die Tür fährt
    (etwa weil der Planer den Weg in der enge Tür für ungültig hält), geht es von hier
    gerade weiter. Vorher plante der Knoten ihn zurück zum Parkpunkt, und die Fahrt
    pendelte (Gegenprobe auf einem erfundenen Grundriss und an der Küchentür der
    Laborwohnung, Simulation 19.12.2026)."""
    _d, _a = _etappe_zum_parkpunkt(anlage)
    park = anlage.knoten._etappe['park']
    anlage.lage(park['park'][0], park['park'][1], math.pi / 2)
    anlage.plane()
    # 0,25 m weiter auf der Achse, Planer findet von hier nicht durch die Tür
    anlage.lage(park['park'][0] + 0.02, park['park'][1] + 0.25, math.pi / 2)
    anlage.planer.versperrt = lambda start, ziel: start is None
    antwort = anlage.plane()
    assert antwort.status == GoalStatus.STATUS_SUCCEEDED
    p = punkte(antwort)
    assert p[0] == pytest.approx((park['park'][0] + 0.02, park['park'][1] + 0.25), abs=0.01)
    assert p[-1] == pytest.approx(ZIEL)
    assert min(y for _x, y in p) >= park['park'][1] + 0.25 - 1e-6    # nicht zurück
    assert anlage.warte(lambda: anlage.stand[-1]['letzter'].get('hindurch') is True)
    assert anlage.warte(lambda: anlage.stand[-1]['etappen_hindurch'] == 2)
    # hinter der Tür angekommen: wie immer der Planer
    anlage.planer.versperrt = lambda start, ziel: False
    anlage.lage(park['hinter'][0], park['hinter'][1] + 0.1, math.pi / 2)
    anlage.plane()
    assert anlage.warte(lambda: anlage.stand[-1]['letzter'].get('hindurch') is not True)
    # weit neben der Achse (versetzt): nicht mehr hindurch
    anlage.knoten._etappe = dict(anlage.knoten._etappe or {}, ziel=ZIEL, park=None,
                                 hindurch_von=park, ende=ZIEL, gier_achse=None, punkte=0,
                                 rahmen='map')
    anlage.lage(park['park'][0] + 0.6, park['park'][1] + 0.1, math.pi / 2)
    assert not tp.hindurch_noch(anlage.knoten._etappe, anlage.knoten._roboterlage('map'))


def test_am_parkpunkt_erst_planen_wenn_er_still_steht(anlage):
    _d, _a = _etappe_zum_parkpunkt(anlage)
    park = anlage.knoten._etappe['park']['park']
    anlage.lage(park[0], park[1], math.pi / 2 - 0.12)
    # der Antrieb läuft nach: noch 1 s mit 0,1 rad/s weiter
    anlage.drehrate, anlage.drehen_bis = 0.1, time.monotonic() + 1.0
    beginn = time.monotonic()
    antwort = anlage.plane()
    dauer = time.monotonic() - beginn
    assert dauer >= 0.9
    # geplant aus der Lage, in der er still steht: gerade hindurch
    assert anlage.warte(lambda: anlage.stand[-1]['letzter'].get('hindurch') is True)
    assert punkte(antwort)[0] == pytest.approx(park, abs=0.01)


def test_steht_er_nicht_still_wird_nach_der_frist_trotzdem_geplant(anlage, monkeypatch):
    _d, _a = _etappe_zum_parkpunkt(anlage)
    monkeypatch.setattr(tp, 'RUHE_FRIST_S', 0.6)
    park = anlage.knoten._etappe['park']['park']
    anlage.lage(park[0], park[1], math.pi / 2 - 0.05)
    anlage.drehrate, anlage.drehen_bis = 0.05, time.monotonic() + 30.0
    beginn = time.monotonic()
    anlage.plane()
    assert 0.5 <= time.monotonic() - beginn < 5.0


def test_unterwegs_wartet_er_nicht(anlage):
    _d, _a = _etappe_zum_parkpunkt(anlage)
    anlage.drehrate, anlage.drehen_bis = 0.3, time.monotonic() + 30.0
    beginn = time.monotonic()
    anlage.plane()                       # Roboter noch am Start: kein Parkpunkt erreicht
    assert time.monotonic() - beginn < 0.5 + 2.0


def test_drehung_steckt_fest_dann_erledigt_wenn_er_still_steht(anlage, monkeypatch):
    _d, antwort = _etappe_zum_parkpunkt(anlage)
    pfad = antwort.result.path
    monkeypatch.setattr(tp, 'FEST_S', 0.8)
    park = anlage.knoten._etappe['park']['park']
    # 14 Grad Restwinkel (über der Zielprüfung, unter der Grenze des Reglers)
    anlage.lage(park[0], park[1], math.pi / 2 - 0.25)
    anlage.drehrate, anlage.drehen_bis = 0.0, 0.0
    assert anlage.gueltig(pfad) is True                # noch nicht lange genug still
    time.sleep(1.2)
    assert anlage.gueltig(pfad) is False               # steht still: erledigt
    # und der nächste Weg geht hindurch (unter hoher Last fehlt der Merkliste manchmal eine
    # Lage; dann gilt er noch nicht als still, und der Baum fragt wieder)
    for _versuch in range(12):
        anlage.plane()
        if anlage.warte(lambda: anlage.stand[-1]['letzter'].get('hindurch') is True, 1.0):
            return
    pytest.fail('nicht als erledigt erkannt')


def test_drehung_unterwegs_oder_zu_schraeg_nicht_erledigt(anlage, monkeypatch):
    _d, antwort = _etappe_zum_parkpunkt(anlage)
    pfad = antwort.result.path
    monkeypatch.setattr(tp, 'FEST_S', 0.8)
    park = anlage.knoten._etappe['park']['park']
    # dreht noch langsam (0,02 rad/s), Restwinkel zwischen Zielprüfung und Grenze: nicht still
    anlage.lage(park[0], park[1], math.pi / 2 - 0.29)
    anlage.drehrate, anlage.drehen_bis = 0.02, time.monotonic() + 30.0
    time.sleep(1.2)
    assert anlage.gueltig(pfad) is True
    # steht still, aber 20 Grad schräg: der Regler müsste auf der Stelle drehen
    anlage.drehrate, anlage.drehen_bis = 0.0, 0.0
    anlage.lage(park[0], park[1], math.pi / 2 - 0.35)
    time.sleep(1.2)
    assert anlage.gueltig(pfad) is True


def test_am_parkpunkt_noch_nicht_gedreht_dieselbe_etappe_ab_hier(anlage):
    _d, _a = _etappe_zum_parkpunkt(anlage)
    etappe = anlage.knoten._etappe
    park = etappe['park']['park']
    anlage.lage(park[0], park[1], 0.0)
    aufrufe = len(anlage.planer.aufrufe)
    antwort = anlage.plane()
    p = punkte(antwort)
    # vom Roboter zum selben letzten Wegpunkt, überall Blick zur Tür
    assert p[0] == pytest.approx(park) and p[-1] == pytest.approx(etappe['ende'])
    assert all(gier(q) == pytest.approx(math.pi / 2, abs=1e-6)
               for q in antwort.result.path.poses)
    neu = anlage.knoten._etappe
    assert neu['ende'] == etappe['ende'] and neu['punkte'] == len(p)
    # dieser Weg gilt als die Etappe: gedreht ist sie erledigt
    anlage.lage(park[0], park[1], math.pi / 2)
    assert anlage.gueltig(antwort.result.path) is False
    # nur der volle Weg wurde geplant (der Knoten fragt den Planer immer zuerst)
    assert len(anlage.planer.aufrufe) == aufrufe + 1
    assert anlage.warte(lambda: anlage.stand and anlage.stand[-1]['letzter'].get('drehen'))


def test_neu_geplant_kurz_vor_dem_parkpunkt_dann_weiter_dorthin(anlage):
    _d, _a = _etappe_zum_parkpunkt(anlage)
    etappe = anlage.knoten._etappe
    park = etappe['park']['park']
    jetzt = (park[0] - 0.15, park[1])           # 0,57 m von der Türmitte: „nah“
    anlage.lage(jetzt[0], jetzt[1], 0.0)
    antwort = anlage.plane()
    p = punkte(antwort)
    assert anlage.knoten._etappe is not None
    assert anlage.knoten._etappe['park']['park'] == pytest.approx(park, abs=0.01)
    assert p[-1] == pytest.approx((park[0] + 0.15, park[1]), abs=0.01)
    assert max(y for _x, y in p) < 2.0


def test_anderes_ziel_hinter_derselben_tuer_gilt_nicht_als_geparkt(anlage):
    _d, _a = _etappe_zum_parkpunkt(anlage)
    park = anlage.knoten._etappe['park']['park']
    anlage.lage(park[0], park[1], math.pi / 2)
    antwort = anlage.plane(ziel=(3.3, 3.5))
    # nicht dieselbe Fahrt: nicht hindurch, sondern eine neue Etappe zum Parkpunkt
    assert max(y for _x, y in punkte(antwort)) < 2.0
    assert anlage.warte(lambda: anlage.stand[-1]['letzter'].get('hindurch') is False
                        and anlage.stand[-1]['letzter'].get('park'))


def test_geparkt_hindurch_auch_wenn_der_planer_nicht_durch_die_tuer_findet(anlage):
    _d, _a = _etappe_zum_parkpunkt(anlage)
    park = anlage.knoten._etappe['park']
    anlage.lage(park['park'][0], park['park'][1], math.pi / 2)
    # der Planer findet vom Roboter aus keinen Weg (Kreis zu breit für die Tür),
    # ab hinter der Tür schon
    anlage.planer.versperrt = lambda start, ziel: start is None
    antwort = anlage.plane()
    assert antwort.status == GoalStatus.STATUS_SUCCEEDED
    p = punkte(antwort)
    assert p[0] == pytest.approx(park['park'], abs=0.01) and p[-1] == pytest.approx(ZIEL)
    assert all(abs(x - TUER_X) < 0.03 for x, y in p if y < park['hinter'][1])
    assert anlage.warte(lambda: anlage.stand[-1]['letzter'].get('hindurch') is True)
    # Gegenprobe: ohne Parkpunkt scheitert er wie der Planer
    anlage.knoten._etappe = None
    assert anlage.plane().status == GoalStatus.STATUS_ABORTED


def test_geparkt_aber_tuer_versperrt_dann_wie_der_planer(anlage):
    d, _a = _etappe_zum_parkpunkt(anlage)
    park = anlage.knoten._etappe['park']
    anlage.lage(park['park'][0], park['park'][1], math.pi / 2)
    k = d.copy()
    setze(k, TUER_X - 0.05, TUER_X + 0.05, 2.3, 2.4, 100)      # Kiste in der Tür
    anlage.karten(d, k)
    anlage.planer.versperrt = lambda start, ziel: start is None
    assert anlage.plane().status == GoalStatus.STATUS_ABORTED


def test_anderes_ziel_vergisst_die_etappe(anlage):
    _d, _a = _etappe_zum_parkpunkt(anlage)
    park = anlage.knoten._etappe['park']['park']
    anlage.lage(park[0], park[1], math.pi / 2)
    # neues Ziel im Flur: keine Tür auf dem Weg, der Weg des Planers
    antwort = anlage.plane(ziel=(5.0, 1.55))
    assert punkte(antwort)[-1] == pytest.approx((5.0, 1.55))
    assert anlage.knoten._etappe is None
    assert anlage.warte(lambda: anlage.stand[-1]['letzter']['ergebnis'] == 'planer')


@pytest.mark.parametrize('anlage', [{'mit_tf': False}], indirect=True)
def test_ohne_lage_der_weg_des_planers(anlage):
    anlage.karten(flur())
    antwort = anlage.plane()
    assert punkte(antwort) == pytest.approx(weg_um_die_ecke())
    assert anlage.knoten._etappe is None
    assert anlage.warte(lambda: anlage.stand
                        and anlage.stand[-1]['letzter']['grund'] == tp.GRUND_OHNE_LAGE)


@pytest.mark.parametrize('anlage', [{'toleranz_xy': 0.30}], indirect=True)
def test_ankunft_nicht_frei_dann_ohne_einparken(anlage):
    # Mit 0,15 m Zieltoleranz liegt die Ankunft ganz im Drehkreis; mit 0,30 m
    # reicht sie darüber hinaus: Wand quer im Flur 0,575 m hinter der Achse
    # (Drehkreis frei), aber im Streifen bis 0,30 + 0,33 m
    d = flur()
    setze(d, TUER_X + 0.56, TUER_X + 0.64, 1.0, 2.1, 100)
    anlage.karten(d)
    anlage.lage(*START, 0.0)
    antwort = anlage.plane()
    assert punkte(antwort) == pytest.approx(weg_um_die_ecke())
    assert anlage.knoten._etappe is None
    befund = anlage.stand[-1]['letzter']['engstellen']
    assert any(e.get('bleibt') == ep.GRUND_AUSGESCHLOSSEN for e in befund)


def test_ohne_antwort_des_planers_gilt_der_weg_als_ungueltig(anlage, monkeypatch):
    _d, antwort = _etappe_zum_parkpunkt(anlage)
    monkeypatch.setattr(tp, 'PRUEF_FRIST_S', 0.3)
    anlage.planer.destroy_service(anlage.planer.dienst)
    assert anlage.gueltig(antwort.result.path) is False


def test_fehler_in_der_regel_dann_weg_des_planers(anlage, monkeypatch):
    anlage.karten(flur())
    anlage.lage(*START, 0.0)

    def kaputt(*_a, **_k):
        raise RuntimeError('kaputt')
    monkeypatch.setattr(ep, 'einparken_plan', kaputt)
    antwort = anlage.plane()
    assert punkte(antwort) == pytest.approx(weg_um_die_ecke())
    assert anlage.knoten._etappe is None


def test_befund_text_nennt_einparken_und_hindurch():
    assert tp.befund_text([{'breite_m': 0.69, 'park': [0, 0], 'hinter': [0, 1]},
                           {'breite_m': 0.66, 'mitte': [1, 1], 'durch': True},
                           {'breite_m': 0.87, 'bleibt': ep.GRUND_BREIT}]) == (
        f'0,69 m einparken; 0,66 m hindurch; 0,87 m {ep.GRUND_BREIT}')


# --- Haltepunkte (KONZEPT 10.35) ------------------------------------------------------

HALT_ORDNER = Pfad('/tmp') / f'haltepunkte_test_{__import__("os").getpid()}'


def _haltepunkte_schreiben(abdruck, y=1.45):
    from robot_navigation import haltepunkt as hp
    hp.speichern(hp.datei_fuer(HALT_ORDNER, abdruck), abdruck,
                 [{'id': 'tuer', 'name': 'Tür im Flur', 'x': TUER_X, 'y': y,
                   'gier': math.pi / 2}])


@pytest.mark.parametrize('anlage', [{'haltepunkte_ordner': str(HALT_ORDNER)}], indirect=True)
def test_haltepunkt_der_karte_beendet_die_etappe(anlage):
    pytest.importorskip('amadeus_map_identity')
    import shutil
    shutil.rmtree(HALT_ORDNER, ignore_errors=True)
    try:
        d = flur()
        abdruck = tp.fingerabdruck_aus(raster_nachricht(d))
        assert abdruck is not None and len(abdruck) == 64
        anlage.karten(d)
        assert anlage.knoten._karte_abdruck == abdruck
        # ohne Datei: der Parkpunkt der Regel
        anlage.lage(*START, 0.0)
        anlage.plane()
        assert not anlage.knoten._etappe['park'].get('haltepunkt')
        # mit Datei (gelesen bei der nächsten Planung, ohne Neustart): der Haltepunkt
        _haltepunkte_schreiben(abdruck)
        anlage.knoten._etappe = None
        antwort = anlage.plane()
        etappe = anlage.knoten._etappe
        assert etappe['park']['haltepunkt'] == 'tuer'
        assert etappe['park']['park'] == pytest.approx((TUER_X, 1.45))
        assert gier(antwort.result.path.poses[-1]) == pytest.approx(math.pi / 2, abs=1e-6)
        assert anlage.warte(lambda: anlage.stand
                            and anlage.stand[-1]['etappen_haltepunkt'] == 1
                            and anlage.stand[-1]['haltepunkte'] == 1)
    finally:
        shutil.rmtree(HALT_ORDNER, ignore_errors=True)


@pytest.mark.parametrize('anlage', [{'haltepunkte_ordner': str(HALT_ORDNER)}], indirect=True)
def test_haltepunkte_einer_anderen_karte_gelten_nicht(anlage):
    pytest.importorskip('amadeus_map_identity')
    import shutil
    shutil.rmtree(HALT_ORDNER, ignore_errors=True)
    try:
        d = flur()
        abdruck = tp.fingerabdruck_aus(raster_nachricht(d))
        # Datei unter dem richtigen Namen, aber für eine andere Karte geschrieben
        from robot_navigation import haltepunkt as hp
        pfad = hp.datei_fuer(HALT_ORDNER, abdruck)
        hp.speichern(pfad, 'cd' * 32, [{'id': 'tuer', 'x': TUER_X, 'y': 1.45,
                                        'gier': math.pi / 2}])
        anlage.karten(d)
        anlage.lage(*START, 0.0)
        anlage.plane()
        assert not anlage.knoten._etappe['park'].get('haltepunkt')
        assert 'anderen Karte' in anlage.knoten._haltepunkte_fehler
    finally:
        shutil.rmtree(HALT_ORDNER, ignore_errors=True)


@pytest.mark.parametrize('anlage', [{'haltepunkte_ordner': ''}], indirect=True)
def test_ohne_ordner_keine_haltepunkte(anlage):
    d = flur()
    anlage.karten(d)
    assert anlage.knoten._karte_abdruck is None
    assert anlage.knoten._haltepunkte_holen() == []


# --- Angelernte Durchfahrt (KONZEPT 10.37) --------------------------------------------

DF_ORDNER = Pfad('/tmp') / f'durchfahrten_test_{__import__("os").getpid()}'


def _durchfahrt_anlage(anlage, abdruck_falsch=False, bild=None):
    """Flur von 2 m mit einer angelernten Durchfahrt durch die Tür; Roboter im Flur."""
    from robot_navigation import durchfahrt as df
    from test_durchfahrt import breiter_flur, lehrfahrt
    d = breiter_flur()
    abdruck = tp.fingerabdruck_aus(raster_nachricht(d))
    eintrag = {'id': 'tuer', 'name': 'Tür', 'lagen': lehrfahrt()}
    if bild is not None:
        eintrag['laserbild'] = [[float(x), float(y)] for x, y in bild]
    df.speichern(df.datei_fuer(DF_ORDNER, abdruck), 'cd' * 32 if abdruck_falsch else abdruck,
                 [eintrag])
    anlage.planer.um_die_ecke = lambda von: weg_um_die_ecke(start=von, flur_mitte=von[1])
    anlage.karten(d)
    anlage.lage(0.6, 1.2, 0.0)
    return d


@pytest.mark.parametrize('anlage', [{'durchfahrten_ordner': str(DF_ORDNER)}], indirect=True)
def test_durchfahrt_anfang_dann_angelernter_weg_dann_planer(anlage):
    pytest.importorskip('amadeus_map_identity')
    import shutil
    from test_durchfahrt import X0, Y0
    shutil.rmtree(DF_ORDNER, ignore_errors=True)
    try:
        d = _durchfahrt_anlage(anlage)
        # 1. Etappe bis zum Anfang, Blick wie am Anfang der Aufnahme, normaler Regler
        antwort = anlage.plane()
        etappe = anlage.knoten._etappe
        assert etappe['park']['durchfahrt'] == 'tuer'
        assert antwort.status == GoalStatus.STATUS_SUCCEEDED
        assert punkte(antwort)[-1] == pytest.approx((X0 + 0.15, Y0), abs=0.01)
        assert gier(antwort.result.path.poses[-1]) == pytest.approx(0.0, abs=0.02)
        assert anlage.warte(lambda: anlage.regler and anlage.regler[-1] == tp.REGLER_NORMAL)
        assert anlage.warte(lambda: anlage.stand and anlage.stand[-1]['durchfahrten'] == 1)
        # 2. am Anfang und still: der angelernte Weg bis zu seinem Ende, Regler
        #    „Durchfahrt“, ohne den Planer zu fragen
        anlage.lage(X0 + 0.1, Y0, 0.05)
        aufrufe = len(anlage.planer.aufrufe)
        antwort = anlage.plane()
        assert antwort.status == GoalStatus.STATUS_SUCCEEDED
        assert len(anlage.planer.aufrufe) == aufrufe
        p = punkte(antwort)
        assert p[0] == pytest.approx((X0, Y0), abs=1e-3)
        assert p[-1] == pytest.approx((TUER_X, 3.2), abs=0.01)
        assert max(abs(x - TUER_X) for x, y in p if y > 1.8) < 0.01      # gerade durch die Tür
        etappe = anlage.knoten._etappe
        assert etappe['durchfahrt_ende'] and etappe['park'] is None
        assert anlage.warte(lambda: anlage.regler[-1] == tp.REGLER_DURCHFAHRT)
        assert anlage.warte(lambda: anlage.stand[-1]['etappen_durchfahrt'] == 1
                            and anlage.stand[-1]['letzter']['ergebnis'] == 'durchfahrt')
        # der Weg gilt, solange er frei ist; die Regel prüft ihn selbst (der Planer
        # hielte ihn in der engen Tür für versperrt)
        pruefungen = anlage.planer.pruefungen
        anlage.planer.gueltig = False
        assert anlage.gueltig(antwort.result.path) is True
        assert anlage.planer.pruefungen == pruefungen
        # 3. unterwegs neu geplant: dieselbe Linie, ab kurz hinter ihm
        weg = etappe['hindurch_von']['weg']
        anlage.lage(weg[80][0] + 0.02, weg[80][1], weg[80][2])
        antwort = anlage.plane()
        p2 = punkte(antwort)
        assert p2[0] == pytest.approx(weg[76][:2], abs=1e-6) and p2[-1] == p[-1]
        assert anlage.planer.aufrufe.__len__() == aufrufe
        # 4. neues Hindernis auf dem angelernten Weg: kein Weg, und der Weg gilt als
        #    versperrt (der Baum wartet und fragt wieder); ausgewichen wird nicht
        k = d.copy()
        setze(k, TUER_X - 0.05, TUER_X + 0.05, 2.6, 2.7, 100)
        anlage.karten(d, k)
        assert anlage.gueltig(antwort.result.path) is False
        assert anlage.plane().status == GoalStatus.STATUS_ABORTED
        assert anlage.knoten._etappe['durchfahrt_ende']
        assert anlage.warte(lambda: anlage.stand[-1]['durchfahrt_belegt'] == 1)
        # 5. wieder frei: weiter auf dem angelernten Weg
        anlage.karten(d)
        assert anlage.plane().status == GoalStatus.STATUS_SUCCEEDED
        assert anlage.warte(lambda: anlage.regler[-1] == tp.REGLER_DURCHFAHRT)
        # 6. am Ende: wieder der Planer bis zum Ziel, normaler Regler
        anlage.planer.gueltig = True
        anlage.lage(TUER_X, 3.1, math.pi / 2)
        antwort = anlage.plane()
        assert anlage.knoten._etappe is None
        assert punkte(antwort)[-1] == pytest.approx(ZIEL)
        assert anlage.warte(lambda: anlage.regler[-1] == tp.REGLER_NORMAL)
    finally:
        shutil.rmtree(DF_ORDNER, ignore_errors=True)


@pytest.mark.parametrize('anlage', [{'durchfahrten_ordner': str(DF_ORDNER)}], indirect=True)
def test_durchfahrt_vom_weg_ab_dann_wieder_der_planer(anlage):
    pytest.importorskip('amadeus_map_identity')
    import shutil
    from test_durchfahrt import X0, Y0
    shutil.rmtree(DF_ORDNER, ignore_errors=True)
    try:
        _durchfahrt_anlage(anlage)
        anlage.plane()
        anlage.lage(X0 + 0.1, Y0, 0.0)
        anlage.plane()
        assert anlage.knoten._etappe['durchfahrt_ende']
        # 0,5 m neben dem angelernten Weg (versetzt): die Etappe ist vergessen
        anlage.lage(X0 + 0.6, Y0 - 0.5, 0.0)
        assert anlage.plane().status == GoalStatus.STATUS_SUCCEEDED
        etappe = anlage.knoten._etappe
        assert etappe is None or not etappe.get('durchfahrt_ende')
        assert anlage.warte(lambda: anlage.regler[-1] == tp.REGLER_NORMAL)
    finally:
        shutil.rmtree(DF_ORDNER, ignore_errors=True)


@pytest.mark.parametrize('anlage', [{'durchfahrten_ordner': str(DF_ORDNER)}], indirect=True)
def test_durchfahrten_einer_anderen_karte_gelten_nicht(anlage):
    pytest.importorskip('amadeus_map_identity')
    import shutil
    shutil.rmtree(DF_ORDNER, ignore_errors=True)
    try:
        _durchfahrt_anlage(anlage, abdruck_falsch=True)
        anlage.plane()
        etappe = anlage.knoten._etappe
        assert etappe is None or not (etappe['park'] or {}).get('durchfahrt')
        assert 'anderen Karte' in anlage.knoten._durchfahrten_fehler
    finally:
        shutil.rmtree(DF_ORDNER, ignore_errors=True)


@pytest.mark.parametrize('anlage', [{'durchfahrten_ordner': str(DF_ORDNER)}], indirect=True)
def test_durchfahrt_mit_laserbild_richtet_den_weg_nach_dem_laser(anlage):
    """Stufe D-2: Die Lokalisierung glaubt sich 4 cm östlich und 3 cm südlich der wahren
    Lage. Der Laser sieht die Wände von der wahren Lage aus; der Knoten legt ihn auf das
    Laserbild und setzt den Weg so, dass Amadeus die angelernte Linie zu den Wänden
    fährt, nicht die der Karte."""
    pytest.importorskip('amadeus_map_identity')
    import shutil
    from test_durchfahrt import X0, Y0
    from test_laserbild import strecke, waende
    shutil.rmtree(DF_ORDNER, ignore_errors=True)
    try:
        w = waende()
        _durchfahrt_anlage(anlage, bild=w)
        anlage.plane()                                   # Etappe bis zum Anfang
        wahr = (X0 + 0.10, Y0, 0.0)
        anlage.lage(wahr[0] + 0.04, wahr[1] - 0.03, 0.0)
        anlage.scan(wahr, w)
        antwort = anlage.plane()
        assert antwort.status == GoalStatus.STATUS_SUCCEEDED
        p = punkte(antwort)
        # im Rahmen der Lokalisierung liegt der Weg um ihren Fehler versetzt
        assert max(abs(x - (TUER_X + 0.04)) for x, y in p if y > 1.9) < 0.008
        assert p[-1] == pytest.approx((TUER_X + 0.04, 3.2 - 0.03), abs=0.01)
        etappe = anlage.knoten._etappe
        assert etappe['durchfahrt_ende'] and etappe['um'] is not None
        assert anlage.warte(lambda: anlage.stand[-1]['letzter'].get('fuehrung') is not None)
        fuehrung = anlage.stand[-1]['letzter']['fuehrung']
        assert fuehrung['korrektur_m'] == pytest.approx(0.05, abs=0.008)
        assert fuehrung['anteil'] > 0.9 and abs(fuehrung['spur_m']) < 0.01
        # unverändert: der Weg gilt
        assert anlage.gueltig(antwort.result.path) is True
        # die Lokalisierung springt um 2 cm (Amadeus steht): der Weg wird neu gesetzt
        anlage.lage(wahr[0] + 0.06, wahr[1] - 0.03, 0.0)
        assert anlage.gueltig(antwort.result.path) is False
        assert anlage.warte(lambda: anlage.knoten._zaehler['nachgefuehrt'] == 1)
        antwort = anlage.plane()
        assert max(abs(x - (TUER_X + 0.06)) for x, y in punkte(antwort) if y > 1.9) < 0.008
        assert anlage.gueltig(antwort.result.path) is True
        # eine Kiste im Streifen des angelernten Wegs, nur im Laser: kein Weg
        kiste = np.vstack([strecke((2.9, 2.6), (3.1, 2.6), 0.005)])
        anlage.scan(wahr, np.vstack([w, kiste]))
        assert anlage.gueltig(antwort.result.path) is False
        assert anlage.plane().status == GoalStatus.STATUS_ABORTED
        assert anlage.warte(lambda: anlage.stand[-1]['durchfahrt_belegt'] == 1)
        # der Laser sieht etwas ganz anderes (falsche Stelle): ohne Führung kein Weg
        anlage.scan(wahr, strecke((1.0, -2.0), (1.0, 4.0)))
        assert anlage.plane().status == GoalStatus.STATUS_ABORTED
        assert anlage.warte(lambda: anlage.stand[-1]['durchfahrt_ohne_fuehrung'] == 1)
        assert anlage.knoten._etappe['durchfahrt_ende']          # die Etappe bleibt
        # hinter dem Anlauf 8 cm neben dem angelernten Weg: kein Weg (Spur)
        weg = anlage.knoten._etappe['hindurch_von']['weg']
        neben = (weg[40][0], weg[40][1] + 0.08, weg[40][2])
        anlage.lage(neben[0] + 0.06, neben[1] - 0.03, neben[2])
        anlage.scan(neben, w)
        assert anlage.plane().status == GoalStatus.STATUS_ABORTED
        assert anlage.warte(lambda: anlage.stand[-1]['durchfahrt_spur'] == 1)
        # auf dem Weg: weiter
        auf = weg[40]
        anlage.lage(auf[0] + 0.06, auf[1] - 0.03, auf[2])
        anlage.scan(auf, w)
        assert anlage.plane().status == GoalStatus.STATUS_SUCCEEDED
    finally:
        shutil.rmtree(DF_ORDNER, ignore_errors=True)


# --- Paket Annäherung (KONZEPT 10.40, Parameter annaeherung) ---------------------------

def test_annaeherung_vorgabe_aus_und_nur_wahr_oder_falsch():
    rclpy.init()
    try:
        knoten = tp.TuerwegPlaner(parameter_overrides=[Parameter('art', value='einparken')])
        assert knoten.annaeherung is False and knoten.drehform is ep.DREHFORM_HALTEBEREICH
        knoten.destroy_node()
        knoten = tp.TuerwegPlaner(parameter_overrides=[
            Parameter('art', value='einparken'), Parameter('annaeherung', value=True)])
        assert knoten.annaeherung is True and knoten.drehform is ep.DREHFORM_KONTUR
        knoten.destroy_node()
        with pytest.raises(Exception):
            tp.TuerwegPlaner(parameter_overrides=[
                Parameter('art', value='einparken'), Parameter('annaeherung', value='ja')])
    finally:
        rclpy.shutdown()


@pytest.mark.parametrize('anlage', [{'annaeherung': True}], indirect=True)
def test_annaeherung_nach_dem_parken_gerade_bis_hinter_die_tuer_mit_regler_gerade(anlage):
    """Mit annaeherung endet die Etappe nach dem Parken hinter der Tür (nur die gerade
    Strecke, Regler „Gerade“: dreht auf der Stelle zur Strecke statt im Bogen in die
    Zarge); dahinter plant der Planer wie immer, mit FollowPath."""
    _d, _a = _etappe_zum_parkpunkt(anlage)
    assert anlage.knoten._etappe['park'] is not None
    assert anlage.warte(lambda: anlage.regler and anlage.regler[-1] == tp.REGLER_NORMAL)
    park = anlage.knoten._etappe['park']
    anlage.lage(park['park'][0], park['park'][1], math.pi / 2)
    antwort = anlage.plane(gier_ziel=0.7)
    assert antwort.status == GoalStatus.STATUS_SUCCEEDED
    p = punkte(antwort)
    assert p[0] == pytest.approx(park['park'], abs=0.01)
    assert p[-1] == pytest.approx(park['hinter'], abs=1e-6)
    assert all(abs(x - TUER_X) < 0.03 for x, _y in p)
    # am Ende Blick entlang der Achse (nicht die Richtung des Ziels)
    assert gier(antwort.result.path.poses[-1]) == pytest.approx(math.pi / 2, abs=1e-6)
    etappe = anlage.knoten._etappe
    assert etappe['gerade_ende'] is True and etappe['park'] is None
    assert etappe['hindurch_von']['mitte'] == park['mitte']
    assert anlage.warte(lambda: anlage.regler[-1] == tp.REGLER_GERADE)
    assert anlage.warte(lambda: anlage.stand[-1]['etappen_gerade'] == 1)
    assert anlage.stand[-1]['letzter']['hindurch'] is True
    # die gerade Strecke prüft die Regel selbst, nicht der Planer (Kreis zu breit)
    pfad = antwort.result.path
    vorher = anlage.planer.pruefungen
    anlage.planer.gueltig = False
    anlage.lage(TUER_X, 2.15, math.pi / 2)                 # mitten in der Tür
    assert anlage.gueltig(pfad) is True
    assert anlage.planer.pruefungen == vorher
    # hinter der Tür (in der Zieltoleranz): erledigt; dann der Planer mit FollowPath
    anlage.planer.gueltig = True
    anlage.lage(park['hinter'][0], park['hinter'][1] - 0.1, math.pi / 2)
    assert anlage.gueltig(pfad) is False
    assert anlage.warte(lambda: anlage.knoten._zaehler['etappe_erledigt'] >= 1)
    antwort = anlage.plane(gier_ziel=0.7)
    assert punkte(antwort)[-1] == pytest.approx(ZIEL)
    assert anlage.warte(lambda: anlage.regler[-1] == tp.REGLER_NORMAL)
    assert not (anlage.knoten._etappe or {}).get('gerade_ende')


@pytest.mark.parametrize('anlage', [{'annaeherung': True}], indirect=True)
def test_annaeherung_gerade_strecke_mit_hindernis_ungueltig(anlage):
    d, _a = _etappe_zum_parkpunkt(anlage)
    park = anlage.knoten._etappe['park']
    anlage.lage(park['park'][0], park['park'][1], math.pi / 2)
    pfad = anlage.plane().result.path
    assert anlage.knoten._etappe['gerade_ende'] is True
    k = d.copy()
    setze(k, TUER_X - 0.05, TUER_X + 0.05, 2.3, 2.4, 100)      # Kiste in der Tür
    anlage.karten(d, k)
    anlage.lage(park['park'][0], park['park'][1] + 0.05, math.pi / 2)
    assert anlage.gueltig(pfad) is False


@pytest.mark.parametrize('anlage', [{'annaeherung': True}], indirect=True)
def test_annaeherung_neu_geplant_in_der_tuer_bleibt_die_gerade_etappe(anlage):
    _d, _a = _etappe_zum_parkpunkt(anlage)
    park = anlage.knoten._etappe['park']
    anlage.lage(park['park'][0], park['park'][1], math.pi / 2)
    anlage.plane()
    # 0,25 m weiter auf der Achse, der Planer findet von hier nicht durch die Tür
    anlage.lage(park['park'][0] + 0.02, park['park'][1] + 0.25, math.pi / 2)
    anlage.planer.versperrt = lambda start, ziel: start is None
    antwort = anlage.plane()
    assert antwort.status == GoalStatus.STATUS_SUCCEEDED
    p = punkte(antwort)
    assert p[0] == pytest.approx((park['park'][0] + 0.02, park['park'][1] + 0.25), abs=0.01)
    assert p[-1] == pytest.approx(park['hinter'], abs=1e-6)
    assert anlage.knoten._etappe['gerade_ende'] is True
    assert anlage.warte(lambda: anlage.regler[-1] == tp.REGLER_GERADE)
    assert anlage.warte(lambda: anlage.stand[-1]['etappen_gerade'] == 2)


@pytest.mark.parametrize('anlage', [{'annaeherung': True, 'zuruecksetzen': True}],
                         indirect=True)
def test_annaeherung_an_der_mitte_vorbei_bleibt_der_regler_gerade(anlage):
    """Bis zum Punkt hinter der Tür fährt der Regler „Gerade“, auch wenn der Knoten auf den
    letzten Zentimetern neu plant und die Tür schon hinter ihm liegt; erst dort übernimmt
    der normale Regler."""
    ziel = (3.0, 3.3)
    park, lage = _am_parkpunkt(anlage, ziel)
    anlage.scan(lage, _seiten_des_gangs())
    anlage.plane(ziel=ziel)
    assert anlage.knoten._etappe['gerade_ende'] is True
    # bis zur Zieltoleranz mit Rand vor dem Punkt dahinter (_erledigt)
    for rest in (0.30, anlage.knoten.toleranz_xy + 0.05 + 0.03):
        jetzt = (3.01, park['hinter'][1] - rest, math.pi / 2)
        assert jetzt[1] > park['mitte'][1]
        anlage.lage(*jetzt)
        anlage.scan(jetzt, _seiten_des_gangs())
        antwort = anlage.plane(ziel=ziel)
        assert antwort.status == GoalStatus.STATUS_SUCCEEDED
        p = punkte(antwort)
        assert p[0] == pytest.approx(jetzt[:2], abs=0.01)
        assert p[-1][1] == pytest.approx(park['hinter'][1], abs=0.01)
        assert anlage.knoten._etappe['gerade_ende'] is True
        assert anlage.warte(lambda: anlage.regler[-1] == tp.REGLER_GERADE)
        # klemmt er hier, darf er zurücksetzen
        n = len(anlage.rueckzug)
        anlage.gueltig(antwort.result.path)
        assert anlage.warte(lambda: len(anlage.rueckzug) > n)
        assert anlage.rueckzug[-1]['erlaubt'] is True
    anlage.lage(3.0, park['hinter'][1], math.pi / 2)
    antwort = anlage.plane(ziel=ziel)
    assert punkte(antwort)[-1] == pytest.approx(ziel)
    assert not (anlage.knoten._etappe or {}).get('gerade_ende')
    assert anlage.warte(lambda: anlage.regler[-1] == tp.REGLER_NORMAL)


@pytest.mark.parametrize('anlage', [{'annaeherung': True, 'zuruecksetzen': True}],
                         indirect=True)
def test_hinter_dem_rahmen_geradeaus_ohne_neue_messung(anlage):
    """Sind die Räder aus dem Rahmen, fährt er parallel zur Achse weiter, wo er gerade steht.
    Mit neuer Messung sprang die Linie dort, und er drehte auf den letzten Zentimetern hin
    und her (Simulation, bis 90 s)."""
    from test_einparken import FEIN, gang, kasten
    ziel = (3.0, 3.3)
    park, lage = _am_parkpunkt(anlage, ziel)
    anlage.scan(lage, _seiten_des_gangs())
    anlage.plane(ziel=ziel)
    assert anlage.knoten._etappe['linie'] == 'laser'
    rahmen = park['mitte_karte'][1] + park['hinter_m']

    def plan_bei(x, y):
        anlage.lage(x, y, math.pi / 2)
        anlage.scan((x, y, math.pi / 2), _seiten_des_gangs())
        return anlage.plane(ziel=ziel)

    # kurz vor dem Ende des Rahmens misst er noch
    plan_bei(3.03, rahmen - 0.03)
    assert anlage.knoten._etappe['linie'] == 'laser'
    # dahinter: 3 cm neben der Mitte, und dort bleibt er
    antwort = plan_bei(3.03, rahmen + 0.03)
    etappe, pfad = anlage.knoten._etappe, antwort.result.path
    assert etappe['gerade_ende'] is True and etappe['linie'] == 'geradeaus'
    quer = _quer(park, (3.03, rahmen + 0.03))
    assert abs(quer) > 0.02
    assert all(_quer(park, q) == pytest.approx(quer, abs=0.006) for q in punkte(antwort))
    # der Laser sieht die Zargen jetzt 6 cm versetzt: kein neuer Weg
    anlage.scan((3.09, rahmen + 0.03, math.pi / 2), _seiten_des_gangs())
    assert anlage.gueltig(pfad) is True
    assert anlage.knoten._zaehler['linie_nachgefuehrt'] == 0
    # was in der Tür stand, liegt hinter ihm und hält ihn nicht auf
    park['lichte'].schmaler = True
    assert anlage.gueltig(pfad) is True
    # steht vor ihm etwas, das nicht zur Karte gehört, wartet er auch hier
    ende = punkte(antwort)[-1][1]
    anlage.karten(gang(), kasten(gang(), (2.85, 3.15, ende - 0.05, ende + 0.15)), aufl=FEIN)
    assert anlage.gueltig(pfad) is False
    assert anlage.plane(ziel=ziel).status == GoalStatus.STATUS_ABORTED
    assert anlage.knoten._wartet is True
    anlage.karten(gang(), aufl=FEIN)
    plan_bei(3.03, rahmen + 0.03)
    assert anlage.knoten._etappe['linie'] == 'geradeaus' and anlage.knoten._wartet is False
    # rutscht er noch einmal, gilt die neue Querlage, wieder parallel zur Achse
    anlage.lage(3.07, rahmen + 0.06, math.pi / 2)
    assert anlage.warte(lambda: anlage.gueltig(pfad) is False)
    antwort = plan_bei(3.07, rahmen + 0.06)
    quer = _quer(park, (3.07, rahmen + 0.06))
    assert all(_quer(park, q) == pytest.approx(quer, abs=0.006) for q in punkte(antwort))
    # zurückgesetzt bis in den Rahmen: wieder die Messung
    plan_bei(3.03, rahmen - 0.10)
    assert anlage.knoten._etappe['linie'] == 'laser' and park['geradeaus'] is None


@pytest.mark.parametrize('anlage', [{'annaeherung': True}], indirect=True)
def test_annaeherung_geparkt_an_einer_tuer_nicht_auf_dem_weg_keine_gerade_etappe(anlage):
    """Liegt die Tür, an der er geparkt hat, nicht mehr auf dem Weg, beginnt die Regel
    nicht mit 'gerade': dann keine gerade Etappe, sondern wie ohne den Schalter."""
    _d, _a = _etappe_zum_parkpunkt(anlage)
    etappe = anlage.knoten._etappe
    anders = dict(etappe['park'], mitte=(5.0, 2.15))
    anlage.knoten._etappe = dict(etappe, park=anders)
    anlage.lage(etappe['park']['park'][0], etappe['park']['park'][1], math.pi / 2)
    antwort = anlage.plane()
    assert antwort.status == GoalStatus.STATUS_SUCCEEDED
    assert not (anlage.knoten._etappe or {}).get('gerade_ende')
    assert anlage.knoten._zaehler['etappen_gerade'] == 0
    assert anlage.warte(lambda: anlage.regler[-1] == tp.REGLER_NORMAL)


def test_ohne_annaeherung_bleibt_es_bei_gerade_hindurch_und_weiter(anlage):
    """Gegenprobe (Vorgabe): nach dem Parken ein Weg bis zum Ziel, Regler FollowPath."""
    _d, _a = _etappe_zum_parkpunkt(anlage)
    park = anlage.knoten._etappe['park']
    anlage.lage(park['park'][0], park['park'][1], math.pi / 2)
    antwort = anlage.plane()
    assert punkte(antwort)[-1] == pytest.approx(ZIEL)
    assert not anlage.knoten._etappe.get('gerade_ende')
    assert anlage.warte(lambda: anlage.regler[-1] == tp.REGLER_NORMAL)
    assert anlage.knoten._zaehler['etappen_gerade'] == 0


def _quer(park, punkt):
    """Querlage eines Punkts zur Achse der Tür durch ihre Mitte laut Karte (links positiv)."""
    (mx, my), (ax, ay) = park['mitte_karte'], park['achse']
    return -(punkt[0] - mx) * ay + (punkt[1] - my) * ax


def _seiten_des_gangs():
    """Laserpunkte (Welt) an den Laibungen des Durchgangs aus test_einparken.gang()."""
    from test_laserbild import strecke
    return np.vstack([strecke((2.69, 1.95), (2.69, 2.2), 0.01),
                      strecke((3.31, 1.95), (3.31, 2.2), 0.01),
                      strecke((2.0, 2.1), (2.69, 2.1), 0.02),
                      strecke((3.31, 2.1), (4.0, 2.1), 0.02)])


@pytest.mark.parametrize('anlage', [{'annaeherung': True}], indirect=True)
def test_annaeherung_gerade_auf_der_linie_aus_dem_laser(anlage):
    """Paket Annäherung (KONZEPT 2.46): Die gerade Strecke liegt auf der Mittellinie des
    Durchgangs, wie der Laser ihn sieht. Steht Amadeus 3 cm neben der geglaubten Lage, sieht
    der Laser die Tür 3 cm daneben, und der Weg folgt ihr; misst der Laser später anders,
    wird der Weg neu gesetzt. Ohne Laser gilt die Linie der Karte."""
    from test_einparken import FEIN, gang
    anlage.karten(gang(), aufl=FEIN)
    ziel = (3.0, 3.3)
    anlage.lage(3.0, 0.6, math.pi / 2)
    anlage.plane(ziel=ziel)
    park = anlage.knoten._etappe['park']
    assert park['versatz'] == 0.0 and 'mitte_karte' in park
    gier_achse = ep.gier_der_achse(park['achse'])
    px, py = park['park']
    # wirklich 3 cm östlich (rechts der Fahrrichtung) der geglaubten Lage
    anlage.lage(px, py, gier_achse)
    anlage.scan((px + 0.03, py, gier_achse), _seiten_des_gangs())
    antwort = anlage.plane(ziel=ziel)
    assert antwort.status == GoalStatus.STATUS_SUCCEEDED
    etappe = anlage.knoten._etappe
    assert etappe['gerade_ende'] and etappe['linie'] == 'laser'
    assert etappe['versatz'] == pytest.approx(0.03, abs=0.011)
    p = punkte(antwort)
    # erst auf die Linie (3 cm westlich der Karte), dann auf ihr bis hinter die Tür
    auf_linie = [x for x, y in p if y >= py + ep.ANSETZ_M]
    assert auf_linie and max(abs(x - (park['mitte_karte'][0] - etappe['versatz']))
                             for x in auf_linie) < 0.02
    assert anlage.warte(lambda: anlage.knoten._zaehler['linie_laser'] == 1)
    assert anlage.warte(lambda: anlage.regler[-1] == tp.REGLER_GERADE)
    # gleiche Messung: der Weg gilt
    assert anlage.gueltig(antwort.result.path) is True
    # die Ortung stimmt wieder (Laser misst 0): neu setzen
    anlage.scan((px, py, gier_achse), _seiten_des_gangs())
    assert anlage.gueltig(antwort.result.path) is False
    assert anlage.warte(lambda: anlage.knoten._zaehler['linie_nachgefuehrt'] == 1)
    antwort = anlage.plane(ziel=ziel)
    assert anlage.knoten._etappe['versatz'] == pytest.approx(0.0, abs=0.011)


def _am_parkpunkt(anlage, ziel):
    """Etappe zum Parkpunkt im Gang geplant, Amadeus steht zur Tür gedreht dort."""
    from test_einparken import FEIN, gang
    anlage.karten(gang(), aufl=FEIN)
    anlage.lage(3.0, 0.6, math.pi / 2)
    anlage.plane(ziel=ziel)
    park = anlage.knoten._etappe['park']
    lage = (park['park'][0], park['park'][1], ep.gier_der_achse(park['achse']))
    anlage.lage(*lage)
    return park, lage


@pytest.mark.parametrize('anlage', [{'annaeherung': True}], indirect=True)
def test_annaeherung_ohne_laser_die_linie_der_karte(anlage, monkeypatch):
    monkeypatch.setattr(tp, 'LINIE_FRIST_S', 2.0)
    ziel = (3.0, 3.3)
    park, _lage = _am_parkpunkt(anlage, ziel)
    vorher = time.monotonic()
    anlage.plane(ziel=ziel)
    dauer = time.monotonic() - vorher
    etappe = anlage.knoten._etappe
    assert etappe['gerade_ende'] and etappe['linie'] == 'karte'
    assert etappe['versatz'] == park['versatz']
    assert anlage.warte(lambda: anlage.knoten._zaehler['linie_karte'] == 1)
    # erst nach der Frist für die Messung im Stand, mit dem Grund
    assert dauer >= tp.LINIE_FRIST_S
    assert park['messung'] == tp.MESSUNG_OHNE_LASER and 'linie' not in park


@pytest.mark.parametrize('anlage', [{'annaeherung': True}], indirect=True)
def test_annaeherung_wartet_am_parkpunkt_auf_die_messung(anlage, monkeypatch):
    """Die gerade Etappe beginnt erst mit einer gemessenen Linie: Der Laser misst die Tür
    zunächst nicht (nur eine Seite), dann doch."""
    monkeypatch.setattr(tp, 'LINIE_FRIST_S', 20.0)
    ziel = (3.0, 3.3)
    park, (px, py, g) = _am_parkpunkt(anlage, ziel)
    seiten = _seiten_des_gangs()
    anlage.scan((px + 0.03, py, g), seiten[seiten[:, 0] < 3.0])
    spaeter = threading.Timer(1.5, lambda: anlage.scan((px + 0.03, py, g), seiten))
    spaeter.start()
    vorher = time.monotonic()
    anlage.plane(ziel=ziel)
    spaeter.join()
    assert time.monotonic() - vorher >= 1.4
    etappe = anlage.knoten._etappe
    assert etappe['gerade_ende'] and etappe['linie'] == 'laser'
    assert etappe['versatz'] == pytest.approx(0.03, abs=0.011)
    assert park['messung'] == ep.MESSUNG_PUNKTE        # der Grund davor
    # noch nicht zur Tür gedreht: gemessen wird erst danach (kein Warten)
    anlage.knoten._etappe_setzen({**etappe, 'park': park, 'ende': (px, py), 'gerade_ende': False,
                                  'gier_achse': g})
    del park['linie']
    anlage.lage(px, py, g + 1.0)
    anlage.knoten._linie_messen(tp.lage(ziel, 'map', anlage.hilfe.get_clock().now().to_msg()),
                                None)
    assert 'linie' not in park


@pytest.mark.parametrize('anlage', [{'annaeherung': True}], indirect=True)
def test_annaeherung_faellt_die_messung_aus_gilt_die_gemessene_linie_weiter(anlage):
    """K-6w (KONZEPT 2.49): Misst der Laser die Tür unterwegs einmal nicht, springt der Weg
    nicht auf die Linie der Karte zurück."""
    ziel = (3.0, 3.3)
    park, (px, py, g) = _am_parkpunkt(anlage, ziel)
    seiten = _seiten_des_gangs()
    anlage.scan((px + 0.03, py, g), seiten)
    antwort = anlage.plane(ziel=ziel)
    gemessen = anlage.knoten._etappe['versatz']
    assert gemessen == pytest.approx(0.03, abs=0.011)
    # nur noch eine Seite zu sehen: der Weg gilt weiter, neu geplant bleibt die Linie
    anlage.scan((px + 0.03, py, g), seiten[seiten[:, 0] < 3.0])
    assert anlage.gueltig(antwort.result.path) is True
    anlage.lage(px, py + 0.10, g)
    anlage.plane(ziel=ziel)
    etappe = anlage.knoten._etappe
    assert etappe['gerade_ende'] and etappe['linie'] == 'gemerkt'
    assert etappe['versatz'] == pytest.approx(gemessen)
    assert anlage.warte(lambda: anlage.knoten._zaehler['linie_gemerkt'] == 1)
    assert anlage.knoten._zaehler['linie_karte'] == 0
    # ein neuer Auftrag beginnt ohne Erinnerung
    anlage.lage(3.0, 0.6, math.pi / 2)
    anlage.plane(ziel=(3.0, 3.6))
    assert 'linie' not in anlage.knoten._etappe['park']


# --- Paket Annäherung: durch enge Türen nur gerade (KONZEPT 10.44) --------------------------

@pytest.mark.parametrize('anlage', [{'annaeherung': True}, {}], indirect=True)
def test_annaeherung_enge_tuer_versperrt_dann_wartet_er(anlage):
    """Steht etwas vor der engen Tür, das nicht zur Karte gehört, gibt es keinen Weg (der
    Baum wartet und fragt wieder), statt mit dem normalen Regler hindurch zu fahren. Ist es
    weg, parkt er ein."""
    from test_einparken import DAVOR, FEIN, gang, kasten
    d, ziel = gang(), (3.0, 3.3)
    anlage.karten(d, kasten(d, DAVOR), aufl=FEIN)
    anlage.lage(0.5, 0.6, 0.0)
    anlage.planer.um_die_ecke = None
    anlage.planer.jetzt = (3.0, 0.6)                    # der Weg des Planers geht hindurch
    antwort = anlage.plane(ziel=ziel)
    if not anlage.knoten.annaeherung:
        assert antwort.status == GoalStatus.STATUS_SUCCEEDED
        assert punkte(antwort)[-1] == pytest.approx(ziel)
        assert anlage.knoten._zaehler['gewartet'] == 0
        return
    assert antwort.status == GoalStatus.STATUS_ABORTED and not antwort.result.path.poses
    assert anlage.warte(lambda: anlage.stand[-1]['gewartet'] == 1)
    letzter = anlage.stand[-1]['letzter']
    assert letzter['ergebnis'] == 'wartet' and letzter['grund'] == tp.GRUND_ENGE_TUER
    assert letzter['engstellen'][-1]['sperre'] == ep.SPERRE_NEUES
    # der Baum fragt nach dem alten Weg: nicht gültig (er wartet 3 s), ohne den Planer
    alt = Path()
    alt.poses.append(tp.lage((0.5, 0.6), 'map', alt.header.stamp))
    vorher = anlage.planer.pruefungen
    assert anlage.gueltig(alt) is False and anlage.planer.pruefungen == vorher
    # das Hindernis ist weg
    anlage.karten(d, aufl=FEIN)
    antwort = anlage.plane(ziel=ziel)
    assert antwort.status == GoalStatus.STATUS_SUCCEEDED
    assert anlage.knoten._etappe['park'] is not None
    assert anlage.gueltig(alt) is True                  # wieder die Antwort des Planers


@pytest.mark.parametrize('anlage', [{'annaeherung': True, 'mit_tf': False}], indirect=True)
def test_annaeherung_ohne_lage_oder_kostenkarte_wartet_er(anlage, monkeypatch):
    anlage.karten(flur())
    assert anlage.plane().status == GoalStatus.STATUS_ABORTED
    assert anlage.warte(lambda: anlage.stand[-1]['gewartet'] == 1)
    assert anlage.stand[-1]['letzter']['grund'] == tp.GRUND_OHNE_LAGE
    monkeypatch.setattr(tp, 'KOSTENKARTE_ALTER_MAX_S', 0.0)
    assert anlage.plane().status == GoalStatus.STATUS_ABORTED
    assert anlage.warte(lambda: anlage.stand[-1]['gewartet'] == 2)
    assert anlage.stand[-1]['letzter']['grund'] == tp.GRUND_KOSTENKARTE_ALT


@pytest.mark.parametrize('anlage', [{'annaeherung': True}], indirect=True)
def test_annaeherung_schon_in_der_tuer_von_dort_gerade_weiter(anlage):
    """K-6w (KONZEPT 2.49): Amadeus stand gerade in der Tür, und der normale Regler fuhr nicht
    weiter. Jetzt: von dort auf der gemessenen Linie mit dem Regler „Gerade“."""
    from test_einparken import FEIN, gang
    anlage.karten(gang(), aufl=FEIN)
    ziel, lage = (3.0, 3.3), (3.02, 2.0, math.pi / 2 + 0.1)
    anlage.lage(*lage)
    anlage.scan(lage, _seiten_des_gangs())
    antwort = anlage.plane(ziel=ziel)
    assert antwort.status == GoalStatus.STATUS_SUCCEEDED
    etappe = anlage.knoten._etappe
    assert etappe['gerade_ende'] and etappe['linie'] == 'laser'
    durch = etappe['hindurch_von']
    assert -0.005 <= etappe['versatz'] <= 0.03          # er steht 2 cm rechts: gegenlenken
    assert etappe['versatz'] == durch['tuer_linie']
    p = punkte(antwort)
    assert p[0] == pytest.approx(lage[:2], abs=0.01)
    assert _quer(durch, p[-1]) == pytest.approx(etappe['versatz'], abs=0.002)
    assert p[-1] == pytest.approx(durch['hinter'], abs=0.03)
    assert anlage.warte(lambda: anlage.regler[-1] == tp.REGLER_GERADE)
    assert anlage.knoten._zaehler['ab_hier'] == 1
    # neu geplant ein Stück weiter: dieselbe Etappe
    anlage.lage(3.01, 2.2, math.pi / 2)
    anlage.scan((3.01, 2.2, math.pi / 2), _seiten_des_gangs())
    anlage.plane(ziel=ziel)
    assert anlage.knoten._etappe['gerade_ende'] and anlage.knoten._zaehler['ab_hier'] == 1


@pytest.mark.parametrize('anlage', [{'annaeherung': True}], indirect=True)
@pytest.mark.parametrize('fall', ['ohne Laser', 'daneben'])
def test_annaeherung_in_der_tuer_ohne_passende_messung_wie_bisher(anlage, fall):
    from test_einparken import FEIN, gang
    anlage.karten(gang(), aufl=FEIN)
    lage = (3.0, 2.0, math.pi / 2)
    anlage.lage(*lage)
    if fall == 'daneben':       # der Laser sieht die Tür 9 cm weiter links, als er steht
        anlage.scan((3.09, 2.0, math.pi / 2), _seiten_des_gangs())
    antwort = anlage.plane(ziel=(3.0, 3.3))
    assert antwort.status == GoalStatus.STATUS_SUCCEEDED
    assert punkte(antwort)[-1] == pytest.approx((3.0, 3.3))     # der Weg des Planers
    assert anlage.knoten._etappe is None and anlage.knoten._zaehler['ab_hier'] == 0
    assert anlage.warte(lambda: anlage.regler[-1] == tp.REGLER_NORMAL)


@pytest.mark.parametrize('anlage', [{'annaeherung': True}], indirect=True)
def test_annaeherung_zu_nah_und_schraeg_erst_zu_einem_parkpunkt_weiter_weg(anlage):
    from test_einparken import FEIN, gang
    anlage.karten(gang(), aufl=FEIN)
    lage = (3.0, 1.675, math.pi / 2 - 1.0)              # 0,40 m vor der Mitte, 57 Grad schräg
    anlage.lage(*lage)
    anlage.scan(lage, _seiten_des_gangs())
    antwort = _plane_bis(anlage, lambda _a: anlage.knoten._etappe is not None, ziel=(3.0, 3.3))
    assert antwort.status == GoalStatus.STATUS_SUCCEEDED
    park = anlage.knoten._etappe['park']
    assert park is not None and park['park'][1] < 1.675 - 0.05
    assert anlage.knoten._zaehler['ab_hier'] == 0


@pytest.mark.parametrize('anlage', [{'annaeherung': True, 'toleranz_xy': 0.30}], indirect=True)
@pytest.mark.parametrize('neu', [True, False])
def test_annaeherung_ankunft_nicht_frei_nur_wegen_neuem_hindernis_warten(anlage, neu):
    d = flur()
    mit = d.copy()
    setze(mit, TUER_X + 0.56, TUER_X + 0.64, 1.0, 2.1, 100)
    anlage.karten(d if neu else mit, mit)
    anlage.lage(*START, 0.0)
    antwort = anlage.plane()
    if neu:
        assert antwort.status == GoalStatus.STATUS_ABORTED
        assert anlage.warte(lambda: anlage.stand[-1]['gewartet'] == 1)
        assert anlage.stand[-1]['letzter']['grund'] == tp.GRUND_ENGE_TUER
    else:                                               # schon laut Karte: wie bisher
        assert punkte(antwort) == pytest.approx(weg_um_die_ecke())
        assert anlage.knoten._zaehler['gewartet'] == 0


@pytest.mark.parametrize('anlage', [{'annaeherung': True}], indirect=True)
def test_annaeherung_planer_findet_nicht_zum_parkpunkt_dann_warten(anlage):
    anlage.karten(flur())
    anlage.lage(*START, 0.0)
    anlage.planer.versperrt = lambda _start, ziel: ziel != ZIEL
    assert anlage.plane().status == GoalStatus.STATUS_ABORTED
    assert anlage.warte(lambda: anlage.stand[-1]['gewartet'] == 1)
    assert anlage.stand[-1]['letzter']['grund'] == tp.GRUND_TEILPLAN


@pytest.mark.parametrize('anlage', [{'annaeherung': True}], indirect=True)
def test_planer_scheitert_dann_der_zweite_rechenweg(anlage):
    """NavFn findet von einzelnen Stellen keinen Weg, solange Amadeus dort steht: Der Knoten
    fragt gleich den zweiten Rechenweg des Planers."""
    anlage.karten(flur())
    anlage.lage(*START, 0.0)
    anlage.planer.kennungen_zu = {'GridBased'}
    antwort = anlage.plane()
    assert antwort.status == GoalStatus.STATUS_SUCCEEDED
    assert anlage.knoten._etappe['park'] is not None
    assert anlage.planer.kennungen == ['GridBased', tp.PLANER_ZWEITER] * 2  # Weg und Teilplan
    assert anlage.knoten._zaehler['planer_zweiter'] == 2
    # gibt es wirklich keinen Weg, scheitert er wie bisher
    anlage.planer.kennungen_zu = {'GridBased', tp.PLANER_ZWEITER}
    n = len(anlage.planer.aufrufe)
    assert anlage.plane().status == GoalStatus.STATUS_ABORTED
    assert len(anlage.planer.aufrufe) == n + 2
    assert anlage.knoten._zaehler['planer_gescheitert'] == 1


@pytest.mark.parametrize('anlage', [{'annaeherung': True}], indirect=True)
def test_zweiter_rechenweg_auch_hinter_der_tuer(anlage):
    """Am Parkpunkt plant er ab dem Punkt hinter der Tür: Findet dort nur der zweite
    Rechenweg etwas (vom Parkpunkt aus keiner), fährt er trotzdem hindurch."""
    ziel = (3.0, 3.3)
    _park, (px, py, g) = _am_parkpunkt(anlage, ziel)
    anlage.scan((px, py, g), _seiten_des_gangs())
    anlage.planer.versperrt = lambda start, _ziel: start is None or start[1] < 2.0
    anlage.planer.kennungen_zu = {'GridBased'}
    assert anlage.plane(ziel=ziel).status == GoalStatus.STATUS_SUCCEEDED
    assert anlage.knoten._etappe['gerade_ende'] is True


def test_ohne_annaeherung_kein_zweiter_rechenweg(anlage):
    anlage.karten(flur())
    anlage.lage(*START, 0.0)
    anlage.planer.kennungen_zu = {'GridBased'}
    assert anlage.plane().status == GoalStatus.STATUS_ABORTED
    assert anlage.planer.kennungen == ['GridBased']


# --- Unterwegs neu nachsehen (KONZEPT 10.48) ------------------------------------------------

def _einparken_geht_erst_ab(monkeypatch, x_ab):
    """Die Regel lehnt die Tür ab, bis Amadeus bei x_ab ist (Ankunft nicht frei)."""
    echt = ep.einparken_plan

    def plan(karte, kosten, weg, start, *rest, **mehr):
        teile, befund, park = echt(karte, kosten, weg, start, *rest, **mehr)
        if start[0] >= x_ab or park is None:
            return teile, befund, park
        zu = [{k: v for k, v in e.items() if k not in ('park', 'hinter')} for e in befund]
        zu[-1]['bleibt'] = ep.GRUND_AUSGESCHLOSSEN
        return None, zu, None
    monkeypatch.setattr(tp.einparken, 'einparken_plan', plan)


@pytest.mark.parametrize('anlage', [{'annaeherung': True}], indirect=True)
def test_unterwegs_neu_nachsehen_bis_er_einparken_kann(anlage, monkeypatch):
    """Vom Start aus ist die Ankunft vor der Tür nicht frei: Weg des Planers. Früher blieb es
    dabei, bis er dicht davor stand und sich nicht mehr bewegen konnte (bis zu 3 min). Jetzt
    gilt der Weg nach jedem Stück als ungültig, der Baum plant neu, und sobald es geht,
    parkt er ein."""
    _einparken_geht_erst_ab(monkeypatch, 1.2)
    anlage.planer.um_die_ecke = lambda von: weg_um_die_ecke(start=von, flur_mitte=von[1])
    anlage.karten(flur())
    anlage.lage(*START, 0.0)
    antwort = anlage.plane()
    assert antwort.status == GoalStatus.STATUS_SUCCEEDED and anlage.knoten._etappe is None
    pfad = antwort.result.path
    assert anlage.gueltig(pfad)                        # noch nicht weitergefahren
    anlage.lage(START[0] + ep.NACHSEHEN_WEG_M - 0.05, START[1], 0.0)
    assert anlage.gueltig(pfad)
    anlage.lage(START[0] + ep.NACHSEHEN_WEG_M + 0.05, START[1], 0.0)
    assert not anlage.gueltig(pfad)                    # neu planen
    assert anlage.gueltig(pfad)                        # aber nur einmal je Stück Weg
    assert anlage.knoten._zaehler['nachgesehen'] == 1
    antwort = anlage.plane()                           # von hier geht es noch nicht
    assert anlage.knoten._etappe is None
    anlage.lage(1.25, START[1], 0.0)
    assert not anlage.gueltig(antwort.result.path)
    antwort = anlage.plane()                           # jetzt schon
    etappe = anlage.knoten._etappe
    assert etappe is not None and etappe['park'] is not None
    assert anlage.knoten._nachsehen is None
    assert anlage.gueltig(antwort.result.path)


@pytest.mark.parametrize('anlage', [{'annaeherung': True}, {}], indirect=True)
def test_nachsehen_nicht_dicht_vor_der_tuer_und_nur_mit_annaeherung(anlage, monkeypatch):
    _einparken_geht_erst_ab(monkeypatch, 99.0)
    anlage.karten(flur())
    anlage.lage(*START, 0.0)
    pfad = anlage.plane().result.path
    nah = (TUER_X - ep.NACHSEHEN_AB_M + 0.15, 2.0)
    anlage.lage(*nah, 0.0)
    assert anlage.gueltig(pfad)
    if anlage.knoten.annaeherung:
        assert anlage.knoten._nachsehen is not None
    else:
        assert anlage.knoten._nachsehen is None
        anlage.lage(START[0] + 1.0, START[1], 0.0)
        assert anlage.gueltig(pfad)
    assert anlage.knoten._zaehler['nachgesehen'] == 0


# --- Klemme: zurücksetzen und versetzt neu ansetzen (KONZEPT 10.44) -------------------------

def test_zuruecksetzen_vorgabe_aus_und_nur_mit_annaeherung():
    rclpy.init()
    try:
        knoten = tp.TuerwegPlaner(parameter_overrides=[Parameter('art', value='einparken')])
        assert knoten.get_parameter('zuruecksetzen').value is False
        assert knoten._monitor_halt is None
        themen = {s.topic_name for s in knoten.subscriptions}
        assert not themen & set(tp.KLEMME_THEMEN)
        knoten.destroy_node()
        for falsch in ([Parameter('zuruecksetzen', value=True)],
                       [Parameter('zuruecksetzen', value='ja'),
                        Parameter('annaeherung', value=True)]):
            with pytest.raises((ValueError, rclpy.exceptions.InvalidParameterTypeException)):
                tp.TuerwegPlaner(parameter_overrides=[Parameter('art', value='einparken')]
                                 + falsch)
    finally:
        rclpy.shutdown()


class Antrieb:
    """Befehl vor und nach dem Kollisionsmonitor und Odometrie, 20-mal je Sekunde."""

    def __init__(self, anlage, durch):
        n = anlage.hilfe
        self.durch = durch
        self.vor = n.create_publisher(Twist, tp.KLEMME_THEMEN[0], 10)
        self.nach = n.create_publisher(Twist, tp.KLEMME_THEMEN[1], 10)
        self.odom = n.create_publisher(Odometry, tp.KLEMME_THEMEN[2], 10)
        n.create_timer(0.05, self.senden)

    def senden(self):
        m = Twist()
        m.linear.x = 0.05
        o = Odometry()
        o.pose.pose.orientation.w = 1.0
        self.odom.publish(o)
        self.vor.publish(m)
        m = Twist()
        m.linear.x = 0.05 * self.durch
        self.nach.publish(m)


def _plane_bis(anlage, gut, **plan):
    """Planen, bis ``gut(antwort)`` gilt, höchstens fünfmal (wie der Baum, der wieder fragt):
    Unter Last rechnet der erste Plan noch mit dem vorigen Laserbild."""
    for _ in range(5):
        antwort = anlage.plane(**plan)
        if antwort.status == GoalStatus.STATUS_SUCCEEDED and gut(antwort):
            break
    return antwort


def _in_der_klemme(anlage, durch=0.0):
    """Amadeus auf der geraden Etappe, etwa an einer Schwelle 8,3 cm nach links gerutscht: Die
    linke Laibung liegt 2,3 cm in seiner Kontur, dicht vor dem Bug. Die Linie stimmt."""
    ziel = (3.0, 3.3)
    park, (px, py, g) = _am_parkpunkt(anlage, ziel)
    anlage.scan((px, py, g), _seiten_des_gangs())
    antwort = anlage.plane(ziel=ziel)
    etappe = anlage.knoten._etappe
    assert etappe['gerade_ende'] and etappe['linie'] == 'laser'
    lage = (3.0 - 0.083, 1.61, math.pi / 2)
    anlage.lage(*lage)
    anlage.scan(lage, _seiten_des_gangs())
    antrieb = Antrieb(anlage, durch)
    return ziel, antwort.result.path, antrieb


@pytest.mark.parametrize('alter, stufe', [(0.0, 1), (3.0, 1), (6.0, 0)])
def test_klemme_gilt_nur_kurz(alter, stufe):
    """Fragt der Baum nicht gleich nach dem Weg, verfällt die gemeldete Klemme: Sonst
    verweigerte der Knoten irgendwann später einen Plan."""
    knoten = types.SimpleNamespace(_schloss=threading.Lock(),
                                   _klemme=(1, time.monotonic() - alter))
    assert tp.TuerwegPlaner._klemme_stufe(knoten) == stufe


@pytest.mark.parametrize('anlage', [{'annaeherung': True, 'zuruecksetzen': True}],
                         indirect=True)
def test_klemme_zuruecksetzen_statt_warten_dann_versetzt(anlage):
    """Der Ablauf des Baums: Weg ungültig, der Plan scheitert, „versperrt?“ nein (also gleich
    das Freikommen, ohne 3 s zu warten), danach ein versetzter Weg."""
    ziel, pfad, antrieb = _in_der_klemme(anlage)
    vorher = anlage.knoten._etappe['versatz']
    anlage.gueltig(pfad)
    assert anlage.knoten._zaehler['klemmen'] == 0       # der Monitor hält noch nicht lange
    assert anlage.warte(lambda: anlage.gueltig(pfad) is False
                        and anlage.knoten._zaehler['klemmen'] == 1, 6.0)
    durch = anlage.knoten._etappe['hindurch_von']
    assert durch['klemme'][1] == pytest.approx(-0.023, abs=0.004)
    assert 'zusatz' not in durch                        # gilt erst nach der Rückfahrt
    assert anlage.warte(lambda: anlage.rueckzug and anlage.rueckzug[-1]['erlaubt'] is True)
    antwort = anlage.plane(ziel=ziel)
    assert antwort.status == GoalStatus.STATUS_ABORTED
    assert anlage.warte(lambda: anlage.stand[-1]['letzter'] == {'ergebnis': 'klemme'})
    leer = Path()                                       # nach dem Scheitern ist der Weg leer
    anlage.planer.gueltig = False
    assert anlage.gueltig(leer) is True                 # genau einmal
    assert anlage.gueltig(leer) is False
    # nach dem Zurücksetzen: dieselbe Tür, versetzt nach rechts, höchstens bis 1 cm an den Rand
    antrieb.durch = 1.0
    park = durch['park']
    anlage.lage(park[0], park[1] + 0.15, math.pi / 2)
    anlage.scan((park[0], park[1] + 0.15, math.pi / 2), _seiten_des_gangs())
    antwort = _plane_bis(anlage, lambda a: anlage.gueltig(a.result.path) is True, ziel=ziel)
    assert antwort.status == GoalStatus.STATUS_SUCCEEDED
    etappe = anlage.knoten._etappe
    assert etappe['gerade_ende'] and etappe['hindurch_von'] is durch
    assert etappe['versatz'] == pytest.approx(vorher - 0.023, abs=0.008)
    assert etappe['versatz'] >= durch['luecke'][0] + ep.KLEMME_RAND_M - 1e-9
    assert anlage.gueltig(antwort.result.path) is True


@pytest.mark.parametrize('anlage', [{'annaeherung': True, 'zuruecksetzen': True}],
                         indirect=True)
def test_keine_klemme_wenn_er_faehrt_oder_etwas_neues_im_weg_steht(anlage):
    from test_einparken import FEIN, gang, kasten
    _ziel, pfad, antrieb = _in_der_klemme(anlage, durch=1.0)
    time.sleep(2.6)
    anlage.gueltig(pfad)
    assert anlage.knoten._zaehler['klemmen'] == 0       # der Monitor lässt ihn fahren
    # jetzt hält er, aber auf der Strecke steht etwas, das nicht zur Karte gehört
    antrieb.durch = 0.0
    anlage.karten(gang(), kasten(gang(), (2.9, 3.1, 2.3, 2.5)), aufl=FEIN)
    from test_laserbild import strecke
    anlage.scan((3.0 - 0.083, 1.61, math.pi / 2),
                np.vstack([_seiten_des_gangs(), strecke((2.9, 2.3), (3.1, 2.3), 0.01)]))
    time.sleep(2.6)
    assert anlage.gueltig(pfad) is False                # versperrt: warten wie bisher
    assert anlage.knoten._zaehler['klemmen'] == 0 and anlage.knoten._klemme is None


# Rutscht Amadeus an der Schwelle zur Seite, merken es die Räder nicht: Er glaubt sich
# mitten vor der Tür, steht aber daneben. Dann passt die Linie, die der Laser misst, nicht
# mehr durch die Tür der Karte (62 cm: 6 cm Spiel je Seite), und die Zarge steht in der
# Kostenkarte an einer Stelle, an der laut Karte nichts ist (Simulation 23.12.2026).
def _verrutscht(anlage, daneben=0.09, y=1.2):
    """Amadeus auf der geraden Etappe ``daneben`` weiter rechts, als er glaubt (er sieht die
    Tür also so weit links); der Planer findet aus der engen Stelle selbst keinen Weg."""
    from test_einparken import FEIN, gang
    ziel = (3.0, 3.3)
    _park, (px, py, g) = _am_parkpunkt(anlage, ziel)
    anlage.scan((px, py, g), _seiten_des_gangs())
    anlage.plane(ziel=ziel)
    assert anlage.knoten._etappe['linie'] == 'laser'
    zelle = int(round(daneben / FEIN))
    anlage.karten(gang(), np.maximum(gang(), np.roll(gang(), -zelle, axis=1)), aufl=FEIN)
    lage = (3.0, y, math.pi / 2)
    anlage.lage(*lage)
    anlage.scan((3.0 + daneben, y, math.pi / 2), _seiten_des_gangs())
    anlage.planer.versperrt = lambda start, _ziel: start is None or start[1] < 2.0
    return ziel


@pytest.mark.parametrize('anlage', [{'annaeherung': True}], indirect=True)
@pytest.mark.parametrize('daneben', [0.09, -0.16])
def test_auf_der_gemessenen_linie_gilt_der_laser_nicht_die_karte(anlage, daneben):
    ziel = _verrutscht(anlage, daneben)
    antwort = _plane_bis(anlage, lambda _a: anlage.knoten._etappe['versatz'] * daneben > 0,
                         ziel=ziel)
    assert antwort.status == GoalStatus.STATUS_SUCCEEDED
    etappe = anlage.knoten._etappe
    assert etappe['gerade_ende'] and etappe['linie'] == 'laser'
    assert etappe['versatz'] == pytest.approx(daneben, abs=0.012)
    assert punkte(antwort)[-1][0] == pytest.approx(3.0 - daneben, abs=0.02)
    assert anlage.gueltig(antwort.result.path) is True


# Rutscht er mitten in der Tür: Wie weit er noch zur Mitte lenkt, rechnet er mit den
# Laserpunkten nach (einparken.quer_im_durchgang; Lücke hier ±6 cm um die Mitte). Der Rahmen
# endet bei y 2,19; dahinter: test_hinter_dem_rahmen_geradeaus_ohne_neue_messung.
@pytest.mark.parametrize('anlage', [{'annaeherung': True}], indirect=True)
@pytest.mark.parametrize('y, quer, zurueck', [
    (1.95, 0.02, True), (1.95, -0.02, True),       # Zarge neben dem Bug: gegenlenken
    (2.17, 0.05, False), (2.17, -0.05, False)])    # neben dem Heck: fast geradeaus
def test_in_der_tuer_lenkt_er_nur_mit_genug_luft_gegen(anlage, y, quer, zurueck):
    from test_laserbild import strecke
    ziel = (3.0, 3.3)
    _park, (px, py, g) = _am_parkpunkt(anlage, ziel)
    anlage.scan((px, py, g), _seiten_des_gangs())
    anlage.plane(ziel=ziel)
    durch = anlage.knoten._etappe['hindurch_von']
    # noch vor der Tür: zur Mitte
    anlage.lage(3.0 - quer, 1.45, g)
    anlage.scan((3.0 - quer, 1.45, g), _seiten_des_gangs())
    _plane_bis(anlage, lambda _a: True, ziel=ziel)
    assert anlage.knoten._etappe['versatz'] == pytest.approx(0.0, abs=0.012)
    assert durch['tuer_linie'] is None
    lage = (3.0 - quer, y, g)
    anlage.lage(*lage)
    anlage.scan(lage, _seiten_des_gangs())
    antwort = _plane_bis(anlage, lambda _a: durch.get('tuer_linie') is not None, ziel=ziel)
    etappe = anlage.knoten._etappe
    assert etappe['gerade_ende'] and etappe['linie'] == 'laser'
    soll = etappe['versatz']
    if zurueck:                                         # doppelt so weit wie zur Mitte
        hier = _quer(durch, lage)
        assert soll == pytest.approx(hier + 2 * (durch['linie'] - hier), abs=1e-6)
    else:
        assert abs(soll - _quer(durch, lage)) <= 0.0251 and abs(soll) >= 0.024
    assert _quer(durch, punkte(antwort)[-1]) == pytest.approx(soll, abs=0.002)
    assert anlage.gueltig(antwort.result.path) is True
    # fällt die Messung aus, bleibt es dabei
    anlage.scan(lage, strecke((2.69, 1.95), (2.69, 2.2), 0.01))
    assert anlage.warte(lambda: anlage.gueltig(antwort.result.path) is True)
    anlage.plane(ziel=ziel)
    assert anlage.knoten._etappe['linie'] == 'gemerkt'
    assert anlage.knoten._etappe['versatz'] == pytest.approx(soll, abs=1e-6)


@pytest.mark.parametrize('anlage', [{'annaeherung': True}], indirect=True)
@pytest.mark.parametrize('y, neu', [(1.95, True), (1.2, False)])
def test_im_durchgang_schon_ab_1_cm_neu_auf_die_linie(anlage, y, neu):
    """Rutscht er an der Schwelle, merken es die Räder nicht: Die Tür wandert im Laser. In der
    Tür gilt der Weg schon ab 1 cm nicht mehr, davor erst ab 2 cm (der Laser rauscht)."""
    ziel = (3.0, 3.3)
    _park, (px, py, g) = _am_parkpunkt(anlage, ziel)
    anlage.scan((px, py, g), _seiten_des_gangs())
    anlage.plane(ziel=ziel)
    anlage.lage(3.0, y, g)
    anlage.scan((3.0, y, g), _seiten_des_gangs())
    pfad = _plane_bis(anlage, lambda _a: anlage.gueltig(_a.result.path) is True,
                      ziel=ziel).result.path
    vorher = anlage.knoten._zaehler['linie_nachgefuehrt']
    anlage.scan((3.0 + 0.015, y, g), _seiten_des_gangs())       # glaubt sich noch in der Mitte
    if neu:
        assert anlage.warte(lambda: anlage.gueltig(pfad) is False)
        assert anlage.knoten._zaehler['linie_nachgefuehrt'] > vorher
    else:
        time.sleep(0.3)
        assert anlage.gueltig(pfad) is True


@pytest.mark.parametrize('anlage', [{'annaeherung': True}], indirect=True)
def test_im_durchgang_ab_1_cm_auch_wenn_er_nur_einfach_gegenlenkt(anlage, monkeypatch):
    """Reicht die Luft nicht für doppeltes Gegenlenken, wandert die Linie nur um 1,5 cm; auch
    das setzt den Weg in der Tür neu."""
    monkeypatch.setattr(tp.einparken, 'GEGENLENKEN_FAKTOR', 1.0)
    ziel = (3.0, 3.3)
    _park, (px, py, g) = _am_parkpunkt(anlage, ziel)
    anlage.scan((px, py, g), _seiten_des_gangs())
    anlage.plane(ziel=ziel)
    anlage.lage(3.0, 1.95, g)
    anlage.scan((3.0, 1.95, g), _seiten_des_gangs())
    pfad = _plane_bis(anlage, lambda _a: anlage.gueltig(_a.result.path) is True,
                      ziel=ziel).result.path
    anlage.scan((3.0 + 0.015, 1.95, g), _seiten_des_gangs())
    assert anlage.warte(lambda: anlage.gueltig(pfad) is False)


@pytest.mark.parametrize('anlage', [{'annaeherung': True}], indirect=True)
def test_luecke_viel_breiter_als_die_tuer_der_karte_zaehlt_nicht(anlage, monkeypatch):
    """Verdeckt jemand eine Zarge, endet die Lücke erst an der Wand dahinter: keine Messung, es
    gilt die Linie der Karte."""
    monkeypatch.setattr(tp, 'LINIE_FRIST_S', 0.5)
    ziel = (3.0, 3.3)
    _park, (px, py, g) = _am_parkpunkt(anlage, ziel)
    punkte_ = _seiten_des_gangs()
    punkte_[punkte_[:, 0] > 3.0, 0] += 0.14
    anlage.scan((px, py, g), punkte_)
    anlage.plane(ziel=ziel)
    etappe = anlage.knoten._etappe
    assert etappe['gerade_ende'] and etappe['linie'] == 'karte'
    assert etappe['hindurch_von']['messung'] == ep.MESSUNG_BREIT


@pytest.mark.parametrize('anlage', [{'annaeherung': True}], indirect=True)
def test_waende_neben_der_karte_kein_grund_zu_warten(anlage):
    """Liegt die Ortung 12 cm daneben, stehen die Wände in der Kostenkarte an anderer Stelle
    als in der Karte. Das ist kein neues Hindernis; eine Person am Parkpunkt schon."""
    from test_einparken import FEIN, gang, kasten
    versetzt = np.maximum(gang(), np.roll(gang(), -int(round(0.12 / FEIN)), axis=0))
    anlage.karten(gang(), versetzt, aufl=FEIN)
    anlage.lage(3.0, 0.6, math.pi / 2)
    antwort = anlage.plane(ziel=(3.0, 3.3))
    assert antwort.status == GoalStatus.STATUS_SUCCEEDED
    assert anlage.knoten._etappe['park'] is not None and anlage.knoten._zaehler['gewartet'] == 0
    anlage.karten(gang(), kasten(versetzt, (2.7, 3.3, 0.3, 1.8)), aufl=FEIN)
    assert anlage.plane(ziel=(3.0, 3.3)).status == GoalStatus.STATUS_ABORTED
    assert anlage.knoten._zaehler['gewartet'] == 1


@pytest.mark.parametrize('anlage', [{'annaeherung': True}], indirect=True)
def test_gemerkte_linie_gilt_ohne_neue_messung_weiter(anlage):
    from test_einparken import FEIN, gang, kasten
    ziel = _verrutscht(anlage)
    antwort = _plane_bis(anlage, lambda _a: anlage.knoten._etappe['versatz'] > 0.07, ziel=ziel)
    pfad = antwort.result.path
    # der Laser sieht nur noch die linke Seite: keine Messung, die gemerkte Linie gilt weiter
    from test_laserbild import strecke
    anlage.scan((3.09, 1.2, math.pi / 2), strecke((2.69, 1.95), (2.69, 2.2), 0.01))
    assert anlage.gueltig(pfad) is True
    # steht dort eine Person in der Tür (30 cm breit, in Karte und Messung nicht), wartet er
    anlage.karten(gang(), kasten(gang(), (2.75, 3.05, 2.0, 2.25)), aufl=FEIN)
    assert anlage.gueltig(pfad) is False
    assert anlage.plane(ziel=ziel).status == GoalStatus.STATUS_ABORTED


@pytest.mark.parametrize('anlage', [{'annaeherung': True}], indirect=True)
def test_hinter_der_tuer_steht_etwas_neues_dann_nicht_weiter(anlage):
    from test_einparken import FEIN, gang, kasten
    ziel = _verrutscht(anlage)
    antwort = _plane_bis(anlage, lambda _a: anlage.knoten._etappe['versatz'] > 0.07, ziel=ziel)
    pfad = antwort.result.path
    ende = punkte(antwort)[-1][1]
    # hinter dem vermessenen Durchgang: Die Messung sieht es nicht, die Kostenkarte schon
    anlage.karten(gang(), kasten(gang(), (2.8, 3.1, ende - 0.1, ende + 0.1)), aufl=FEIN)
    assert anlage.gueltig(pfad) is False


@pytest.mark.parametrize('anlage', [{'annaeherung': True, 'zuruecksetzen': True}],
                         indirect=True)
def test_klemme_auch_wenn_die_ortung_daneben_liegt(anlage):
    """Die Zarge, an der er hängt, sieht wegen der Ortung wie ein neues Hindernis aus; sie
    ist trotzdem keins."""
    ziel = _verrutscht(anlage, y=1.61)
    antwort = _plane_bis(anlage, lambda _a: anlage.knoten._etappe['versatz'] > 0.07, ziel=ziel)
    pfad = antwort.result.path
    Antrieb(anlage, 0.0)
    assert anlage.warte(lambda: anlage.gueltig(pfad) is False
                        and anlage.knoten._zaehler['klemmen'] == 1, 6.0)


@pytest.mark.parametrize('anlage', [{'annaeherung': True, 'zuruecksetzen': True}],
                         indirect=True)
def test_klemme_auch_nach_einem_haltepunkt(anlage, monkeypatch):
    """Die Etappe ab einem Haltepunkt kennt keine Mittellinie (kein mitte_karte)."""
    from test_einparken import FEIN, gang
    anlage.karten(gang(), aufl=FEIN)
    lage = (3.0, 1.6, math.pi / 2)
    anlage.lage(*lage)
    monkeypatch.setattr(anlage.knoten._monitor_halt, 'haelt', lambda _t: True)
    karte, kosten, grund = anlage.knoten._gitter('map')
    durch = {'mitte': (3.0, 2.1), 'achse': (0.0, 1.0), 'hinter': (3.0, 2.6), 'breite': 0.62}
    etappe = {'ziel': (3.0, 3.3), 'ende': (3.0, 2.6), 'gerade_ende': True, 'hindurch_von': durch}
    assert grund is None and anlage.knoten._klemmt(etappe, lage, karte, kosten) is True
    assert durch['klemme'][0] == pytest.approx(-0.5) and anlage.knoten._klemme_stufe() == 1
    anlage.knoten._klemme_uebernehmen(durch, (3.0, 1.5, math.pi / 2))
    assert durch['klemme'] is None


@pytest.mark.parametrize('anlage', [{'annaeherung': True}], indirect=True)
def test_ohne_zuruecksetzen_keine_klemme(anlage):
    ziel, pfad, _antrieb = _in_der_klemme(anlage)
    time.sleep(2.6)
    anlage.gueltig(pfad)
    assert anlage.knoten._zaehler['klemmen'] == 0
    assert anlage.rueckzug == []                        # fragt auch niemanden danach
    assert anlage.plane(ziel=ziel).status == GoalStatus.STATUS_SUCCEEDED


@pytest.mark.parametrize('anlage', [{'annaeherung': True, 'zuruecksetzen': True}],
                         indirect=True)
def test_versatz_waechst_je_klemme_hoechstens_bis_8_cm(anlage, monkeypatch):
    _ziel, pfad, _antrieb = _in_der_klemme(anlage)
    monkeypatch.setattr(ep, 'klemme_versatz', lambda _p: -0.03)
    durch = anlage.knoten._etappe['hindurch_von']
    hier = anlage.knoten._roboterlage('map')
    erreicht = []
    for k in range(4):
        assert anlage.warte(lambda: anlage.gueltig(pfad) is False
                            and anlage.knoten._zaehler['klemmen'] == k + 1, 6.0)
        # steht er noch, oder kam er kaum zurück, gilt der Versatz nicht
        for weg in (0.0, tp.KLEMME_ZURUECK_M - 0.005):
            anlage.knoten._klemme_uebernehmen(durch, (hier[0], hier[1] - weg, hier[2]))
            assert round(durch.get('zusatz', 0.0), 3) == (erreicht[-1] if erreicht else 0.0)
        for _ in range(2):                              # und je Klemme nur einmal
            anlage.knoten._klemme_uebernehmen(
                durch, (hier[0], hier[1] - tp.KLEMME_ZURUECK_M - 0.005, hier[2]))
        erreicht.append(round(durch['zusatz'], 3))
        anlage.knoten._klemme_setzen(None)
    assert erreicht == [-0.03, -0.06, -0.08, -0.08]
    # eine gemeldete Klemme verfällt
    anlage.knoten._klemme = (1, time.monotonic() - tp.KLEMME_FRIST_S - 0.1)
    assert anlage.knoten._klemme_stufe() == 0


# --- Jemand in der Tür (KONZEPT 10.44): warten, nicht darauf zufahren und nicht zurück ------

def _jemand_an_der_zarge(breit):
    """Die Laibungen des Gangs und jemand, ``breit`` von links in die Tür hinein."""
    from test_laserbild import strecke
    return np.vstack([_seiten_des_gangs(),
                      strecke((2.69, 2.05), (2.69 + breit, 2.05), 0.01),
                      strecke((2.69 + breit, 2.05), (2.69 + breit, 2.2), 0.01)])


@pytest.mark.parametrize('anlage', [{'annaeherung': True, 'zuruecksetzen': True}],
                         indirect=True)
@pytest.mark.parametrize('breit', [0.10, 0.25])
def test_jemand_an_der_zarge_dann_wartet_er(anlage, breit, monkeypatch):
    """Dicht an der Zarge ist eine Person in der Kostenkarte nicht von der Wand zu
    unterscheiden; die gemessene Breite der Tür zeigt sie (10 cm: er passte noch knapp
    hindurch, 25 cm: gar nicht mehr)."""
    ziel = (3.0, 3.3)
    _park, (px, py, g) = _am_parkpunkt(anlage, ziel)
    anlage.scan((px, py, g), _seiten_des_gangs())
    antwort = anlage.plane(ziel=ziel)
    pfad = antwort.result.path
    assert anlage.knoten._etappe['linie'] == 'laser' and anlage.gueltig(pfad) is True
    durch = anlage.knoten._etappe['hindurch_von']
    anlage.scan((px, py, g), _jemand_an_der_zarge(breit))
    assert anlage.warte(lambda: anlage.gueltig(pfad) is False)
    assert durch['lichte'].schmaler is True
    assert anlage.plane(ziel=ziel).status == GoalStatus.STATUS_ABORTED
    assert anlage.warte(lambda: anlage.stand[-1]['letzter'].get('grund') == tp.GRUND_ENGE_TUER)
    nicht = {'schema': tp.RUECKZUG_SCHEMA, 'erlaubt': False, 'grund': 'etwas Neues vor ihm'}
    assert anlage.warte(lambda: anlage.rueckzug[-1] == nicht)
    # passt er noch hindurch, gilt nach LICHTE_FRIST_S die Tür, wie sie jetzt ist, sonst nie
    monkeypatch.setattr(ep, 'LICHTE_FRIST_S', 0.5)
    time.sleep(0.6)
    if breit > 0.12:
        for _ in range(3):
            assert anlage.plane(ziel=ziel).status == GoalStatus.STATUS_ABORTED
        return
    antwort = _plane_bis(anlage, lambda _a: not durch['lichte'].schmaler, ziel=ziel)
    assert antwort.status == GoalStatus.STATUS_SUCCEEDED
    assert anlage.knoten._etappe['linie'] == 'laser'
    # hält ihn dann der Kollisionsmonitor an, ist das keine Klemme, und zurück geht er nicht
    monkeypatch.setattr(anlage.knoten._monitor_halt, 'haelt', lambda _t: True)
    n = len(anlage.rueckzug)
    assert anlage.gueltig(antwort.result.path) is True
    assert anlage.knoten._zaehler['klemmen'] == 0
    assert anlage.warte(lambda: len(anlage.rueckzug) > n and anlage.rueckzug[-1] == nicht)


@pytest.mark.parametrize('anlage', [{'annaeherung': True}], indirect=True)
def test_wer_schon_in_der_tuer_steht_faellt_auch_auf(anlage, monkeypatch):
    monkeypatch.setattr(tp, 'LINIE_FRIST_S', 0.5)
    ziel = (3.0, 3.3)
    _park, (px, py, g) = _am_parkpunkt(anlage, ziel)
    anlage.scan((px, py, g), _jemand_an_der_zarge(0.10))
    assert anlage.plane(ziel=ziel).status == GoalStatus.STATUS_ABORTED
    assert anlage.warte(lambda: anlage.stand[-1]['letzter'].get('grund') == tp.GRUND_ENGE_TUER)
    anlage.scan((px, py, g), _seiten_des_gangs())
    assert _plane_bis(anlage, lambda _a: True, ziel=ziel).status == GoalStatus.STATUS_SUCCEEDED


@pytest.mark.parametrize('anlage', [{'annaeherung': True}], indirect=True)
def test_versperrt_jemand_die_tuer_von_anfang_an_wartet_er(anlage, monkeypatch):
    """Es bleibt keine Lücke, also gibt es keine gemessene Linie. Auf die Linie der Karte
    weicht er dann nicht aus, auch wenn die Kostenkarte die Person noch nicht zeigt."""
    monkeypatch.setattr(tp, 'LINIE_FRIST_S', 0.5)
    ziel = (3.0, 3.3)
    _park, (px, py, g) = _am_parkpunkt(anlage, ziel)
    anlage.scan((px, py, g), _jemand_an_der_zarge(0.25))
    assert anlage.plane(ziel=ziel).status == GoalStatus.STATUS_ABORTED
    assert anlage.warte(lambda: anlage.stand[-1]['letzter'].get('grund') == tp.GRUND_ENGE_TUER)
    anlage.scan((px, py, g), _seiten_des_gangs())                # die Person geht weg
    antwort = _plane_bis(anlage, lambda _a: True, ziel=ziel)
    assert antwort.status == GoalStatus.STATUS_SUCCEEDED
    assert anlage.knoten._etappe['linie'] == 'laser'


@pytest.mark.parametrize('anlage', [{'annaeherung': True}], indirect=True)
def test_die_messung_nimmt_die_lage_zum_zeitpunkt_des_scans(anlage):
    """Er dreht mit 0,2 rad/s, und der letzte Scan ist 0,3 s alt: Mit der jetzigen Lage läge
    die Tür 90 cm voraus über 5 cm daneben."""
    ziel = (3.0, 3.3)
    _park, (px, py, g) = _am_parkpunkt(anlage, ziel)
    anlage.scan((px, py, g), _seiten_des_gangs())
    anlage.plane(ziel=ziel)
    durch = anlage.knoten._etappe['hindurch_von']
    mitte = anlage.knoten._gerade_linie(durch, (px, py, g))[0]
    alt = anlage._scan
    anlage._scan = None                                 # kein neuer Scan mehr
    time.sleep(0.15)                                    # Lagen (20 Hz) auch nach dem letzten
    anlage.lage(px, py, g + 0.06)
    assert anlage.knoten._scan[1].header.stamp == alt.header.stamp
    assert anlage.knoten._gerade_linie(durch, (px, py, g + 0.06)) == (
        pytest.approx(mitte, abs=0.012), 'laser')


@pytest.mark.parametrize('anlage', [{'annaeherung': True}], indirect=True)
def test_jemand_vor_der_tuer_dann_faehrt_er_nicht_darauf_zu(anlage):
    """Eine Person zwischen Amadeus und der Tür: Der Laser misst dahinter vielleicht noch
    eine Lücke; die Kostenkarte zeigt sie."""
    from test_einparken import FEIN, gang, kasten
    ziel = (3.0, 3.3)
    _park, (px, py, g) = _am_parkpunkt(anlage, ziel)
    anlage.scan((px, py, g), _seiten_des_gangs())
    pfad = anlage.plane(ziel=ziel).result.path
    assert anlage.gueltig(pfad) is True
    anlage.karten(gang(), kasten(gang(), (2.9, 3.1, 1.55, 1.7)), aufl=FEIN)
    assert anlage.gueltig(pfad) is False
    assert anlage.plane(ziel=ziel).status == GoalStatus.STATUS_ABORTED
    anlage.karten(gang(), aufl=FEIN)
    assert anlage.plane(ziel=ziel).status == GoalStatus.STATUS_SUCCEEDED


@pytest.mark.parametrize('anlage', [{'annaeherung': True, 'zuruecksetzen': True}],
                         indirect=True)
def test_erlaubnis_zum_zuruecksetzen_nur_an_der_engen_tuer(anlage):
    from test_einparken import FEIN, gang, kasten
    ziel = (3.0, 3.3)

    def erlaubt(lage, d_kosten=None):
        anlage.lage(*lage)
        if d_kosten is not None:
            anlage.karten(gang(), d_kosten, aufl=FEIN)
        assert anlage.warte(lambda: anlage.knoten._roboterlage('map')[:2]
                            == pytest.approx(lage[:2], abs=0.005))
        n = len(anlage.rueckzug)
        anlage.gueltig(Path())                          # ohne Rahmen: die Karte
        assert anlage.warte(lambda: len(anlage.rueckzug) > n)
        assert set(anlage.rueckzug[-1]) == {'schema', 'erlaubt', 'grund'}
        return anlage.rueckzug[-1]['erlaubt'], anlage.rueckzug[-1]['grund']

    g = math.pi / 2
    anlage.gueltig(Path())
    assert anlage.warte(lambda: anlage.rueckzug and anlage.rueckzug[-1]['erlaubt'] is False)
    _park, lage = _am_parkpunkt(anlage, ziel)           # ein Weg durch die enge Tür (62 cm)
    assert erlaubt(lage) == (True, '')
    assert erlaubt((3.0, 2.0, g)) == (True, '')         # in ihr
    assert erlaubt((3.0, 0.4, g)) == (False, 'keine enge Tür')
    assert erlaubt((3.6, 1.6, g)) == (False, 'keine enge Tür')
    # vor ihm steht etwas, das nicht zur Karte gehört; neben oder hinter ihm stört es nicht
    assert erlaubt((3.0, 1.5, g), kasten(gang(), (2.9, 3.1, 1.95, 2.15))) == (
        False, 'etwas Neues vor ihm')
    assert erlaubt((3.0, 1.5, g), kasten(gang(), (2.9, 3.1, 0.8, 1.0))) == (True, '')
    # eine breitere Tür: nur, während er gerade durch sie fährt
    anlage.knoten._befund = [dict(e, breite_m=ep.NUR_GERADE_M) for e in anlage.knoten._befund]
    assert erlaubt((3.0, 1.5, g)) == (False, 'keine enge Tür')
    anlage.knoten._etappe = {
        'gerade_ende': True, 'ziel': ziel, 'park': None, 'ende': (3.0, 2.6), 'gier_achse': g,
        'punkte': 99, 'rahmen': 'map',
        'hindurch_von': {'mitte': (3.0, 2.1), 'achse': (0.0, 1.0)}}
    assert erlaubt((3.0, 1.5, g)) == (True, '')
    anlage.knoten._etappe = None
    assert erlaubt((3.0, 1.5, g)) == (False, 'keine enge Tür')

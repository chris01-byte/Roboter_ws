"""Knoten tuerweg_planer (KONZEPT 10.31) gegen einen nachgestellten Planer.

Der nachgestellte Planer liefert eine gerade Strecke vom Start (oder von einer
festen „jetzigen Lage“) zum Ziel. Raster wie in test_tuerweg.py: erfunden."""
import json
import math
import sys
import threading
import time
from pathlib import Path as Pfad
from types import SimpleNamespace

import numpy as np
import pytest

sys.path.insert(0, str(Pfad(__file__).resolve().parents[1]))
sys.path.insert(0, str(Pfad(__file__).resolve().parent))

rclpy = pytest.importorskip('rclpy')
pytest.importorskip('nav2_msgs')

from action_msgs.msg import GoalStatus  # noqa: E402
from nav2_msgs.action import ComputePathToPose  # noqa: E402
from nav_msgs.msg import OccupancyGrid, Path  # noqa: E402
from rclpy.action import ActionClient, ActionServer, CancelResponse  # noqa: E402
from rclpy.callback_groups import ReentrantCallbackGroup  # noqa: E402
from rclpy.executors import MultiThreadedExecutor  # noqa: E402
from rclpy.node import Node  # noqa: E402
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy  # noqa: E402
from std_msgs.msg import String  # noqa: E402

from robot_navigation import tuerweg as tw  # noqa: E402
from robot_navigation import tuerweg_planer as tp  # noqa: E402
from test_tuerweg import AUFL, setze, wand_mit_tuer  # noqa: E402

JETZT = (1.2, 0.5)                      # „jetzige Lage“ des nachgestellten Planers
ZIEL = (1.5, 3.5)
FEST = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE,
                  durability=DurabilityPolicy.TRANSIENT_LOCAL)


# --- Hilfen ohne ROS-Graph ---------------------------------------------------

def test_gitter_aus_nachricht_uebernimmt_ursprung_und_schwelle():
    n = SimpleNamespace(data=[0, 64, 65, -1], info=SimpleNamespace(
        width=2, height=2, resolution=0.1,
        origin=SimpleNamespace(position=SimpleNamespace(x=-1.0, y=2.0))))
    g = tp.gitter_aus_nachricht(n)
    assert g.aufl == 0.1 and (g.ox, g.oy) == (-1.0, 2.0)
    assert not g.belegt_bei(-0.85, 2.05)             # 64
    assert g.belegt_bei(-0.95, 2.15) and g.belegt_bei(-0.85, 2.15)       # 65, unbekannt
    k = tp.gitter_aus_nachricht(n, belegt_ab=tw.KOSTEN_HINDERNIS)
    assert not k.belegt_bei(-0.95, 2.15)             # 65 ist in der Kostenkarte kein Hindernis


def test_gier_entlang_folgt_dem_weg():
    g = tp.gier_entlang([(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)])
    assert g[0] == pytest.approx(0.0) and g[-1] == pytest.approx(math.pi)
    assert g[1] == pytest.approx(math.pi / 4) and g[2] == pytest.approx(3 * math.pi / 4)
    assert tp.gier_entlang([(0.0, 0.0)]) == [0.0]


class Zukunft:
    def __init__(self):
        self.fertig, self.rueckrufe = False, []

    def add_done_callback(self, r):
        self.rueckrufe.append(r)

    def done(self):
        return self.fertig

    def erledigen(self):
        self.fertig = True
        for r in self.rueckrufe:
            r(self)


def test_befund_text():
    assert tp.befund_text([]) == 'keine Engstelle auf dem Weg'
    assert tp.befund_text([{'breite_m': 0.695, 'vor': [0, 0], 'hinter': [0, 1]},
                           {'breite_m': 0.66, 'bleibt': tw.GRUND_NAH}]) == (
        f'0,69 m gerade; 0,66 m {tw.GRUND_NAH}')


def test_warte_auf_fertig_frist_und_abbruch():
    z = Zukunft()
    threading.Timer(0.05, z.erledigen).start()
    assert tp.warte_auf(z, 2.0, takt_s=0.01)
    assert len(z.rueckrufe) == 1                      # ein Rückruf, nicht einer je Takt
    t0 = time.monotonic()
    assert not tp.warte_auf(Zukunft(), 0.1, takt_s=0.01)
    assert 0.09 <= time.monotonic() - t0 < 0.5
    t0 = time.monotonic()
    assert not tp.warte_auf(Zukunft(), 5.0, abbruch=lambda: True, takt_s=0.01)
    assert time.monotonic() - t0 < 0.5
    schon = Zukunft()
    schon.fertig = True                               # fertig, aber ohne Rückruf
    assert tp.warte_auf(schon, 0.5, takt_s=0.01)


# --- Knoten im ROS-Graph -------------------------------------------------------

def raster_nachricht(d, rahmen='map', aufl=AUFL):
    n = OccupancyGrid()
    n.header.frame_id = rahmen
    n.info.resolution = aufl
    n.info.width, n.info.height = d.shape[1], d.shape[0]
    n.data = [int(v) for v in np.asarray(d, dtype=np.int8).ravel()]
    return n


class PlanerNachgestellt(Node):
    """Gerade Strecke vom Start zum Ziel. Schalter für die Fehlerfälle."""

    def __init__(self):
        super().__init__('planer_nachgestellt')
        self.aufrufe = []                 # (Start oder None, Ziel) je Aufruf
        self.scheitern_ab = None          # ab diesem Aufruf (0 = erster) abbrechen
        self.scheitern_mit_weg = False    # beim Abbrechen trotzdem einen Weg mitgeben
        self.dauer_s = 0.0
        self.rahmen = 'map'
        self.abgebrochen = 0
        self.server = ActionServer(
            self, ComputePathToPose, tp.PLANER_AKTION, execute_callback=self._ausfuehren,
            callback_group=ReentrantCallbackGroup(),
            cancel_callback=lambda _g: CancelResponse.ACCEPT)

    def _ausfuehren(self, auftrag):
        a = auftrag.request
        start = (a.start.pose.position.x, a.start.pose.position.y) if a.use_start else None
        ziel = (a.goal.pose.position.x, a.goal.pose.position.y)
        nummer = len(self.aufrufe)
        self.aufrufe.append((start, ziel))
        ende = time.monotonic() + self.dauer_s
        while time.monotonic() < ende:
            if auftrag.is_cancel_requested:
                self.abgebrochen += 1
                auftrag.canceled()
                return ComputePathToPose.Result()
            time.sleep(0.01)
        ergebnis = ComputePathToPose.Result()
        pfad = Path()
        pfad.header.frame_id = self.rahmen
        for xy in tw.gerade(start or JETZT, ziel):
            pfad.poses.append(tp.lage(xy, self.rahmen, pfad.header.stamp))
        if self.scheitern_ab is not None and nummer >= self.scheitern_ab:
            if self.scheitern_mit_weg:
                ergebnis.path = pfad
            auftrag.abort()
            return ergebnis
        ergebnis.path = pfad
        auftrag.succeed()
        return ergebnis


class Anlage:
    def __init__(self, mit_planer=True):
        self.knoten = tp.TuerwegPlaner()
        self.planer = PlanerNachgestellt() if mit_planer else Node('kein_planer')
        self.hilfe = Node('pruefer')
        self.karte_pub = self.hilfe.create_publisher(OccupancyGrid, tp.KARTE_THEMA, FEST)
        self.kosten_pub = self.hilfe.create_publisher(OccupancyGrid, tp.KOSTENKARTE_THEMA, FEST)
        self.stand = []
        self.hilfe.create_subscription(String, tp.STAND_THEMA,
                                       lambda m: self.stand.append(json.loads(m.data)), FEST)
        self.kunde = ActionClient(self.hilfe, ComputePathToPose, tp.AKTION)
        self.ausf = MultiThreadedExecutor(num_threads=6)
        for n in (self.knoten, self.planer, self.hilfe):
            self.ausf.add_node(n)
        self.faden = threading.Thread(target=self.ausf.spin, daemon=True)
        self.faden.start()

    def verbunden(self):
        """Haben sich Kunde, Knoten und Planer gefunden (DDS)? Unter hoher Last manchmal
        nicht. Danach gelten sie als da (Reste der vorigen Tests zählen bei DDS noch mit)."""
        warten = (self.kunde, self.knoten._planer)
        if not all(k.wait_for_server(timeout_sec=10.0) for k in warten):
            return False
        for k in warten:
            k.wait_for_server = lambda timeout_sec=None: True
        return True

    def warte(self, bedingung, frist_s=10.0):
        ende = time.monotonic() + frist_s
        while time.monotonic() < ende:
            if bedingung():
                return True
            time.sleep(0.02)
        return False

    def karten(self, d_karte=None, d_kosten=None, rahmen_kosten='map'):
        if d_karte is not None:
            self.karte_pub.publish(raster_nachricht(d_karte))
            assert self.warte(lambda: self.knoten._karte is not None)
        if d_kosten is not None:
            vorher = self.knoten._kosten_zeit
            self.kosten_pub.publish(raster_nachricht(d_kosten, rahmen_kosten))
            assert self.warte(lambda: self.knoten._kosten_zeit not in (None, vorher))

    def plane(self, ziel=ZIEL, start=None, gier_ziel=0.7, abbrechen_nach_s=None):
        g = ComputePathToPose.Goal()
        g.goal = tp.lage(ziel, 'map', self.hilfe.get_clock().now().to_msg(), gier_ziel)
        g.planner_id = 'GridBased'
        if start is not None:
            g.start, g.use_start = tp.lage(start, 'map', g.goal.header.stamp), True
        senden = self.kunde.send_goal_async(g)
        assert self.warte(senden.done)
        griff = senden.result()
        assert griff.accepted
        if abbrechen_nach_s is not None:
            time.sleep(abbrechen_nach_s)
            griff.cancel_goal_async()
        ergebnis = griff.get_result_async()
        assert self.warte(ergebnis.done, 20.0)
        return ergebnis.result()

    def ende(self):
        self.ausf.shutdown()
        for n in (self.knoten, self.planer, self.hilfe):
            n.destroy_node()


@pytest.fixture
def anlage(request):
    # Unter hoher Last finden sich die Knoten manchmal nicht; das ist nicht, was hier geprüft
    # wird: dann neu aufbauen, höchstens dreimal. Aufgeräumt wird immer, sonst scheiterte jeder
    # folgende Test an rclpy.init().
    for versuch in range(3):
        rclpy.init()
        a = None
        try:
            a = Anlage(mit_planer=getattr(request, 'param', True))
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


def test_ohne_karte_geht_der_weg_des_planers_weiter(anlage):
    antwort = anlage.plane()
    assert antwort.status == GoalStatus.STATUS_SUCCEEDED
    assert punkte(antwort) == pytest.approx(tw.gerade(JETZT, ZIEL))
    assert anlage.warte(lambda: anlage.stand and anlage.stand[-1]['plaene'] == 1)
    letzter = anlage.stand[-1]
    assert letzter['schema'] == tp.SCHEMA and letzter['mit_tuerweg'] == 0
    assert letzter['letzter'] == {'ergebnis': 'planer', 'grund': tp.GRUND_OHNE_KARTE}
    assert anlage.planer.aufrufe == [(None, pytest.approx(ZIEL))]


def test_ohne_kostenkarte_geht_der_weg_des_planers_weiter(anlage):
    anlage.karten(d_karte=wand_mit_tuer())
    antwort = anlage.plane()
    assert punkte(antwort) == pytest.approx(tw.gerade(JETZT, ZIEL))
    assert anlage.warte(lambda: anlage.stand[-1]['plaene'] == 1)
    assert anlage.stand[-1]['letzter']['grund'] == tp.GRUND_OHNE_KOSTENKARTE


def test_tuerweg_mittig_und_gerade_durch_die_tuer(anlage):
    d = wand_mit_tuer()                              # Tür x 1,0..1,7, Wand y 2,0..2,2
    anlage.karten(d_karte=d, d_kosten=d)
    antwort = anlage.plane(gier_ziel=0.7)
    assert antwort.status == GoalStatus.STATUS_SUCCEEDED
    p = punkte(antwort)
    # in der Tür und 0,25 m davor und dahinter auf der Achse x = 1,35
    in_der_tuer = [q for q in p if 1.75 <= q[1] <= 2.45]
    assert len(in_der_tuer) >= 10
    assert all(q[0] == pytest.approx(1.35, abs=0.03) for q in in_der_tuer)
    assert p[0] == pytest.approx(JETZT) and p[-1] == pytest.approx(ZIEL)
    # drei Aufrufe: ganzer Weg, bis davor, ab dahinter
    aufrufe = anlage.planer.aufrufe
    assert len(aufrufe) == 3 and aufrufe[0][0] is None and aufrufe[1][0] is None
    vor, hinter = aufrufe[1][1], aufrufe[2][0]
    assert vor[0] == pytest.approx(1.35, abs=0.03) and vor[1] < 1.75
    assert hinter[0] == pytest.approx(1.35, abs=0.03) and hinter[1] > 2.45
    assert aufrufe[2][1] == pytest.approx(ZIEL)
    # keine doppelten Punkte an den Nähten, Blickrichtung längs des Wegs, Ziel wie verlangt
    schritte = [math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(p, p[1:])]
    assert min(schritte) > 1e-6 and max(schritte) <= tw.SCHRITT_M + 1e-6
    lagen = antwort.result.path.poses
    mitte = next(q for q in lagen if 2.05 <= q.pose.position.y <= 2.15)
    gier = 2 * math.atan2(mitte.pose.orientation.z, mitte.pose.orientation.w)
    assert gier == pytest.approx(math.pi / 2, abs=0.05)
    gier_ende = 2 * math.atan2(lagen[-1].pose.orientation.z, lagen[-1].pose.orientation.w)
    assert gier_ende == pytest.approx(0.7, abs=1e-6)
    assert antwort.result.path.header.frame_id == 'map'
    assert anlage.warte(lambda: anlage.stand[-1]['mit_tuerweg'] == 1)
    letzter = anlage.stand[-1]['letzter']
    assert letzter['ergebnis'] == 'tuerweg' and len(letzter['engstellen']) == 1
    assert letzter['engstellen'][0]['breite_m'] == pytest.approx(0.70, abs=0.05)


def test_start_aus_der_anfrage_geht_an_den_planer(anlage):
    d = wand_mit_tuer()
    anlage.karten(d_karte=d, d_kosten=d)
    start = (1.6, 0.6)
    antwort = anlage.plane(start=start)
    assert punkte(antwort)[0] == pytest.approx(start)
    aufrufe = anlage.planer.aufrufe
    assert aufrufe[0][0] == pytest.approx(start) and aufrufe[1][0] == pytest.approx(start)


def test_planer_scheitert_dann_scheitert_die_aktion(anlage):
    d = wand_mit_tuer()
    anlage.karten(d_karte=d, d_kosten=d)
    anlage.planer.scheitern_ab = 0
    antwort = anlage.plane()
    assert antwort.status == GoalStatus.STATUS_ABORTED
    assert not antwort.result.path.poses
    assert anlage.warte(lambda: anlage.stand[-1]['planer_gescheitert'] == 1)
    assert anlage.stand[-1]['letzter'] == {'ergebnis': 'planer_gescheitert'}
    assert len(anlage.planer.aufrufe) == 1


def test_gescheitert_zaehlt_auch_mit_weg(anlage):
    """Nur der Status „gelungen“ zählt, nicht ein mitgegebener Weg."""
    d = wand_mit_tuer()
    anlage.karten(d_karte=d, d_kosten=d)
    anlage.planer.scheitern_ab = 0
    anlage.planer.scheitern_mit_weg = True
    antwort = anlage.plane()
    assert antwort.status == GoalStatus.STATUS_ABORTED
    assert anlage.warte(lambda: anlage.stand[-1]['planer_gescheitert'] == 1)


def test_teilplan_scheitert_dann_weg_des_planers(anlage):
    d = wand_mit_tuer()
    anlage.karten(d_karte=d, d_kosten=d)
    anlage.planer.scheitern_ab = 2                   # der Teilplan ab „dahinter“
    antwort = anlage.plane()
    assert antwort.status == GoalStatus.STATUS_SUCCEEDED
    assert punkte(antwort) == pytest.approx(tw.gerade(JETZT, ZIEL))
    assert anlage.warte(lambda: anlage.stand[-1]['plaene'] == 1)
    assert anlage.stand[-1]['letzter']['grund'] == tp.GRUND_TEILPLAN
    assert anlage.stand[-1]['mit_tuerweg'] == 0


def test_neues_hindernis_in_der_tuer_dann_weg_des_planers(anlage):
    d = wand_mit_tuer()
    k = d.copy()
    setze(k, 1.25, 1.3, 2.3, 2.35, 100)
    anlage.karten(d_karte=d, d_kosten=k)
    antwort = anlage.plane()
    assert punkte(antwort) == pytest.approx(tw.gerade(JETZT, ZIEL))
    assert anlage.warte(lambda: anlage.stand[-1]['plaene'] == 1)
    letzter = anlage.stand[-1]['letzter']
    assert letzter['grund'] == tp.GRUND_KEINE
    assert letzter['engstellen'][0]['bleibt'] == tw.GRUND_BELEGT
    assert len(anlage.planer.aufrufe) == 1


def test_hindernis_nur_im_laser_macht_keine_tuer(anlage):
    frei = np.zeros_like(wand_mit_tuer())
    setze(frei, 0.0, 0.1, 0.0, 4.0, 100)             # nur eine Wand links
    k = frei.copy()
    setze(k, 1.6, 1.9, 1.8, 2.1, 100)                # Kiste: Lücke zur Wand
    anlage.karten(d_karte=frei, d_kosten=k)
    antwort = anlage.plane()
    assert punkte(antwort) == pytest.approx(tw.gerade(JETZT, ZIEL))
    assert anlage.warte(lambda: anlage.stand[-1]['plaene'] == 1)
    assert anlage.stand[-1]['letzter'] == {'ergebnis': 'planer', 'grund': tp.GRUND_KEINE,
                                           'engstellen': []}


def test_veraltete_kostenkarte_dann_weg_des_planers(anlage, monkeypatch):
    d = wand_mit_tuer()
    anlage.karten(d_karte=d, d_kosten=d)
    monkeypatch.setattr(tp, 'KOSTENKARTE_ALTER_MAX_S', 0.2)
    time.sleep(0.4)
    antwort = anlage.plane()
    assert punkte(antwort) == pytest.approx(tw.gerade(JETZT, ZIEL))
    assert anlage.warte(lambda: anlage.stand[-1]['plaene'] == 1)
    assert anlage.stand[-1]['letzter']['grund'] == tp.GRUND_KOSTENKARTE_ALT
    # eine frische Kostenkarte gilt wieder
    anlage.karten(d_kosten=d)
    anlage.plane()
    assert anlage.warte(lambda: anlage.stand[-1]['mit_tuerweg'] == 1)


def test_anderer_rahmen_dann_weg_des_planers(anlage):
    d = wand_mit_tuer()
    anlage.karten(d_karte=d, d_kosten=d, rahmen_kosten='odom')
    antwort = anlage.plane()
    assert punkte(antwort) == pytest.approx(tw.gerade(JETZT, ZIEL))
    assert anlage.warte(lambda: anlage.stand[-1]['plaene'] == 1)
    assert anlage.stand[-1]['letzter']['grund'] == tp.GRUND_RAHMEN


def test_fehler_in_der_regel_dann_weg_des_planers(anlage, monkeypatch):
    d = wand_mit_tuer()
    anlage.karten(d_karte=d, d_kosten=d)

    def kaputt(*_a, **_k):
        raise ValueError('erfunden')
    monkeypatch.setattr(tp.tuerweg, 'tuerweg_plan', kaputt)
    antwort = anlage.plane()
    assert antwort.status == GoalStatus.STATUS_SUCCEEDED
    assert punkte(antwort) == pytest.approx(tw.gerade(JETZT, ZIEL))
    assert anlage.warte(lambda: anlage.stand[-1]['plaene'] == 1)
    assert anlage.stand[-1]['letzter']['grund'] == tp.GRUND_REGEL


def test_umweg_zu_lang_dann_weg_des_planers(anlage, monkeypatch):
    d = wand_mit_tuer()
    anlage.karten(d_karte=d, d_kosten=d)
    monkeypatch.setattr(tp.tuerweg, 'umweg_zulaessig', lambda _a, _b: False)
    antwort = anlage.plane()
    assert punkte(antwort) == pytest.approx(tw.gerade(JETZT, ZIEL))
    assert anlage.warte(lambda: anlage.stand[-1]['plaene'] == 1)
    assert anlage.stand[-1]['letzter']['grund'] == tp.GRUND_UMWEG


def test_planer_ueber_der_frist_scheitert_und_wird_abgebrochen(anlage, monkeypatch):
    monkeypatch.setattr(tp, 'PLANER_FRIST_S', 0.3)
    anlage.planer.dauer_s = 3.0
    t0 = time.monotonic()
    antwort = anlage.plane()
    assert antwort.status == GoalStatus.STATUS_ABORTED
    assert time.monotonic() - t0 < 2.5
    assert anlage.warte(lambda: anlage.planer.abgebrochen == 1)


def test_abbruch_der_anfrage_bricht_auch_den_planer_ab(anlage):
    anlage.planer.dauer_s = 3.0
    t0 = time.monotonic()
    antwort = anlage.plane(abbrechen_nach_s=0.3)
    assert antwort.status == GoalStatus.STATUS_CANCELED
    assert time.monotonic() - t0 < 2.5
    assert anlage.warte(lambda: anlage.planer.abgebrochen == 1)


@pytest.mark.parametrize('anlage', [False], indirect=True)
def test_planer_nicht_da_scheitert_die_aktion(anlage, monkeypatch):
    monkeypatch.setattr(tp, 'PLANER_DA_FRIST_S', 0.3)
    antwort = anlage.plane()
    assert antwort.status == GoalStatus.STATUS_ABORTED
    assert anlage.warte(lambda: anlage.stand[-1]['planer_gescheitert'] == 1)

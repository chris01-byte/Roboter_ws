"""Knoten durchfahrt_aufnahme (KONZEPT 10.37, Anlernen): Er hört beim Fahren von Hand
zu, prüft den Weg und legt ihn zur Karte ab. Er sendet nie einen Fahrbefehl.

Erfundener Grundriss wie in test_durchfahrt.py (Flur von 2 m, Tür nach Norden); die
Lage (TF map -> base_link), der Laser und die Meldung des Wächters sind nachgestellt."""
import json
import math
import os
import re
import shutil
import sys
import threading
import time
from pathlib import Path as Pfad

import pytest

sys.path.insert(0, str(Pfad(__file__).resolve().parents[1]))
sys.path.insert(0, str(Pfad(__file__).resolve().parent))

rclpy = pytest.importorskip('rclpy')
tf2_ros = pytest.importorskip('tf2_ros')
pytest.importorskip('amadeus_map_identity')

from geometry_msgs.msg import TransformStamped  # noqa: E402
from nav_msgs.msg import OccupancyGrid  # noqa: E402
import numpy as np  # noqa: E402
from rclpy.executors import MultiThreadedExecutor  # noqa: E402
from rclpy.node import Node  # noqa: E402
from rclpy.parameter import Parameter  # noqa: E402
from rclpy.qos import qos_profile_sensor_data  # noqa: E402
from sensor_msgs.msg import LaserScan  # noqa: E402
from std_msgs.msg import Bool, String  # noqa: E402
from std_srvs.srv import Trigger  # noqa: E402

from robot_navigation import durchfahrt as df  # noqa: E402
from robot_navigation import durchfahrt_aufnahme as da  # noqa: E402
from robot_navigation import tuerweg_planer as tp  # noqa: E402
from test_durchfahrt import breiter_flur, lehrfahrt  # noqa: E402
from test_laserbild import waende  # noqa: E402
from test_tuerweg_planer import FEST, raster_nachricht  # noqa: E402

ORDNER = Pfad('/tmp') / f'durchfahrt_aufnahme_test_{os.getpid()}'


class Anlage:
    def __init__(self, kennung='kueche', name='Flur in die Küche'):
        shutil.rmtree(ORDNER, ignore_errors=True)
        self.knoten = da.DurchfahrtAufnahme(parameter_overrides=[
            Parameter('durchfahrten_ordner', value=str(ORDNER)),
            Parameter('kennung', value=kennung), Parameter('name', value=name)])
        self.hilfe = Node('pruefer')
        self.karte_pub = self.hilfe.create_publisher(OccupancyGrid, da.KARTE_THEMA, FEST)
        self.bereit_pub = self.hilfe.create_publisher(Bool, da.BEREIT_THEMA, 1)
        self.scan_pub = self.hilfe.create_publisher(LaserScan, da.SCAN_THEMA_VORGABE,
                                                    qos_profile_sensor_data)
        self.tf = tf2_ros.TransformBroadcaster(self.hilfe)
        self.wand = waende()
        self._lage = None
        self._gesendet = None
        self.tf_an = True
        self.bereit = True
        self.hilfe.create_timer(0.02, self._lage_senden)
        self.hilfe.create_timer(0.1, self._umfeld_senden)
        self.stand = []
        self.hilfe.create_subscription(String, da.STAND_THEMA,
                                       lambda m: self.stand.append(json.loads(m.data)), FEST)
        self.dienste = {n: self.hilfe.create_client(Trigger, f'{da.KNOTEN}/{n}')
                        for n in ('beginnen', 'fertig', 'verwerfen')}
        self.ausf = MultiThreadedExecutor(num_threads=6)
        for n in (self.knoten, self.hilfe):
            self.ausf.add_node(n)
        threading.Thread(target=self.ausf.spin, daemon=True).start()

    def verbunden(self):
        """Haben sich die Knoten gefunden (DDS)? Unter hoher Last manchmal nicht."""
        return self.dienste['fertig'].wait_for_service(timeout_sec=10.0)

    def warte(self, bedingung, frist_s=10.0):
        ende = time.monotonic() + frist_s
        while time.monotonic() < ende:
            if bedingung():
                return True
            time.sleep(0.01)
        return False

    def _lage_senden(self):
        if self._lage is None or not self.tf_an:
            return
        x, y, gier = self._lage
        t = TransformStamped()
        t.header.frame_id, t.child_frame_id = 'map', 'base_link'
        t.header.stamp = self.hilfe.get_clock().now().to_msg()
        t.transform.translation.x, t.transform.translation.y = float(x), float(y)
        t.transform.rotation.z, t.transform.rotation.w = math.sin(gier / 2), math.cos(gier / 2)
        self.tf.sendTransform(t)
        self._gesendet = (t.header.stamp, (x, y, gier))

    def _umfeld_senden(self):
        """Wächter und Laser, 10-mal je Sekunde; der Laser sieht die Wände von der zuletzt
        gesendeten Lage und trägt deren Stempel (die Lage springt hier in Stufen)."""
        self.bereit_pub.publish(Bool(data=self.bereit))
        if self._gesendet is None:
            return
        (stempel, lage), strahlen = self._gesendet, 720
        p = self.wand - np.array(lage[:2])
        c, s = math.cos(-lage[2]), math.sin(-lage[2])
        x, y = c * p[:, 0] - s * p[:, 1], s * p[:, 0] + c * p[:, 1]
        m = LaserScan()
        m.header.frame_id = 'base_link'
        m.header.stamp = stempel
        m.angle_min, m.angle_increment = -math.pi, 2 * math.pi / strahlen
        m.angle_max = math.pi - m.angle_increment
        m.range_min, m.range_max = 0.05, 12.0
        r = np.full(strahlen, np.inf)
        fach = ((np.arctan2(y, x) + math.pi) / m.angle_increment).astype(int) % strahlen
        np.minimum.at(r, fach, np.hypot(x, y))
        m.ranges = [float(v) for v in r]
        self.scan_pub.publish(m)

    def karte(self, d=None):
        d = breiter_flur() if d is None else d
        self.karte_pub.publish(raster_nachricht(d))
        assert self.warte(lambda: self.knoten._abdruck is not None)
        return tp.fingerabdruck_aus(raster_nachricht(d))

    def lage(self, x, y, gier):
        self._lage = (x, y, gier)
        assert self.warte(lambda: self.knoten._lage() is not None
                          and math.hypot(self.knoten._lage()[0] - x,
                                         self.knoten._lage()[1] - y) < 1e-6)

    def startklar(self, lagen):
        abdruck = self.karte()
        self.lage(*lagen[0])
        assert self.warte(self.knoten._standort_sicher)
        assert self.warte(lambda: self.knoten._laserpunkte() is not None)
        return abdruck

    def rufe(self, dienst):
        z = self.dienste[dienst].call_async(Trigger.Request())
        assert self.warte(z.done, 20.0)
        return z.result()

    def beginne(self):
        """Beginnt eine Aufnahme; wartet dafür auf frischen Laser und sicheren Standort."""
        assert self.warte(lambda: self.knoten._laserpunkte() is not None
                          and self.knoten._standort_sicher())
        antwort = self.rufe('beginnen')
        assert antwort.success, antwort.message

    def fahre(self, lagen, schritt=6):
        """Der Mensch fährt: die Lage wandert durch die Lagen (6 cm je Schritt), und zwar
        so langsam, dass der Knoten jede sieht (der Test hängt nicht an der Rechenlast)."""
        for lg in lagen[::schritt] + [lagen[-1]]:
            self._lage = tuple(lg)
            assert self.warte(lambda: self.knoten._lagen and math.hypot(
                self.knoten._lagen[-1][0] - lg[0], self.knoten._lagen[-1][1] - lg[1]) < 1e-3)

    def ende(self):
        self.ausf.shutdown()
        for n in (self.knoten, self.hilfe):
            n.destroy_node()
        shutil.rmtree(ORDNER, ignore_errors=True)


@pytest.fixture
def anlage(request):
    # Unter hoher Last finden sich die Knoten manchmal nicht; das ist nicht, was hier geprüft
    # wird: dann neu aufbauen, höchstens dreimal. Aufgeräumt wird immer, sonst scheiterte jeder
    # folgende Test an rclpy.init().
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


def test_handfahrt_wird_aufgenommen_geprueft_und_zur_karte_abgelegt(anlage):
    lagen = lehrfahrt()
    abdruck = anlage.startklar(lagen)
    anlage.beginne()
    assert anlage.warte(lambda: anlage.stand[-1]['zustand'] == da.NIMMT_AUF)
    anlage.fahre(lagen)
    antwort = anlage.rufe('fertig')
    assert antwort.success, antwort.message
    assert 'Gespeichert als „Flur in die Küche“' in antwort.message
    # in der Ablage der Karte: der Weg der Hand und das Laserbild
    (eintrag,) = df.laden(df.datei_fuer(ORDNER, abdruck), abdruck)
    assert eintrag['id'] == 'kueche' and eintrag['bild'] is not None
    assert eintrag['weg'][0][:2] == pytest.approx(lagen[0][:2], abs=0.03)
    assert eintrag['weg'][-1][:2] == pytest.approx(lagen[-1][:2], abs=0.03)
    soll = np.asarray(df.aufbereiten(lagen))[:, :2]
    ist = np.asarray(eintrag['weg'])[:, :2]
    assert max(np.hypot(soll[:, 0] - x, soll[:, 1] - y).min() for x, y in ist) < 0.02
    # das Laserbild liegt auf den Wänden (im Rahmen der Karte)
    bild = eintrag['bild'].punkte
    assert len(bild) > 300
    assert np.hypot(bild[:, None, 0] - anlage.wand[None, :, 0],
                    bild[:, None, 1] - anlage.wand[None, :, 1]).min(axis=1).max() < 0.03
    # der Stand nennt das Urteil und die Vorschau des Schutzes, keine Koordinaten
    assert anlage.warte(lambda: anlage.stand[-1]['letztes'] is not None)
    letztes = anlage.stand[-1]['letztes']
    assert anlage.stand[-1]['zustand'] == da.BEREIT
    assert letztes['gespeichert'] and letztes['urteil'] == df.GUT
    assert set(letztes['schutz']) == {'monitor_bei_m', 'monitor_m', 'regler_bei_m',
                                      'regler_m', 'engste_m', 'hinweis'}
    assert 'lagen' not in json.dumps(letztes['pruefung']) and letztes['lagen'] > 40


def test_stand_meldet_die_gebundene_karte_ohne_aufnahme(anlage):
    """K-6u: Der Stand ist gelatcht; kommt die Karte nach dem Start, muss er neu melden,
    sonst bleibt „Karte nicht gebunden“ stehen (anlernen.py --zustand liest nur ihn)."""
    assert anlage.warte(lambda: anlage.stand and anlage.stand[-1]['karte'] is False)
    anlage.karte()
    assert anlage.warte(lambda: anlage.stand[-1]['karte'] is True)
    assert anlage.stand[-1]['zustand'] == da.BEREIT


def test_knoten_hat_keinen_ausgang_fuer_fahrbefehle(anlage):
    """Nur der eigene Stand (und was jeder Knoten hat); kein Twist, kein cmd_vel."""
    themen = dict(anlage.knoten.get_publisher_names_and_types_by_node(
        da.KNOTEN, anlage.knoten.get_namespace()))
    assert f'/{da.STAND_THEMA}' in themen
    for name, arten in themen.items():
        assert 'cmd_vel' not in name
        assert not any('Twist' in art for art in arten)
    assert set(themen) <= {f'/{da.STAND_THEMA}', '/parameter_events', '/rosout'}


def test_beginnen_nur_mit_karte_lage_laser_und_sicherem_standort(anlage):
    lagen = lehrfahrt()
    assert 'Karte' in anlage.rufe('beginnen').message
    anlage.karte()
    assert 'Lage' in anlage.rufe('beginnen').message
    anlage.bereit = False
    anlage.lage(*lagen[0])
    assert anlage.warte(lambda: anlage.knoten._laserpunkte() is not None)
    antwort = anlage.rufe('beginnen')
    assert not antwort.success and 'Standort' in antwort.message
    anlage.bereit = True
    assert anlage.warte(anlage.knoten._standort_sicher)
    anlage.beginne()
    zweite = anlage.rufe('beginnen')
    assert not zweite.success and 'läuft schon' in zweite.message


@pytest.mark.parametrize('anlage', [{'kennung': ''}], indirect=True)
def test_ohne_kennung_beginnt_keine_aufnahme(anlage):
    anlage.startklar(lehrfahrt())
    antwort = anlage.rufe('beginnen')
    assert not antwort.success and 'kennung' in antwort.message


def test_standort_unterwegs_unsicher_dann_nicht_gespeichert(anlage):
    lagen = lehrfahrt()
    abdruck = anlage.startklar(lagen)
    anlage.beginne()
    anlage.fahre(lagen[:150])
    anlage.bereit = False
    assert anlage.warte(lambda: anlage.knoten._unsicher)
    anlage.bereit = True
    anlage.fahre(lagen[150:])
    antwort = anlage.rufe('fertig')
    assert not antwort.success and 'Standort' in antwort.message
    # wie oft, hängt an der Rechenlast des Tests (Meldungen des Wächters bleiben aus)
    assert re.search(r'\(Standort [1-9]-mal nicht sicher, zusammen etwa ', antwort.message)
    assert not df.datei_fuer(ORDNER, abdruck).exists()
    assert anlage.warte(lambda: anlage.stand[-1]['letztes'] is not None)
    letztes = anlage.stand[-1]['letztes']
    assert letztes['urteil'] is None and letztes['standort_unsicher_mal'] >= 1
    assert letztes['standort_unsicher_s'] > 0.0


def test_lage_faellt_unterwegs_aus_dann_nicht_gespeichert(anlage):
    lagen = lehrfahrt()
    abdruck = anlage.startklar(lagen)
    anlage.beginne()
    anlage.fahre(lagen[:150])
    anlage.tf_an = False
    assert anlage.warte(lambda: anlage.knoten._unsicher, 2 * da.LAGE_ALTER_MAX_S + 3.0)
    anlage.tf_an = True
    anlage.fahre(lagen[150:])
    assert not anlage.rufe('fertig').success
    assert not df.datei_fuer(ORDNER, abdruck).exists()


def test_zu_kurze_fahrt_wird_mit_grund_abgelehnt(anlage):
    lagen = lehrfahrt()
    abdruck = anlage.startklar(lagen)
    anlage.beginne()
    anlage.fahre(lagen[:40])
    antwort = anlage.rufe('fertig')
    assert not antwort.success and df.ZU_KURZ in antwort.message
    assert not df.datei_fuer(ORDNER, abdruck).exists()
    anlage.beginne()                                          # gleich noch einmal möglich


def test_nicht_bewegt_und_verwerfen(anlage):
    lagen = lehrfahrt()
    abdruck = anlage.startklar(lagen)
    assert not anlage.rufe('fertig').success                  # es läuft keine Aufnahme
    anlage.beginne()
    time.sleep(0.3)
    antwort = anlage.rufe('fertig')
    assert not antwort.success and 'nicht bewegt' in antwort.message
    anlage.beginne()
    anlage.fahre(lagen)
    assert anlage.rufe('verwerfen').success
    assert anlage.stand[-1]['zustand'] == da.BEREIT or anlage.warte(
        lambda: anlage.stand[-1]['zustand'] == da.BEREIT)
    assert not df.datei_fuer(ORDNER, abdruck).exists()


def test_kennung_und_name_gelten_ab_dem_beginnen(anlage):
    """Wer Kennung oder Namen während der Aufnahme ändert, ändert nicht, wohin sie
    gespeichert wird; ein zu langer Name wird beim Beginnen abgelehnt."""
    from rclpy.parameter import Parameter
    from robot_navigation import haltepunkt as hp
    lagen = lehrfahrt()
    abdruck = anlage.startklar(lagen)
    anlage.beginne()
    assert anlage.warte(lambda: anlage.stand[-1]['kennung'] == 'kueche')
    anlage.knoten.set_parameters([Parameter('kennung', value='anders'),
                                  Parameter('name', value='Anders')])
    anlage.fahre(lagen)
    assert anlage.rufe('fertig').success
    (eintrag,) = df.laden(df.datei_fuer(ORDNER, abdruck), abdruck)
    assert eintrag['id'] == 'kueche' and eintrag['name'] == 'Flur in die Küche'
    anlage.knoten.set_parameters([Parameter('kennung', value='lang'),
                                  Parameter('name', value='x' * (hp.NAME_MAX + 1))])
    antwort = anlage.rufe('beginnen')
    assert not antwort.success and 'name' in antwort.message


def test_gleiche_kennung_ersetzt_andere_durchfahrten_bleiben(anlage):
    lagen = lehrfahrt()
    abdruck = anlage.startklar(lagen)
    pfad = df.datei_fuer(ORDNER, abdruck)
    df.speichern(pfad, abdruck, [
        {'id': 'bad', 'name': 'Bad', 'lagen': lehrfahrt(y0=1.0)},
        {'id': 'kueche', 'name': 'alt', 'lagen': lehrfahrt(y0=1.0)}])
    anlage.beginne()
    anlage.fahre(lagen)
    assert anlage.rufe('fertig').success
    neu = {e['id']: e for e in df.laden(pfad, abdruck)}
    assert set(neu) == {'bad', 'kueche'}
    assert neu['kueche']['name'] == 'Flur in die Küche'
    assert neu['kueche']['weg'][0][1] == pytest.approx(lagen[0][1], abs=0.02)
    assert neu['bad']['weg'][0][1] == pytest.approx(1.0, abs=0.02)

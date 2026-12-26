#!/usr/bin/env python3
"""Nachgespielte Sensorkette des Antriebs für raumfahrt_sim.py (KONZEPT 10.42).

NUR SIMULATION, NIE AM ROBOTER: Dieser Prozess sendet unter den Themen der echten
Geräteknoten.

Warum: Ohne ihn ist die Sensorprüfung des Fahrtors (Kreisel HWT601 und Radsensoren) in
der Simulation ausgeschaltet (raumfahrt_sim.SIM_ABWEICHUNG, require_hwt601_fusion
false). In K-6v gingen etwa 13 von 31 Fahrten an genau dieser Prüfung verloren: Die
Radmessung kam für Bruchteile einer Sekunde nicht an, das Fahrtor hielt an und blieb für
den Rest der Fahrt zu. Mit dem Szenarioschlüssel ``sensorkette`` entfällt die Abweichung;
das Fahrtor prüft wie am Roboter, und Aussetzer lassen sich gezielt nachstellen.

Am Roboter -> hier:
  hwt601_imu_node     /shadow/hwt601/imu/data_raw (100 Hz), /shadow/hwt601/raw_status_json
  hwt601_shadow_node  /shadow/hwt601/imu/yaw_rate (100 Hz), /shadow/hwt601/status_json
  base_hardware       /fusion/hwt601/wheel_odom_raw (alle 60 ms)
Den Zustand des Antriebs (/base_hardware/state_json) sendet weiter die Anlage der
Simulation, mit den Feldern aus ``antrieb_vertrag``.

Vereinfacht: Drehrate und Tempo kommen aus /odom der Anlage (kein eigenes Rauschen, keine
Drift des Kreisels); die Status sind die eines gesunden Geräts. Fehlt /odom länger als
ODOM_ALT_S, schweigt auch die Radmessung.

Aussetzer: Auf STEUER_THEMA nennt die Simulation, wie lange die Radmessung ausbleibt
({"rad_aus_s": 0.6}). Kreisel und Status laufen weiter, wie in K-6v: Der Treiber meldete
die Radsensoren durchgehend als gesund.

Ein eigener Prozess, weil die Anlage im Python-Prozess der Simulation auch den Laser
rechnet; ihr Takt stockt dabei länger als die 0,18 s, die das Fahrtor der Radmessung
zugesteht.
"""
import argparse
import json
import math
import random
import sys
import time

KNOTEN = 'raumfahrt_sim_sensorkette'
STEUER_THEMA = '/raumfahrt_sim/sensorkette_json'
ROH_THEMA = '/shadow/hwt601/imu/data_raw'
GIER_THEMA = '/shadow/hwt601/imu/yaw_rate'
RAD_THEMA = '/fusion/hwt601/wheel_odom_raw'
ROH_STATUS_THEMA = '/shadow/hwt601/raw_status_json'
GIER_STATUS_THEMA = '/shadow/hwt601/status_json'
KREISEL_HZ = 100.0
RAD_TAKT_S = 0.06          # base_hardware liest beide Räder alle 60 ms
STATUS_TAKT_S = 0.5        # wie hwt601_imu_node und hwt601_shadow_node
ODOM_ALT_S = 0.2
# Längster Aussetzer, den ein Manifest nennen darf (s)
LUECKE_MAX_S = 30.0
SENSORKETTE_SCHLUESSEL = frozenset({'radluecken'})
RADLUECKEN_SCHLUESSEL = frozenset({'saat', 'abstand_s', 'dauer_s'})


# ---------------------------------------------------------------------------
#  Reine Teile (ohne ROS, getestet in test_raumfahrt_sensorkette.py)
# ---------------------------------------------------------------------------

def _bereich(wert, wo: str) -> tuple:
    if (not isinstance(wert, (list, tuple)) or len(wert) != 2
            or not all(isinstance(v, (int, float)) and not isinstance(v, bool)
                       and math.isfinite(v) and v > 0 for v in wert) or wert[0] > wert[1]):
        raise ValueError(f'{wo}: [von, bis] mit 0 < von <= bis erwartet, nicht {wert!r}')
    return float(wert[0]), float(wert[1])


def sensorkette_pruefen(eintrag, wo: str = 'sensorkette'):
    """``sensorkette`` eines Szenarios streng prüfen -> None (fehlt) oder Wörterbuch.

    ``true``: Kette ohne Aussetzer. ``{"radluecken": {"saat": 1, "abstand_s": [15, 45],
    "dauer_s": [0.25, 0.9]}}``: dazu ab „bereit“ zufällige Aussetzer der Radmessung,
    gleich verteilt gezogen, mit der Saat wiederholbar.
    """
    if eintrag is None:
        return None
    if eintrag is True:
        return {}
    if not isinstance(eintrag, dict):
        raise ValueError(f'{wo}: true oder Wörterbuch erwartet, nicht {eintrag!r}')
    unbekannt = sorted(set(eintrag) - SENSORKETTE_SCHLUESSEL)
    if unbekannt:
        raise ValueError(f'{wo}: unbekannte Schlüssel {unbekannt} (erlaubt: '
                         f'{", ".join(sorted(SENSORKETTE_SCHLUESSEL))})')
    if 'radluecken' not in eintrag:
        return {}
    r = eintrag['radluecken']
    if not isinstance(r, dict) or set(r) != RADLUECKEN_SCHLUESSEL:
        raise ValueError(f'{wo}.radluecken: genau die Schlüssel '
                         f'{", ".join(sorted(RADLUECKEN_SCHLUESSEL))}')
    if isinstance(r['saat'], bool) or not isinstance(r['saat'], int):
        raise ValueError(f'{wo}.radluecken.saat: ganze Zahl erwartet')
    abstand = _bereich(r['abstand_s'], f'{wo}.radluecken.abstand_s')
    dauer = _bereich(r['dauer_s'], f'{wo}.radluecken.dauer_s')
    if dauer[1] > LUECKE_MAX_S:
        raise ValueError(f'{wo}.radluecken.dauer_s: höchstens {LUECKE_MAX_S:g} s')
    return {'radluecken': {'saat': r['saat'], 'abstand_s': list(abstand),
                           'dauer_s': list(dauer)}}


def radluecken_ziehen(konfig, bis_s: float) -> list:
    """Aussetzer [(Beginn, Dauer)] in s ab „bereit“, bis ``bis_s`` (ohne radluecken: keine).

    Der Abstand zählt vom Ende des vorigen Aussetzers.
    """
    r = (konfig or {}).get('radluecken')
    if not r:
        return []
    zufall = random.Random(int(r['saat']))
    aus, t = [], 0.0
    while True:
        t += zufall.uniform(*r['abstand_s'])
        if t > bis_s:
            return aus
        dauer = zufall.uniform(*r['dauer_s'])
        aus.append((round(t, 3), round(dauer, 3)))
        t += dauer


def antrieb_vertrag(stumm: bool = False) -> dict:
    """Felder von /base_hardware/state_json, die die Sensorprüfung liest (Antrieb scharf).

    Wie base_hardware mit encoder_timing_recovery (raumfahrt_basis.launch.py): Der Treiber
    meldet die Radsensoren als gesund, auch während ihre Messung im Fahrtor ausbleibt
    (K-6v). ``stumm``: Die Motoren antworten nicht (NOT-AUS am Gerät).
    """
    return {
        'dry_run': False, 'allow_rs485': True, 'rs485_ready': not stumm,
        'odometry_source': 'encoder_position', 'encoder_feedback_ok': not stumm,
        'encoder_stale': stumm, 'encoder_config_fault_latched': False,
        'encoder_feedback_age_s': 5.0 if stumm else 0.03,
        'encoder_timing_recovery': {
            'state': 'ready', 'ready': not stumm, 'timing_recovery_pending': False,
            'timing_recovery_count': 0, 'timing_recovery_budget_s': 2.0,
            'timing_recovery_attempt_limit': 2, 'odometry_continuity_valid': True,
            'source': 'ess23_absolute_fc03', 'synthetic': False, 'command_derived': False,
            'read_only': False, 'actuator_output': True, 'connected': not stumm,
            'configuration_valid': True, 'fault_latched': False, 'port': '/dev/ttyUSB_BASE',
            'complete_pair_count': 100, 'baseline_count': 1, 'continuity_max_gap_s': 0.18,
            # base_hardware mit encoder_selbstheilung; ohne sie nennt es das Feld nicht,
            # ohne verriegelten Fehler liest es niemand
            'selbstheilung': True}}


def kreisel_stand(alter_s: float = 0.01) -> dict:
    """Gesunder Status von hwt601_imu_node."""
    return {'ready': True, 'raw_data_ready': True, 'state': 'bereit',
            'port': '/dev/ttyUSB_HWT601', 'sensor_write_commands': False,
            'consecutive_errors': 0, 'reconnects': 0, 'age_s': alter_s}


def gier_stand(alter_s: float = 0.01) -> dict:
    """Gesunder Status von hwt601_shadow_node (Kalibrierung abgeschlossen)."""
    return {'ready': True, 'data_continuity_pending': False,
            'operator_stationary_confirmed': True, 'bias_frozen_after_startup': True,
            'latched_fault': None, 'age_s': alter_s,
            'bias': {'calibrated': True, 'stable': True, 'adaptation_samples': 0}}


def rad_aus_lesen(text: str):
    """Dauer eines Aussetzers aus STEUER_THEMA (s) oder None (unlesbar, nicht größer 0)."""
    try:
        dauer = json.loads(text).get('rad_aus_s')
    except (ValueError, TypeError, AttributeError):
        return None
    if (isinstance(dauer, bool) or not isinstance(dauer, (int, float))
            or not 0 < dauer <= LUECKE_MAX_S):
        return None
    return float(dauer)


# ---------------------------------------------------------------------------
#  Knoten
# ---------------------------------------------------------------------------

def main(argv=None) -> int:
    argparse.ArgumentParser(description=__doc__.split('\n')[0]).parse_args(argv)
    import rclpy
    from nav_msgs.msg import Odometry
    from rclpy.executors import ExternalShutdownException
    from rclpy.node import Node
    from rclpy.qos import qos_profile_sensor_data
    from sensor_msgs.msg import Imu
    from std_msgs.msg import String

    class Sensorkette(Node):
        def __init__(self):
            super().__init__(KNOTEN)
            self.v = self.w = 0.0
            self.odom_zeit = -math.inf
            self.rad_aus_bis = -math.inf
            self.roh = self.create_publisher(Imu, ROH_THEMA, qos_profile_sensor_data)
            self.gier = self.create_publisher(Imu, GIER_THEMA, qos_profile_sensor_data)
            self.rad = self.create_publisher(Odometry, RAD_THEMA, 10)
            self.roh_status = self.create_publisher(String, ROH_STATUS_THEMA, 10)
            self.gier_status = self.create_publisher(String, GIER_STATUS_THEMA, 10)
            self.create_subscription(Odometry, '/odom', self.auf_odom, 20)
            self.create_subscription(String, STEUER_THEMA, self.auf_steuer, 10)
            self.create_timer(1.0 / KREISEL_HZ, self.kreisel)
            self.create_timer(RAD_TAKT_S, self.raeder)
            self.create_timer(STATUS_TAKT_S, self.status)

        def auf_odom(self, m):
            self.v, self.w = float(m.twist.twist.linear.x), float(m.twist.twist.angular.z)
            self.odom_zeit = time.monotonic()

        def auf_steuer(self, m):
            dauer = rad_aus_lesen(m.data)
            if dauer is None:
                self.get_logger().error(f'Steuerung nicht lesbar: {m.data!r}')
                return
            self.rad_aus_bis = max(self.rad_aus_bis, time.monotonic() + dauer)
            self.get_logger().info(f'Radmessung bleibt {dauer:.2f} s aus.')

        def kreisel(self):
            stempel = self.get_clock().now().to_msg()
            for sender, rahmen in ((self.roh, 'hwt601_link'), (self.gier, 'base_link')):
                m = Imu()
                m.header.stamp, m.header.frame_id = stempel, rahmen
                m.angular_velocity.z = self.w
                m.angular_velocity_covariance[8] = 1e-4
                sender.publish(m)

        def raeder(self):
            jetzt = time.monotonic()
            if jetzt < self.rad_aus_bis or jetzt - self.odom_zeit > ODOM_ALT_S:
                return
            m = Odometry()
            m.header.stamp = self.get_clock().now().to_msg()
            m.header.frame_id, m.child_frame_id = 'odom', 'base_link'
            m.pose.pose.orientation.w = 1.0
            m.twist.twist.linear.x, m.twist.twist.angular.z = self.v, self.w
            m.twist.covariance[0] = m.twist.covariance[35] = 1e-3
            self.rad.publish(m)

        def status(self):
            self.roh_status.publish(String(data=json.dumps(kreisel_stand())))
            self.gier_status.publish(String(data=json.dumps(gier_stand())))

    rclpy.init()
    knoten = Sensorkette()
    knoten.get_logger().warn('Nachgespielte Sensorkette (nur Simulation).')
    try:
        rclpy.spin(knoten)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        knoten.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
    return 0


if __name__ == '__main__':
    sys.exit(main())

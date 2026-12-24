"""Knoten im Hintergrund: sauber beenden, auch wenn rclpy schon selbst beendet hat."""
import threading
import unittest
from types import ModuleType

from hilfe import module_ersetzen

from sehen.ros import im_hintergrund


class ExternalShutdownException(Exception):
    pass


def nachgebautes_rclpy(ablauf):
    """rclpy, so weit im_hintergrund es braucht: spin wartet auf das Beenden."""
    aus = threading.Event()

    def spin(knoten):
        aus.wait(5.0)
        ablauf.append('spin zu Ende')
        raise ExternalShutdownException()

    def try_shutdown():
        ablauf.append('shutdown')
        aus.set()

    rclpy, executors = ModuleType('rclpy'), ModuleType('rclpy.executors')
    executors.ExternalShutdownException = ExternalShutdownException
    rclpy.spin, rclpy.try_shutdown, rclpy.executors = spin, try_shutdown, executors
    return {'rclpy': rclpy, 'rclpy.executors': executors}, aus


class Knoten:
    def __init__(self, ablauf):
        self.ablauf = ablauf

    def destroy_node(self):
        self.ablauf.append('Knoten weg')


class ImHintergrund(unittest.TestCase):

    def test_erst_beenden_dann_warten_dann_aufraeumen(self):
        ablauf = []
        module, _ = nachgebautes_rclpy(ablauf)
        with module_ersetzen(module):
            beenden = im_hintergrund(Knoten(ablauf))
            beenden()
        self.assertEqual(ablauf, ['shutdown', 'spin zu Ende', 'Knoten weg'])

    def test_nach_strg_c_hat_rclpy_schon_beendet(self):
        ablauf = []
        module, aus = nachgebautes_rclpy(ablauf)
        with module_ersetzen(module):
            beenden = im_hintergrund(Knoten(ablauf))
            aus.set()                                # das macht rclpy bei SIGINT selbst
            beenden()
        self.assertEqual(ablauf[-1], 'Knoten weg')
        self.assertIn('spin zu Ende', ablauf)


if __name__ == '__main__':
    unittest.main()

"""Das Kameraprofil dieser Linie: was es von dem der Fahrsoftware unterscheidet, und dass Sucher
und Werkzeuge genau die Themen lesen, die der Treiber damit schickt."""
import copy
import unittest

from hilfe import ORDNER

import aufnehmen
from sehen import ros

try:
    import yaml
except ImportError:
    yaml = None

PROFIL = ORDNER / 'kamera' / 'oak_sehen.yaml'
FAHRSOFTWARE = ORDNER.parent / 'src' / 'robot_bringup' / 'config' / 'oak_params_slam.yaml'
SUCHER = ORDNER.parent / 'src' / 'semantic_perception' / 'config' / 'semantic_perception_s2_params.yaml'


def oak(pfad):
    return yaml.safe_load(pfad.read_text(encoding='utf-8'))['/oak']['ros__parameters']


@unittest.skipIf(yaml is None, 'PyYAML fehlt')
class Kameraprofil(unittest.TestCase):

    def test_nur_die_beschriebenen_unterschiede(self):
        soll = copy.deepcopy(oak(FAHRSOFTWARE))
        soll['stereo']['i_board_socket_id'] = 0             # Tiefe aus Sicht der Farbkamera
        for linse, je_s in (('rgb', 5.0), ('left', 2.0), ('right', 2.0)):    # weniger als 2 kann die Kamera nicht
            soll[linse]['i_fps'] = je_s
        ist = oak(PROFIL)
        klein = ist.pop('oak')
        self.assertEqual(ist, soll)
        self.assertEqual(klein['stereo']['image_raw'], {'format': 'png', 'png_level': 1}, 'JPEG zerstört die Tiefe')
        self.assertEqual(klein['rgb']['image_raw'], {'format': 'jpeg', 'jpeg_quality': 80}, 'wie die Fotos aus S-1')

    def test_alle_lesen_dieselben_themen(self):
        sucher = yaml.safe_load(SUCHER.read_text(encoding='utf-8'))['/**']['ros__parameters']
        self.assertEqual((sucher['rgb_topic'], sucher['depth_topic'], sucher['camera_info_topic']),
                         (ros.FARBE, ros.TIEFE, ros.KENNDATEN))
        self.assertEqual(aufnehmen.STANDARD_THEMA, ros.FARBE)


if __name__ == '__main__':
    unittest.main()

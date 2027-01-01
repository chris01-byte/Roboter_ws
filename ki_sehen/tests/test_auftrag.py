"""Das Kameraprofil dieser Linie: was es von dem der Fahrsoftware unterscheidet, und dass Sucher
und Werkzeuge genau die Themen lesen, die der Treiber damit schickt."""
import copy
import datetime
import re
import subprocess
import sys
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



class AuftragS3(unittest.TestCase):
    """Die beiden Aufträge zur ersten Suche mit Fahrt. Entfällt, sobald sie ausgeführt sind."""

    JETSON = (ORDNER / 'AUFTRAG_S3_JETSON.md').read_text(encoding='utf-8')
    KI = (ORDNER / 'AUFTRAG_S3.md').read_text(encoding='utf-8')

    def git(self, *angaben):
        return subprocess.run(['git', '-C', str(ORDNER.parent), *angaben], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)

    def test_bloecke_sind_gueltiges_bash(self):
        for text in (self.JETSON, self.KI):
            bloecke = re.findall(r'```bash\n(.*?)```', text, re.S)
            self.assertGreater(len(bloecke), 5)
            for block in bloecke:
                lauf = subprocess.run(['bash', '-n'], input=block.replace('<jetson>', 'jetson'), text=True, stderr=subprocess.PIPE)
                self.assertEqual(lauf.stderr, '', block)

    def test_der_genannte_commit_enthaelt_genau_diese_werkzeuge(self):
        commit = re.search(r'git show ([0-9a-f]{7,40}):ki_sehen', self.JETSON)[1]
        self.assertIn(f'Commit `{commit}`', self.JETSON)
        if self.git('cat-file', '-e', commit).returncode:
            self.skipTest('der Commit fehlt in dieser Kopie')
        for datei in re.search(r'for f in (.*?); do\n  git show', self.JETSON)[1].split():
            self.assertEqual(self.git('show', f'{commit}:ki_sehen/{datei}').stdout, (ORDNER / datei).read_bytes(), datei)

    def test_die_ueberschrift_sperrt_bis_zum_datum(self):
        try:
            sys.path.insert(0, str(ORDNER.parent / 'tools' / 'kartierung'))
            import raumfahrt_pruefen as rp
        except ImportError:
            self.skipTest('raumfahrt_pruefen.py hier nicht ladbar')
        kopf, zu, tag = self.JETSON.split('\n', 1)[0], '(mit Antrieb, Freigabe folgt vor Ort)', datetime.date(2027, 1, 2)
        self.assertTrue(kopf.endswith(zu))
        self.assertTrue(rp.auftrag_gruende(kopf, tag))
        self.assertEqual(rp.auftrag_gruende(kopf.replace(zu, '(mit Antrieb, freigegeben am 02.01.2027)'), tag), [])


if __name__ == '__main__':
    unittest.main()

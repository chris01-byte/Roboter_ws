"""Befehle im Auftrag S-2, die von Dateien an anderer Stelle abhängen."""
import re
import subprocess
import unittest

from hilfe import ORDNER

PROFIL = ORDNER.parent / 'src' / 'robot_bringup' / 'config' / 'oak_params_slam.yaml'


class Kameraprofil(unittest.TestCase):

    def test_genau_eine_zeile_anders(self):
        """Schritt 2: Die OAK soll die Tiefe für die Farbkamera (0) rechnen, sonst bleibt alles gleich."""
        auftrag = (ORDNER / 'AUFTRAG_S2.md').read_text(encoding='utf-8')
        ersetzung = re.search(r"sed '(s/[^']+/)' \"\$VORLAGE\"", auftrag).group(1)
        neu = subprocess.run(['sed', ersetzung, str(PROFIL)], check=True, stdout=subprocess.PIPE, text=True,
                             encoding='utf-8').stdout.splitlines()
        alt = PROFIL.read_text(encoding='utf-8').splitlines()
        anders = [(a.strip(), n.strip()) for a, n in zip(alt, neu) if a != n]
        self.assertEqual(anders, [('i_board_socket_id: 2', 'i_board_socket_id: 0')],
                         'Ist die Datei der Fahrsoftware berichtigt, braucht S-2 kein eigenes Profil mehr')
        self.assertEqual(len(alt), len(neu))


if __name__ == '__main__':
    unittest.main()

"""Einrichten der Rechner für S-2: Netzwerkprofil, Prüfskript, festgelegte Fassungen."""
import os
import subprocess
import unittest
import xml.etree.ElementTree as ET

from hilfe import ORDNER, MitOrdner

UMGEBUNG = ORDNER / 'umgebung'
JETSON_PAKETE = ('ros-humble-depthai-ros-driver', 'ros-humble-depth-image-proc', 'ros-humble-cv-bridge',
                 'ros-humble-rmw-cyclonedds-cpp', 'python3-colcon-common-extensions', 'python3-numpy', 'python3-opencv')


class Umgebung(MitOrdner):

    def setUp(self):
        super().setUp()
        self.heim = self.ordner / 'heim'
        self.werkzeuge = self.ordner / 'bin'
        self.wurzel = self.ordner / 'wurzel'
        for ordner in (self.heim, self.werkzeuge, self.wurzel):
            ordner.mkdir()

    def skript(self, name, *angaben):
        umgebung = {'PATH': f'{self.werkzeuge}:{os.environ["PATH"]}', 'HOME': str(self.heim),
                    'PRUEFEN_WURZEL': str(self.wurzel)}
        lauf = subprocess.run(['bash', str(UMGEBUNG / name), *angaben], env=umgebung, text=True,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=30)
        return lauf.returncode, lauf.stdout

    def werkzeug(self, name, inhalt):
        pfad = self.werkzeuge / name
        pfad.write_text('#!/bin/sh\n' + inhalt + '\n', encoding='utf-8')
        pfad.chmod(0o755)

    def netz(self):
        return self.heim / '.config' / 'amadeus' / 'cyclonedds_sehen.xml'

    # ------------------------------------------------------------ netz.sh

    def test_netzwerkprofil(self):
        ende, text = self.skript('netz.sh', 'lo', '192.0.2.7')
        self.assertEqual(ende, 0, text)
        ns = '{https://cdds.io/config}'
        wurzel = ET.parse(self.netz()).getroot()
        self.assertEqual(wurzel.find(f'.//{ns}NetworkInterface').get('name'), 'lo')
        self.assertEqual(wurzel.find(f'.//{ns}Peer').get('address'), '192.0.2.7')
        self.assertGreaterEqual(int(wurzel.find(f'.//{ns}MaxAutoParticipantIndex').text), 60)
        self.assertNotIn('192.0.2.7', text, 'Adressen gehören nicht in den Bericht')

    def test_netzwerkprofil_lehnt_unsinn_ab(self):
        for angaben in ((), ('lo',), ('gibtesnicht0', '192.0.2.7'), ('lo', 'jetson')):
            with self.subTest(angaben=angaben):
                self.assertNotEqual(self.skript('netz.sh', *angaben)[0], 0)
                self.assertFalse(self.netz().exists())

    # ------------------------------------------------------------ pruefen.sh

    def jetson_nachstellen(self, ohne=()):
        for pfad, inhalt in (('etc/os-release', 'VERSION_ID="22.04"\n'), ('opt/ros/humble/setup.bash', ''),
                             ('etc/udev/rules.d/80-movidius.rules', 'ATTRS{idVendor}=="03e7"\n')):
            ziel = self.wurzel / pfad
            ziel.parent.mkdir(parents=True, exist_ok=True)
            ziel.write_text(inhalt, encoding='utf-8')
        faelle = '|'.join(p for p in JETSON_PAKETE if p not in ohne)
        self.werkzeug('dpkg-query', f'case "$4" in {faelle}) printf "install ok installed";; *) exit 1;; esac')
        self.werkzeug('lsusb', 'exit 0')
        self.werkzeug('pgrep', 'exit 1')

    def test_jetson_nennt_die_fehlenden_pakete_als_eine_zeile(self):
        self.jetson_nachstellen(ohne=('ros-humble-depthai-ros-driver', 'python3-opencv'))
        ende, text = self.skript('pruefen.sh', 'jetson')
        self.assertEqual(ende, 1)
        self.assertIn('FEHLT   sudo apt install ros-humble-depthai-ros-driver python3-opencv\n', text)
        self.assertIn('ok      Ubuntu 22.04', text)
        self.assertIn('ok      Zugriffsregel für die OAK', text)

    def test_jetson_ohne_ros_und_mit_laufendem_start(self):
        self.jetson_nachstellen()
        (self.wurzel / 'opt/ros/humble/setup.bash').unlink()
        self.werkzeug('pgrep', 'echo "4711 ros2 launch robot_bringup raumfahrt.launch.py"')
        ende, text = self.skript('pruefen.sh', 'jetson')
        self.assertEqual(ende, 1)
        self.assertIn('FEHLT   ROS 2 Humble', text)
        self.assertIn('nichts davon beenden', text)
        self.assertIn('4711 ros2 launch', text)

    def test_grafiktreiber(self):
        for fassung, gut in (('580.95.05', True), ('595.58', True), ('535.183.01', False)):
            with self.subTest(fassung=fassung):
                self.werkzeug('nvidia-smi', f'echo "NVIDIA GeForce RTX 3090, {fassung}"')
                text = self.skript('pruefen.sh', 'ki-rechner')[1]
                self.assertIn(('ok      Grafikkarte' if gut else 'FEHLT   Grafiktreiber ab Fassung 580'), text)
        self.werkzeug('nvidia-smi', 'exit 9')
        self.assertIn('FEHLT   Grafiktreiber: nvidia-smi antwortet nicht', self.skript('pruefen.sh', 'ki-rechner')[1])

    def test_ohne_rolle_nur_die_hilfe(self):
        ende, text = self.skript('pruefen.sh')
        self.assertEqual(ende, 2)
        self.assertIn('pruefen.sh ki-rechner', text)

    # ------------------------------------------------------------ Fassungen

    def test_fassungen_wie_in_s1(self):
        sperre = (UMGEBUNG / 'pixi.lock').read_text(encoding='utf-8')
        for paket in ('torch-2.13.0-', 'torchvision-0.28.0-', 'transformers-5.27.1-', 'ros-humble-rclpy-'):
            self.assertIn(paket, sperre)


if __name__ == '__main__':
    unittest.main()

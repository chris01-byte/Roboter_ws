"""Aufnahme einer Durchfahrt beim Anlernen (KONZEPT 10.37, ENTWURF_DURCHFAHRT.md 3.1).

Der Mensch fährt Amadeus mit der Fernbedienung durch eine schwierige Stelle.
Dieser Knoten hört nur zu: Er merkt sich die Lagen auf der gespeicherten Karte
und was der Laser unterwegs sieht (das Laserbild), bereitet den Weg auf, prüft
ihn (durchfahrt.pruefen, mit der Vorschau des Schutzes) und legt ihn zur Karte
ab. **Er sendet nie einen Fahrbefehl** und veröffentlicht nur seinen Stand.

Bedienung über drei Dienste (std_srvs/Trigger), für die App wie für die
Kommandozeile:

- ``durchfahrt_aufnahme/beginnen``: Aufnahme beginnt an der jetzigen Lage.
  Nur mit gebundener Karte, bekannter Lage, frischem Laser und sicherem
  Standort (/localization/ready).
- ``durchfahrt_aufnahme/fertig``: Aufnahme endet; der Weg wird geprüft und,
  wenn das Urteil gut ist, unter den Parametern ``kennung`` und ``name``
  (gelesen beim Beginnen; Werkzeug: tools/kartierung/anlernen.py)
  gespeichert (eine vorhandene Durchfahrt derselben Kennung wird ersetzt). Die
  Antwort nennt Urteil, Grund und den Hinweis der Schutz-Vorschau, ohne
  Koordinaten.
- ``durchfahrt_aufnahme/verwerfen``: Aufnahme endet ohne Speichern.

War der Standort während der Aufnahme einmal nicht sicher, wird nicht
gespeichert: Der Weg stünde dann an der falschen Stelle der Karte.
"""
import json
import math
import os
import threading
import time
from typing import List, Optional

import numpy as np
import rclpy
from nav_msgs.msg import OccupancyGrid
from rclpy.callback_groups import MutuallyExclusiveCallbackGroup, ReentrantCallbackGroup
from rclpy.duration import Duration
from rclpy.executors import ExternalShutdownException, MultiThreadedExecutor
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy, qos_profile_sensor_data
from rclpy.time import Time
from sensor_msgs.msg import LaserScan
from std_msgs.msg import Bool, String
from std_srvs.srv import Trigger
import tf2_ros

from robot_navigation import durchfahrt, haltepunkt, laserbild
from robot_navigation.tuerweg_planer import fingerabdruck_aus, gier_aus, gitter_aus_nachricht

KNOTEN = 'durchfahrt_aufnahme'
STAND_THEMA = 'durchfahrt_aufnahme/stand_json'
SCHEMA = 'durchfahrt_aufnahme.v1'
KARTE_THEMA = 'map'
BEREIT_THEMA = '/localization/ready'
SCAN_THEMA_VORGABE = '/scan_normiert'
# Eine Lage wird gemerkt, sobald Amadeus so weit gefahren ist oder sich so weit gedreht
# hat; ein Laserbild alle AUFNAHME_M.
TAKT_S = 0.05
LAGE_M = 0.01
LAGE_RAD = 0.02
AUFNAHME_M = 0.10
SCAN_ALTER_MAX_S = 0.5
BEREIT_ALTER_MAX_S = 2.0
TF_FRIST_S = 0.2
# Älter darf die Lage aus TF nicht sein (sonst ist die Lokalisierung oder die Odometrie weg).
LAGE_ALTER_MAX_S = 1.0
# Mehr nimmt eine Durchfahrt nicht auf (LAENGE_MAX_M der Regel mit Reserve für Rangieren).
LAGEN_MAX = durchfahrt.LAGEN_MAX

BEREIT = 'bereit'
NIMMT_AUF = 'nimmt_auf'


class DurchfahrtAufnahme(Node):
    def __init__(self, **optionen):
        super().__init__(KNOTEN, **optionen)
        gruppe = ReentrantCallbackGroup()
        self.ordner = str(self.declare_parameter('durchfahrten_ordner',
                                                 durchfahrt.ORDNER_VORGABE).value)
        self.scan_thema = str(self.declare_parameter('scan_thema', SCAN_THEMA_VORGABE).value)
        self.roboter_rahmen = str(self.declare_parameter('roboter_rahmen', 'base_link').value)
        self.declare_parameter('kennung', '')
        self.declare_parameter('name', '')
        self._schloss = threading.Lock()
        self._karte = None
        self._karte_rahmen = 'map'
        self._abdruck: Optional[str] = None
        self._scan = None                    # (Zeit, LaserScan)
        self._laser_lage = {}
        self._bereit = None                  # (Zeit, bool)
        self._zustand = BEREIT
        self._lagen: List[List[float]] = []
        self._aufnahmen = []                 # (Lage, Laserpunkte im Rahmen des Roboters)
        self._strecke = 0.0
        self._seit_bild = math.inf
        self._unsicher = False               # Standort war in der Aufnahme einmal nicht sicher
        self._unsicher_mal = 0               # wie oft er unsicher wurde (für den Bericht)
        self._unsicher_s = 0.0               # wie lange zusammen (Takte)
        self._war_sicher = True
        self._kennung = ''                   # beim Beginnen festgehalten
        self._name = ''
        self._ohne_lage_seit = None
        self._bild_marke = None              # Stempel des zuletzt aufgenommenen Scans
        self._letztes = None
        fest = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE,
                          durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self._tf = tf2_ros.Buffer()
        self._tf_hoerer = tf2_ros.TransformListener(self._tf, self)
        self.create_subscription(OccupancyGrid, KARTE_THEMA, self._karte_neu, fest,
                                 callback_group=gruppe)
        self.create_subscription(LaserScan, self.scan_thema, self._scan_neu,
                                 qos_profile_sensor_data, callback_group=gruppe)
        self.create_subscription(Bool, BEREIT_THEMA, self._bereit_neu, 1, callback_group=gruppe)
        self._stand = self.create_publisher(String, STAND_THEMA, fest)
        self.create_service(Trigger, f'{KNOTEN}/beginnen', self._beginnen, callback_group=gruppe)
        self.create_service(Trigger, f'{KNOTEN}/fertig', self._fertig, callback_group=gruppe)
        self.create_service(Trigger, f'{KNOTEN}/verwerfen', self._verwerfen,
                            callback_group=gruppe)
        # der Takt läuft nie doppelt (eigene Gruppe), sonst stünden Lagen zweimal im Weg
        self.create_timer(TAKT_S, self._takt,
                          callback_group=MutuallyExclusiveCallbackGroup())
        self._melden()
        self.get_logger().info('Aufnahme einer Durchfahrt bereit (hört nur zu, sendet keine '
                               f'Fahrbefehle): Dienste {KNOTEN}/beginnen, fertig, verwerfen.')

    # --- Eingänge ----------------------------------------------------------
    def _karte_neu(self, nachricht):
        gitter, abdruck = gitter_aus_nachricht(nachricht), fingerabdruck_aus(nachricht)
        with self._schloss:
            neu = abdruck != self._abdruck
            self._karte, self._abdruck = gitter, abdruck
            self._karte_rahmen = nachricht.header.frame_id or 'map'
        if abdruck is None:
            self.get_logger().warn('Karte empfangen, aber ihr Fingerabdruck lässt sich nicht '
                                   'rechnen; ohne ihn speichert die Aufnahme nichts.')
        if neu:
            # Der Stand ist gelatcht; ohne neue Meldung bliebe „keine Karte“ vom Start
            # stehen (K-6u: „Karte NICHT gebunden“, obwohl sie da war).
            self._melden()

    def _scan_neu(self, nachricht):
        with self._schloss:
            self._scan = (time.monotonic(), nachricht)

    def _bereit_neu(self, nachricht):
        with self._schloss:
            self._bereit = (time.monotonic(), bool(nachricht.data))
            if self._zustand == NIMMT_AUF and not nachricht.data:
                self._unsicher = True

    def _standort_sicher(self) -> bool:
        with self._schloss:
            bereit = self._bereit
        return (bereit is not None and bereit[1]
                and time.monotonic() - bereit[0] <= BEREIT_ALTER_MAX_S)

    def _lage(self, frist_s=TF_FRIST_S, zeit=None):
        """Lage auf der Karte (x, y, gier), jetzt oder zum Zeitpunkt zeit (Stempel einer
        Nachricht); None, wenn sie fehlt oder veraltet ist."""
        try:
            t = self._tf.lookup_transform(self._karte_rahmen, self.roboter_rahmen,
                                          Time() if zeit is None else Time.from_msg(zeit),
                                          timeout=Duration(seconds=frist_s))
        except tf2_ros.TransformException:
            return None
        alter = (self.get_clock().now() - Time.from_msg(t.header.stamp)).nanoseconds / 1e9
        if alter > LAGE_ALTER_MAX_S:
            return None
        v = t.transform.translation
        return [float(v.x), float(v.y), gier_aus(t.transform.rotation)]

    def _laserpunkte(self):
        """Frischer Laser als (Stempel, Punkte im Rahmen des Roboters) oder None."""
        with self._schloss:
            scan = self._scan
        if scan is None or time.monotonic() - scan[0] > SCAN_ALTER_MAX_S:
            return None
        m = scan[1]
        rahmen = m.header.frame_id
        lage_laser = self._laser_lage.get(rahmen)
        if lage_laser is None:
            try:
                t = self._tf.lookup_transform(self.roboter_rahmen, rahmen, Time(),
                                              timeout=Duration(seconds=TF_FRIST_S))
            except tf2_ros.TransformException:
                return None
            lage_laser = (float(t.transform.translation.x), float(t.transform.translation.y),
                          gier_aus(t.transform.rotation))
            self._laser_lage[rahmen] = lage_laser
        r = np.asarray(m.ranges, dtype=float)
        w = m.angle_min + m.angle_increment * np.arange(len(r))
        gut = (np.isfinite(r) & (r >= max(float(m.range_min), 0.05))
               & (r <= min(float(m.range_max), laserbild.BILD_REICHWEITE_M)))
        return m.header.stamp, laserbild.in_welt(
            np.column_stack((r[gut] * np.cos(w[gut]), r[gut] * np.sin(w[gut]))), lage_laser)

    def _laserbild_aufnehmen(self):
        """Ein Scan mit der Lage **zu seinem Zeitstempel**: Beim Drehen stünde er mit der
        jetzigen Lage verdreht im Bild (0,1 s bei 0,5 rad/s sind 15 cm in 3 m). Kennt TF
        die Lage zu dem Stempel noch nicht, gelingt es beim nächsten Takt."""
        laser = self._laserpunkte()
        if laser is None or not len(laser[1]):
            return
        stempel, punkte = laser
        marke = (stempel.sec, stempel.nanosec)
        if marke == self._bild_marke:
            return
        lage = self._lage(0.0, stempel)
        if lage is None:
            return
        with self._schloss:
            if self._zustand != NIMMT_AUF:
                return
            self._aufnahmen.append((tuple(lage), punkte))
            self._seit_bild = 0.0
            self._bild_marke = marke

    # --- Aufnahme ----------------------------------------------------------
    def _takt(self):
        with self._schloss:
            if self._zustand != NIMMT_AUF:
                return
        jetzt = self._lage(0.0)
        if jetzt is None:
            # ohne Lage keine Aufnahme; fehlt sie länger, steht der Weg nicht sicher
            with self._schloss:
                if self._ohne_lage_seit is None:
                    self._ohne_lage_seit = time.monotonic()
                elif time.monotonic() - self._ohne_lage_seit > LAGE_ALTER_MAX_S:
                    self._unsicher_takt()
            return
        sicher = self._standort_sicher()
        with self._schloss:
            self._ohne_lage_seit = None
            if sicher:
                self._war_sicher = True
            else:
                self._unsicher_takt()
        with self._schloss:
            bild_faellig = self._seit_bild >= AUFNAHME_M
        if bild_faellig:
            self._laserbild_aufnehmen()
        with self._schloss:
            letzte = self._lagen[-1] if self._lagen else None
            weit = math.inf if letzte is None else math.hypot(jetzt[0] - letzte[0],
                                                              jetzt[1] - letzte[1])
            dreh = (math.inf if letzte is None
                    else abs(haltepunkt.winkel(jetzt[2] - letzte[2])))
            if (weit < LAGE_M and dreh < LAGE_RAD) or len(self._lagen) >= LAGEN_MAX:
                return
            self._lagen.append(jetzt)
            if letzte is not None:
                self._strecke += weit
                self._seit_bild += weit
            melden = len(self._lagen) % 20 == 0
        if melden:
            self._melden()

    def _unsicher_takt(self):
        """Ein Takt ohne sicheren Standort (unter dem Schloss)."""
        self._unsicher = True
        self._unsicher_s += TAKT_S
        if self._war_sicher:
            self._unsicher_mal += 1
        self._war_sicher = False

    def _beginnen(self, _anfrage, antwort):
        with self._schloss:
            karte, abdruck, zustand = self._karte, self._abdruck, self._zustand
        grund = None
        kennung = str(self.get_parameter('kennung').value)
        name = str(self.get_parameter('name').value)
        if zustand == NIMMT_AUF:
            grund = 'Eine Aufnahme läuft schon.'
        elif not haltepunkt.KENNUNG.fullmatch(kennung):
            grund = 'Parameter kennung fehlt oder ist ungültig (unter ihr wird gespeichert).'
        elif len(name) > haltepunkt.NAME_MAX:
            grund = f'Parameter name ist länger als {haltepunkt.NAME_MAX} Zeichen.'
        elif karte is None or abdruck is None:
            grund = 'Keine gespeicherte Karte gebunden.'
        elif self._lage() is None:
            grund = 'Die Lage von Amadeus auf der Karte ist unbekannt.'
        elif self._laserpunkte() is None:
            grund = 'Kein frischer Laser.'
        elif not self._standort_sicher():
            grund = 'Der Standort ist nicht sicher (Amadeus hat sich noch nicht wiedergefunden).'
        if grund is not None:
            antwort.success, antwort.message = False, grund
            return antwort
        with self._schloss:
            self._zustand = NIMMT_AUF
            self._lagen, self._aufnahmen = [], []
            self._strecke, self._seit_bild, self._unsicher = 0.0, math.inf, False
            self._unsicher_mal, self._unsicher_s, self._war_sicher = 0, 0.0, True
            self._ohne_lage_seit = None
            self._kennung, self._name = kennung, name
        self._melden()
        self.get_logger().info('Aufnahme begonnen.')
        antwort.success, antwort.message = True, 'Aufnahme läuft. Langsam hindurchfahren.'
        return antwort

    def _verwerfen(self, _anfrage, antwort):
        with self._schloss:
            lief = self._zustand == NIMMT_AUF
            self._zustand = BEREIT
            self._lagen, self._aufnahmen = [], []
        self._melden()
        antwort.success = True
        antwort.message = 'Aufnahme verworfen.' if lief else 'Es lief keine Aufnahme.'
        return antwort

    def _fertig(self, _anfrage, antwort):
        with self._schloss:
            if self._zustand != NIMMT_AUF:
                antwort.success, antwort.message = False, 'Es läuft keine Aufnahme.'
                return antwort
            self._zustand = BEREIT
            lagen, aufnahmen = list(self._lagen), list(self._aufnahmen)
            unsicher, karte, abdruck = self._unsicher, self._karte, self._abdruck
            mal, dauer = max(self._unsicher_mal, int(unsicher)), self._unsicher_s
            kennung, name = self._kennung, self._name
            self._lagen, self._aufnahmen = [], []
        ergebnis = self._auswerten(lagen, aufnahmen, unsicher, karte, abdruck, kennung, name)
        ergebnis['standort_unsicher_mal'] = mal
        ergebnis['standort_unsicher_s'] = round(dauer, 1)
        if unsicher:
            ergebnis['text'] += (f' (Standort {mal}-mal nicht sicher, zusammen etwa '
                                 f'{dauer:.1f} s)'.replace('.', ','))
        with self._schloss:
            self._letztes = ergebnis
        self._melden()
        antwort.success, antwort.message = ergebnis['gespeichert'], ergebnis['text']
        self.get_logger().info(f'Aufnahme beendet: {ergebnis["text"]}')
        return antwort

    def _auswerten(self, lagen, aufnahmen, unsicher, karte, abdruck, kennung, name):
        """Urteil über die Aufnahme und, wenn gut, das Speichern -> Befund ohne Koordinaten."""
        aus = {'gespeichert': False, 'kennung': kennung, 'lagen': len(lagen),
               'laserbilder': len(aufnahmen), 'urteil': None, 'text': ''}
        if unsicher:
            aus['text'] = ('Nicht gespeichert: Der Standort war während der Aufnahme nicht '
                           'durchgehend sicher. Noch einmal aufnehmen.')
            return aus
        if len(lagen) < 2:
            aus['text'] = 'Nicht gespeichert: Amadeus wurde nicht bewegt.'
            return aus
        eintrag = {'id': kennung, 'name': name, 'lagen': lagen}
        try:
            bild = laserbild.bild_bauen(aufnahmen)
            if len(bild) >= laserbild.BILD_PUNKTE_MIN:
                eintrag['laserbild'] = [[float(x), float(y)] for x, y in bild]
            voll = durchfahrt.vorbereiten(eintrag)
        except haltepunkt.AblageFehler as fehler:
            aus['text'] = f'Nicht gespeichert: {fehler}.'
            return aus
        urteil = durchfahrt.pruefen(karte, voll)
        aus['urteil'] = urteil['urteil']
        aus['pruefung'] = {k: v for k, v in urteil.items() if k not in ('grund', 'schutz')}
        schutz = urteil.get('schutz')
        if schutz is not None:
            aus['schutz'] = schutz
        if urteil['urteil'] != durchfahrt.GUT:
            aus['text'] = f'Nicht gespeichert ({urteil["urteil"]}): {urteil["grund"]}'
            return aus
        if voll['bild'] is None:
            aus['text'] = ('Nicht gespeichert: Der Laser hat unterwegs zu wenig gesehen '
                           '(kein Laserbild). Noch einmal aufnehmen.')
            return aus
        try:
            pfad = durchfahrt.datei_fuer(os.path.expanduser(self.ordner), abdruck)
            vorhandene = [{k: e[k] for k in ('id', 'name', 'lagen', 'laserbild') if k in e}
                          for e in durchfahrt.laden(pfad, abdruck) if e['id'] != kennung]
            durchfahrt.speichern(pfad, abdruck, vorhandene + [eintrag])
        except (haltepunkt.AblageFehler, OSError) as fehler:
            aus['text'] = f'Nicht gespeichert: {fehler}.'
            return aus
        aus['gespeichert'] = True
        aus['text'] = f'Gespeichert als „{name or kennung}“: {urteil["grund"]}'
        if schutz is not None and schutz['hinweis']:
            aus['text'] += ' Hinweis: ' + schutz['hinweis']
        return aus

    def _melden(self):
        with self._schloss:
            stand = {'schema': SCHEMA, 'zustand': self._zustand, 'lagen': len(self._lagen),
                     'strecke_m': round(self._strecke, 2), 'laserbilder': len(self._aufnahmen),
                     'standort_unsicher': self._unsicher, 'karte': self._abdruck is not None,
                     'kennung': self._kennung if self._zustand == NIMMT_AUF else '',
                     'name': self._name if self._zustand == NIMMT_AUF else '',
                     'letztes': self._letztes}
        self._stand.publish(String(data=json.dumps(stand, ensure_ascii=False)))


def main(argv=None):
    rclpy.init(args=argv)
    knoten = DurchfahrtAufnahme()
    ausfuehrer = MultiThreadedExecutor(num_threads=4)
    ausfuehrer.add_node(knoten)
    try:
        ausfuehrer.spin()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        knoten.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()

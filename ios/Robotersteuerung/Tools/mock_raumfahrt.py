#!/usr/bin/env python3
"""Raumfahrt für den rosbridge-Simulator (``mock_rosbridge.py --raumfahrt``).

Amadeus als Punkt in einer erfundenen Wohnung (9 m × 7 m): fünf Räume mit
Fahrziel, ein Flur ohne. ``go_to_room``, Abbruch und NOT-AUS verhalten sich
für die App wie der mission_manager in der Raumfahrt, mit dessen Meldungen.
Damit lassen sich „Hinfahren“ und „Auftrag in Worten“ ohne Roboter
ausprobieren. Es ist eine Attrappe: keine Navigation, keine Hindernisse,
keine Aussage über den echten Roboter.
"""
import math
import time

AUFLOESUNG = 0.05
BREITE_M, HOEHE_M = 9.0, 7.0
URSPRUNG = (-1.0, -1.0)
TEMPO_M_S = 0.6
FLUR_Y = 3.5

# Alle Maße in Metern ab der linken unteren Ecke der Karte.
FREI = ((0.3, 0.3, 8.7, 6.7),)
BELEGT = (
    # Außenwände
    (0.2, 0.2, 8.8, 0.3), (0.2, 6.7, 8.8, 6.8), (0.2, 0.2, 0.3, 6.8), (8.7, 0.2, 8.8, 6.8),
    # Wände am Flur und zwischen den Räumen
    (0.3, 2.8, 8.7, 2.9), (0.3, 4.1, 8.7, 4.2),
    (3.2, 0.3, 3.3, 2.8), (2.6, 4.2, 2.7, 6.7), (5.6, 4.2, 5.7, 6.7),
    # Möbel
    (0.3, 0.3, 3.2, 0.9), (7.6, 0.8, 8.7, 2.4), (5.6, 0.9, 6.6, 1.5),
    (0.3, 5.0, 1.0, 6.7), (2.7, 5.2, 3.4, 6.7), (6.6, 5.7, 8.7, 6.7),
)
# Türen: Lücken in den Wänden am Flur
TUEREN = (
    (1.3, 2.8, 2.2, 2.9), (5.5, 2.8, 6.4, 2.9),
    (1.0, 4.1, 1.9, 4.2), (3.7, 4.1, 4.6, 4.2), (6.7, 4.1, 7.6, 4.2),
)
# id: (Name, Farbe, Fläche, Fahrziel (x, y, Blickrichtung) oder None, Mitte der Tür)
RAEUME = {
    'kueche': ('Küche', '#F2B84B', (0.3, 0.3, 3.2, 2.8), (1.75, 1.85, -math.pi / 2), 1.75),
    'wohnzimmer': ('Wohnzimmer', '#4FB3A5', (3.3, 0.3, 8.7, 2.8), (4.5, 1.6, 0.0), 5.95),
    'bad': ('Bad', '#5B8DEF', (0.3, 4.2, 2.6, 6.7), (1.8, 5.2, math.pi / 2), 1.45),
    'arbeitszimmer': ('Arbeitszimmer', '#B07CE8', (2.7, 4.2, 5.6, 6.7), (4.5, 5.4, math.pi), 4.15),
    'gaestezimmer': ('Gästezimmer', '#E58A5F', (5.7, 4.2, 8.7, 6.7), (6.35, 5.0, 0.0), 7.15),
    'flur': ('Flur', '#8A97A6', (0.3, 2.9, 8.7, 4.1), None, None),
}
START = (0.9, FLUR_Y, 0.0)

VERSPERRT = ('Weg versperrt: Amadeus kam nach 3-mal Warten und Neuplanen nicht zum Raumziel '
             '(Action-Status 6). Hindernis wegraeumen oder ein anderes Fahrziel waehlen.')
NOTAUS_ABGELEHNT = 'NOT-AUS aktiv oder unbekannt - keine Raumfahrt'


def karte_zellen():
    """``data`` der Karte: -1 unbekannt, 0 frei, 100 belegt."""
    breite, hoehe = round(BREITE_M / AUFLOESUNG), round(HOEHE_M / AUFLOESUNG)
    zellen = [-1] * (breite * hoehe)
    for rechtecke, wert in ((FREI, 0), (BELEGT, 100), (TUEREN, 0)):
        for x0, y0, x1, y1 in rechtecke:
            for y in range(round(y0 / AUFLOESUNG), round(y1 / AUFLOESUNG)):
                for x in range(round(x0 / AUFLOESUNG), round(x1 / AUFLOESUNG)):
                    zellen[y * breite + x] = wert
    return breite, hoehe, zellen


def welt(x, y):
    return x + URSPRUNG[0], y + URSPRUNG[1]


def raum_daten(raum_id):
    """Ein Raum, wie die App ihn an den Raumspeicher schickt."""
    name, farbe, (x0, y0, x1, y1), ziel, _ = RAEUME[raum_id]
    ecken = [welt(x, y) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    raum = {'id': raum_id, 'name': name, 'color': farbe,
            'polygon': [{'x': x, 'y': y} for x, y in ecken]}
    if ziel is not None:
        x, y = welt(ziel[0], ziel[1])
        raum['navigation_goal'] = {'x': x, 'y': y, 'yaw': ziel[2]}
    return raum


def raum_an(x, y):
    for raum_id, (_, _, (x0, y0, x1, y1), _, _) in RAEUME.items():
        if x0 <= x <= x1 and y0 <= y <= y1:
            return raum_id
    return None


def weg(von, nach_id):
    """Punkte vom Standort durch die Türen zum Fahrziel des Raums."""
    punkte = [von[:2]]
    hier = raum_an(*von[:2])
    if hier != nach_id:
        if hier is not None and RAEUME[hier][4] is not None:
            punkte += [(RAEUME[hier][4], von[1]), (RAEUME[hier][4], FLUR_Y)]
        else:
            punkte.append((von[0], FLUR_Y))
        punkte.append((RAEUME[nach_id][4], FLUR_Y))
        punkte.append((RAEUME[nach_id][4], RAEUME[nach_id][3][1]))
    punkte.append(RAEUME[nach_id][3][:2])
    return punkte


def laenge(punkte):
    return sum(math.dist(a, b) for a, b in zip(punkte, punkte[1:]))


def punkt_auf(punkte, strecke):
    """Ort und Blickrichtung nach ``strecke`` Metern auf dem Weg."""
    richtung = 0.0
    for a, b in zip(punkte, punkte[1:]):
        teil = math.dist(a, b)
        if teil < 1e-9:
            continue
        richtung = math.atan2(b[1] - a[1], b[0] - a[0])
        if strecke <= teil:
            anteil = strecke / teil
            return a[0] + (b[0] - a[0]) * anteil, a[1] + (b[1] - a[1]) * anteil, richtung
        strecke -= teil
    return punkte[-1][0], punkte[-1][1], richtung


class Raumfahrt:
    """Fahrten im Simulator; ``status`` ist das Statusfeld des mission_manager.

    Der Aufrufer hält die Sperre seines Zustands, ``uhr`` ist die Zeit in
    Sekunden (in Tests stellbar).
    """

    def __init__(self, status, tempo=1.0, uhr=time.monotonic):
        self.status = status
        self.tempo = max(0.1, tempo)
        self.uhr = uhr
        self.standort = START
        self.notaus = False
        self.versperrt = {}      # Raum-ID -> so viele Fahrten scheitern noch
        self.fahrt = None        # (Punkte, Beginn, Raum-ID, scheitert)
        self.abbruch_ab = None
        self.endmeldung = ''     # nach einem Abbruch
        self.zellen = karte_zellen()
        self.ruhe()

    def ruhe(self):
        self.standort, self.fahrt, self.abbruch_ab = START, None, None
        self.status.update({
            'state': 'idle', 'phase': 'bereit', 'message': 'Bereit (Simulator, Raumfahrt)',
            'progress': 0.0, 'active_command': {}, 'cancel_pending': False,
            'last_rejection': '', 'rooms': [r[0] for r in RAEUME.values() if r[3]],
        })

    # ------------------------------------------------------------ Aufträge

    def starten(self, befehl):
        """``go_to_room``: annehmen oder mit Grund ablehnen (dann ``False``)."""
        self.takt()
        raum_id = befehl.get('room_id')
        grund = None
        if self.fahrt is not None:
            grund = 'Es laeuft bereits eine Mission'
        elif self.notaus:
            grund = NOTAUS_ABGELEHNT
        elif raum_id not in RAEUME or RAEUME[raum_id][0] != befehl.get('room'):
            grund = f"Raum {befehl.get('room')!r} passt nicht zur ID {raum_id!r}"
        elif RAEUME[raum_id][3] is None:
            grund = f"Raum {befehl.get('room')!r} hat kein Fahrziel"
        if grund is not None:
            self.status['last_rejection'] = grund
            return False
        scheitert = self.versperrt.get(raum_id, 0) > 0
        if scheitert:
            self.versperrt[raum_id] -= 1
        self.fahrt = (weg(self.standort, raum_id), self.uhr(), raum_id, scheitert)
        self.status.update({
            'state': 'running', 'phase': 'nav2_ziel_senden', 'progress': 0.0,
            'message': f"Fahrt zu '{RAEUME[raum_id][0]}' wird gestartet.",
            'active_command': dict(befehl), 'cancel_pending': False, 'last_rejection': '',
        })
        return True

    def abbrechen(self):
        self.takt()
        if self.fahrt is None:
            self.status['last_rejection'] = 'Keine laufende Mission'
            return
        self._anhalten('Mission durch GUI abgebrochen', 'Raumfahrt abgebrochen.')

    def notaus_setzen(self, aktiv):
        """NOT-AUS beendet eine Fahrt auf demselben Weg wie ein Abbruch.

        Wie beim mission_manager steht das Ende erst fest, wenn Nav2 es
        bestätigt hat; ``/safety/estop`` meldet den NOT-AUS vorher.
        """
        self.takt()
        self.notaus = aktiv
        if aktiv and self.fahrt is not None:
            self._anhalten('NOT-AUS: Raumfahrt wird beendet', 'NOT-AUS: Raumfahrt beendet.')

    def _anhalten(self, grund, endmeldung):
        if self.abbruch_ab is None:
            self.abbruch_ab = self.uhr()
        self.endmeldung = endmeldung
        self.status.update({
            'phase': 'abbruch_angefordert', 'cancel_pending': True,
            'message': f'{grund}; warte auf Action-Bestaetigung ...',
        })

    def _ende(self, zustand, phase, meldung, **mehr):
        self.fahrt = self.abbruch_ab = None
        self.status.update({'state': zustand, 'phase': phase, 'message': meldung,
                            'cancel_pending': False, **mehr})

    # ---------------------------------------------------------------- Takt

    def takt(self):
        """Standort und Status auf jetzt bringen."""
        if self.fahrt is None:
            return
        punkte, beginn, raum_id, scheitert = self.fahrt
        jetzt = self.uhr()
        ganz = laenge(punkte)
        steht_ab = self.abbruch_ab
        strecke = ((steht_ab or jetzt) - beginn) * TEMPO_M_S * self.tempo
        ende = ganz / 2 if scheitert else ganz
        self.standort = punkt_auf(punkte, min(strecke, ende))
        if steht_ab is not None:
            if jetzt - steht_ab >= 0.4:
                self._ende('canceled', 'abgebrochen', self.endmeldung)
            return
        if strecke < ende:
            self.status.update({
                'phase': 'fahre_zum_raum',
                'message': f'Noch {ganz - strecke:.2f} m bis zum Raumziel.',
                'progress': min(0.99, strecke / ganz),
            })
        elif scheitert:
            self._ende('failed', 'fehler', VERSPERRT)
        else:
            self.standort = RAEUME[raum_id][3]
            self._ende('success', 'angekommen', 'Raumziel erreicht.', progress=1.0)

    # ---------------------------------------------------------- Nachrichten

    def karte(self, geladen):
        breite, hoehe, zellen = self.zellen
        jetzt = time.time()
        return {
            'header': {'stamp': _stempel(jetzt), 'frame_id': 'map'},
            'info': {
                'map_load_time': _stempel(geladen), 'resolution': AUFLOESUNG,
                'width': breite, 'height': hoehe,
                'origin': {'position': {'x': URSPRUNG[0], 'y': URSPRUNG[1], 'z': 0.0},
                           'orientation': {'x': 0.0, 'y': 0.0, 'z': 0.0, 'w': 1.0}},
            },
            'data': list(zellen),
        }

    def pose(self):
        """``geometry_msgs/PoseStamped`` auf ``/robot_map_manager/robot_pose``."""
        x, y = welt(self.standort[0], self.standort[1])
        halb = self.standort[2] / 2
        return {
            'header': {'stamp': _stempel(time.time()), 'frame_id': 'map'},
            'pose': {'position': {'x': x, 'y': y, 'z': 0.0},
                     'orientation': {'x': 0.0, 'y': 0.0,
                                     'z': math.sin(halb), 'w': math.cos(halb)}},
        }


def _stempel(zeit):
    sekunden = int(zeit)
    return {'sec': sekunden, 'nanosec': int((zeit - sekunden) * 1_000_000_000)}

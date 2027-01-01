"""Fundbuch: Was hat der Sucher wo auf der Karte gesehen, und wann? (S-3b)

Zwei Teile, beide ohne ROS, damit sie sich pruefen lassen:

``Standort``  sagt, ob Amadeus seinen Platz auf der Karte kannte, als ein Bild
              aufgenommen wurde. Nur dann ist der berechnete Ort etwas wert.
``Fundbuch``  fasst Sichtungen zu Funden zusammen, ordnet sie einem Raum zu und
              legt sie je Karte in einer Datei ab.

Orte in Metern im Rahmen der Karte. Zeiten der Funde: Sekunden seit 1970 auf dem
Rechner des Suchers. Zeiten im ``Standort``: Uhr des Roboters, wie im Bild.
Die Ablage enthaelt Orte der Wohnung und bleibt auf diesem Rechner.
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path
from statistics import median
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

Punkt = Tuple[float, float]
Sichtung = Tuple[str, float, float, float, float]       # Gegenstand, x, y, z, Sicherheit


# ---------------------------------------------------------------- Standort

class Standort:
    """Zeitraum, in dem der Roboter ohne Unterbrechung wusste, wo er ist.

    Quelle ist die Meldung des Waechters der Fahrsoftware
    (``/localization/status_json``: ready, map_fingerprint, reasons, time).
    """

    # Der Waechter meldet 5-mal je s. Nachgestellt mit 1 Mbit/s kamen seine Meldungen zwischen den
    # Bildern bis 3 s zu spaet und einmal mit einer Luecke von 2,2 s an. Das macht das Netz, nicht
    # der Standort; springt der in einer Luecke, faellt es als Bewegung auf.
    LUECKE_S = 3.0          # erst nach einer so langen Luecke neu anfangen
    FRISCH_S = 5.0          # so lange nach der letzten Meldung gilt die Fahrsoftware noch als da
    NACHLAUF_S = 1.0        # so viel juenger als die letzte Meldung darf ein Bild sein

    def __init__(self) -> None:
        self.karte: Optional[str] = None
        self.grund = 'keine Meldung zum Standort'
        self._ab = self._bis = None
        self._ankunft = -math.inf

    def meldung(self, text: str, jetzt: float = 0.0) -> None:
        self._ankunft = jetzt
        try:
            m = json.loads(text)
            zeit, bereit, karte = float(m['time']), m['ready'] is True, m.get('map_fingerprint')
        except (ValueError, KeyError, TypeError):
            self._ab = self._bis = None
            self.grund = 'Meldung zum Standort nicht lesbar'
            return
        if not bereit or not isinstance(karte, str) or not karte:
            self._ab = self._bis = None
            gruende = m.get('reasons')
            erster = str(gruende[0])[:120] if isinstance(gruende, list) and gruende else 'ohne Grund'
            self.grund = f'Standort nicht sicher ({erster})'
            return
        if self._bis is None or karte != self.karte or not 0.0 <= zeit - self._bis <= self.LUECKE_S:
            self._ab = zeit
        self.karte, self._bis, self.grund = karte, zeit, ''

    def hindernis(self, jetzt: float) -> str:
        """Warum der Standort gerade nicht sicher ist; leer: Er ist es. ``jetzt`` wie in ``meldung``."""
        return self.grund if self.frisch(jetzt) or not math.isfinite(self._ankunft) else 'keine frische Meldung zum Standort'

    def frisch(self, jetzt: float) -> bool:
        """Meldet sich die Fahrsoftware ueberhaupt noch?"""
        return jetzt - self._ankunft <= self.FRISCH_S

    def gilt(self, aufnahme: float) -> bool:
        """War der Standort sicher, als dieses Bild aufgenommen wurde?"""
        return self._ab is not None and self._ab <= aufnahme <= self._bis + self.NACHLAUF_S


# ---------------------------------------------------------------- Raeume

def raeume_lesen(text: str) -> Tuple[Optional[str], str, List[dict]]:
    """(Fingerabdruck, Name, Raeume) aus ``/semantic_map/status_json``."""
    try:
        karte = json.loads(text).get('semantic_map') or {}
        bezug = karte.get('map_ref') or {}
        raeume = []
        for raum in karte.get('rooms') or []:
            ecken = [(float(p['x']), float(p['y'])) for p in raum['polygon']]
            if len(ecken) >= 3:
                raeume.append({'id': str(raum['id']), 'name': str(raum['name']), 'ecken': ecken})
        finger = bezug.get('fingerprint')
        return (finger if isinstance(finger, str) and finger else None), str(bezug.get('name') or ''), raeume
    except (ValueError, KeyError, TypeError, AttributeError):
        return None, '', []


def im_vieleck(x: float, y: float, ecken: Sequence[Punkt]) -> bool:
    innen = False
    for (x1, y1), (x2, y2) in zip(ecken, list(ecken[1:]) + [ecken[0]]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            innen = not innen
    return innen


def abstand_zum_rand(x: float, y: float, ecken: Sequence[Punkt]) -> float:
    kleinster = math.inf
    for (x1, y1), (x2, y2) in zip(ecken, list(ecken[1:]) + [ecken[0]]):
        laenge = (x2 - x1) ** 2 + (y2 - y1) ** 2
        t = 0.0 if laenge == 0.0 else max(0.0, min(1.0, ((x - x1) * (x2 - x1) + (y - y1) * (y2 - y1)) / laenge))
        kleinster = min(kleinster, math.hypot(x - x1 - t * (x2 - x1), y - y1 - t * (y2 - y1)))
    return kleinster


def raum_bei(x: float, y: float, raeume: Iterable[dict], rand_m: float = 0.5,
             steht_in: Optional[str] = None) -> Optional[dict]:
    """Der Raum, in dem der Punkt liegt.

    Die Grenzen sind von Hand in der App gezeichnet: Sie ueberlappen an Tueren
    (dann zaehlt der Raum, in dem der Punkt tiefer liegt) und lassen Moebel an
    der Wand gern aus (dann ein Raum bis ``rand_m`` daneben). Dort zuerst
    ``steht_in``, der Raum des Roboters: Der naechste waere hinten auf der
    Arbeitsplatte manchmal der hinter der Wand.
    """
    drin, nah = [], []
    for raum in raeume:
        rand = abstand_zum_rand(x, y, raum['ecken'])
        if im_vieleck(x, y, raum['ecken']):
            drin.append((-rand, raum))
        elif rand <= rand_m:
            nah.append((rand, raum))
    wahl = drin or [e for e in nah if e[1]['id'] == steht_in] or nah
    return min(wahl, key=lambda e: e[0])[1] if wahl else None


# ---------------------------------------------------------------- Funde

def zur_mitte(kamera: Punkt, vorn: Punkt, breite: float, hoechstens: float = 0.10) -> Punkt:
    """Von der gemessenen Vorderseite zur Mitte des Gegenstands, waagerecht in Blickrichtung.

    Die Tiefe misst nur die nahe Seite. Tassen, Flaschen und Schuesseln sind
    etwa so tief wie breit, also liegt die Mitte eine halbe Breite dahinter.
    Ohne das laege dieselbe Tasse von zwei Seiten aus an zwei Orten.
    """
    weg = math.dist(kamera, vorn)
    um = max(0.0, min(hoechstens, breite / 2)) / weg if weg > 0.0 else 0.0
    return vorn[0] + um * (vorn[0] - kamera[0]), vorn[1] + um * (vorn[1] - kamera[1])


class Fundbuch:
    GLEICH_M = 0.25         # naeher beieinander ist derselbe Gegenstand (Standort und Kamera zusammen)
    GLEICH_HOCH_M = 0.30
    NOETIG = 3              # erst so viele Bilder machen einen Fund, ein einzelner Fehltreffer nicht
    LETZTE = 15             # der Ort ist der Median der letzten Sichtungen
    VERDACHT_S = 600.0      # was in dieser Zeit nicht zum Fund wird, faellt weg
    HOECHSTENS = 200

    def __init__(self, ordner: Optional[Path] = None, boden_z: float = 0.0):
        self.ordner = None if ordner is None else Path(ordner).expanduser()
        self.boden_z = boden_z          # so hoch liegt der Fussboden im Rahmen der Karte
        self.karte: Optional[str] = None
        self.karte_name = ''
        self.raeume: List[dict] = []
        self.hinweis = ''               # etwas fuer das Protokoll, etwa eine kaputte Ablage
        self._funde: List[dict] = []

    # ------------------------------------------------------------ Karte

    def karte_setzen(self, karte: str, name: str = '', raeume: Sequence[dict] = ()) -> bool:
        """Andere Karte: deren Funde laden. Dieselbe: nur die Raeume auffrischen. Wahr, wenn sich etwas aendert."""
        neu = karte != self.karte
        anders = neu or list(raeume) != self.raeume
        self.karte, self.karte_name, self.raeume = karte, name, list(raeume)
        if neu:
            self._funde = self._laden()
        return anders

    def _datei(self) -> Optional[Path]:
        return None if self.ordner is None or self.karte is None else self.ordner / f'{self.karte[:16]}.json'

    def _laden(self) -> List[dict]:
        datei = self._datei()
        if datei is None or not datei.exists():
            return []
        try:
            daten = json.loads(datei.read_text(encoding='utf-8'))
            if daten['fassung'] != 1 or daten['karte'] != self.karte:
                raise ValueError('andere Karte oder Fassung')
            for fund in daten['funde']:
                if not (isinstance(fund['nr'], int) and fund['orte']
                        and all(math.isfinite(fund[k]) for k in ('x', 'y', 'z', 'zuerst', 'zuletzt', 'gesehen'))):
                    raise ValueError('unvollstaendiger Fund')
            self.boden_z = float(daten.get('boden_z', self.boden_z))
            return daten['funde']
        except (ValueError, KeyError, TypeError) as fehler:
            beiseite = datei.with_suffix('.defekt')
            os.replace(datei, beiseite)             # nicht ueberschreiben, vielleicht laesst sie sich retten
            self.hinweis = f'Fundbuch nicht lesbar ({fehler}), beiseitegelegt als {beiseite.name}'
            return []

    def speichern(self) -> None:
        datei = self._datei()
        if datei is None:
            return
        datei.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        daneben = datei.with_suffix('.neu')
        daneben.write_text(json.dumps({'fassung': 1, 'karte': self.karte, 'name': self.karte_name, 'raeume': self.raeume,
                                       'boden_z': self.boden_z, 'funde': self._funde}, ensure_ascii=False), encoding='utf-8')
        os.replace(daneben, datei)

    # ------------------------------------------------------------ Eintragen

    def bild(self, sichtungen: Iterable[Sichtung], zeit: float, roboter: Optional[Punkt] = None) -> Dict[int, int]:
        """Alles eintragen, was auf einem Bild zu sehen war. ``roboter``: wo er dabei stand.

        Je Bild und Fund zaehlt nur die sicherste Sichtung. Zurueck kommt zu
        jeder Fundnummer, welche Sichtung es war (Stelle in der Liste).
        """
        if self.karte is None:
            raise ValueError('ohne Karte kein Fund')
        steht = raum_bei(*roboter, self.raeume) if roboter is not None else None
        schon: Dict[int, int] = {}
        for i, (gegenstand, x, y, z, sicherheit) in sorted(enumerate(sichtungen), key=lambda e: -e[1][4]):
            if not all(map(math.isfinite, (x, y, z))):
                continue
            fund = self._derselbe(gegenstand, x, y, z)
            if fund is None:
                fund = {'nr': 1 + max((f['nr'] for f in self._funde), default=0), 'gegenstand': gegenstand,
                        'zuerst': zeit, 'gesehen': 0, 'orte': []}
                self._funde.append(fund)
            if fund['nr'] in schon:
                continue
            schon[fund['nr']] = i
            fund['orte'] = (fund['orte'] + [[round(x, 3), round(y, 3), round(z, 3)]])[-self.LETZTE:]
            fund['x'], fund['y'], fund['z'] = (median(o[i] for o in fund['orte']) for i in range(3))
            fund.update(zuletzt=zeit, gesehen=fund['gesehen'] + 1, sicherheit=round(sicherheit, 3),
                        steht_in=steht['id'] if steht else None)
        bleibt = [f for f in self._funde if f['gesehen'] >= self.NOETIG or zeit - f['zuletzt'] <= self.VERDACHT_S]
        self._behalten(sorted(bleibt, key=lambda f: f['zuletzt'])[-self.HOECHSTENS:])
        return schon

    def _behalten(self, funde: List[dict]) -> None:
        nummern = {f['nr'] for f in funde}
        for fund in self._funde:
            if fund['nr'] not in nummern and fund.get('bild_wert') and self.bilddatei(fund['nr']):
                self.bilddatei(fund['nr']).unlink(missing_ok=True)
        self._funde = funde

    def bilddatei(self, nr: int) -> Optional[Path]:
        """Hier liegt das Bild zu einem Fund. Es verlaesst diesen Rechner nicht."""
        datei = self._datei()
        return None if datei is None else datei.parent / 'bilder' / f'{datei.stem}_{nr}.jpg'

    def bild_noetig(self, nr: int, sicherheit: float) -> bool:
        """Lohnt sich ein neues Bild? Erst fuer bestaetigte Funde, dann nur, wenn es deutlich besser ist."""
        fund = next((f for f in self._funde if f['nr'] == nr), None)
        if self.ordner is None or fund is None or fund['gesehen'] < self.NOETIG \
                or sicherheit < fund.get('bild_wert', 0.0) + 0.03:
            return False
        fund['bild_wert'] = round(sicherheit, 3)
        return True

    def _derselbe(self, gegenstand: str, x: float, y: float, z: float) -> Optional[dict]:
        nah = [(math.hypot(x - f['x'], y - f['y']), f) for f in self._funde
               if f['gegenstand'] == gegenstand and abs(z - f['z']) <= self.GLEICH_HOCH_M]
        nah = [e for e in nah if e[0] <= self.GLEICH_M]
        return min(nah, key=lambda e: e[0])[1] if nah else None

    def vergessen(self, nr: Optional[int] = None) -> int:
        """Einen Fund streichen, ohne Nummer alle dieser Karte."""
        vorher = len(self._funde)
        self._behalten([] if nr is None else [f for f in self._funde if f['nr'] != nr])
        return vorher - len(self._funde)

    # ------------------------------------------------------------ Lesen

    def funde(self, gegenstand: Optional[str] = None) -> List[dict]:
        """Bestaetigte Funde, der juengste zuerst, mit Raum und Hoehe ueber dem Boden."""
        gut = [f for f in self._funde if f['gesehen'] >= self.NOETIG and gegenstand in (None, f['gegenstand'])]
        ausgabe = []
        for f in sorted(gut, key=lambda f: -f['zuletzt']):
            raum = raum_bei(f['x'], f['y'], self.raeume, steht_in=f.get('steht_in'))
            ausgabe.append({**{k: f[k] for k in ('nr', 'gegenstand', 'x', 'y', 'z', 'zuerst', 'zuletzt', 'gesehen',
                                                 'sicherheit')},
                            'hoehe': round(f['z'] - self.boden_z, 3), 'letzter_ort': f['orte'][-1],
                            'raum': raum['name'] if raum else None,
                            'raum_id': raum['id'] if raum else None})
        return ausgabe

    def meldung(self, zeit: float, standort: str = '', roboter: Optional[Punkt] = None,
                bilder: int = 0, erkannt: Optional[Dict[str, int]] = None, gesucht: bool = True) -> Dict[str, object]:
        """Inhalt von ``/ki_sehen/funde_json``.

        ``standort`` leer: Der Roboter steht und weiss, wo er ist. ``roboter``:
        sein Ort auf der Karte, gemeldet wird nur der Raum. ``bilder``: so viele
        hat der Sucher bisher ausgewertet, ``erkannt``: auf so vielen davon war
        der Gegenstand, auch wenn kein Fund daraus wurde. ``gesucht``: Jemand fragt.
        """
        raum = None if roboter is None else raum_bei(*roboter, self.raeume)
        return {'fassung': 1, 'zeit': zeit, 'standort_sicher': not standort, 'standort_grund': standort,
                'roboter_raum': raum['name'] if raum else None, 'bilder': bilder, 'erkannt': dict(erkannt or {}),
                'gesucht': gesucht,
                'karte': None if self.karte is None else {'fingerabdruck': self.karte, 'name': self.karte_name},
                'funde': self.funde()}

"""Wann der Sucher den Kamerabildern zuhoert (Linie ki_sehen, seit S-3a).

Der Kameratreiber verschickt jedes Bild in dem Faden, der die Kamera ausliest.
Ist das WLAN langsamer als die Kamera, stauen sich davor bis zu etwa 30 Bilder,
und jedes kommt Sekunden zu spaet an (S-3a, 27.12.2026: Tiefe bis 5,7 s).
Verschickt wird aber nur, wenn jemand zuhoert: Hoert der Sucher kurz weg, ist
der Stau sofort leer. Darum zwei Regeln:

* nur zuhoeren, solange jemand sucht,
* kurz weghoeren, sobald die Bilder deutlich spaeter kommen als am Anfang oder
  lange kein vollstaendiges Bildpaar mehr kam.

Ohne ROS, damit es sich pruefen laesst. Alle Zeiten in Sekunden.
"""
from __future__ import annotations

from typing import Dict, Optional

EWIG = float('inf')


class Zuhoeren:
    PAUSE = 'weggehoert'

    def __init__(self, halten_s: float = 10.0, verzug_s: float = 2.0,
                 pause_s: float = 2.0, stille_s: float = 10.0):
        if min(halten_s, verzug_s, pause_s, stille_s) <= 0.0:
            raise ValueError('Zeiten fuer das Zuhoeren muessen groesser als 0 sein')
        self.halten_s, self.verzug_s = halten_s, verzug_s
        self.pause_s, self.stille_s = pause_s, stille_s
        self.an = False
        self._bis = -EWIG               # so lange sucht jemand
        self._pause_bis = self._an_seit = -EWIG
        self._frueh: Dict[str, float] = {}     # kleinster Verzug je Bildstrom
        self._stau = False
        self._letztes: Optional[float] = None  # Aufnahmezeit des letzten Paars
        self._neue_suche()

    def _neue_suche(self) -> None:
        self._seit: Optional[float] = None
        self._zuletzt = 0.0
        self.paare = self.pausen = 0
        self.luecke = 0.0
        self.erstes: Optional[float] = None     # so lange dauerte es bis zum ersten Paar

    def anfrage(self, jetzt: float) -> None:
        """Jemand sucht. Ab jetzt noch ``halten_s`` lang zuhoeren."""
        self._bis = jetzt + self.halten_s

    def gesucht(self, jetzt: float) -> bool:
        return jetzt < self._bis

    def bild(self, strom: str, aufnahme: float, jetzt: float) -> None:
        """Ein Bild ist angekommen.

        Es zaehlt nur, wie viel spaeter es kommt als das puenktlichste seit dem
        Zuhoeren. Die Uhren der beiden Rechner duerfen darum verschieden gehen.
        """
        verzug = jetzt - aufnahme
        self._frueh[strom] = min(verzug, self._frueh.get(strom, verzug))
        if verzug - self._frueh[strom] > self.verzug_s:
            self._stau = True

    def paar(self, aufnahme: float, jetzt: float) -> bool:
        """Ein vollstaendiges Bildpaar liegt bereit. Falsch, wenn es schon dran war."""
        if aufnahme == self._letztes:
            return False
        self._letztes = aufnahme
        self.paare += 1
        if self.erstes is None and self._seit is not None:
            self.erstes = jetzt - self._seit
        self.luecke = max(self.luecke, jetzt - self._zuletzt)
        self._zuletzt = jetzt
        return True

    def takt(self, jetzt: float, darf: bool = True) -> bool:
        """Regelmaessig aufrufen: Soll der Sucher gerade zuhoeren?

        ``darf`` falsch: Ein Bild waere jetzt nichts wert, etwa in der Fahrt.
        """
        if not darf:
            self.an = False
            self._zuletzt = jetzt
        elif self.an:
            still = jetzt - max(self._zuletzt, self._an_seit) > self.stille_s
            if jetzt >= self._bis:
                self.an = False
            elif self._stau or still:
                self.an = False
                self.pausen += 1
                self._pause_bis = jetzt + self.pause_s
        elif self._pause_bis <= jetzt < self._bis:
            if self._seit is None:
                self._seit = self._zuletzt = jetzt
            self.an, self._an_seit = True, jetzt
            self._stau, self._frueh = False, {}
        return self.an

    def fertig(self, jetzt: float) -> Optional[str]:
        """Nach dem Ende einer Suche einmal: eine Zeile fuer das Protokoll."""
        if self.an or self._seit is None or jetzt < self._bis:
            return None
        erstes = 'keins' if self.erstes is None else f'nach {self.erstes:.1f} s'
        text = (f'{self._bis - self._seit:.0f} s zugehoert, {self.paare} Bildpaare ausgewertet (erstes {erstes}), '
                f'laengste Luecke {self.luecke:.1f} s, {self.pausen}-mal {self.PAUSE}')
        self._neue_suche()
        return text


class Abruf(Zuhoeren):
    """Bildpaare einzeln abholen, statt einem Strom zuzuhoeren (seit S-3).

    Neben der Kamera laeuft dafuer ``ki_sehen/werkzeuge/bilder_auf_abruf.py``. So
    ist hoechstens ein Bildpaar unterwegs, wie langsam das WLAN auch ist, und die
    Meldungen der Fahrsoftware bleiben nicht hinter den Bildern stecken.
    """

    PAUSE = 'nachgefragt'

    def __init__(self, halten_s: float = 10.0, frist_s: float = 8.0):
        super().__init__(halten_s=halten_s)
        if frist_s <= 0.0:
            raise ValueError('Zeiten fuer das Zuhoeren muessen groesser als 0 sein')
        self.frist_s = frist_s
        self._offen: Optional[float] = None     # seit wann ein Bildpaar unterwegs ist

    def bild(self, strom: str, aufnahme: float, jetzt: float) -> None:
        """Wie spaet ein Bild kommt, spielt hier keine Rolle."""

    def paar(self, aufnahme: float, jetzt: float) -> bool:
        neu = super().paar(aufnahme, jetzt)
        if neu:
            self._offen = None
        return neu

    def takt(self, jetzt: float, darf: bool = True) -> bool:
        """Regelmaessig aufrufen: Soll der Sucher jetzt ein Bildpaar anfordern?"""
        if not darf or jetzt >= self._bis:
            self._offen = None
            if not darf:
                self._zuletzt = jetzt
            return False
        if self._seit is None:
            self._seit = self._zuletzt = jetzt
        if self._offen is not None:
            if jetzt - self._offen < self.frist_s:
                return False
            self.pausen += 1                    # verloren gegangen, noch einmal
        self._offen = jetzt
        return True

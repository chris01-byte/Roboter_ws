"""KI-Aufträge: aus einem Auftrag in Worten genau einen nächsten Schritt machen.

Reines Python ohne ROS. Läuft auf dem KI-Rechner im Haus; die App fragt,
die KI schlägt vor, Christopher bestätigt, und nur die App beauftragt den
Roboter (Konzept in ``ki_auftraege/KONZEPT.md``).

Module:
    vertrag     Anfrage und Entscheidung: prüfen, kodieren, Grenzen.
    verstehen   Was das Modell liest und herausschreibt: verlangt, Orte der Reihe nach.
    modelle     Woher die Antwort kommt: lokal (Ollama), Claude, einfach (Regel).
    namensprobe Welcher beschriftete Raum ein genannter Ort ist; ohne KI.
    planen      Daraus der nächste Schritt; ohne KI.
    entscheider Der Ablauf: feste Regeln, Modell, Plan, Rückfall.
"""

SCHEMA_VERSION = 1

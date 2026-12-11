"""KI-Aufträge: aus einem Auftrag in Worten genau einen nächsten Schritt machen.

Reines Python ohne ROS. Läuft auf dem KI-Rechner im Haus; die App fragt,
die KI schlägt vor, Christopher bestätigt, und nur die App beauftragt den
Roboter (Konzept in ``ki_auftraege/KONZEPT.md``).

Module:
    vertrag     Anfrage und Entscheidung: prüfen, kodieren, Grenzen.
    anweisung   Was das Modell zu lesen bekommt (ohne Raumnamen im festen Teil).
    modelle     Woher die Antwort kommt: lokal (Ollama), Claude, einfach (Regel).
    entscheider Die Prüfungen rund um das Modell: Regeln vorher, Prüfung danach.
"""

SCHEMA_VERSION = 1

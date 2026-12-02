# Handkartierung in der App – aktueller Status

**02.12.2026 (abends): K-0 beauftragt, Entscheidung zu Fernbedienung und
Nahbereichssensoren.** Christopher: „Totmannschalter und Nahbereichssensoren brauchen wir nicht. Handfahrt mit dem DualShock hat bisher gut funktioniert, habe ich die Taste los gelassen ist der Roboter auch gestoppt! Das verkomplizieren wir nicht weiter. Beginne nun mit K-0.“
- Die Fernbedienung bleibt, wie sie ist (keine Totmann-Taste, Schnellgang
  mit R1); die Kartiersitzung startet keine Nahbereichssensoren und keinen
  Kollisionsmonitor (Konzept 0.3, Abschnitt 7 und 10).
- Für den Funkabriss mit gedrückter Taste bleibt in K-2 eine kurze Probe
  ohne scharfen Antrieb und ohne neue Software; das Loslassen ist erprobt.
- **Offener Auftrag: K-0** ([AUFTRAG.md](AUFTRAG.md)): Nachsehen am Jetson,
  nur lesen.

**02.12.2026: Konzept als Entwurf 0.2, nichts gebaut, kein Auftrag.**
Entscheidung des Projektinhabers vom 02.12.2026: automatisches Erkennen von
Türen und automatisches Kartieren auf Eis; stattdessen das Werkzeug „Wohnung
kartografieren“ in der App ([KONZEPT.md](KONZEPT.md), MASTERPLAN §11).

- **Bestand gelesen** (sieben Durchgänge, eine Gegenprüfung) und **Konzept
  gegengeprüft** (drei Durchgänge, 40 Befunde, eingearbeitet in 0.2).
- **Am Roboter belegt** (August 2026, ein Zimmer): Laser-Karte bei Handfahrt,
  Raum darauf, Wiederfinden, Fahrt zum Raum; Raumeditor der App an der
  Testkarte.
- **Seither geändert und von Hand nie gefahren:** berichtigte
  Laser-Drehrichtung (16.08.), Kreisel HWT601 gegen das Schwanken auf
  Fliesen.
- **Am Roboter ist für diese Linie nichts gelaufen.**

## Was nicht geprüft ist

Alles in KONZEPT.md Abschnitt 13: kein Lauf mit dem heutigen Softwarestand;
Verhalten der Fernbedienung bei Funkabriss; Wirkung und Reichweite des
Halts; wie die Wohnungskarte vom August entstand.

## Genau ein nächster Schritt

K-0 am Jetson ausführen ([AUFTRAG.md](AUFTRAG.md), nur lesen) und den
Bericht `~/handkartierung_bericht_k0.md` hier auswerten.

# K-6b2 – Wiederholung: Fahrziele und NOT-AUS mit der neuen App, ohne Antrieb (09.12.2026)

Auftrag: diese `AUFTRAG.md`. Ausgeführt am 09.12.2026 ab 06:01 auf dem Jetson
mit `e8444c2`, ohne Build (Release `k6b-20261208_1826`; `src/` seit `593f095`
unverändert, geprüft); Bericht `~/handkartierung_bericht_k6b2w.md`, von
Christopher hochgeladen und hier ausgewertet. **Amadeus fuhr nicht**;
`/cmd_vel` hatte bei jeder Prüfung 0 Abnehmer. Kein fremder Start.

## Ergebnis

1. **Tests unter Humble:** 640 bestanden, 9 übersprungen.
2. **Wiederfinden:** An Christophers erster Stelle wieder nicht eindeutig
   (Abstand zum Zweitbesten 1,121 bis 1,130 < 1,150, Nav2 deshalb inaktiv).
   Nach dem Auftrag beendet, Amadeus in die Mitte des Labors geschoben, ein
   Neustart: eindeutiger Treffer (Score 0,958), AMCL bestätigt, Nav2 aktiv,
   **BEREIT (ohne Antrieb)**. Startplatz 0,96 m frei.
3. **Fahrziele mit der neuen App:** Labor neu gesetzt (0,67 m frei), auf
   Nachfrage Küche (0,61 m) und Wohnzimmer (0,71 m); Raumspeicher Revision 7
   → 12. Bad und Schlafzimmer ohne Fahrziel. Zur Leiste unter der Karte gab
   Christopher keine Einzelheiten.
4. **NOT-AUS während einer laufenden Raumfahrt:** Raumfahrt zum Labor
   gestartet (06:36:15), nach 17 s NOT-AUS der App (06:36:32): `safety_monitor`
   aktiv, `mission_manager` „NOT-AUS: Raumfahrt wird beendet.“, Nav2-Ziel
   abgebrochen, Mission „abgebrochen (canceled)“ mit „NOT-AUS: Raumfahrt
   beendet.“. Christopher: „Nach dem Not-Aus wurde die Fahrt beendet“. Nach
   dem Lösen keine neue Mission, keine Befehle.
5. **Abbruch ohne Bewegung:** zweite Raumfahrt zum Labor („Noch 1.95 m bis
   zum Raumziel“), nach 30 s „Failed to make progress“, Mission
   „fehlgeschlagen“; Christopher: „Fahrt fehlgeschlagen“. Der Regler sandte
   600 Befehle ungleich null, durch das Fahrtor kam ohne Antrieb keiner.
6. **Kollisionsmonitor mit dem Laser, beide Richtungen:** mit Christopher
   davor 0 Befehle auf `/cmd_vel` und eine neue Zeile „Robot to stop due to
   StopVorne polygon“; nach „bin weg“ und 0 Laserpunkten im Haltebereich 92
   von 274 Befehlen auf `/cmd_vel` ungleich null (10 je Sekunde, dazwischen
   Nullen des Glätters).
7. **Ende:** BEREIT (ohne Antrieb), ein SIGINT, nichts übrig.

## Was daraus folgt

- Die Voraussetzungen für die erste Raumfahrt aus der Entscheidung vom
  07.12.2026 sind erfüllt: Prüfung ohne Antrieb bestanden, Fahrziele gesetzt,
  der NOT-AUS der App beendet eine laufende Raumfahrt.
- **Startplatz:** Die Mitte des Labors findet eindeutig zurück; Christophers
  erste Stelle zweimal nicht. Die erste Fahrt beginnt in der Labormitte.
- **Hinweis zum Auftrag:** Die `grep`-Zeile für `wiederfinden.txt` nahm bei
  einem angenommenen Treffer Zeilen mit Koordinaten mit (lokal, im Bericht
  maskiert). Künftige Aufträge filtern solche Zeilen.
- Die Küche hat nur 0,61 m Freiraum am Ziel und liegt hinter der 66-cm-Tür
  (bekannte Grenze der Simulation); für die ersten Fahrten nicht nutzen.

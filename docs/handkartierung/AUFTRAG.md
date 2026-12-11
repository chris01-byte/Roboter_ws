# Aktueller Auftrag der Handkartierung: keiner

Stand 11.12.2026: K-6i ist ausgeführt und ausgewertet
([Archiv](archiv/20261211-k6i-befehlskette/)). Die Stelle des Drehens ist
gefunden: Der Regler von Nav2 begrenzt seinen Drehbefehl gegen die gemessene
Drehrate, und der Antrieb folgt feinen Schritten nur langsam; beim
Richtungswechsel dreht der Befehl deshalb in die falsche Richtung. Die
Abhilfe (eine Einstellung im Profil der Raumfahrt) ist gebaut und in der
Simulation geprüft, aber nicht am Roboter. Der nächste Schritt, eine Fahrt
mit genau dieser einen Änderung (neuer Build, mit Aufzeichnung), braucht
eine Entscheidung und eine eigene Freigabe von Christopher; bis dahin läuft
am Roboter nichts für die Handkartierung.

**Am Jetson ist diese Datei seit K-6i lokal geändert** (nur die Überschrift,
nicht committet). Der nächste Auftrag setzt das vor dem `git pull` zurück.

Stand und nächster Schritt: [STATUS.md](STATUS.md).

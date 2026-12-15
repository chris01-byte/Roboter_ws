# Prüfreihe enge Türen (Simulation, 15.12.2026)

Daten zum [Prüfbericht](../../PRUEFBERICHT_ENGE_TUEREN.md), Auftrag KONZEPT
10.30. Erfundene Grundrisse (Familie G4), keine echten Wohnungsdaten.

- `fahrten.json`: je Reihe die Schalter, der Grundriss-Satz (`alt` =
  Grundrisse 1 bis 4, `neu` = Grundrisse 5, 6, 7, 9), die Rechenzeit und je
  gültiger Fahrt eine Zeile: angekommen; `klasse` (Ende nach dem Endtext:
  `planer` = „Weg versperrt“, `regler` = Abbruch des Reglers, `standort` =
  Lokalisierung verloren); `letzter_abbruch` und `planer_abbrueche` (aus dem
  Protokoll des Starts); `ende_naechste_tuer` (Breite der nächsten Öffnung
  und Abstand der Endlage zu ihrer Mitte); Fahrzeit, Strecke, Drehweg,
  Berührung, kleinster Abstand, Halte des Kollisionsmonitors, Meldungen des
  Reglers, Durchfahrten je Tür (Reihenfolge West, NordA, NordB, SuedA,
  SuedB, Ost), `wiederholt`. Die Laufordner selbst lagen im Arbeitsordner
  der Sitzung und sind nicht abgelegt.
- `auswertung.py`: rechnet alle Tabellen des Berichts aus `fahrten.json`
  (`python3 auswertung.py`, braucht nur numpy).
- `tabellen.md`: Ausgabe von `auswertung.py`.

Reihen: GL1 bis GL3 heute; V3 F; V4 F+N; V5 P+L+R; V6 F+P+L+R; V7 F+G; V8
F+G+P+L+R; V9 F+L+R; V10 F+P; V11 F+G+P; V12 F+G+L+R; V13 G+P; V14
F+G+N+P; V15 und V16 F+G+P mit 2,0 und 3,5 cm; V17 F+L; mit `N-` davor
dieselbe Variante auf den neuen Grundrissen (N-V18: F+R).

Schalter: F feine Felder der lokalen Kostenkarte (2,5 cm; `feld_cm` nennt
Abweichungen), N ohne Polster, G Planer-Grenze 0,25 m, P Türanflug-Weg
(Zwischenknoten), L Zielpunkt des Reglers 0,25 m voraus, R Drehen auf der Stelle ab 7°. Die
Änderungen selbst liegen als Patch unter `tools/simulation/experimente/`.

# Prüfreihe enge Türen (Simulation, 15./16.12.2026)

Daten zum [Prüfbericht](../../PRUEFBERICHT_ENGE_TUEREN.md), Auftrag KONZEPT
10.30. Erfundene Grundrisse (Familie G4), keine echten Wohnungsdaten.

- `fahrten.json`: je Reihe die Schalter, der Grundriss-Satz (`alt` =
  Grundrisse 1 bis 4, `neu` = Grundrisse 5, 6, 7, 9, `best` = Grundrisse 10
  bis 13, nur zur Bestätigung), die Rechenzeit und je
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
- `szenarien.json`: die vorhandenen Szenarien (gespielte Laborwohnung, g1,
  g2) je Variante, ein Lauf je Szenario; Tabelle mit
  `python3 szenarien_tabelle.py`.
- `kiste.json`: Szenario „Kiste erscheint auf dem Weg“, je Variante sechs
  Läufe.
- `anfahrt.py`, `anfahrt.txt`, `anfahrten.json`: Nachauswertung „Kommt er
  wirklich gerade an?“ (Bericht 5.10, seit 5.11 mit den Reihen des
  Einparkens). Je Anfahrt an einer Tür bis 0,80 m
  Versatz zur Türmitte und Winkel 0,60/0,45/0,35 m vor der Türebene,
  Einlenken, nächste Stelle, durch ja/nein. Das Skript liest die Laufordner
  (nicht abgelegt); `anfahrten.json` ist seine Zeilenausgabe, `anfahrt.txt`
  die Tabellen.

Reihen: GL1 bis GL3 heute; V3 F; V4 F+N; V5 P+L+R; V6 F+P+L+R; V7 F+G; V8
F+G+P+L+R; V9 F+L+R; V10 F+P; V11 F+G+P; V12 F+G+L+R; V13 G+P; V14
F+G+N+P; V15 und V16 F+G+P mit 2,0 und 3,5 cm; V17 F+L; mit `N-` davor
dieselbe Variante auf den neuen Grundrissen (N-V18: F+R), mit `B-` auf den
Grundrissen 10 bis 13 (B-heute, B-V3, B-V9, B-T5). Neuer Türweg (KONZEPT
10.31, Schalter T): T1 F+T, T2 F+G+T (erster Bau), T5 F+G+T nach der
Berichtigung (Wandrauschen, Gang in einer Linie). Einparken (KONZEPT 10.32,
Schalter E, Bericht 5.11): E1, E2, E4, E5 je F+E auf allen zwölf
Grundrissen (ohne Vorsilbe 1 bis 4, `N-` 5, 6, 7, 9, `B-` 10 bis 13); E4 ist
die maßgebliche Fassung, E5 wurde zurückgenommen. Seit 5.11 stehen die
Szenarien (`szenarien.json`) und die Kiste (`kiste.json`) auch mit E4 im
Archiv, und die Summen in `tabellen.md` zählen alle 49 Reihen.

Schalter: F feine Felder der lokalen Kostenkarte (2,5 cm; `feld_cm` nennt
Abweichungen), N ohne Polster, G Planer-Grenze 0,25 m, P Türanflug-Weg
(Versuch aus der Prüfreihe, Zwischenknoten), T Türweg (Neubau, tuerweg_planer), L Zielpunkt des Reglers 0,25 m voraus, R Drehen auf der Stelle ab 7°. Die
Änderungen selbst liegen als Patch unter `tools/simulation/experimente/`.

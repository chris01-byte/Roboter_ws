# K-6e – Umfahren im Flur, Rückfahrt, Halt aus voller Fahrt (10./11.12.2026)

Auftrag: diese `AUFTRAG.md` (Überschrift beim Archivieren um „– ausgeführt
am 10./11.12.2026, archiviert“ ergänzt, damit sie keine Fahrt mehr freigibt;
sonst unverändert). Ausgeführt am 10.12.2026 ab 23:26 bis 11.12.2026 00:13
auf dem Jetson mit `f303a4b`, **neuer Build** `k6e-20261210_2326` (14
Pakete, 174 s) mit `~/roboter_worktrees/k6e.env`; Tests unter Humble 734
bestanden, 12 übersprungen. Freigabe 23:43:27, wörtlich „freigegeben,
bereit“. Bericht `~/handkartierung_bericht_k6e.md`, von Christopher
hochgeladen und hier ausgewertet.

## Ergebnis

- **Start:** erster Start NICHT BEREIT nur wegen Startplatz 0,49 m (Grenze
  0,50 m); Christopher schob Amadeus freier, zweiter Start BEREIT mit
  „Umfahren: … wie vorgesehen“ und „Raumfahrt-Profil, Raumfahrt-Baum“ gleich
  dem Arbeitsstand.
- **Fahrt 1 (Labor, NOT-AUS):** Amadeus stand nach 0,9 s, Nachlauf 0,04 m,
  4°, aber beim NOT-AUS nur 0,06 m/s (Grenze des Auftrags 0,08 m/s; höchstes
  Tempo der ganzen Fahrt 0,07 m/s). Christopher verzichtete auf die
  Wiederholung: „Er bleibt stehen, die 0,06 m/s reichen mir, die vielen
  Umdrehungen müssen geklährt werden.“ Lösen setzte nichts fort.
- **Fahrt 2 (Flur):** fehlgeschlagen nach etwa 100 s („Controller patience
  exceeded“, Nav2-Raumfahrt fehlgeschlagen), 2,03 m Weg, 3,21 m vor dem
  Ziel; Amadeus „steht schräg in der Tür ziemlich nah am Türrahmen, hat
  nichts berührt“. Die Jacken erreichte er nicht. Kein „Weg versperrt“,
  kein StopVorne. Danach Startplatz 0,30 m, 209 Laserpunkte im Drehbereich,
  keine Rückfahrt; später „HWT-Prüfung nicht bereit
  (awaiting_explore_resume)“ (zweites Mal nach einer festgefahrenen Fahrt,
  wie in K-6d).
- **Drehen auf der Stelle:** In beiden Fahrten etwa 80 % der
  Befehlssekunden reines Drehen, meist rechts herum, die Hälfte mit der
  Höchstrate 0,2 rad/s: Fahrt 1 1165° auf 2,24 m in 112 s, Fahrt 2 1127°
  auf 2,03 m. Der Restabstand stieg in Fahrt 1 24-mal (Neuplanung), in
  Fahrt 2 12-mal. Zum Vergleich: K-6c 248° auf 1,79 m (Planung nur auf der
  Karte); Simulation `gleicher_raum` auf `dacf007` 121°, eine Neuplanung.
  Im Protokoll einmal „Planner loop missed its desired rate“.

## Was daraus folgt

- **Umfahren Schritt a taugt so nicht für den Roboter.** Die Planung mit
  dem Laser plant in der echten Wohnung ständig neu; Amadeus dreht sich zum
  jeweils neuen Weg und kommt kaum voran. In der Simulation (Laser mit 1 cm
  Rauschen, AMCL auf idealer Odometrie, keine Menschen) zeigte sich das
  nicht. Die Ursache ist nicht belegt; Kandidaten: Korrekturen von AMCL, mit
  denen die Laserpunkte in der Karte wandern, Christopher im Laserbild,
  Reflexe oder Möbel nahe am Weg, Rechenlast (2 Hz auf dem Jetson). Vor
  einer Änderung messen (welche Wege, wie oft, warum ungültig).
- **Halt beim NOT-AUS** aus 0,06 m/s: 0,9 s, 0,04 m – gut, aber nicht aus
  voller Fahrt (0,10 m/s).
- **HOLD des Rad-/Kreisel-Wächters** nach einer festgefahrenen Fahrt zum
  zweiten Mal (K-6d, K-6e): ein Muster, das eine eigene Klärung braucht.
- **Startplatz 0,49 m:** Die 50-cm-Regel griff knapp; Christopher schob.

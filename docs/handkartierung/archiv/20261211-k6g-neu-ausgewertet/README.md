# K-6g – Aufzeichnung von K-6f neu ausgewertet (11.12.2026, ohne Antrieb)

Auftrag: diese `AUFTRAG.md` (Überschrift beim Archivieren ergänzt).
Ausgeführt am 11.12.2026 ab 02:25 auf dem Jetson mit `29d7df7`, ohne Start
und ohne Fahrt; Tests 51 bestanden, 1 übersprungen; Auswertung
„raumfahrt_messung 2“ ohne Fehler. Bericht
`~/handkartierung_bericht_k6g.md`, von Christopher hochgeladen.

## Ergebnis (Fahrt 1 von K-6f, Labor)

- **Der Weg war einfach:** 1,70 m lang bei 1,68 m Luftlinie, stärkster Knick
  21°, kein Knick über 45°, keine Umkehr; Hindernisse mindestens 0,51 m
  entfernt (Median 0,87 m), kein Wegpunkt in der Polsterung.
- **Amadeus folgte ihm schlecht:** Abstand zum Weg Median 21 cm, bis 40 cm;
  dem Ziel nie näher als 15 cm (Nav2 meldete trotzdem „angekommen“ –
  Toleranz 0,15 m; das erklärt, warum die App nicht „schon am Fahrziel“
  zeigte). **48 % der Zeit blickte er mehr als 90° gegen den Weg.**
- **Er drehte auf der Stelle nur links herum, auch wenn der Zielpunkt rechts
  lag:** 26 kurze Drehphasen (Median 12°). Phasen 1 bis 5: Zielpunkt links
  (159° → 31°), Drehung links – richtig. **Phasen 6 bis 9: Zielpunkt rechts
  (−47° → −155°), Drehung trotzdem links** – vom Zielpunkt weg, bis er hinter
  Amadeus herum wieder links lag (Phasen 10 bis 12: 167° → 128°). Beim Drehen
  mit seitlichem Zielpunkt drehte er nur zu 80 % zu ihm hin; rechts herum auf
  der Stelle: 0°.
- **Messung und Regler sind in Ordnung:** Drehrate der Odometrie und der Lage
  stimmen überein (Vorzeichen 100 %, Verhältnis 1,00, kein Verzug); Takt des
  Reglers 20 Hz (Median 0,050 s, längste Lücke 0,39 s, 2 % über 0,1 s).
  Am Anfang stand Amadeus fast verkehrt herum zum Weg (167°).

## Was daraus folgt

- Nav2 will nach rechts drehen, Amadeus dreht aber nach links. Fehler in
  Planung, Lokalisierung oder Messung passen nicht dazu.
- **Verdacht: Der Servo (ESS23-RS) wechselt seine Drehrichtung nicht, solange
  er läuft.** `base_hardware` gibt den Startimpuls (0x0027) nur aus dem
  Stillstand und schreibt danach nur noch den vorzeichenbehafteten Sollwert
  (0x001D). Gemessen ist das nie: AT-1b und AT-2 prüften Rampen und Stufen in
  derselben Richtung; Richtungswechsel kamen dort immer nach einem Halt.
  Schon in SH-8b (14.11.2026) verweigerte Amadeus nach einer Rückfahrt jede
  Drehung.
- **Simulation (Cloud, nur Analyse):** Das Antriebsmodell kennt dafür
  `richtungswechsel` („frei“ wie bisher, „betrag“: Richtung bleibt bis zum
  nächsten Stillstand, „null“: Gegenrichtung wirkt wie 0). `gleicher_raum`
  mit „betrag“ kreiselt wie Amadeus in K-6f: 76 % der Zeit auf der Stelle,
  Zielpunkt 48 % hinten, Blick 47 % gegen den Weg, nur 34 % zum Zielpunkt
  hin (er kommt dort gar nicht an). Mit „frei“ (bisher) nie; mit „null“
  bleibt er stehen statt zu kreiseln.
- Das erklärt auch, warum K-6c und K-6d gut liefen: Beim Fahren in Kurven
  laufen beide Räder vorwärts, kein Rad muss die Richtung wechseln. Erst wenn
  Amadeus erst auf der Stelle drehen und dann losfahren muss oder mitten in
  der Fahrt die Drehrichtung wechselt, bleibt ein Rad in der alten Richtung.
- Nächster Schritt: das am Antrieb messen (Antriebsprobe „Richtungswechsel“,
  eigene Freigabe), erst danach eine getrennte Korrektur in `base_hardware`.

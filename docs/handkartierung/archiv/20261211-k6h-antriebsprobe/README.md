# K-6h – Antriebsprobe Richtungswechsel, aufgebockt (11.12.2026, mit Antrieb)

Auftrag: diese `AUFTRAG.md` (Überschrift beim Archivieren ergänzt).
Ausgeführt am 11.12.2026, 04:18–04:42, auf dem Jetson mit `560e8dc`, ohne
Build (Release `k6e-20261210_2326`), Amadeus aufgebockt, nur die Basis der
Raumfahrt (`raumfahrt_basis.launch.py`, 100 ms). Tests 31/6 ohne ROS, 6/6
über ROS. Freigabe: Christopher auf A zuerst „los gehts“, auf Nachfrage
„freigebe bereit“ (als Freigabe gewertet). Bericht
`~/handkartierung_bericht_k6h.md`, von Christopher hochgeladen.

**Abweichung vom Auftrag:** drei statt höchstens zwei Durchgänge. Nach dem
zweiten bat Christopher um einen weiteren („nein wiedehole den test dann
passe ich genauer auf“), wählte auf die Rückfrage zuerst „Beenden wie im
Auftrag“, unterbrach dann den Ende-Block und schrieb „mache einen dritten“.
Die Basis lief zu dem Zeitpunkt nicht mehr. Der Agent startete sie neu
(Dateien des ersten Starts in `start1/`) und fuhr den dritten Durchgang erst
nach Christophers „bereit“ und „los“. Zwei SIGINTs, je eines an einen
geprüften Start. Kein Fehler, kein Traceback, kein SIGTERM/SIGKILL, alle
Vorprüfungen frei, kein Abbruch.

## Ergebnis

| Durchgang | Richtungswechsel im Lauf (W, U, F) | Wie Nav2 (R, A) | in befohlener Richtung nach: R links / rechts, A links |
|---|---|---|---|
| 1 | widerlegt | folgt | 2,60 / 2,70 s, 1,75 s |
| 2 | widerlegt | folgt | 3,05 / 3,05 s, 2,45 s |
| 3 | widerlegt | folgt | 2,95 / 3,00 s, 1,25 s |

- **Der Verdacht aus K-6g ist widerlegt.** Der ESS23-RS übernimmt einen
  Vorzeichenwechsel des Sollwerts auch, solange der Motor läuft, ohne
  Startimpuls. Das gilt in allen drei Durchgängen und für jedes Rad, das
  wechseln sollte.
- **Sprung im Lauf (W, U, F):** Das Rad läuft nach 0,45–0,55 s mit mindestens
  dem halben Sollwert in der neuen Richtung, nach etwa 0,75 s mit vollem
  Sollwert (Verlauf z. B. links in W: −62 −59 −50 **+43** +60 … U/min).
- **Wechsel wie unter Nav2 (R, A, Rampe des Glätters):** 1,25–3,05 s, bis das
  Rad mit mindestens dem halben Sollwert in der neuen Richtung läuft. Der
  Befehl selbst kreuzt null nach 0,33 s und erreicht den neuen Wert nach etwa
  1 s. Das Rad läuft dagegen etwa 2 s nach dem Wechsel noch in der alten
  Richtung, gleichmäßig mit etwa 30 U/min je Sekunde (R, Durchgang 2, links:
  −59 −58 −56 −53 −46 −38 −30 −20 −13 −4 **+8** +16 … +59).
- Das Antriebsmodell der Simulation (Regel aus AT-1b) sagte 2,35 s für R und
  1,70 s für A voraus, 0,45/0,25/0,50 s für W/U/F; gemessen 2,6–3,05 s,
  1,25–2,45 s und 0,45–0,55 s. Es trifft den Richtungswechsel also grob,
  unterschätzt die Rampe R um etwa 0,5 s.
- Register 0x000C und Encoder stimmten in allen Fenstern überein (bei der
  Probe kein Fehlbild wie in AP-06).
- Christopher nach dem dritten Durchgang: „alles normal die Räder haben im
  Test abwechselt die Richtungen geändert“.

## Was daraus folgt

- Das Drehen auf der Stelle in K-6e/K-6f hat eine andere Ursache als einen
  Servo, der die Richtung nicht wechselt. Die Erklärung „warum erst jetzt“
  (Startimpuls seit 16.08.2026) trägt nicht mehr.
- Was Nav2 in K-6f wirklich befohlen hat, ist nicht gemessen: Die Aufzeichnung
  enthielt keine Fahrbefehle. K-6g schloss aus dem Zielpunkt des Reglers auf
  „Nav2 will rechts“. Das ist nicht dasselbe wie der Befehl an `/cmd_vel`.
  RPP begrenzt seine Drehbeschleunigung gegen die gemessene Drehrate, und
  der Glätter liegt dazwischen.
- Bekannt ist jetzt: Ein Richtungswechsel mit der Rampe des Glätters dauert
  am Rad 1,3–3 s. In dieser Zeit dreht Amadeus weiter in die alte Richtung.
  Ob das zusammen mit RPP das Kreiseln erklärt, ist offen; die Simulation
  mit diesem Antriebsverhalten kreiselte nicht.
- Nächster Schritt: die Befehlskette während einer Raumfahrt messen (Befehl
  von RPP, Glätter, Kollisionsmonitor, Soll und Ist je Rad), statt weiter zu
  vermuten.

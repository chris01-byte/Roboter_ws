# K-6x – Türpaket an der Küchentür (24.12.2026, mit Antrieb, nach 8 von 30 Durchfahrten beendet)

Auftrag: diese `AUFTRAG.md` (Überschrift beim Archivieren ergänzt, sonst wie
übergeben, Stand `3d93411`). Ausgeführt auf dem Jetson mit `45d8e82`, **mit neuem
Build** (Release `k6x-20261224_1111`, `k6x.env`; Build rc=0 in 184 s, 14 Pakete).
Freigabe wörtlich „Freigegeben, bereit“ (11:47:04). Bericht
`~/handkartierung_bericht_k6x.md`, von Christopher hochgeladen. Hier nur Zahlen der
Werkzeuge; Deutung und Berichtigung stehen in KONZEPT 2.52, die Folgen in 10.46 und
10.47.

## Unter Humble und ohne Antrieb

Tests: 1157 bestanden (1 übersprungen), 494 und 1353 bestanden (18 übersprungen),
keiner fehlgeschlagen. Start ohne Antrieb mit allen Schaltern BEREIT, keine
Fehlerzeile. Alte Aufzeichnungen (K-6v, K-6w), Türen unter 0,72 m: Mittellinie
gemessen bei 98 % von 3796 Scans, mit der Regel von K-6w 36 %.

## Fahrten (ein Start, 12:00 bis 12:25)

| Nr. | von | nach | Dauer | kleinster Abstand zur gepolsterten Kontur |
|---|---|---|---|---|
| 1 | Labor | Küche | 205 s | 5 cm |
| 2 | Küche | Flur | 161 s | 4 cm |
| 3 | Flur | Küche | 125 s | 5 cm |
| 4 | Küche | Flur | 204 s | 2 cm |
| 5 | Flur | Küche | 109 s | 5 cm |
| 6 | Küche | Flur | 136 s | 2 cm |
| 7 | Flur | Küche | 110 s | 5 cm |
| 8 | Küche | Flur | 144 s | 2 cm |

Alle angekommen, keine Berührung gemeldet. **An der Küchenschwelle hob Christopher
Amadeus bei jeder Fahrt an** (erst nach der Sitzung mitgeteilt); nach der Zählregel
zählt darum keine Durchfahrt als „geschafft“. Der Bericht selbst nennt „8 geschafft“.

- **Türpaket:** 90 gerade Etappen, 89 auf der Linie des Lasers; „klemmt in der
  engen Tür“ 0, Rückfahrten 0.
- **Radsensoren:** 3 Halte (`wheel_missing_stale_or_invalid`), dreimal dieselbe Fahrt
  weiter. **Standort:** in Fahrt 4 einmal verloren, nach 8 s wiedergefunden,
  Berichtigung 29 cm.
- **Räder:** Richtungswechsel bis zum halben Sollwert im Median 0,45 s (0,35 bis
  0,97 s je Fahrt und Rad); Verzug 0,20 bis 0,40 s.
- **Schwelle** (enthält das Anheben, nicht vergleichbar): seitlich Median 4,9 cm,
  höchstens 9,2 cm; Räder höchstens 67 cm zu viel.
- **Last:** Fahrtor 47 % eines Kerns, `rustdesk` 40 %, `claude-desktop` 22 %; Last (1
  min) meist 13 bis 18, höchstens 22.

## Christopher (wörtlich)

- 12:23:06 „so reicht für heute, es ist der 24.12 und wir feiern gleich bei den
  schwiegereltern“
- nach der Auswertung: „Ja, der Gummi klebte schon an der Türschwelle und ich habe
  auch weniger Drift gesehen. Das Problem ist nur, dass jetzt mit Gummi die Leiste so
  hoch ist, dass die winzigen Stützräder nicht mehr darüber kommen und ich ihn bei
  jeder Fahrt ein Stückchen anheben musste. Dann hat es geklappt. […] Aber von der
  Software her sah das schon mal top aus.“

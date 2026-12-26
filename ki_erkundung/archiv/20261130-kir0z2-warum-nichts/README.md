# KI-R0Z2 – warum der Zweitblick nichts fand (Jetson, 30.11.2026)

Auftrag: diese `AUFTRAG.md`. Nur Rechnen, kein Stack, kein Sensor, kein
Motor. 00:49 bis 01:01 auf `331de1c`; Bericht
`~/ki_erkundung_bericht_kir0z2.md`, von Christopher hochgeladen und hier
ausgewertet. Tests unter Humble 546 bestanden.

## Teil 1 – Laser: die vier Hinweise ohne KI nachgerechnet

| Stelle | Ergebnis des Nachmessens mit `tuer_belegt` |
|---|---|
| Tür A an p2 (B1 Mitte) | **gefunden:** neu 0,81 m breit in 2,1 m, +12°, dahinter frei 0,04 m (belegt) |
| Küchentür an p4 (B1 links) | nichts: Kante +20° in 2,2 m ohne Gegenkante; +32° in 1,3 m, jede Gegenkante zu breit |
| Küchentür an p5 (B1 Mitte) | nichts: Kante +9° in 2,1 m, jede Gegenkante zu breit |
| Flur (B1 links, laut KI Küche) | nichts: Kante +18° in 2,4 m ohne Gegenkante |

Ein richtiger Hinweis hilft dem Laser nur, wenn er beide Pfosten sieht (Tür
A). An der Küchentür sieht er nur eine Kante; dort kann kein Nachmessen eine
Breite liefern.

## Teil 2 – KI: Begründungen und drei Wiederholungen

- Die KI antwortet **immer gleich**: drei Wiederholungen je Runde, Wort für
  Wort dieselbe Begründung, keine Hinweise (21 von 21). Zufall ist es nicht.
- Antwort in 0,6 bis 1,0 s, Begründungen allgemein („Es gibt keine offene
  Tür oder Durchgang ohne Nummer im Bild“). An p5: „der einzige sichtbare
  Durchgang ist mit der Nummer 1 markiert“; an p7: „die sichtbare Öffnung
  ist eine geschlossene Tür mit Griff und Schloss“.
- Dieselben Fotos, dieselbe KI: In KI-R0S Teil B nannte sie mit dem Satz in
  der ersten, langen Frage Tür A und die Küchentür. Es liegt also an der
  Form der Frage, nicht am Sehen.

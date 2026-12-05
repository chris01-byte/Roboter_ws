# KI-R0Z – der Zweitblick an den gespeicherten Runden (Jetson, 30.11.2026)

Auftrag: diese `AUFTRAG.md`. Nur Rechnen, kein Stack, kein Sensor, kein
Motor. Ab 00:12 auf `590e0b0`; Bericht `~/ki_erkundung_bericht_kir0z.md`,
von Christopher hochgeladen und hier ausgewertet. Tests unter Humble 545
bestanden.

## Ergebnis (34 Runden, ohne und mit `--zweitblick`)

- **Die erste Frage blieb unberührt:** Wahl gleich in 34 von 34 Runden;
  Einordnung der Nummern Zeile für Zeile gleich in 30 von 34, richtig 25
  (ohne) und 27 (mit) von 50 – dieselbe Größe wie ohne Schalter in KI-R0S
  Teil B (27). Die Nebenwirkung des Feldes in der ersten Frage (16 von 50)
  ist damit weg.
- **Die eigene Hinweisfrage brachte fast nichts:** ein Hinweis in 34
  Runden (`flur`, B1 links, +6° bis +37°; dort eine Kante bei +18° in
  2,4 m ohne Gegenkante). Das Nachmessen fand dort nichts Neues. Eine
  dritte Frage wurde nie gestellt.
- **An p2, p4 und p5 kein Hinweis,** obwohl die KI dort in KI-R0S Teil B
  mit dem Feld in der ersten Frage Tür A und die Küchentür nannte. Die
  Schlafzimmertür (p6, p7) nannte sie wie damals nicht.
- Antwortzeit der ersten Frage: Median 1,5 s (ohne), 1,8 s (mit).
- **Wahl der KI ohne Schalter** (Tabelle der Auswertung im Bericht, 34
  Runden, 33 mit Angaben des Menschen): richtig 28 von 32, davon 23-mal die
  richtige Tür gewählt und 5-mal zu Recht keine (kein Ausgang angeboten);
  falsch 0; keine Wahl trotz Ausgang 4; nicht beurteilt 1. Auf Glas, Spiegel
  oder Fenster fiel bei 9 solchen Vorschlägen keine Wahl.

## Was daraus nicht folgt

Zwei Ursachen sind offen und nicht gemessen: (A) Die KI sieht die Türen in
der kurzen eigenen Frage nicht oder antwortet nur mit der leeren Liste;
(B) selbst bei richtigem Hinweis findet das Nachmessen dort nichts, weil die
Türen nach Teil A von KI-R0S nur eine Kante haben (`tuer_belegt` braucht
beide Pfosten in einer Wandlinie). Folgeauftrag KI-R0Z2 misst beides.

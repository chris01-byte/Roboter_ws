# KI-R0S – still verworfene Kanten und der Hinweis „Tür ohne Nummer“ (Jetson, 29.11.2026)

Auftrag: diese `AUFTRAG.md`. Nur Rechnen, kein Stack, kein Sensor, kein
Motor. Teil A ab 19:15 auf `6f50a0e` (Bericht `~/ki_erkundung_bericht_kir0s.md`),
Teil B von 19:54 bis 20:35 auf `e88bc0b` (Bericht
`~/ki_erkundung_bericht_kir0s_b.md`); beide von Christopher hochgeladen und
hier ausgewertet. Tests unter Humble 526 und 535 bestanden.

## Teil A

Bei allen übersehenen Türen im Flur (Tür A, Küchentür an zwei Plätzen,
Schlafzimmertür) fand die Vermessung eine Kante, aber keine passende
Gegenkante. Vermutung: An der Scharnierseite geht der Rahmen ohne Sprung in
das 80 bis 90° ins Zimmer geöffnete Blatt über (STATUS, „KI-R0S Teil A“).

## Teil B (34 gespeicherte Runden, KI ohne und mit `--tuer-ohne-nummer`)

- **Die Wahl der KI blieb in 34 von 34 Runden gleich.**
- **Vier Hinweise:** Tür A an p2 (B1 Mitte), Küchentür an p4 (B1 links) und
  an p5 (B1 Mitte) – genau die Türen, die Christopher in KI-R0 als offene
  Tür ohne Nummer nannte. Der vierte (`kif9_lauf2w2`, B2 links) lag auf einer
  schon nummerierten Öffnung. Die Schlafzimmertür (p6, p7) nannte die KI
  nicht. In den übrigen 29 Runden kein Hinweis.
- Die Erklärung der Vermessung zu den Hinweisen bestätigt Teil A: an p4
  „+20° in 2,2 m (keine Gegenkante gefunden)“, an p5 „+9° in 2,1 m (jede
  Gegenkante zu breit)“.
- **Nebenwirkung:** Die Einordnung der Nummern war mit dem Schalter
  schlechter: richtig 16 von 50 statt 27 von 50 (ohne Schalter). K0-1 bis
  K0-5 gleich (Antwortzeit Median 1,8 s). Woran es liegt, zeigt der Bericht
  nicht (keine Aufstellung je Nummer).
- Gegen eine eigene Angabe des Menschen („ausgang_ohne_nummer“) ließ sich
  nicht zählen: Diese Angabe gibt es erst in künftigen `wahrheit.json`; die
  drei Treffer stammen aus Christophers Antworten im Bericht KI-R0.

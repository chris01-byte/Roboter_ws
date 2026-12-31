# K-6a – Wiederfinden auf der Wohnungskarte messen, ohne Antrieb (07.12.2026)

Auftrag: diese `AUFTRAG.md`. Ausgeführt am 07.12.2026 ab 23:13 auf dem Jetson
mit `ea9457f`; Bericht `~/handkartierung_bericht_k6a.md`, von Christopher
hochgeladen und hier ausgewertet. **Amadeus fuhr nicht:** Es liefen nur der
Laser und „Karte ansehen“; Christopher schob ihn bei gedrücktem Not-Halt.
Kein Build, keine Code- oder Parameteränderung.

## Ergebnis

1. **Unter Humble:** 112 Tests, Probe „wie erwartet“; scipy 1.8.0.
2. **Start mit Laser:** „genau diese Fassung“ (`2a35c5c2672e`), sechs Räume,
   kein Antriebsknoten, keine Fehlerzeile; Ende mit einem SIGINT, SIGTERM 0,
   SIGKILL 0.
3. **Fahrziele:** **Keiner** der sechs Räume hat ein Fahrziel.
4. **Messrunde** an 12 Stellen (Labor 2, Flur 4, Bad 2, Küche 2,
   Wohnzimmer 2; das Schlafzimmer war nicht zugänglich):

| Stelle | Raum (Christopher) | Freigabe | Ergebnis | letzter Versuch: Score / Wandtreffer / Abstand zum Zweitbesten |
|---|---|---|---|---|
| 1 | Labor Mitte | Versuch 2 | EINDEUTIG, Labor | 0,97 / 98,5 % / 1,23 |
| 2 | Labor nahe Tür | Versuch 2 | EINDEUTIG, Labor | 0,96 / 96,2 % / 1,23 |
| 3 | Flur, ein Ende | keine | NICHT EINDEUTIG (Treffer im Flur, aber Abstand 1,06) | 0,99 / 99,7 % / 1,06 |
| 4 | Flur, anderes Ende | keine | NICHT EINDEUTIG (Treffer in der Küche, abgelehnt) | 0,80 / 77,1 % / 1,04 |
| 5 | Bad | Versuch 2 | EINDEUTIG, Bad | 0,97 / 100 % / 1,17 |
| 6 | Bad („bad 3“) | keine | NICHT EINDEUTIG (Treffer wechselnd Bad/Wohnzimmer, abgelehnt) | 0,83 / 83,2 % / 1,00 |
| 7 | Küche 1 | Versuch 2 | EINDEUTIG, Küche | 0,93 / 100 % / 1,18 |
| 8 | Küche 2 | Versuch 2 | EINDEUTIG, Küche | 0,99 / 100 % / 1,25 |
| 9 | Wohnzimmer 1 | Versuch 2 | EINDEUTIG, Wohnzimmer | 0,97 / 96,5 % / 1,25 |
| 10 | Wohnzimmer 2 | Versuch 2 | EINDEUTIG, Wohnzimmer | 0,94 / 98,6 % / 1,25 |
| 11 | Flur 3 | Versuch 2 | EINDEUTIG, Flur | 0,99 / 98,9 % / 1,24 |
| 12 | Flur 4 | keine | NICHT EINDEUTIG (Treffer im Flur, abgelehnt) | 0,79 / 75,1 % / 1,09 |

5. **Suchzeit** je Versuch auf dem Jetson 3,1 bis 4,6 s.

## Was daraus folgt

- **8 von 12 Stellen eindeutig, jeweils im richtigen Raum** (Labor 2 von 2,
  Küche 2 von 2, Wohnzimmer 2 von 2, Bad 1 von 2, Flur 1 von 4). An keiner
  Stelle hätte die Initialisierung in einem falschen Raum freigegeben; wo
  ein Treffer im falschen Raum lag (Stelle 4: Küche, Stelle 6: Wohnzimmer),
  lag er unter den Grenzen und wurde abgelehnt. Die Sperre arbeitet wie
  gebaut.
- **Schwach ist der Flur** (3 von 4 Stellen ohne Freigabe): einmal mit fast
  vollkommenem Treffer, aber einem gleich guten zweiten Ort (Abstand 1,06;
  ein Flur sieht an mehreren Stellen gleich aus), zweimal mit niedrigem Score
  (0,79 bis 0,80: der Scan passt dort schlecht zur Karte). Dazu eine Stelle im
  Bad. Eine Ursache ist nicht gemessen (möglich: Türen anders als beim
  Kartieren, Blick in mehrere Räume, im Flur ähnliche Abschnitte).
- **Folge für K-6:** Eine Raumfahrt sollte in einem der Räume beginnen, in
  denen das Wiederfinden belegt ist (Labor, Küche, Wohnzimmer), nicht im Flur.
  Die Räume brauchen Fahrziele.

## Hinweise

- **DATEN FEHLEN** dreimal beim ersten Aufruf (TF `base_link` → Laser fehlte),
  die Wiederholung lieferte jeweils Daten. Ursache: Das Werkzeug fragte die
  Montagepose ab, ohne dabei den Knoten zu drehen. **Behoben** in der Cloud:
  Es wartet jetzt drehend, bis sie da ist.
- **Wunsch Christophers** (wörtlich): „kannst du mit nicht in der app auf der
  karte den roboter als punkt darstellen, so kann ich auch gleich überprüfen
  ob der roboter seinen standort richtig bestimmt hat“.
- Christopher bestätigte die vom Agenten angenommenen Stellen (wörtlich):
  „die angenommenen stellen waren richtig sonst hätte ich einen einwand
  eingelegt“. Das Schlafzimmer war an diesem Abend nicht zugänglich.
- Nach jeder Stelle schrieb der Agent einen Satz zum Ergebnis (mehr als im
  Auftrag vorgesehen).

## Neu am Jetson

`~/handkartierung_k6a/` (mit Notizen und dem Berichtsgenerator
`make_k6a.py`) und der Bericht.

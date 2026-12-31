# KI-F12 – der erste autonome Durchgang (Jetson, 29.11.2026, 00:21 bis 01:32)

Auftrag: diese `AUFTRAG.md`. Ausgeführt auf `7eacc98`, Release
`kif8-20261123_2138`, kein Build; ohne Nahsensoren (`nahsensoren:=false`),
mit `--ohne-rueckfrage`. Bericht auf dem Jetson:
`~/ki_erkundung_bericht_kif12.md` (von Christopher hochgeladen und hier
ausgewertet). Christopher: „Prima ein neuer Meilenstein ist geschafft, alle
Läufe liefen perfekt.“

## Ergebnis

**Dreimal ohne menschliche Entscheidung durch die Labortür.** Lauf 1 nach
dem Auftrag; Lauf 2 und 3 auf Christophers Anweisung („okay dann wachen wir
noch zwei läufe um mehr daten zu sammeln“), mit denselben Blöcken und
Grenzen, Startplatz von ihm gewählt.

| | Lauf 1 | Lauf 2 | Lauf 3 |
|---|---|---|---|
| Startplatz | Fensterplatz (Tür 2,3 m, 20° links) | Tür 3,1 m entfernt, 82° links | schon vor der Tür (1,75 m) |
| Rundblick | 363,1° | 363,0° | 362,8° |
| Wahl der KI (Antwortzeit) | Nr. 1 „offene Tür“ (1,9 s) | Nr. 1 „Durchgang“ (2,4 s) | Nr. 1 „offene Tür“ (2,1 s) |
| laut Christopher | Nr. 1 offene Tür, Nr. 2 Fenster | Nr. 1 offene Tür, Nr. 2 Schrank | Nr. 1 offene Tür, Nr. 2 Fenster und Wand |
| Entscheidung des Werkzeugs | Anfahrt 1,43 m | Anfahrt 1,44 m | gleich Durchfahrt |
| Wiedergefunden | Stufe 2 (Mitten 0,39 m) | Stufe 1 (0,12 m) | – |
| Durchfahrt | 2,39 m, 2 cm links der Mitte, frei 0,34/0,34 m | 2,13 m, Türmitte, 0,34/0,34 m | 1,96 m, Türmitte, 0,34/0,35 m |
| ganze Fahrt | 10 Etappen, 3,56 m | 9 Etappen, 3,37 m | 6 Etappen, 1,96 m |
| im Flur / berührt / eingegriffen | ja / nein / nein | ja / nein / nein | ja / nein / nein |

In jedem Lauf: Restfehler beim Ausrichten höchstens 1,0°, Kette ohne
Zwischenfall (alle Zähler 0), höchstens 0,05 m/s und 0,10 rad/s, Kamera im
TF 0,0° (aus den Tiefenbildern 0,1°, 0,4°, −0,7°), `antwort.quelle =
ki_allein`, keine Frage an Christopher zwischen Start und Ende. Von
Missionsstart bis „Durchfahrt abgeschlossen“ in Lauf 1 knapp 5 Minuten.

## Kriterien

- T-1, U-1, V-0, V-1, V-3 treffen zu. **V-2 trifft nicht zu, weil das
  Kriterium falsch gefasst war:** Entscheidet `messen` „Anfahrt“, kommt die
  Zeile „Fahrlinie in der Mitte des freien Raums“ erst nach dem neuen Messen
  vor der Tür; im Stand kann sie nicht erscheinen. Im Lauf stand sie jedes
  Mal (F-2).
- Je Lauf treffen N-1, R-1, W-1, A-1, W-2, W-3, F-2, T-2, T-3, T-4, T-6 zu,
  F-1 in Lauf 1 und 2 (in Lauf 3 ohne Anfahrt entfallen). S-2 trifft zu.
- **T-5 ist nicht beurteilbar**, weil Christopher die Fragen „gesehen
  (ja/nein)“ und „Wo standest du?“ nicht beantwortete („das ist nicht von
  bedeutung fahre fort“, „die anderen offenen fragen sind irrelevant“).
  Nach der Regel des Auftrags trifft **G-A** deshalb formal nicht zu. Alle
  übrigen Teile von G-A treffen in allen drei Läufen zu; die Frage des
  Auftrags („Kommt Amadeus vom Fensterplatz aus ganz ohne menschliche
  Entscheidung durch die Labortür?“) ist mit Ja beantwortet.

## Abweichungen und Befunde

- Lauf 2 und 3 standen nicht im Auftrag (Christophers Anweisung, wörtlich
  im Bericht).
- Lauf 3: Der Radsensor sperrte sich beim ersten Start
  (`encoder_timing_continuity_unproven`, Last 9,17); behandelt wie im
  Auftrag, der eine Neustart bestand.
- Lauf 1: Die erste Messung sah die Tür 26° schräg und legte ihre Mitte
  0,38 m zu flach; von vorn neu gemessen und in Stufe 2 wiedergefunden. Die
  Stufen haben hier gewirkt, die schräge Messung bleibt ungenau.
- Lauf 2: Nach der Anfahrt sah der Laser die Wand neben der Tür nicht lang
  genug; das Werkzeug nahm die Türachse aus der Messung vor der Anfahrt (mit
  Ansage).
- Die KI nannte den Laborraum „Wohnzimmer“ (für heute ohne Bedeutung, für
  Raumnamen später wichtig).

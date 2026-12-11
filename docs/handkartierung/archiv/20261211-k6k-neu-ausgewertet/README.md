# K-6k – Aufzeichnung von K-6j neu ausgewertet (11.12.2026, ohne Antrieb)

Auftrag: diese `AUFTRAG.md` (Überschrift beim Archivieren um „– ausgeführt
am 11.12.2026, archiviert“ ergänzt, sonst unverändert). Ausgeführt am
11.12.2026 von 19:55 bis 20:10 auf dem Jetson mit `3149d3d`, ohne Start,
ohne Build, ohne Fahrt; Tests des Messwerkzeugs 99 bestanden, 1
übersprungen; „Stand der Auswertung raumfahrt_messung 4“ ohne Fehler über
die Aufzeichnung von K-6j (14 Fahrten, 1530 s). Bericht
`~/handkartierung_bericht_k6k.md`, von Christopher hochgeladen. Die Deutung
unten ist in der Cloud gegengeprüft (zwei Prüfer: Zahlen gegen den Bericht,
Bedeutung der Zeilen gegen das Werkzeug); Berichtigungen sind eingearbeitet.

**Abweichung, Fehler des Auftrags:** Schritt 1 verlangte, dass
`grep -c 'Stand der Auswertung raumfahrt_messung 4'` eine Zahl ab 1 liefert.
Der Satz wird aber erst zur Laufzeit zusammengesetzt; grep fand ihn nicht.
Der Agent hielt richtig an und fragte; Christopher antwortete „Ja,
fortsetzen“. Die Auswertung trug danach genau diesen Satz. Lehre für
künftige Aufträge: Prüfzeilen nur auf Text, der wörtlich im Quelltext steht.

## Ergebnis

### 1. Küchentür: der Regler hielt, die Lage stimmte

- **Halt am Ende von Fahrt 8 (Rückweg) und sofort wieder in Fahrt 9:**
  gepolsterte Kontur rechts 4 cm (Vorderecke; Fahrt 9: 3 cm), links 8 cm
  (Seite), gerade voraus 12 cm; 60 bzw. 64 Laserpunkte im 5-cm-Saum, keiner
  in der Kontur. Angehalten hat der **Regler** („collision ahead“ 61- und
  31-mal, je einmal „Controller patience exceeded“), **nicht der
  Kollisionsmonitor** (0 Halte, Haltebereich StopVorne nie belegt).
- **Der Haltebereich war nur knapp frei:** „voraus 12 cm“ liegt 0,45 m vor
  der Achse, StopVorne reicht bis 0,43 m. Die rechte Vorderecke lag 2 bis
  3,5 cm seitlich neben ihm. Etwas anders gestanden, und auch der Monitor
  hätte gehalten – und der sperrt jede Bewegung, auch rückwärts.
- **Die Lage war dabei gut:** Wandtrefferquote 96–100 %, nie unter 85 %.
- **Dieselbe Tür gelang in der Gegenrichtung** (Fahrt 7: lichte Breite quer
  etwa 62 cm, kleinster Abstand 5 cm, kein Punkt im Saum, kein „collision
  ahead“). Drei weitere enge Durchgänge gelangen (Fahrt 3: 75 cm, 9 cm;
  Fahrt 4: 68 cm, 5 cm, zwei Zeilen „collision ahead“; Fahrt 6: 72 cm,
  9 cm). Zwischen Durchkommen (5 cm) und Halt (3–4 cm) liegt eine Zelle der
  lokalen Kostenkarte.
- **Der geplante Weg selbst hatte keine Reserve:** In Fahrt 8 und 9 führte
  er mit 0,28 m an der nächsten tödlichen Zelle vorbei (Inkreis des Planers
  0,275 m), mit einer Umkehr über 120°; in den gelungenen Fahrten
  0,34–0,36 m. Das stützt die gerade Anfahrt (KONZEPT 10.9) als allgemeine
  Lösung; an Türbreiten in der Simulation zu prüfen.

### 2. Versetzen: bemerkbar mit dem Maß des Starts, wiederfindbar im Stand

- **Dreimal Bewegung ohne Fahrbefehl** zwischen den Fahrten (nach Fahrt 9,
  11 und 14): Die Odometrie zählte 36°, 60° und 444° Drehung (Summe der
  Beträge, aus dem Kreisel) und **0,00 m Weg**. In den übrigen elf Pausen
  keine Bewegung ohne Befehl.
- **Lagefehler danach** (Abstand der geglaubten Lage zum Treffer der Suche,
  aufgelaufen): 1,24 m / 13° nach dem ersten, 1,68 m / 13° nach dem zweiten,
  1,97 m / 163° nach dem dritten Versetzen. Die Größe der einzelnen
  Versetzungen ist nur für das erste ablesbar (rund 1,2 m); der kleine
  Winkelfehler zeigt, dass die Odometrie die Drehung mitnahm.
- **Wandtrefferquote** (dasselbe Maß wie beim Start, aber an der laufenden
  Lage statt an der besten Lage der Suche): in allen guten Fahrten im
  2-s-Mittel nie unter 85 % (tiefstes 89 %, Fahrt 7); nach dem Versetzen
  dauerhaft 38–50 %. **Im Stand bei richtiger Lage zweimal darunter**
  (81 % für 6,4 s nach Fahrt 1, dabei sechs Halte des Monitors, also stand
  etwas dicht davor; 85 % für 0,2 s nach Fahrt 3). Eine laufende Prüfung
  mit Maß und Grenze des Starts trennt also Versetzen von guter Fahrt, muss
  aber mit Dingen dicht vor dem Laser umgehen.
- **Wie schnell sie es bemerkt hätte, ist nicht gemessen:** „zuerst nach
  2 s“ ist die Länge des Fensters, nicht eine Reaktionszeit, und der
  Zeitpunkt des Versetzens steht in keiner Zeile.
- **Neue Suche im Stand:** an allen drei Orten nach dem Versetzen eindeutig
  (Bestenabstand 1,25, 1,28 und 1,16 bei verlangt 1,15; der dritte knapp).
  Ob der Treffer der wahre Ort ist, prüft das Werkzeug nicht (keine
  Referenz). **In der Tür ist keine Suche möglich** (Freiraum der Karte
  30 cm, die Suche verlangt 40 cm; „nicht eindeutig“, bester Kandidat 2 m
  daneben) – dort war die Lage aber gut. Nach Fahrt 1 war die Suche bei
  richtiger Lage „nicht eindeutig“, als etwas vor dem Laser stand: Prüfung
  und Suche scheitern dann aus demselben Grund.
- **Der Wächter** schrieb in 1530 s eine Zeile: nach dem dritten Versetzen
  „map→odom korrigiert die Position noch zu stark“ (die Unruhe nach der
  Drehung von Hand, nicht der Versatz), danach blieb er bis zum Ende
  gesperrt. Die ersten beiden Versetzungen blieben unbemerkt.
- **Zweites Maß:** „neue Punkte je Scan“ (über 10 cm von der Karte) bei
  guter Lage 0–108, nach dem Versetzen 897–1090 von 2160 Strahlen. Der
  mittlere Abstand zu bekannten Wänden trennt nicht (er zählt nur Punkte
  bis 15 cm). Nach dem dritten Versetzen lag die geglaubte Lage in einer
  belegten Zelle der Karte (Freiraum 0 cm), wo Amadeus nicht stehen kann.

### 3. Fahrt 13 bei falscher Lage: Amadeus drehte, der Regler hielt

- Mit 1,68 m Lagefehler nahm die Software das Ziel an, fand 5 von 6 Wegen,
  und Amadeus drehte 52° auf der Stelle mit voller Drehrate; dann
  „collision ahead“ (30-mal) und „Controller patience exceeded“. **Kein
  Laserpunkt lag näher als 29 cm**; das „collision ahead“ ist durch den
  Scan nicht erklärt. Vermutung, nicht belegt: alte Marken in der lokalen
  Kostenkarte, die nach dem Versetzen an falscher Stelle stehen blieben.
- **Berichtigung zum Archiv K-6j** (dort „lag daran, dass der Planer aus der
  Küche keinen Weg fand“): Der Planer fand Wege; angehalten hat der Regler,
  keine Sperre, die die falsche Lage kennt. Berührt wurde nichts.

### 4. „Kein Weg“ (33-mal)

- **24-mal Folge der falschen Lage** (Fahrten 10, 11, 12, 14): Kostenkarte
  getrennt durch Lasermarken, wo die gespeicherte Karte nicht belegt ist;
  die Karte allein ist verbunden.
- **Fahrt 6 (3-mal, angekommen):** zweimal getrennt, jeweils nur in einem
  der zwei Bilder (flüchtig); einmal verbunden und trotzdem kein Potential
  – offen.
- **Fahrt 5 (5-mal):** Kostenkarte verbunden, NavFn erreichte die Zielzelle
  und scheiterte an der Wegbildung („legal potential“). Ursache offen; in
  Frage kommen nach dem Quelltext von Humble u. a. die Schrittgrenze beim
  Abstieg oder ein sehr schmaler Streifen. Gehört zu keinem der zwei Pakete.

### 5. Schwächen des Messwerkzeugs (in der nächsten Auswertung beheben)

- Die Zeilen „Bahn“ und „Ziel“ rechnen mit dem Weg der vorigen Fahrt, wenn
  die eigene keinen hat (Fahrten 5, 10, 11, 12, 14; Anfang von Fahrt 8).
- „Freiraum der Karte an dieser Lage“ meint die geglaubte Lage; nach einem
  Versetzen führt der Zusatz in der Klammer in die Irre.
- Die Suche zeigt nur die Werte des letzten Scans; „nicht eindeutig“ mit
  bestandenen Werten (nach Fahrt 1) heißt: der erste Scan bestand nicht.
- Der Zeitpunkt der Bewegung ohne Befehl wird nicht ausgegeben.
- „Sprünge der Lokalisierung“ sind Sprünge von map→odom; sie wachsen mit
  dem Abstand vom Ursprung der Odometrie, auch bei reiner Gierkorrektur.
- Die Warnungsliste ordnet die zwei NOT-AUS keiner Fahrt zu; 36-mal lief die
  Warteschlange zur App über (betrifft die Anzeige, nicht die Fahrt).

## Was daraus folgt (für die Pakete, KONZEPT 10.15)

- **Wiederfinden:** Die laufende Prüfung mit Maß und Grenze des Starts ist
  tragfähig; sie muss Dinge dicht vor dem Laser von einem Versetzen
  unterscheiden (Strahlen, die im kartierten Freiraum an etwas Neuem enden,
  zählen nicht gegen die Lage) und darf bei einer Suche, die daran
  scheitert, nicht „verloren“ melden, solange nichts für ein Versetzen
  spricht. Nach einem erkannten Verlust die lokale Kostenkarte leeren.
  Plausibilität „Lage in belegter Zelle“ als billige Zusatzprüfung. An einer
  engen Stelle, wo die Suche nicht möglich ist, das ehrlich melden.
- **Freikommen:** Der Halt an der Tür ist genau der Fall des Pakets (Regler
  hielt, Monitor frei, Lage gut, davor 4,31 m gefahren). Die Reserve zum
  Haltebereich war 2 cm; der Fall „StopVorne belegt“ gehört in die
  Simulation. Ob die strenge Spurregel diese Stelle befreit hätte, hängt an
  der Form der letzten 0,4 m vor dem Halt – das zeigt der Bericht nicht und
  wird offline an der Aufzeichnung nachgerechnet.
- **Simulation:** Größenordnungen (keine Grenzwerte): Verschieben um gut
  1 m bei stehenden Rädern, die Odometrie zählt die Drehung; Dinge dicht vor
  dem Laser bei richtiger Lage; Türen, an denen eine Zelle über Durchkommen
  entscheidet.

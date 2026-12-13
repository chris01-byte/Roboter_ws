# K-6l – Wiederfinden ohne Antrieb am Roboter und Nachrechnung an K-6i/K-6j (13.12.2026, ohne Antrieb)

Auftrag: diese `AUFTRAG.md` (Überschrift beim Archivieren um „– ausgeführt
am 13.12.2026, archiviert“ ergänzt, sonst unverändert). Ausgeführt am
13.12.2026 von 19:20 bis 20:50 auf dem Jetson mit `da15e53`, **ohne
Antrieb** (Start ohne `--antrieb`, `base_hardware` lief nie, kein Empfänger
von `/cmd_vel`). Neues Release `k6l-20261213_1930` mit `k6l.env` (Build
rc=0, 175 s). Tests am Jetson: Auswertung 260 bestanden, 1 übersprungen;
Pakete 1432 bestanden, 16 übersprungen; Aufzeichner 1 bestanden. Ein Start
mit Stufe `suchen`, Ende mit genau einem SIGINT, danach „Nichts läuft.“,
ERROR 0. Bericht `~/handkartierung_bericht_k6l.md`, von Christopher
hochgeladen. Nur Zahlen der Werkzeuge; keine Karten, Scans, Koordinaten.

## Ergebnis

### 1. Nachrechnung für `bewegung_scharf`: bestanden

- **Bewegung ohne Befehl bei befohlener Fahrt: nie.** K-6j: 2 Bewegungen,
  beide in Pausen (Drehung von Hand 118° und 457°, Weg 0,00 m), 0 in den 14
  Fahrten. K-6i: 0.
- **Lageprüfung ohne Anlass:** K-6j 9 von 14 Fahrten und 9 Pausen ohne
  Anlass, darin kein Verlust und keine einzelne widerlegte Probe; K-6i 1
  von 1, 717 Proben, keine widerlegt.
- **Das Versetzen aus K-6j wäre bemerkt worden:** Nach dem Drehen von Hand
  nach Fahrt 9 widerlegte die nachgerechnete Lageprüfung die Lage nach
  2,1 s, Verlust nach 2,6 s.
- Damit ist die Bedingung aus dem STATUS für `bewegung_scharf` am Roboter
  erfüllt (nachgerechnet an Aufzeichnungen echter Missionen). Am Roboter
  zuerst ohne Antrieb.

### 2. Freikommen: der eine echte Halt war gerade angefahren, der Auslöser griff nicht

- **K-6j, Küchentür, Ende von Fahrt 8:** 0,39 m Gehäuseweg gerade vor dem
  Halt, Drehung 1°, Haltebereich frei (0 Punkte), Lage bestätigt (135 von
  135 Proben). **Die gerade Spurregel hätte 0,40 m zurück erlaubt.** Der
  gebaute Auslöser (`freikommen_befund.anlass`) verlangt aber eine
  Nullfolge des Reglers von mindestens 1,25 s; die Auswertung fand dort
  keine („kein_halt“). Die Befehlskette zeigt für Fahrt 8 „Ohne Befehl
  (älter als 0,3 s): Regler 1,6 s“: Der Regler schwieg offenbar, statt null
  zu senden. Ob das so ist, zeigt erst die Zeitreihe der Reglerbefehle vor
  „Controller patience exceeded“ (Prüfung P5 des Entwurfs Freikommen,
  bisher nicht gemacht).
- **Fahrt 9 (gleiche Stelle, neuer Auftrag):** der einzige Halt mit
  Auslöser „Regler“, aber ohne Spur (die Fahrt begann dort; die Spur gilt
  nur in derselben Fahrt).
- **Die gebogene Regel hätte an keinem Halt mehr erlaubt** als die gerade
  (nur mit der gebogenen zugelassen: 0). An den zwei geraden Anfahrten
  (Halte 4 und 6) lehnte sie mit `hand_oder_schlupf` ab: Ihre vorläufige
  Prüfung Räder gegen Kreisel hätte in den Fahrten von K-6j 5-mal die Spur
  geleert.
- **K-6i:** ein Halt nach 53° Drehen, Haltebereich belegt (95 Punkte) –
  keine Regel hätte zurückgesetzt.

### 3. Kreisel, Räder, eigene Laserpunkte

- **Kreiseldrift im Stand:** Standaufnahme 9,5 µrad/s (2,0°/h), größte über
  40 s 14,4 µrad/s; in den Pausen von K-6j bis 53,9 µrad/s (10,3°/h).
  Vorschlag der Auswertung für die Spurdauer: 22 bis 25 s (heute 25 s).
- **Drehung laut Rädern gegen Kreisel:** beim Fahren Verhältnis Median
  0,986 (K-6j) und 0,989 (K-6i).
- **Eigene Laserpunkte im Stand** (586 Scans, freie Umgebung): im Umriss 0,
  im Polster 0.

### 4. Stufe `suchen` am Roboter: kaum gemessen

- In den ersten etwa 18 Minuten nach Nachricht B bewegte niemand Amadeus;
  Christopher danach: „du hast mir gar nicht richtig gesagt was ich machen
  soll“. **Fehler des Auftrags:** „frei versetzen“ war für eine Messung
  ohne Antrieb zu offen; künftig eine kurze Liste fester Handgriffe.
- Bewegt wurde er in zwei Abschnitten (laut Christopher „drei mal
  umgesetzt“): 5 Drehungen von Hand (40° bis 146°, Räder 0°), Weg laut
  Odometrie 0,00 m. Der Schatten erkannte sie (5 Auslösungen). Die Freigabe
  wurde nie entzogen, Suchaufträge 0: Die Lageprüfung bestätigte die Lage
  in 3063 von 3088 Proben (8 gestützt, 17 ausgesetzt, nie widerlegt). Der
  Wächter sperrte zweimal kurz (2 und 4 s, „map->odom korrigiert die
  Position noch zu stark“). Ob der Punkt in der App stimmte, ist nicht
  gemeldet.
- **Gerades Schieben und Tragen in einen anderen Raum sind nicht gemessen**
  (keine Nachricht „gerade“; ob es vorkam, ist nicht bestimmbar).
- **Rechenzeit der Lageprüfung am Roboter:** im Stand Median 14 ms,
  höchstens 28 ms; beim Versetzen Median 23 ms, in einzelnen Abschnitten
  Median 270 bis 360 ms, höchstens 881 ms.

### 5. Werkzeug: Nachrechnung der Lageprüfung oft ausgesetzt

- In der Standaufnahme 117 von 117, im Erproben 2223 von 3088 Proben
  „ausgesetzt: Odometrie zum Stempel der AMCL-Pose fehlt“ (in K-6j 722 von
  3061). AMCL sendet seine Lage nur nach Bewegung (Standaufnahme: 1
  Nachricht); die Nachrechnung braucht aber die Odometrie zu deren Stempel.
  Die Lageprüfung am Roboter selbst ist davon nicht betroffen.

## Abweichungen

- `git fetch` im ersten Block scheiterte an der Namensauflösung; der Pull
  danach gelang.
- Der Agent schrieb dreimal Nachrichten außerhalb des Auftrags (eine
  Rückfrage nach dem Not-Halt; Antwort „nein“).
- HWT-Prüfung zweimal „HOLD“ ohne gedrückten Not-Halt (ohne Antrieb
  erwartet).

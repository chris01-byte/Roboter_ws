# K-6q – feine Felder und Einparken am Roboter (18./19.12.2026, mit Antrieb)

Auftrag: diese `AUFTRAG.md` (Überschrift beim Archivieren um „– ausgeführt
am 18./19.12.2026, archiviert“ ergänzt, sonst unverändert). Ausgeführt auf
dem Jetson mit `3e3faff`, **mit neuem Build** (Release `k6q-20261218_2332`,
`k6q.env`; Build rc=0 in 179 s, 14 Pakete). Bericht
`~/handkartierung_bericht_k6q.md`, von Christopher hochgeladen. Nur Zahlen
der Werkzeuge; Deutung und Folgerungen stehen in KONZEPT 2.38.

- **Durchgang 1** (ohne Einparken, nur feine Felder): 18.12.2026, 23:28 bis
  00:45. Freigabe wörtlich „bereit, freigegeben“ (23:51:45).
- **Durchgang 2** (mit `--einparken`): 19.12.2026, 10:27 bis 11:00, nach
  einem Neustart des Jetson. Christopher: „so machen wir jetzt die fahrt
  von gestern mit einparken“, Freigabe „bereit freigegeben“ (10:28:34).

## Unter Humble (Frage 1)

Tests der Auswertung 307 bestanden, 1 übersprungen; Pakete (4a) 1755
bestanden, 18 übersprungen; Einparken (4b) 217 bestanden. Beide Kurzstarts
ohne Antrieb BEREIT, Start mit Antrieb mit und ohne `--einparken` BEREIT.
Der Baum mit Etappen lädt, `tuerweg_planer` läuft und plant, das
Prüfwerkzeug zeigt „Umfahren … wie vorgesehen“ und „Einparken an/aus“ wie
erwartet.

## Einparken auf der echten Karte (Fragen 2 und 5)

**Amadeus hat nie eingeparkt.** Probe im Stand (aus der Mitte des Labors):
- Küche: „Weg des Planers (0,75 m kein Platz zum Drehen davor; 0,90 m breit
  genug ohne Einparken; 0,62 m kein Platz zum Drehen davor)“.
- Bad: „Weg des Planers (0,75 m kein Platz zum Drehen davor; 0,89 m breit
  genug ohne Einparken; 0,61 m kein freier Punkt dahinter)“.

Danach Nachricht P0; Christopher: „mit einparken“. In Durchgang 2 plante
der Knoten 21-mal, jedes Mal „Weg des Planers“: 14× „0,61 m nah an Start
oder Ziel“ (in 15 s, Neuplanen im Stand an der Tür), 2× „0,89 m breit
genug ohne Einparken; 0,61 m kein freier Punkt dahinter“, je 1× „0,75 m
nah an Start oder Ziel“, „0,75 m kein Platz zum Drehen davor“, „0,61 m
kein Platz zum Drehen davor“, „0,62 m nah an Start oder Ziel“ und „0,62 m
nah an Start oder Ziel; 0,89 m breit genug ohne Einparken; 0,75 m kein
freier Punkt dahinter“. Etappe bis zum Parkpunkt 0, gerade hindurch 0.

## Fahrten

| | Durchgang 1 (feine Felder) | Durchgang 2 (dazu Einparken, griff nie) |
|---|---|---|
| Aufzeichnung | 1729 s | 1129 s |
| Fahrten laut Auswertung | 13 | 9 |
| angekommen | 4 (Fahrt 1, 6, 8, 13) | 2 (Fahrt 2; Fahrt 6 stand schon am Ziel, 0,0 s) |
| „collision ahead“ | 383 | 95 |
| „Failed to make progress“ | 4 | 5 |
| Halt des Kollisionsmonitors (StopVorne) | 7 | 0 |
| Selbstheilung nach Sensor-Halt | 3 | 4, danach verriegelt |
| Takt verfehlt (Regler, Kostenkarte) | 0, 0 | 0, 0 |
| Last (1 min) | 9,6 bis 15,7 | 8,8 bis 16,9 |

Je Ziel laut Beobachtung, Durchgang 1: Flur 2 Starts (1 angekommen, 1 vom
Wächter abgebrochen), Küche 8 (2 angekommen), Labor 5 (1 angekommen),
Wohnzimmer 1 (abgebrochen). Durchgang 2: Flur 6 (2 angekommen), Küche 2,
Bad 1, Labor 1 (je fehlgeschlagen). Die Beobachtung zählt Starts (16 und
10), die Auswertung Fahrten aus dem Baumlog (13 und 9).

**Woran die Fahrten endeten (laut Auswertung, je Fahrt ein Hauptgrund):**

| Grund | Durchgang 1 | Durchgang 2 |
|---|---|---|
| angekommen | 1, 6, 8, 13 | 2, 6 |
| Regler „collision ahead“ an der Tür (lichte Breite 58 bis 62 cm laut Laser) | 4 (37×), 5 (155×, 0 m), 9 (32×), 12 (31×) | 5 (92×) |
| Kollisionsmonitor hält vorn (10 bis 13 Punkte im Haltebereich) | 10, 11, 12 | – |
| Fahrtor hielt etwa 10 s zurück (`tor_gesperrt_vorher`), Regler gab ohne Fortschritt auf | 3, 11 | 1, 3, 7, 8, 9 |
| Planer fand keinen Weg | 2, 7 | 4 (5×) |

- Fahrt 6 (Durchgang 1, Küche) kam nach 93× „collision ahead“ und 8
  Neuplanungen an (97 s); Fahrt 8 (Küche) ohne ein einziges (64 s, lichte
  Breite etwa 65 cm).
- Fahrt 3 in Durchgang 2 stand in einem Durchgang von etwa 59 cm, 1,03 m
  vor dem Ziel, als das Fahrtor 9,9 s zurückhielt.
- **Teil D der Auswertung** (Kollisionsmonitor nachgerechnet im Verfahren
  „Annäherung“ mit der gepolsterten Kontur statt des Haltebereichs): Der
  Befehl von Nav2 wäre frei gewesen in 4 von 4 Halten (Durchgang 1) und 5
  von 7 (Durchgang 2); gerade zurück war frei in 13 von 13 und 9 von 9.
- **Teil A** (Freikommen, wie gebaut): Rückfahrt zugelassen 0 von 13 und 0
  von 9 (`keine_spur`, `spur_zu_kurz`, `haltebereich_belegt`,
  `keine_engstelle`).

## Sensoren, Wiederfinden (Frage 7)

- Durchgang 1: „HWT-Sperre ohne Erkunder geloest“ 3-mal, kein Neustart.
- Durchgang 2: Der 1. Start war nicht bereit (`TERMINAL_FAULT`,
  `wheel_missing_stale_or_invalid`; Not-Halt laut Christopher gelöst), der
  2. Start war BEREIT. In 13 Minuten 4 Selbstheilungen (+554, +620, +705,
  +775 s), danach `wheel_recovery_attempt_limit`, verriegelt. HWT-Verlauf:
  „HOLD Kreisel 2, Räder 2; erster Fehler HOLD:
  raw_missing_stale_or_invalid“.
- Wiederfinden: „Bewegung ohne Befehl erkannt“ 3 und 1; wiedergefunden 2
  und 1; „braucht Hilfe“ 1 (danach wiedergefunden) und 0. Christopher
  versetzte Amadeus in Durchgang 1 von Hand, ohne ‚versetze‘ zu schreiben;
  der Wächter bemerkte es.
- „Startplatz zu eng“ 0-mal.

## Christopher (wörtlich)

Nach Durchgang 1: „Das selbe Fahrziel in der Küche wurde erst angefahren
nachdem ich mehrmals in der App die Fahrt verlangt habe!  Der Roboter
schneidet die Kurve zur Küchentür und kommt dann schräg an ohne Chanse
gerade hindurch zu fahren. Erst nachdem ich ihn etwas weiter weg
positioniert habe schafft er die Durchfahrt. Bei der Rückfahrt gab es die
Problem das der Roboter an der Türschwelle etwas wegdriftet und somit der
Kollisionswarner angeht. Leider ist es Konstruktiv derzeit nicht anders
möglich, jedoch könnte der Roboter versuchen anstatt nicht mehr weiter zu
fahren versuchen seine Position zu korrigieren!“

Ende von Durchgang 2: „fahrt beenden, der Roboter bleibt immer genau in der
Tür hängen“. Eine Berührung meldete er nicht.

## Abweichungen vom Auftrag

- Durchgang 2 lief am nächsten Tag nach einem Neustart des Jetson; der
  Agent passte den Ablauf ab Schritt 10c an und fragte die Freigabe neu ab.
- In Durchgang 1 sendete der Agent die Nachrichten N, C und E nicht.
- Beim Beenden des 1. Starts von Durchgang 2 endete
  `global_scan_localizer` mit einem Traceback.
- Die Sitzung endete in Schritt 10a ohne Neustart, weil Christopher sie
  beendete.

Die Aufzeichnungen liegen am Jetson unter `$SH_PR/k6q/lauf1/aufz`
(Durchgang 1) und `$SH_PR/k6q/aufz` (Durchgang 2, 700 MB).

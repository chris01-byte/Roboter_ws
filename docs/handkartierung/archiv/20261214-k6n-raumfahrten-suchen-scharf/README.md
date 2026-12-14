# K-6n – Raumfahrten mit Wiederfinden `suchen` und `bewegung_scharf` (14.12.2026, mit Antrieb)

Auftrag: diese `AUFTRAG.md` (Überschrift beim Archivieren um „– ausgeführt
am 14.12.2026, archiviert“ ergänzt, sonst unverändert; Stand `65a3338` mit
dem Zusatz für den zweiten Lauf). Ausgeführt am 14.12.2026 von 10:06 bis
10:52 auf dem Jetson, **mit Antrieb, ohne Build** (Release
`k6l-20261213_1930`, Code seit `da15e53` unverändert, geprüft). Drei Läufe,
zwei Berichte (`~/handkartierung_bericht_k6n_lauf1.md` und
`~/handkartierung_bericht_k6n.md` mit allen drei Läufen), von Christopher
hochgeladen. Nur Zahlen der Werkzeuge.

| Lauf | Zeit | Fahrten | Ende |
|---|---|---|---|
| 1 (`k6n_lauf1`) | 10:06–10:20 | keine | „HWT-Prüfung nicht bereit (awaiting_explore_resume)“, nachdem Christopher die Fahrziele gesetzt hatte |
| 2 (`k6n_lauf2`) | 10:21–10:45 | 4 | „HWT-Prüfung nicht bereit (raw_driver_not_ready)“ |
| 3 (`k6n2`) | 10:44–10:52 | keine | Start 1 „braucht Hilfe: keine eindeutige Stelle“; Start 2 „HWT … wheel_missing_stale_or_invalid“ und „Startplatz zu eng (0,41 m)“ |

## Ergebnis

**Erste Raumfahrten mit `suchen` und `bewegung_scharf`: Die Lage blieb in
jeder Fahrt bestätigt, `bewegung_scharf` löste in keiner Fahrt aus. Gefahren
wurde aber wenig, weil zweimal die HWT-Prüfung und zweimal die Startplatz-
grenze von 0,50 m den Auftrag sperrten.**

Lauf 2, vier Fahrten (alle von Christopher in der App ausgelöst):

| Fahrt | Ausgang | Weg | Befund |
|---|---|---|---|
| Flur | angekommen (79 s) | 4,94 m, 389° gedreht (23 % auf der Stelle) | am Ende 10 cm vom Ziel |
| Wohnzimmer | gescheitert nach 29 s | 0,39 m | danach 7 cm voraus, 39 Laserpunkte im Haltebereich |
| Bad | gescheitert nach 10 s | – | kein Befehl erreichte `/cmd_vel` (Kollisionsmonitor vorn) |
| Küche | gescheitert nach 10 s | – | ebenso |

- **Lageprüfung:** in allen vier Fahrten nie widerlegt (158/58/20/21
  Proben bestätigt); ganze Aufzeichnung 1594 Proben, widerlegt 0, Verlust 0.
- **`bewegung_scharf`:** 0 Auslösungen, auch in den Fahrten.
- **Wächter:** Freigabe entzogen 0, Suchaufträge 0, braucht Hilfe 0.
- **Rechenzeit der Lageprüfung** in den Fahrten: Median 10,3–15,9 ms,
  höchstens 83 ms (ganze Aufzeichnung Median 13,5 ms, höchstens 95 ms).
- **Fest vor einem Hindernis:** Nach dem Abbruch der Fahrt ins Wohnzimmer
  stand Amadeus 7 cm vor einem Hindernis; jede weitere Fahrt hielt der
  Kollisionsmonitor vorn sofort an. Das ist der Fall, für den das gerade
  Freikommen gebaut ist (Schalter aus, mit Antrieb noch gesperrt).
  Christopher fragte zweimal, ob er Amadeus drehen oder befreien soll; nach
  Ende des Laufs hat er ihn verschoben.

## Befund: Festgefahren an der Türzarge, auch Drehen gesperrt

**Beobachtung des Projektinhabers** (14.12.2026, sinngemäß): Amadeus stand
im Flur und sollte in die Stube fahren; dabei drehte er sich und kam
wahrscheinlich zu nah an die Türzarge (vielleicht noch 30 cm Platz),
danach nahm er keinen Auftrag mehr an. „So was darf halt nicht passieren,
dass er sich selber festfährt und dann jegliche Aktion verweigert.“

**Aus dem Bericht:** Die Fahrt ins Wohnzimmer drehte 192° (51 % der Zeit
auf der Stelle) und fuhr 0,33 m; danach 39 Laserpunkte im Haltebereich
vorn. In den Fahrten ins Bad und in die Küche wollte der Regler auf der
Stelle weg drehen (99 % der Proben 0,2 rad/s zum Zielpunkt hinter
Amadeus); Fahrtor und Glätter gaben das weiter, der Kollisionsmonitor gab
10 s lang nichts aus. Sein Haltebereich vorn sperrt auch das Drehen auf
der Stelle. **Das gerade Freikommen hätte hier nicht ausgelöst:** Sein
Auslöser verlangt Nullbefehle des Reglers, der Regler wollte aber drehen.
Ob die letzte Bewegung vor dem Halt gerade oder gedreht war, ist nicht
ausgewertet (Auswertung 6 an dieser Aufzeichnung, KONZEPT 10.20: „Zeigen
sich Halte nach Drehen, wird neu entschieden“).

## Befund: HWT-Prüfung sperrte dreimal

1. **Lauf 1, `awaiting_explore_resume`:** Kurz nach dem Start meldete die
   HWT-Prüfung „bereit“, 2,5 Minuten später, nachdem Christopher die
   Fahrziele gesetzt hatte, „awaiting_explore_resume“. Das Fahrtor setzt
   nach jedem HOLD der HWT-Prüfung eine Sperre, die nur der Erkunder mit
   RESUME löst. In der Raumfahrt läuft kein Erkunder: Die Sperre blieb bis
   zum Neustart, obwohl sich die Quellen erholt hatten. **Behoben in der
   Cloud (KONZEPT 10.22):** Das Fahrtor löst sie in der Raumfahrt selbst
   nach 1 s Stillstand ohne laufende Fahrt mit gesunden Quellen; die
   nächste Fahrt braucht einen neuen Auftrag.
2. **Lauf 2, `raw_driver_not_ready`:** Der Treiber des Kreisels meldete
   sich nicht bereit (10:37). Die Ursache ist nicht gemessen; der Auftrag
   las den Status des Fahrtors nicht aus. **Neu im Prüfwerkzeug:** eine
   Zeile „HWT-Verlauf“ mit Zustand, HOLDs, erstem und letztem Fehler
   (Verstöße, Zustand des Kreiseltreibers, Merkmale der Räder).
3. **Lauf 3, `wheel_missing_stale_or_invalid`:** Die Räder meldeten beim
   Start keine gültigen Daten. Das passt zu einem gedrückten Not-Halt (so
   schon in K-6m); die Rückfrage des Agenten blieb unbeantwortet
   („schreibe den finalen bericht“).

## Befund: Startplatzgrenze 0,50 m

Nach der Fahrt ins Wohnzimmer meldete die Vorprüfung „Startplatz zu eng
(0,44 m)“ und 55 bis 61 Laserpunkte im Drehbereich, im dritten Lauf im
Flur „Startplatz zu eng (0,41 m)“. **Entscheidung des Projektinhabers
(KONZEPT 10.21):** Am Startplatz genügen 0,20 m; die Laserpunkte im
Drehbereich sind nur noch ein Hinweis.

## Abweichungen

- Lauf 2 und 3 auf Christophers Wunsch („starte den auftrag nochmals neu“,
  „Ja, Lauf 3 starten“); die Ordner der früheren Läufe hat der Agent
  umbenannt.
- Der Block `tee messung.txt | head -n 5` schnitt `messung.txt` ab; in
  Lauf 1 und 2 aus `messung_roh.txt` neu gefiltert.
- Lauf 3 kam nicht bis zur Aufzeichnung, daher keine Auswertung und keine
  Auslesung des HWT-Status (Schritt 6a).
- Beim Beenden beider Starts in Lauf 3 starb `localization_guard` nach dem
  SIGINT mit einem Traceback (je einer); im ersten Start zusätzlich Fehler
  von planner_server und lifecycle_manager beim Herunterfahren. Nach dem
  SIGINT, ohne Wirkung auf die Fahrt; noch nicht untersucht.
- E wurde in Lauf 3 nicht gesendet.

Die Aufzeichnungen (`$SH_PR/k6n_lauf1/`, `$SH_PR/k6n_lauf2/`,
`$SH_PR/k6n2/`) bleiben am Jetson liegen; nicht löschen, nicht kopieren.

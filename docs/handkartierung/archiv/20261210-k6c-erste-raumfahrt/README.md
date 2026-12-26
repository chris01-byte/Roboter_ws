# K-6c – Erste Raumfahrt im Labor, mit Antrieb (10.12.2026)

Auftrag: diese `AUFTRAG.md` (in der Überschrift beim Archivieren um „– ausgeführt am 10.12.2026, archiviert“ ergänzt, damit sie keine Fahrt mehr freigibt; sonst unverändert). Ausgeführt am 10.12.2026 ab 14:28 auf dem Jetson
mit `6e77a0b`, ohne Build (Release `k6b-20261208_1826`; `src/` seit `593f095`
unverändert, geprüft); Bericht `~/handkartierung_bericht_k6c.md`, von
Christopher hochgeladen und hier ausgewertet. Freigabe wörtlich (14:33:32):
„freigegeben und bereit“. **Amadeus fuhr dreimal selbst im Labor**, jede
Fahrt von Christopher in der App ausgelöst; der Agent sandte keine
Fahrbefehle. Tests unter Humble: 673 bestanden, 10 übersprungen.

## Ergebnis

1. **Start mit Antrieb:** BEREIT (mit Antrieb) in der Labormitte; alle
   Prüfungen grün (Antrieb, Kreisel, Wiederfinden, Kollisionsmonitor,
   Glätter, `use_sim_time`, Freigabe mit Datum).
2. **Zwei Fahrten bis zum Ziel** (statt der vorgesehenen Fahrt mit
   NOT-AUS; Christopher: „ich habe zwei labor-fahrten gemacht und sie haben
   tatelos funktioniert.“). Fahrt 1 beobachtet: „Mission erfolgreich beendet
   – Raumziel erreicht.“, Weg 1,79 m, Drehung 248°, **etwa 169 s für 1,83 m
   Restabstand**; vor der Mission keine Bewegung. Fahrt 2 nur im Protokoll
   („Goal succeeded“). Zwischen den Fahrten zwei Halte des
   Kollisionsmonitors (StopVorne) ohne Mission.
3. **Wiederfinden:** Ein zweiter Start an der Stelle nach den Fahrten war
   nicht eindeutig (Bestenabstand 1,12 < 1,15, Abgleich nach 5 von 5
   Versuchen aufgegeben); das Werkzeug nannte den Grund richtig. Nach dem
   Verschieben dritter Start BEREIT.
4. **Dritte Fahrt mit NOT-AUS** (auf Christophers Wunsch): Der NOT-AUS
   beendete die Raumfahrt, Amadeus stand nach 0,4 s, Nachlauf 0,00 m.
   Beim NOT-AUS fuhr er aber nur 0,01 m/s (47 s nach dem Auftrag, Weg bis
   dahin 0,25 m, Drehung 60°). **Ein Halt aus voller Fahrt ist damit nicht
   gemessen.** Das Lösen setzte nichts fort (Weg 0,00 m).
5. **Ende:** je Start ein SIGINT, nichts übrig; beim ersten Ende ein
   Traceback von `global_scan_localizer` (Rückgabe 1) beim Beenden.

## Ursache des Kriechtempos (Auswertung)

Amadeus fuhr etwa 1 cm/s und drehte etwa 2,7°/s, rund ein Viertel bis ein
Zehntel dessen, was Nav2 befahl (0,10 m/s, 0,2 rad/s). Das ist der seit
15.11.2026 bekannte Befund AT-1b: Mit 2000 ms Anfahrzeit verteilt der
ESS23-Antrieb jede Sollwertänderung auf 2 s und folgt den 20-Hz-Rampen von
Nav2 nur zu 11–22 %; mit 100 ms folgt er voll (AT-2, Entscheidung des
Projektinhabers vom 15.11.2026). `raumfahrt.launch.py` hat als Vorgabe
`hwt601_accel_ms` 2000, und `start_raumfahrt.sh` gab 100 nicht weiter. Die
Simulation fiel darauf nicht herein, weil ihr Antriebsmodell eine einfache
Verzögerung ist (Zeitkonstante 1,3 s), nicht das gemessene Verhalten des
ESS23 (`tools/kartierung/antriebsmodell.py`); in ihr fuhr Amadeus 0,096 m/s.

## Was daraus folgt

- Die Raumfahrt mit Antrieb funktioniert: Start, Wiederfinden, Nav2,
  Fahrtor ohne Nahbereichssensoren, Kollisionsmonitor und NOT-AUS greifen
  ineinander, dreimal ohne Berührung.
- **Anfahrzeit 100 ms** für Raumfahrten (Werkzeug, kein Build), mit
  Prüfung je Start; danach Tempo und **NOT-AUS aus voller Fahrt** in einer
  eigenen Fahrt messen.
- **Simulation:** das gemessene Antriebsmodell übernehmen, sonst zeigt sie
  ein Tempo, das der Roboter nicht fährt.
- **Wiederfinden nach einer Fahrt:** Die Stelle am Ende einer Fahrt ist
  nicht immer eindeutig; zweimal 1,12 an solchen Stellen.
- **Ablauf:** B1 („nach 2 Sekunden NOT-AUS“) wurde nicht so ausgeführt;
  künftige Aufträge trennen die Fahrt mit NOT-AUS deutlicher von der
  ganzen Fahrt.

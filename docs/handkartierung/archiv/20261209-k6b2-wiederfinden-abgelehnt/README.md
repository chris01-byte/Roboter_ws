# K-6b2 – erster Versuch: Wiederfinden abgelehnt, ohne Antrieb (09.12.2026)

Auftrag: diese `AUFTRAG.md`. Ausgeführt am 09.12.2026 ab 05:35 auf dem Jetson
mit `5ee8a06`, ohne Build (Release `k6b-20261208_1826`; `src/` seit `593f095`
unverändert, geprüft); Bericht `~/handkartierung_bericht_k6b2.md`, von
Christopher hochgeladen und hier ausgewertet. **Amadeus fuhr nicht**;
`/cmd_vel` hatte bei jeder Prüfung 0 Abnehmer.

## Ergebnis

1. **Tests unter Humble:** 640 bestanden, 9 übersprungen – wie in der Cloud.
2. **Vorprüfung:** frei, auch mit den neuen Prüfungen (niemand sendet
   `/goal_pose` oder `/initialpose`, keine Kunden von Nav2-Aktionen).
3. **Zwei Starts ohne Antrieb** (erster und ein erlaubter Neustart), beide
   NICHT BEREIT: Das Wiederfinden lehnte an Christophers Platz im Labor jeden
   Vollscan-Treffer ab (je fünfmal, Abstand zum Zweitbesten 1,120 bis 1,128,
   gefordert 1,150), und Nav2 blieb beim Einschalten von `planner_server`
   stehen. Alles andere in `--zustand` war wie vorgesehen: Glätter mit allen
   14 Werten wie im Produkt, keine abgelehnte Änderung in der Ausgabe des
   Starts, Ziele an Nav2 nur von den vorgesehenen Stellen, Kollisionsmonitor,
   Laser-Montage, App-Verbindung, keine unbekannten Knoten.
4. Schritte 5 bis 8 (Fahrziele, laufende Raumfahrt mit NOT-AUS, Abbruch ohne
   Bewegung, Kollisionsmonitor) sind **nicht gelaufen**. Die neue App war
   aufgespielt, wurde aber nicht benutzt.
5. Zwischen Nachricht A und „bereit“ lief ein **anderer Start** der
   Raumfahrt (05:41:43, mit zwei Dateien im Prüfordner); er war vor dem
   eigenen Start beendet. Christopher auf Rückfrage: „Nur ich, neu starten“.

## Ursache

- **Nav2 wartet auf das Wiederfinden.** Die globale Kostenkarte im
  `planner_server` schaltet sich erst ein, wenn die Lage `map` → `base_link`
  bekannt ist; die gibt es erst, wenn das Wiederfinden einen eindeutigen
  Treffer an AMCL übergeben hat. Bis dahin meldet sie „Timed out waiting for
  transform from base_link to map“, und `behavior_server`, `bt_navigator` und
  `velocity_smoother` bleiben inaktiv. Genau so in der eigenen Simulation
  (Lauf mit nicht eindeutigem Startplatz in der Küche: 121 solche Zeilen,
  Nav2 nie aktiv). Die Fehlerzeilen „Aborting bringup“ kamen erst mit dem
  SIGINT. Das ist gewolltes Verhalten (fail-closed), kein Fehler.
- **Der Platz war nicht eindeutig.** K-6a fand im Labor an zwei Stellen
  eindeutig zurück (Abstand 1,23), K-6b an der damaligen Stelle sofort. Die
  neue Stelle (Nachricht A verlangte zusätzlich eine zweite freie Stelle
  mindestens 1,5 m entfernt) sieht der Karte an mehreren Orten ähnlich genug.
- **Der Auftrag war daran mitschuld:** Er erlaubte den Neustart nur bei einem
  nicht aktiven Knoten, nicht beim Wiederfinden, und ließ Amadeus am selben
  Platz neu starten. Das Prüfwerkzeug nannte „Nav2 nicht vollständig aktiv“
  als eigenen Grund, statt zu sagen, dass Nav2 auf das Wiederfinden wartet.

## Was daraus folgt

- Wiederholung K-6b2 mit Amadeus an einer erprobten Stelle (der Platz von
  K-6b oder die Mitte des Labors); findet er sich nicht eindeutig wieder:
  beenden, verschieben, neu starten.
- Prüfwerkzeug: bei fehlendem Wiederfinden den Grund aus der Ausgabe des
  Starts nennen („Stelle nicht eindeutig, Bestenabstand …“) und Nav2 als
  „wartet auf das Wiederfinden“ melden.
- Immer nur ein Agent am Roboter.

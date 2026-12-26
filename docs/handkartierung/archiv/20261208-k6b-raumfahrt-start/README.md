# K-6b – Raumfahrt-Start am Roboter prüfen, ohne Antrieb (08.12.2026)

Auftrag: diese `AUFTRAG.md`. Ausgeführt am 08.12.2026 ab 18:26 auf dem Jetson
mit `593f095`; Bericht `~/handkartierung_bericht_k6b.md`, von Christopher
hochgeladen und hier ausgewertet. **Amadeus fuhr nicht:** Start mit
`antrieb:=false`, nur der Leser der Radsensoren lief, `/cmd_vel` hatte bei
jeder Prüfung 0 Abnehmer. Neu am Jetson: Release `k6b-20261208_1826`,
`~/roboter_worktrees/k6b.env` (nur `SH_REL` anders als `kif8.env`), das
Fahrziel im Labor (Revision 7).

## Ergebnis

1. **Build unter Humble:** `rc=0`, 171 s, 14 Pakete; alle vier Marker des
   K-6b-Stands im installierten Fahrtor und `mission_manager` (Schalter,
   Nullbefehl nur beim Übergang, NOT-AUS-Abbruch, Fehlermeldung des
   Abbruchs).
2. **Tests unter Humble:** 619 bestanden, 7 übersprungen – genau wie in der
   Cloud unter Jazzy.
3. **Start ohne Antrieb:** Vorprüfung frei (auch „der Start ignoriert SIGINT
   nicht“), keine Fehlerzeile, Ende mit genau einem SIGINT, SIGTERM 0,
   SIGKILL 0, danach „Nichts läuft.“
4. **`--zustand` am echten Stapel** (dreimal): Wiederfinden bestätigt,
   Kreisel-Prüfung „bereit ohne Antrieb“, Position für die App 5/s,
   Kartenspeicher und Raumspeicher gebunden, die zehn Status- und
   Sensorthemen je genau vom vorgesehenen Sender, App-Verbindung begrenzt
   (5 Themen senden, 8 lesen), Kollisionsmonitor aktiv nur mit dem Laser,
   beide Schalter an, Glätter höchstens 0,12 m/s und nie rückwärts,
   Montage des Lasers 0,0 cm und 0,0 Grad Abweichung, Befehlskette bis
   `collision_monitor`, **keine unbekannten Knoten** (die Erlaubnisliste
   passt zum echten Humble-Stapel). Startplatz 1,07 m frei, 0 Laserpunkte
   in Haltebereich, Kontur und Drehbereich.
5. **Punkt in der App:** laut Christopher stimmen Ort und Blickrichtung.
6. **NOT-AUS der App:** zweimal gedrückt („AKTIV (Halt)“) und gelöst
   („frei“); danach keine neue Mission und keine Befehle ungleich null.
7. **Kollisionsmonitor mit dem Laser:** Mit Christopher vor Amadeus kam
   kein Testbefehl auf `/cmd_vel` durch, im Protokoll „Robot to stop due to
   StopVorne polygon“; `--zustand` zählte danach 679 Punkte im Haltebereich.

## Was nicht ging

- **Fahrziele in der App:** Nach Christophers „Fahrziel gesetzt“ hatte kein
  Raum ein Fahrziel. Erst später kam genau eines an (Labor), und zwar genau
  an Amadeus' Platz. Christopher (wörtlich, nach der Prüfung): „Ich war auch verwirrt, man kann in der App einmal über der Karte ein Fahrziel festlegen und einmal wenn man auf der Karte einen Raum anklickt. Jedoch passiert bei beiden Fällen nichts und man erhält auch keine Bestädigung oder Fortschrittsanzeige/Balken!“
  **Ursache (im Code nachgesehen):** Gewählt wird das Fahrziel durch Tippen
  auf die Karte, aber Anleitung, Fehlermeldung (etwa „zu eng“, häufig bei
  60 cm Mindestabstand), Knopf „Fahrziel speichern“ und das Ergebnis stehen
  über der Karte, außerhalb des Bildes. Nach dem Speichern verschwand der
  Editor nur. Ein angetippter Raum wurde nur oben in der Liste markiert.
- **Darum keine laufende Raumfahrt:** Mit dem Fahrziel am eigenen Platz
  endete jedes „Hinfahren“ sofort mit „Noch 0.00 m bis zum Raumziel“ und
  Erfolg. Der NOT-AUS während einer laufenden Fahrt (Abbruch „NOT-AUS:
  Raumfahrt beendet.“) und der Nav2-Abbruch ohne Bewegung kamen nicht vor.
- **Gegentest des Kollisionsmonitors fehlt:** Beim Test „frei“ stand
  Christopher noch vor Amadeus (er hatte „zur Seite gehen“ nicht gelesen);
  dass Befehle ohne Hindernis durchkommen, ist am Roboter nicht gezeigt.
- **Zwei Fehler im Auftrag (Agent):** `raumauftrag.py --beobachten …
  --ohne-antrieb` ist nicht erlaubt (`--ohne-antrieb` nur mit `--raum`);
  und Schritt 5 erwartete BEREIT, bevor Fahrziele gesetzt waren (das
  Werkzeug meldet ohne Fahrziel NICHT BEREIT). Der Agent am Jetson umging
  beides sauber und fragte Christopher.

## Was daraus folgt

- Die Kette am Roboter ist unter Humble belegt, soweit es ohne Bewegung
  geht. Offen für die erste Fahrt bleiben die Fahrziele, der NOT-AUS
  während einer laufenden Raumfahrt und der Gegentest „frei“.
- **App nachbessern:** Fahrziel direkt an der Karte setzen (Anleitung,
  Fehler, Blickrichtung, Speichern und Ergebnis unter der Karte, mit
  Fortschrittsanzeige); ein angetippter Raum zeigt dort seine Knöpfe; eine
  laufende Raumfahrt zeigt Fortschritt und Ergebnis an der Karte; steht
  Amadeus schon am Fahrziel, sagt die App das und lässt „Hinfahren“ aus.
- Danach ein kurzer Nachtest ohne Antrieb (K-6b2): Fahrziele mindestens
  1,5 m entfernt, NOT-AUS während einer laufenden Raumfahrt, Gegentest des
  Kollisionsmonitors.

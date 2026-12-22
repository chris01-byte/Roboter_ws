# K-6v – Paket Annäherung am Roboter (21.12.2026, mit Antrieb)

Auftrag: diese `AUFTRAG.md` (Überschrift beim Archivieren um „– ausgeführt
am 21.12.2026, archiviert“ ergänzt, sonst unverändert). Ausgeführt auf dem
Jetson mit `d399d1d`, **mit neuem Build** (Release `k6v-20261221_1846`,
`k6v.env`; Build rc=0 in 175 s, 14 Pakete). Freigabe wörtlich „Fahrt
freigegeben, bereit“ (19:01:50). Bericht `~/handkartierung_bericht_k6v.md`
und `~/radsensoren_befund_k6v.md`, von Christopher hochgeladen. Hier nur
Zahlen der Werkzeuge; Deutung und Folgerungen stehen in KONZEPT 2.47.

## Unter Humble (Frage 1)

Tests der Auswertung 307 bestanden, 1 übersprungen; Pakete (4a) 1755
bestanden, 18 übersprungen (527 s); Paket Annäherung (4b) 323 bestanden.
Kurzstart ohne Antrieb BEREIT, kein AN-AUS. Kollisionsmonitor „Annäherung
wie vorgesehen“, Regler „Gerade“ geladen, Baum ladbar, in allen sechs
Starts. Eigene Laserpunkte in der gepolsterten Kontur im Stand: 0.

## Fahrten (Frage 3)

31 gestartet, **4 angekommen**, keine Berührung gemeldet.

| Raum | Fahrten | angekommen |
|---|---|---|
| Labor | 8 | 2 (Lauf 2, Lauf 4) |
| Küche | 10 | 1 (Lauf 3) |
| Flur | 6 | 1 (Lauf 3, von der Küche zurück) |
| Wohnzimmer | 6 | 0 |
| Bad | 1 | 0 |

| Zähler | Lauf 1 | Lauf 2 | Lauf 3 | Lauf 4 |
|---|---|---|---|---|
| Fahrten / angekommen | 4 / 0 | 8 / 1 | 12 / 2 | 7 / 1 |
| Etappe bis zum Parkpunkt | 0 | 8 | 12 | 4 |
| gerade durch die Tür | 0 | 1 | 19 | 3 |
| davon Linie aus dem Laser / der Karte | 0 / 0 | 0 / 1 | 14 / 5 | 0 / 3 |
| Monitor bremst („Robot to approach“) | 0 | 0 | 7 | 0 |
| Monitor hält (StopKontur) | 6 | 4 | 8 | 0 |
| „collision ahead“ | 0 | 0 | 309 | 0 |
| „Failed to make progress“ | 1 | 7 | 0 | 5 |
| Sensorhalt ohne Neustart gelöst | 3 | 3 | 3 | 2 |
| danach verriegelt (`wheel_recovery_attempt_limit`) | ja (19:16) | ja (19:39) | nein | ja (20:24) |

- Lauf 1: 3-mal „Weg versperrt: Amadeus kam nach 4-mal Warten und Neuplanen
  nicht zum Raumziel“; angelernte Durchfahrt `labor_hinaus` 5-mal „ohne
  Führung … kein Weg“, 1-mal „belegt“. Einmal „Bewegung ohne Befehl
  erkannt“ (+491 s), wiedergefunden bei +524 s.
- Lauf 3: nach den Küchenfahrten zehn Fahrten, die nach etwa 2 s mit
  „collision ahead“ endeten (10-mal „Controller patience exceeded“), dabei
  0 Laserpunkte in der Kontur.
- Vor Lauf 4 zwei gescheiterte Starts: „braucht Hilfe“ (Bestenabstand 1,11
  unter 1,15) und `TERMINAL_FAULT` der Sensorprüfung schon beim Start.
- Last (1 min) in den Lesungen meist 9 bis 16.
- Drei Neustarts aus 10a/10b (Grenze erreicht), Ende mit Nachricht E.

## Christopher (wörtlich)

- 19:16:52 „eine person ist vor amadeus gelaufen, der roboter ist
  angehalten, soweit so gut, jedoch ist er danach nicht wieder losgefahren
  als die person weg war“; 19:18:40 „ich will weiterfahren“
- 19:30:07 „bereit, dass muss dann unbedingt in den bereicht das sich die
  sensoren selbstheilen und nicht den roboter komplett sperren, so darf das
  bei einem kunden nicht passieren“
- 19:40:15 „roboter will nicht weiter fahren“
- 19:59:41 „wow er ist durch die Küchentür und hat sich dabei selber
  nachgeregelt nachdem er auf der türleiste gedriftet ist, sehr gutes
  ergebniss. Jedoch mussd das problem mit den radsensoren überprüft werden
  CPU Last zu Hoch oder timings zu streng, außerdem muss er bei verlust
  seines standortes nicht um hilfe fragen sonden ihn durch kurze fahrtwege
  versuchen selbstständig zu ermitteln“
- 20:06:05 „warum verweigert er die fahrt ins wohnzimmer“; 20:09:39 „er
  steht aber frei“; 20:10:22 „hängt“
- 20:22:27 „er ist im labor angekommen hone das ich ihn vor dem letzten
  neustart verschoben habe, also es war wirklich nichts im weg. Warum musste
  ich jetzt in der app 2x auf labor faht klicken weil er einfach während der
  fahrt angehalten hat“
- 20:26:14 „er ist nicht im wohnzimmer angekommen sondern im labor stehn
  geblieben“; 20:27:35 „kannst du herausfinden was mit den radsensoren nicht
  stimmt“

## Radsensoren (Befund des Jetson-Agenten, nur gelesen)

Der Antrieb meldete seine Radsensoren durchgehend gesund (einmal ein
Modbus-Fehler, Lauf 2). Verriegelt hat die Prüfung im Fahrtor, weil dort die
letzte Radmessung älter als 0,18 s war (sie kommt alle 60 ms), dreimal in
einem Start. Vorschlag des Agenten: eigene Callback-Gruppe für die Radmessung
im Fahrtor. Umgesetzt ist es anders (Selbstheilung, neueste Radmessung vor
jeder Entscheidung abholen; KONZEPT 10.42).

## Abweichungen vom Auftrag

- Leseblock als Hilfsschleife statt einzelner Aufrufe; Zwischenstände und
  Antworten auf Christophers Fragen außerhalb des festen Wortlauts.
- Beim letzten SIGINT (Lauf 4) lief noch eine eben angetippte Fahrt; das
  Fahrtor war dabei verriegelt.
- Die Auswertung von Lauf 3 brach mit einem Fehler im Werkzeug ab
  (`ValueError` in `verzug`; behoben mit `cd86692`, Auswertung 11). Sie wird
  mit K-6w nachgeholt.
- Eine Person lief vor Amadeus (19:16), entgegen der Bedingung „niemand
  außer Christopher“.

Die Aufzeichnungen liegen am Jetson unter `$SH_PR/k6v/` (Lauf 1 467 MB,
Lauf 2 368 MB, Lauf 3 612 MB, Lauf 4 303 MB).

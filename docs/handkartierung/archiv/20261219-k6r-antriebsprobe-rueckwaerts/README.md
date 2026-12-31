# K-6r – Antriebsprobe rückwärts am aufgebockten Amadeus (19.12.2026, mit Antrieb, aufgebockt)

Auftrag: diese `AUFTRAG.md` (Überschrift beim Archivieren ergänzt, sonst
unverändert). Ausgeführt am 19.12.2026 von 11:46 bis 12:10 auf dem Jetson
mit `c46b41f`, ohne Build (Release `k6q-20261218_2332`, `k6q.env`). Freigabe
wörtlich „bereit, freigegeben“ (11:48:36). Bericht
`~/handkartierung_bericht_k6r.md`, von Christopher hochgeladen; die Probe
`$SH_PR/k6r/fkp1.json` liegt am Jetson.

## Ergebnis

Ein Durchgang. Die Phasen S, V und K liefen je fünfmal ganz; in Phase A
(Halt über die Fristen, erste von fünf) brach das Werkzeug ab: „ABBRUCH:
Phase A (1): Laser sieht Bewegung (nicht beurteilbar): Amadeus ist nicht
aufgebockt“. Der Agent sendete X und beendete den Start mit genau einem
SIGINT; kein zweiter Durchgang. `freikommen_probe.launch.py` startete zum
ersten Mal am Jetson, ohne Fehlerzeile.

| Größe | S, V, K (15 Wiederholungen) | Grenze |
|---|---|---|
| Anlaufunterschied der Räder rückwärts | 0,00 bis 0,05 s | 0,20 s |
| Verzug bis zum Anlauf | 0,46 bis 0,62 s | – |
| Nachlauf nach dem Halt | 0,005 bis 0,010 m | – |
| Gleichlauf | 1,00 bis 1,01 | – |
| Kollisionsmonitor rückwärts | reicht durch (15 von 15) | – |

Vorschläge des Werkzeugs: Anhalteweg 0,020 m (größter Nachlauf 0,010 m);
Frist ohne Fortschritt 1,12 s; „Vorschlag Beleg (RUECKWAERTS_PROBE): dieses
Archiv – beide Räder liefen gleich an (größter Anlaufunterschied 0,05 s,
Grenze 0,20 s)“. Phase A (1): Nachlauf ohne Befehl 0,011 m.

## Einordnung (Agent)

- **Formal kein Beleg:** Nach dem Auftrag ist ein Durchgang mit ABBRUCH
  kein Beleg; das Werkzeug druckt den Vorschlag trotzdem (bekannte Lücke,
  STATUS vom 14.12.2026). `RUECKWAERTS_PROBE` bleibt ungesetzt.
- **Zum Abbruch:** „nicht beurteilbar“ heißt, dass der Laser in zwei Scans
  hintereinander keine Verschiebung schätzen konnte (`scan_versatz` ohne
  Wert), nicht, dass er eine gemessen hat. Die Schutzprüfung bricht dann
  ab. In den 15 Phasen davor war sie ruhig; Kreisel und Odometrie zeigten
  keine Drehung und keinen seitlichen Weg. Was den Blick des Lasers störte,
  ist nicht gemessen.
- **Sensor-Aussetzer:** in 24 Minuten keine Fehlerzeile zu Kreisel oder
  Radsensoren.
- Ob dieser Durchgang als Beleg gelten soll oder die Probe wiederholt wird,
  entscheidet Christopher, sobald das Zurücksetzen an den Roboter soll.

# K-6s – Zurücksetzen am Boden: 40 cm gerade rückwärts im freien Labor (19.12.2026, mit Antrieb)

Auftrag: diese `AUFTRAG.md` (Überschrift beim Archivieren ergänzt, sonst
unverändert). Ausgeführt am 19.12.2026 von 12:35 bis 12:55 auf dem Jetson
mit `348bea8`, ohne Build (Release `k6q-20261218_2332`, `k6q.env`). Freigabe
wörtlich „bereit, freigegeben“ (12:36:50), nachdem Nachricht A den Abbruch
von K-6r genannt hatte. Bericht `~/handkartierung_bericht_k6s.md`, von
Christopher hochgeladen; die Probe `$SH_PR/k6s/fkl1.json` liegt am Jetson.

## Ergebnis

Ein Durchgang des Programms FK-L, ohne Abbruch, Rückgabe 0.

| Größe | gemessen | Grenze des Werkzeugs |
|---|---|---|
| Strecke | 0,389 m (befohlen 0,40 m) | Abbruch über 0,42 m |
| seitlicher Versatz | 0,002 m | Abbruch über 0,05 m |
| Drehung | 0,5 Grad | – |
| Anlaufunterschied der Räder | 0,00 s | 0,20 s |
| Verzug bis zum Anlauf | 0,56 s je Rad | – |
| Nachlauf nach dem Halt | 0,007 und 0,008 m | – |
| Kollisionsmonitor rückwärts | reicht durch | – |

Vorschläge des Werkzeugs: Anhalteweg 0,020 m (wie im Code), Frist ohne
Fortschritt 1,06 s, „Vorschlag Beleg (RUECKWAERTS_PROBE): dieses Archiv –
beide Räder liefen gleich an (größter Anlaufunterschied 0,00 s, Grenze
0,20 s)“. Keine Fehlerzeile, kein Aussetzer von Kreisel oder Radsensoren.

Christopher auf Nachricht D (wörtlich): „alles gut, einen weiteren durchgang
wird nicht benötigt“.

## Einordnung (Agent)

- Zusammen mit K-6r (15 Wiederholungen auf dem Bock, alle Größen in den
  Grenzen, Abbruch erst in der nicht gewerteten Phase A) ist die
  Antriebsprobe rückwärts gemessen: Amadeus setzt am Boden gerade zurück
  und hält sauber an.
- **`RUECKWAERTS_PROBE` ist noch nicht gesetzt.** Der Commit dafür berührt
  die Spurregel, den Start, das Prüfwerkzeug und die Simulation
  (Schutzbereich) und kommt zusammen mit dem Umbau des Auslösers (KONZEPT
  10.34), vor der ersten Raumfahrt mit `--freikommen`.
- **Fehler im Auftrag:** Schritt 2 erwartete in `modell.txt` die Zeile
  „Phase L …“, behielt aber nur die letzten vier Zeilen (`tail -n 4`). Der
  Agent hat das richtig als Abweichung vermerkt und nichts geändert.

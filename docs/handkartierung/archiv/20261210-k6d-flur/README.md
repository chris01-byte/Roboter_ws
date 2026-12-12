# K-6d – 100 ms Anfahrzeit und erste Fahrt durch die Labortür (10.12.2026)

Auftrag: diese `AUFTRAG.md` (in der Überschrift beim Archivieren um
„– ausgeführt am 10.12.2026, archiviert“ ergänzt, damit sie keine Fahrt mehr
freigibt; sonst unverändert). Ausgeführt am 10.12.2026 von 19:56 bis 20:37 auf
dem Jetson mit `bcb1e02`, ohne Build (Release `k6b-20261208_1826`; `src/`
seit `593f095` unverändert); Bericht `~/handkartierung_bericht_k6d.md`, von
Christopher hochgeladen und hier ausgewertet. Freigabe: „ja“ auf die
Nachfrage nach „Fahrt freigegeben“ (20:03:58, in Lauf 2 ebenso). Tests unter
Humble: 686 bestanden, 11 übersprungen. Jeder Start BEREIT (mit Antrieb),
„Anfahrverhalten des Antriebs: Beschleunigen 100 ms, Bremsen 400 ms“
bestätigt.

## Ergebnis

Drei Läufe, weil die vorgesehene Reihenfolge (Bremstest im Labor, dann Flur,
dann zurück) zweimal durch Fahrten ohne Bitte unterbrochen wurde:

1. **Lauf 1:** Christopher wählte den Flur (Fahrziel 0,68 m frei) und
   startete während der Vorbereitung eine Fahrt dorthin (Z bat, nicht
   „Hinfahren“ zu tippen). Nach der Regel „Keine unbeobachtete Fahrt“: X2
   und SIGINT; bis dahin 0,72 m, 222° Drehung, höchstens 0,07 m/s, kein Halt.
   Christopher: „ich habe die fahrt gestartet, war das ein fehler“.
2. **Lauf 2** („Ja, neu von vorn“): Während des Starts kam ohne Bitte eine
   Fahrt zum Labor; Christophers NOT-AUS beendete sie nach 6 s („Not aus
   getestet und bestanden“), unbeobachtet (kein Tempo, kein Nachlauf).
3. **Lauf 3** (Christopher: „nein ich bin der chef wir machen jetzt eine
   fahrt in den Flur und dann zurück und eine in einen  anderen raum
   noch“; der Agent: Flur hin und zurück ja, Bremstest entfällt, kein
   weiterer Raum): **Fahrt durch die Labortür (78 cm) in den Flur ohne
   Berührung**, 4,40 m in rund 50 s (im Mittel knapp 0,09 m/s, höchstens
   0,10 m/s), 186° Drehung. 1,20 m vor dem Ziel hielt der Kollisionsmonitor (StopVorne)
   vor der Jackengarderobe, eine Sekunde später „Controller patience
   exceeded“, Mission „fehlgeschlagen“. Christopher: „er steht kurz vor dem
   Ziel, er ist nirgends angeeckt und steht vor der Jackengardrobe“.
   Danach: 166 Laserpunkte im Haltebereich, 137 in der eigenen Kontur,
   406 im Drehbereich, Platz auf der Karte 0,33 m frei; keine Rückfahrt.
   Bis zur nächsten Zustandsabfrage (etwa zwei Minuten später) war der
   Wächter für Räder und Kreisel einmal in HOLD gegangen: „HWT-Prüfung
   nicht bereit (awaiting_explore_resume)“. In der Raumfahrt gibt es keinen
   Erkunder, der das quittiert; das Fahrtor bleibt dann bis zum Neustart
   zu (so gebaut, `cmd_vel_mission_gate.py`). Die Ursache steht nicht im
   Bericht. Beim Beenden ein Modbus-Fehler des Antriebs (Motor 1, keine
   Antwort).

## Was daraus folgt

- **100 ms wirkt:** bis 0,10 m/s statt 1 cm/s; die Labortür (78 cm) ging
  ohne Berührung.
- **Halt aus voller Fahrt nicht gemessen:** Der NOT-AUS beendete in Lauf 2
  eine laufende Fahrt mit Antrieb (Christophers Beobachtung), Nachlauf und
  Tempo fehlen.
- **Warum er auf die Jacken zufuhr** (nachgelesen in `nav2_raumfahrt.yaml`
  und `navigate_to_pose_no_recovery.xml`): Den Weg plant Nav2 nur auf der
  gespeicherten Karte vom 07.12.2026 (globale Kostenkarte: `static_layer`
  und Polsterung, kein Laser). Was dort an der Garderobe frei war, gilt dem
  Planer als frei, auch wenn heute Jacken hineinhängen; er plant jede
  Sekunde neu, aber immer gegen dieselbe Karte. Die Jacken sieht nur der
  Laser live: in der lokalen Kostenkarte (der Regler bremst davor) und im
  Kollisionsmonitor (StopVorne). Ein Umweg wird so nie geplant, und der
  Baum ohne Recovery bricht ab, sobald der Regler 1,5 s lang nicht
  weiterkommt („Controller patience exceeded“). Diese Grenze steht im Kopf
  von `nav2_raumfahrt.yaml`. Ob die Jacken beim Kartieren anders hingen oder
  die Karte sie nur zum Teil enthält, zeigt erst ein Blick auf die Karte an
  der Garderobe.
- **Garderobe:** Hängende Jacken auf Laserhöhe engen den Flur ein; Amadeus
  blieb davor stehen. Die 137 Punkte in der eigenen Kontur danach zeigen
  Gegenstände auf Laserhöhe dicht an oder über dem Gehäuse (vermutlich die
  Jacken). Fahrziele im Flur nicht hinter der Garderobe setzen oder die
  Garderobe freihalten.
- **HOLD nach der Fahrt:** Ursache nicht belegt (Amadeus stand da schon;
  möglich sind eine Lücke in den Rad- oder Kreiseldaten oder ein Anschieben
  von Hand). Der Wächter griff wie vorgesehen; nach einem HOLD braucht eine
  Raumfahrt einen Neustart. Künftige Aufträge lesen dafür die Meldungen des
  Wächters mit.
- **Ablauf:** Die strenge Reihenfolge des Auftrags passte nicht zu
  Christophers Vorgehen; zweimal fuhr Amadeus auf Christophers Tippen ohne
  Bitte des Agenten. Künftige Aufträge sollten Christophers Fahrten in einem
  freigegebenen Bereich zulassen und durchgehend beobachten, statt jede Fahrt
  einzeln zu erbitten.
- **Simulation:** Die echte Flurfahrt (4,40 m, im Mittel knapp 0,09 m/s,
  höchstens 0,10 m/s) ist länger und gerader als die simulierte Laborfahrt
  `gleicher_raum` (1,82 m, etwa 130° Drehung, im Mittel 0,057 m/s); direkt
  vergleichbar sind die Zahlen nicht. Das Antriebsmodell mit der
  Bremsannahme ist damit weder bestätigt noch widerlegt; kleine
  Sollwertschritte (Lenkkorrekturen in der Tür) bleiben ungemessen.

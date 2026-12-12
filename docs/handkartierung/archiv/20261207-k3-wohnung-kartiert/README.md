# K-3 – Erste Handfahrt mit dem Knopf: die Wohnung kartiert (05./07.12.2026)

Auftrag: diese `AUFTRAG.md` (Stand `39b8439`), mit der wörtlich
festgehaltenen Fahrfreigabe vom 05.12.2026 (ganze Wohnung). Ausgeführt am
07.12.2026 auf dem Jetson.

- **Erster Lauf (K-3):** abgebrochen. Sein Bericht
  (`~/handkartierung_bericht_k3.md`) liegt hier noch nicht vor; aus K-3b
  ist nur bekannt, dass es einen Abbruch und eine „Nachprüfung“ gab
  (Abschnitt 10 jenes Berichts) und dass eine Fassung
  `wohnung/20261207T131742704881Z-d039ed4e66c3` (207 × 237 Zellen, 3 cm,
  frei 16,20 m², ohne Räume) entstand. **Offen.**
- **Wiederholung (K-3b):** nach dem Ablauf dieses Auftrags. Es gab keinen
  neuen Auftrag im Repository; der Agent fragte Christopher, ob genau nach
  K-3 mit seiner Freigabe vom 05.12. gefahren werden soll. Antwort
  (Auswahl): „Ja, wie K-3 fahren“. Bericht
  `~/handkartierung_bericht_k3b.md`, von Christopher hochgeladen und hier
  ausgewertet. Christopher fuhr, der Agent sendete keine Fahrbefehle.

## Ergebnis K-3b

1. **Vorher:** Stand `39b8439`, Code seit K-2c unverändert, 97 Tests
   bestanden. Die Aktualisierungsverwaltung (etwa 30 % CPU) schloss
   Christopher vor der Fahrt.
2. **App-Betrieb mit Antrieb:** begrenzte App-Verbindung wie in K-2c
   (Parameter gelesen), „Kartierdienst bereit (MIT Antrieb)“, kein
   Antriebsknoten vor dem Knopf.
3. **Knopf:** `startet` 14:40:40, Antwort nach 13 s, zunächst „NICHT
   BEREIT: Kreisel noch nicht bereit“, „Bereit zum Fahren“ 14:41:35 (55 s
   nach dem Druck). Jetzt lief `base_hardware` (der Antrieb), kein
   `encoder_shadow_reader`. `--zustand` BEREIT: `/cmd_vel` von
   `teleop_twist_joy_node` an `base_hardware`, Kreisel bereit, Laser
   10,0/s, Radsensoren 16,8/s, `/odom` 29,9/s, Karte 3 cm.
4. **Anfahrprobe** (Christopher: „alles io.“): Befehle ≠ 0 nur in den
   Sekunden 42 bis 52 (+0,12 m/s, −0,12 m/s, ±0,40 rad/s), sonst 0;
   Fernbedienung durchgehend 12 bis 34 Meldungen je Sekunde.
5. **Wohnung:** Christopher fuhr nach Nachricht D die ganze Wohnung in
   einem Zug (etwa 18 Minuten, bis 15:00:25): „die komplette wohnung ist
   fertig“. Prüfung danach BEREIT, Karte 395 × 436 Zellen. Ein
   Zwischenstand vor „Fertig“. `slam_toolbox` im Mittel 10,8 % CPU.
6. **„Fertig“** in 10 s: `wohnung/20261207T140133130753Z-2a35c5c2672e`,
   395 × 436 Zellen bei 3 cm, frei 60,56 m², unbekannt 86,43 m²
   (Kennzahlen, kein Gütebeleg), „der Kartenserver veröffentlicht genau
   diese Fassung“; danach kein Antriebsknoten mehr. Christopher legte sechs
   Räume an: Schlafzimmer, Wohnzimmer, Flur, Bad, Labor, Küche (Revision 6,
   bearbeitbar).
7. **Antrieb:** Ein Leser der Statusmeldung des Antriebs (nur lesen, vom
   Agenten zusätzlich wegen des ersten Laufs) sah während der ganzen Fahrt
   keine Sperre und keinen Fehler (`rs485_ready`, Encoder gesund, keine
   Zeitwiederherstellung).
8. **Ende:** ein SIGINT, „Nichts läuft.“, SIGTERM 0, SIGKILL 0, Traceback
   0, ERROR 0; „Kartierdienst beim Ende: karte beendet (Rückgabe 0)“.

## Befunde und Hinweise

- **Wie die Karte aussieht, steht nirgends:** Christophers Antworten
  beschreiben weder Wände noch Küche und Bad. Eine Kennzahl beweist nichts
  (`AGENTS.md` §3); Christopher muss die Karte ansehen.
- `slam_toolbox` meldete 13-mal „queue is full“ (7 beim Start, 6 während
  der Fahrt zwischen 14:51 und 14:59): einzelne Scans verworfen, weil die
  Verarbeitung kurz nicht nachkam. Am Jetson lief daneben `rustdesk` mit
  etwa 22 % CPU.
- Ein `TIMEOUT-STOP` des Antriebs um 14:41:11, beim Start vor „Bereit zum
  Fahren“ (Wächter hält an, wenn kurz keine Befehle kommen).
- 30 Warnungen des Kartenspeichers „Pose … nicht verfügbar“ nach dem Ende
  der Sitzung: In „Karte ansehen“ gibt es keine Lage; erwartet.
- Zwischenstand und Ergebnis haben denselben Fingerabdruck; beide zeigen
  die sechs Räume (die Räume hängen am Fingerabdruck).
- Kein `bluetoothctl power off`: Bluetooth war diesmal schon an.

## Neu am Jetson

`~/handkartierung_k3b/` (mit dem Leseskript `antrieb_status.py` und dem
Berichtsgenerator `make_k3b.py`), Protokolle unter
`~/.local/share/amadeus/kartierdienst/20261207T144040/`, die Fassungen
`wohnung/20261207T140036087337Z-2a35c5c2672e` (Zwischenstand) und
`wohnung/20261207T140133130753Z-2a35c5c2672e` (Ergebnis) mit sechs Räumen,
der Bericht. Aus dem ersten Lauf: `~/handkartierung_k3/`, die Fassung
`wohnung/20261207T131742704881Z-d039ed4e66c3`, sein Bericht.

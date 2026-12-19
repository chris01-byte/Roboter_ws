# K-2b – Kartiersitzung ohne Antrieb (05.12.2026)

Auftrag: diese `AUFTRAG.md`. Ausgeführt am 05.12.2026 ab 13:26 auf dem Jetson
mit `596583a`; Bericht `~/handkartierung_bericht_k2b.md`, von Christopher
hochgeladen und hier ausgewertet. **Amadeus ist nicht gefahren:** nie
`--mit-antrieb`, die Radsensoren sollten nur gelesen werden. Kein Build, keine
Code- oder Parameteränderung.

## Ergebnis

1. **Unter Humble:** 53 Tests bestanden. Beide Proben „ERGEBNIS: wie
   erwartet“: die Kartiersitzung mit gespielten Geräten (das gepatchte
   `slam_toolbox` ohne Lebenszyklus; Netz vorher frei, Kreisel erst „noch
   nicht bereit“, dann BEREIT; Runde 8,0 m; 98,9 % der belegten Zellen an
   Wänden oder Möbeln, Abdeckung 100 %, Tür frei; gleicher Fingerabdruck,
   Raum angelegt) und „Karte ansehen“. SIGTERM-Nachhilfe in allen Starts 0.
2. **Start ohne Antrieb:** Vorprüfung in Ordnung, Netz frei, Laserstart und
   `teleop_joy.yaml` der Umgebung gleich diesem Stand, `slam_toolbox` aus
   dem Release `ap06-20261010T070231Z` (gepatcht). Es lief nur der Leser der
   Radsensoren (`encoder_shadow_reader`), nicht der Antrieb. `--zustand`
   meldete bei der ersten Abfrage (46 s nach dem Start) „BEREIT (ohne
   Antrieb)“: `/joy` nur von `joy_node` an `teleop_twist_joy_node`, `/cmd_vel`
   ohne Empfänger, Kreisel bereit, Laser 10/s, `/odom` 29,8/s, Karte 3 cm von
   `slam_toolbox`, App verbunden. `slam_toolbox` im Stand 2,6 % CPU.
3. **App:** Christopher, wörtlich: „gespeichert, ich sehe Arbeitszimmer“.
   Die App speicherte `wohnung/20261205T131724210798Z-24bf3ace009c`
   (229 × 133 Zellen, 3 cm).
4. **Raum über einen Neustart, an einer echten Karte:** bereitgestellt mit
   „genau diese Fassung“; Christopher legte den Raum „Labor“ an
   (Revision 1); nach dem Neustart „Räume: 1 (Labor)“, bearbeitbar. Damit ist
   die offene Frage aus K-2a beantwortet.
5. **Beenden:** je ein SIGINT, nichts übrig, SIGTERM 0, SIGKILL 0,
   Traceback 0.

## Befunde

- **Die Radsensoren lieferten nichts.** Im Protokoll eine `[ERROR]`-Zeile
  31 s nach dem Start: „Encoder-Shadow dauerhaft gesperrt:
  encoderkonfiguration_ungueltig; FC03-Leseexception: Modbus … No response
  received“. Der Antrieb antwortete über RS485 nicht (Ursache offen; ob sein
  Strom aus war, steht nicht im Bericht). `--zustand` meldete trotzdem
  BEREIT, weil der EKF `/odom` auch nur mit dem Kreisel ausgibt. **Behoben in
  der Cloud:** `--zustand` prüft jetzt den Eingang der Radsensoren
  (`/fusion/hwt601/wheel_odom_raw`) und meldet sonst NICHT BEREIT mit dem
  Hinweis auf RS485 und Strom.
- **Funkabriss:** Der DualShock ließ sich mit der PS-Taste nicht
  ausschalten. Christopher schaltete stattdessen Bluetooth am Jetson aus,
  während er „hoch“ hielt. Ergebnis: Bis dahin wiederholte der Empfang den
  gedrückten Befehl 12- bis 22-mal je Sekunde (+0,12 m/s); in der Sekunde
  des Abrisses kamen noch 7 solche Befehle, dann **ein Nullbefehl**, danach
  weder `/joy` noch `/cmd_vel`. Mit Antrieb hätte der Nullbefehl gehalten,
  sonst der Wächter des Antriebs nach 0,25 s. Ab Sekunde 76 stand zusätzlich
  eine Drehung −0,40 rad/s im Befehl (ein Handgriff dafür ist nicht
  berichtet). **Nicht geprüft:** ein echter Funkabriss durch Entfernung oder
  Wände. Dabei kann Bluetooth die Verbindung eine Weile halten, bevor es sie
  aufgibt; so lange würde der letzte Befehl wiederholt.
- **Bluetooth am Jetson** war per `rfkill` gesperrt; `bluetoothctl power on`
  schlug fehl („org.bluez.Error.Busy“). Christopher schaltete es selbst ein
  und für die Probe Funkabriss wieder aus; am Ende `Powered: no`.
- Raumname „Labor“ statt „Test“; die Wartezeiten liefen als Zählschleife;
  einmal `pgrep -f` (nur gelesen, traf die eigene Shell).

## Neu am Jetson

`~/handkartierung_k2b/` (mit Notizen und dem Berichtsgenerator
`make_k2b.py`), der Bericht, die Kartenfassung
`wohnung/20261205T131724210798Z-24bf3ace009c` mit dem Raum „Labor“
(Raumablage zu ihrem Fingerabdruck). Bluetooth am Ende aus.

# K-2c – Knopf „Wohnung kartografieren“ ohne Antrieb (05.12.2026)

Auftrag: diese `AUFTRAG.md`. Ausgeführt am 05.12.2026 ab 18:12 auf dem Jetson
mit `9a91fea`; Bericht `~/handkartierung_bericht_k2c.md`, von Christopher
hochgeladen und hier ausgewertet. **Amadeus ist nicht gefahren:** App-Betrieb
mit `antrieb_erlaubt:=false`, nie `--mit-antrieb`; der Antriebsknoten lief
nicht, die Radsensoren wurden nur gelesen (Not-Halt gelöst). Kein Build,
keine Code- oder Parameteränderung. Die neue App hatte Christopher vorher mit
Xcode aufs iPhone gespielt.

## Ergebnis

1. **Unter Humble:** 97 Tests bestanden. Alle drei Proben „ERGEBNIS: wie
   erwartet“: App-Verbindung (verboten durchgekommen: Fahrbefehle 0,
   Fernbedienung 0, Missionsbefehle 0, Dienstaufrufe 0, angemeldeter Dienst
   oder Aktion 0; Gegenprobe unbegrenzt: Missionsbefehle 4), Kartiersitzung
   (Runde 8,0 m, gleicher Fingerabdruck, Raum angelegt) und der ganze
   Knopf-Ablauf (bereit → startet → kartiert → speichert → beendet →
   stellt_bereit → karte → beendet → bereit → startet → beendet → bereit).
   rosbridge am Jetson: **2.0.8**.
2. **App-Betrieb:** „Nichts läuft (außer dem App-Betrieb).“; die Begrenzung
   wirkt wie gebaut (`topics_glob` leer, `topics_sub_glob` die fünf
   Lesethemen, `topics_pub_glob` die drei Befehlsthemen, `services_glob`
   `[]`, `actions_glob` `[/rosbridge_keine_aktion]`); „Kartierdienst bereit
   (OHNE Antrieb)“, keine `[ERROR]`- und keine Traceback-Zeile. Abgelehnt
   wurden genau die fünf Themen, nach denen der Reiter „Steuerung“ fragt
   (`/mission_manager/command_json`, `/safety/estop_request`,
   `/explore/status_json`, `/mission_manager/status_json`, `/safety/estop`).
3. **Knopf „Wohnung kartografieren“** (Christopher: „ja alles wie
   bschrieben“): `startet` um 19:47:27, Antwort nach **13 s** (die alte
   Wartezeit der App von 12 s wäre hier abgelaufen), `kartiert` mit „Bereit
   (ohne Antrieb)“ nach 41 s. Vor dem Start war das Netz frei, Laserstart und
   `teleop_joy.yaml` gleich diesem Stand. Es lief nur der Leser der
   Radsensoren (`encoder_shadow_reader`), nicht der Antrieb. `--zustand`:
   `/joy` nur von `joy_node` an `teleop_twist_joy_node`, `/cmd_vel` ohne
   Empfänger, Kreisel bereit, Laser 9,8/s, **Radsensoren 20,2/s** (mit
   gelöstem Not-Halt; in K-2b 0), `/odom` 30,2/s, Karte 3 cm von
   `slam_toolbox`, App verbunden.
4. **„Fertig“** (Christopher: „fertig“): speichert → beendet → stellt_bereit
   → karte in 10 s; gespeichert und bereitgestellt
   `wohnung/20261205T184903640574Z-1aa4a51f4625` (179 × 258 Zellen, 3 cm,
   frei 10,40 m²), „der Kartenserver veröffentlicht genau diese Fassung“.
   Christopher legte den Raum „labor“ an (Revision 1, bearbeitbar). Danach
   liefen nur noch die Teile von „Karte ansehen“, keine der Sitzung.
5. **Karte schließen, neu starten, App verlassen, Abbrechen** (Christopher:
   „ja passt alles soweit“): karte → beendet → bereit → startet → kartiert →
   beendet → bereit; Abbrechen speicherte nichts (Liste unverändert).
6. **Ende:** ein SIGINT an den App-Betrieb, „Nichts läuft.“, SIGTERM 0,
   SIGKILL 0, Traceback 0, ERROR 0; alle Teile „finished cleanly“.

## Befunde und Hinweise

- **Christophers Antworten** auf B und D sind knapp („ja alles wie
  bschrieben“, „ja passt alles soweit“). Den Hinweis statt NOT-AUS in beiden
  Reitern und das Wiederöffnen der App bestätigen sie nur pauschal; der
  Beobachter zeigt einen ungestörten Ablauf.
- **Bluetooth** war wieder per `rfkill` gesperrt („org.bluez.Error.Blocked“);
  Christopher schaltete es selbst ein, am Ende `bluetoothctl power off`.
  Dessen Ausgabe nannte Adressen fremder Geräte; nicht aufbewahrt.
- **Beobachter** (`--beobachten 10800`) lief nach dem Ende weiter (nur
  lesend, endet von selbst nach drei Stunden). Künftige Aufträge beenden ihn
  am Schluss mit einem SIGINT.
- Keine Zeile „Kartierdienst beim Ende“: richtig, beim Ende lief kein Start
  mehr.
- Raumname „labor“ statt „Knopf“; die Wartezeiten liefen als Zählschleife;
  das `ps`-Suchmuster traf die eigene Shell.

## Neu am Jetson

`~/handkartierung_k2c/` (mit Notizen und dem Berichtsgenerator
`make_k2c.py`), Protokolle unter
`~/.local/share/amadeus/kartierdienst/20261205T194727/` und dem Ordner des
zweiten Starts, der Bericht, die Kartenfassung
`wohnung/20261205T184903640574Z-1aa4a51f4625` mit dem Raum „labor“.
Bluetooth am Ende aus.

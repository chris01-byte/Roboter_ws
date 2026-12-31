# K-0 – Nachsehen am Jetson (05.12.2026, nur gelesen)

Auftrag: diese `AUFTRAG.md`. Ausgeführt ab 09:39 auf `703b439`; Bericht
`~/handkartierung_bericht_k0.md`, von Christopher hochgeladen und hier
ausgewertet. Nichts gestartet, nichts geändert; neu am Jetson nur
`~/handkartierung_k0/` und der Bericht. Kein Robotik-Stack lief.

## Ergebnis

1. **Die Wohnung wurde am 24.08.2026 von Hand kartiert.** Ordner
   `~/.local/share/amadeus/lidar_maps/wohnung_referenz_manuell_2026-08-24/`:
   Zwischenstände nach Räumen (Arbeitszimmer 18:49, Flur 18:54, Bad 19:11,
   Küche 19:29, Wohnzimmer 19:40), Endstand 19:45 mit Graph (`final_posegraph`,
   gut 300 MB) und Protokoll (`slam_live.log`). Das war nach der Berichtigung
   der Laser-Drehrichtung (16.08.) und vor dem Kreisel (September). Die
   berichtigte Fassung `final_nav.yaml` (20:23) besteht die Kartenprüfung:
   437 × 575 Zellen bei 3 cm, 115,97 m² frei, 95,52 m² unbekannt. Danach der
   Küchen-Nachscan (21:46, 123,06 m² frei; verworfen laut Unterlagen). Am
   28.08. in den Kartenspeicher übernommen (`amadeus/20260828T132746…-0f8c38e2c9ad`,
   gleiche Größe und Fläche); Raumablage dazu mit 0 Räumen.
2. **Weitere Handkarten:** Zimmer 14.08. (zwei Runden); Küche Stop-and-go
   25.08. (Haltepunkte P1 bis P19, Endstand 116,63 m² frei);
   Stillstands-Kartierung 30.08. in Sitzungen (Küche 8 Punkte, Flur 4,
   Arbeitszimmer 4, zuletzt „wohnung_stillstand_komplett“ mit 59,24 m² frei).
   Fassungen von `map_saver` mit `free_thresh 0.25` fallen in der Prüfung durch;
   die `_nav`-Fassungen bestehen.
3. **Kartenspeicher:** 23 Fassungen unter vier Namen; **Räume** nur auf
   Zimmerkarten („Arbeitszimmer“) und einer Testkarte („Test“).
4. **Befehle von damals:** nicht im Shellverlauf (77 Zeilen, eine Zeile zum
   Kreisel), nicht in den Protokollen unter `logs`; die Protokolle in den
   Kartenordnern wurden nicht durchsucht.
5. **Fernbedienung:** „Wireless Controller“ gekoppelt und vertraut, nicht
   verbunden; Bluetooth „Powered: no“; kein `/dev/input/js*`;
   `amadeus-dualshock-keepalive.service` eingerichtet und laufend.
6. **Pakete und Stände:** alle nötigen ROS-Pakete installiert; in allen 44
   installierten Ständen ist die Laser-Richtung berichtigt; zuletzt genutzter
   Release `kif8-20261123_2138` mit beiden Laser-Startdateien, Kartenspeicher
   und Raumspeicher; `~/roboter_ws` auf `main` `23928d9` mit 5 nicht
   eingecheckten Dateien.
7. **Netzwerk:** `ROS_DOMAIN_ID=42`, CycloneDDS über WLAN mit zwei festen
   Gegenstellen, Multicast für die Suche, `ROS_LOCALHOST_ONLY=0`.

## Abweichungen

Seriennummern zweier USB-Wandler im Bericht maskiert; Heimatordner im Bericht
durch `~` ersetzt (die Befehle ersetzten nur das erste Vorkommen je Zeile).
Die Frage nach dem App-Stand auf dem iPhone war nicht Teil des Auftrags und
ist offen.

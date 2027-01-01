# Handkartierung in der App – Konzept

**Entwurf 0.20 · 10.12.2026 · gebaut und am Jetson geprüft: „Karte ansehen“ (K-2a), die Kartiersitzung (K-2b), der Knopf mit dem iPhone (K-2c); die ganze Wohnung mit dem Knopf von Hand kartiert und benannt (K-3); Wiederfinden ohne Antrieb gemessen (K-6a: 8 von 12 Stellen eindeutig, nie im falschen Raum); Raumfahrten ohne Nahbereichssensoren entschieden (Abschnitt 10.6); die Raumfahrt gebaut und ohne Antrieb geprüft (K-6b, K-6b2); erste Raumfahrten mit Antrieb im Labor (K-6c, Kriechtempo) und mit 100 ms durch die Labortür in den Flur (K-6d, vor der Garderobe stehen geblieben); Nachtrag 11.12.2026: Kreiseln gemessen und auf zwei Ursachen zurückgeführt (K-6e bis K-6i, Abschnitte 2.16–2.21: träger Antrieb und Drehgrenze des Reglers), Auftrag K-6j mit beiden Einstellungen (Entscheidung 10.12); K-6j gefahren: Kreiseln behoben, Fahrt durch die ganze Wohnung, drei Befunde (Abschnitt 2.22: Küchentür, Versetzen von Hand, „kein Weg“); entschieden: freies Erproben (10.13), allgemein bleiben statt an diese Wohnung anpassen (10.14), Bremszeit 100 ms bleibt (10.12); Nachtrag 12.12.2026: Schieben bei laufendem Start bei „braucht Hilfe“ mit Wiederfinden `suchen` erlaubt (10.17), Umsehen trotz unsichtbarem Heckbereich erlaubt (10.18); den aktuellen Auftrag nennt nur AUFTRAG.md.**
Maßgeblich bleiben `AGENTS.md`, [LAB-1](../LABORMODUS.md) und der
[MASTERPLAN](../wohnungserkundung/MASTERPLAN.md) (§11 verweist hierher). Den
Stand dieser Linie führt nur [STATUS.md](STATUS.md), den Auftrag nur
[AUFTRAG.md](AUFTRAG.md). Jede Stufe braucht einen eigenen Auftrag des
Projektinhabers.

Fassung 0.2 enthält die Gegenprüfung vom 02.12.2026 (drei Durchgänge, 40
Befunde; Abschnitt 14), Fassung 0.3 die Entscheidung des Projektinhabers zu
Totmann-Taste und Nahbereichssensoren (Abschnitt 10), Fassung 0.4 das
Ergebnis von K-0 (Nachsehen am Jetson, 05.12.2026), Fassung 0.5 den
gebauten Teil ohne Fahrt, Fassung 0.6 das Ergebnis von K-2a (Abschnitt 2.6),
Fassung 0.7 die gebaute Kartiersitzung samt Gegenprüfung (Abschnitt 6 und 7),
Fassung 0.8 das Ergebnis von K-2b und Christophers Wunsch nach einem Knopf
in der App (Abschnitt 2.7 und 10), Fassung 0.9 den gebauten Knopf samt
Gegenprüfung (Abschnitte 6, 7, 9, 13), Fassung 0.10 das Ergebnis von K-2c
(Abschnitt 2.8), Fassung 0.11 die Fahrfreigabe für die ganze Wohnung
(Abschnitte 7, 9, 10), Fassung 0.12 das Ergebnis von K-3 (Abschnitt 2.9),
Fassung 0.13 den Bestand für K-6 und K-6a (Abschnitt 9), Fassung 0.14 das
Ergebnis von K-6a (Abschnitt 2.10), Fassung 0.15 die Entscheidung für
Raumfahrten ohne Nahbereichssensoren und die berichtigte Rolle des Lasers
(Abschnitte 9 und 10.6), Fassung 0.16 die gebaute Raumfahrt K-6b samt
Gegenprüfungen und Simulation (Abschnitt 9), Fassung 0.17 das Ergebnis von
K-6b am Jetson (Abschnitt 2.11), Fassung 0.18 den ersten Versuch von K-6b2
(Abschnitt 2.12), Fassung 0.19 die bestandene Wiederholung (Abschnitt 2.13),
Fassung 0.20 die Ergebnisse von K-6c und K-6d (Abschnitte 2.14 und 2.15)
und die Entscheidungen 10.8 bis 10.10.

## 0. In Kürze

- **Die Idee:** In der App „Wohnung kartografieren“ antippen, Amadeus mit der
  Fernbedienung einmal durch die Wohnung fahren, am Ende „Fertig“ antippen,
  dann die Räume in der App benennen. Der Mensch zeigt den Weg, Amadeus
  misst nur; das hängt an keiner bestimmten Wohnung.
- **Was am Roboter belegt ist** (August 2026): **die ganze Wohnung von
  Hand kartiert am 24.08.** (Arbeitszimmer, Flur, Bad, Küche, Wohnzimmer
  nacheinander in gut einer Stunde, mit berichtigtem Laser, Radsensoren,
  3 cm; die Küche danach neu gescannt und verworfen; **laut Christopher am
  05.12. „noch keine richtige karte von der Wohnung“**, 2.6); in einem Zimmer eine
  Handkarte (14.08.), darauf ein benannter Raum, das Wiederfinden nach einem
  Neustart und die Fahrt zu diesem Raum (15./16.08., mit Handgriffen am
  Terminal); der Raumeditor der App an einer Testkarte (14.08.). Karten,
  Graphen und Protokolle liegen auf dem Jetson (K-0).
- **Was fehlt:** Handfahrt und App sind nie zusammen gelaufen; eine
  Position des Roboters auf der Karte zeigt die App nicht. (Stand 02.12.;
  „Karte ansehen“ und der Knopf sind seither gebaut.)
- **Seither geändert:** Gegen das Schwanken auf den Küchenfliesen wurde der
  Kreisel HWT601 eingebaut; mit ihm ist noch nie von Hand kartiert worden.
  Die Wohnungskarte vom 24.08. entstand ohne ihn. (Die Drehrichtung des
  Lasers war am 16.08. berichtigt worden; nur die Zimmerkarte vom 14.08.
  stammt von davor.)
- **Räume benennen:** mit dem Bestand geht nur **danach**, auf der fertigen
  Karte. Vorschlag: so beginnen (Abschnitt 5).
- **Entschieden (02.12.2026):** Fernbedienung wie bisher, ohne
  Totmann-Taste; keine Nahbereichssensoren. Der Projektinhaber: Taste
  losgelassen, Amadeus stand.
- **K-0 ausgeführt (05.12.2026):** alle nötigen Pakete sind installiert;
  die Fernbedienung ist gekoppelt, Bluetooth war aber ausgeschaltet; auf der
  Wohnungskarte gibt es noch keine Räume (Abschnitt 2.5).
- **K-2a ausgeführt (05.12.2026):** Die Kette Karte → App → Räume läuft am
  Jetson ohne Fahrt; die Wohnungskarte vom August taugt laut Christopher
  nicht. Die Wohnung wird neu kartiert, mit Kreisel (Abschnitt 2.6).
- **K-2b ausgeführt (05.12.2026):** Die Kartiersitzung läuft am Jetson ohne
  Antrieb, die App zeigt und speichert die Karte, ein Raum überlebt den
  Neustart. Die Radsensoren antworteten nicht (Ursache offen); der
  Funkabriss mit Bluetooth-Abschaltung endet mit einem Nullbefehl
  (Abschnitt 2.7).
- **Knopf gebaut (05.12.2026, vor der ersten Fahrt, Entscheidung 10.2):**
  In der App „Wohnung kartografieren“, „Fertig – Karte speichern“,
  „Abbrechen“, „Karte schließen“. Am Jetson läuft dafür der App-Betrieb mit
  dem Kartierdienst, der nur die vorhandenen Startskripte aufruft; ob mit
  Antrieb, legt nur der Start am Jetson fest.
- **K-2c ausgeführt (05.12.2026):** Der Knopf läuft am Jetson und auf dem
  iPhone ohne Antrieb: Starten, Bereit, Fertig mit derselben Fassung, Raum,
  Abbrechen; die App-Verbindung ist begrenzt; die Radsensoren liefern bei
  gelöstem Not-Halt (Abschnitt 2.8).
- **K-3 ausgeführt (07.12.2026):** Die ganze Wohnung ist mit dem Knopf von
  Hand kartiert (Christopher mit dem DualShock, etwa 18 Minuten), mit „Fertig“
  gespeichert und mit sechs Räumen benannt; der erste Lauf war abgebrochen
  worden (Abschnitt 2.9).

## 1. Anlass und Entscheidung

Der Projektinhaber am 02.12.2026, nach der Standortbestimmung zur
KI-Erkundung („Ich bin der Meinung, dass wir gerade zu sehr overfitten und
nicht generalisieren“):

> „Ich habe vor ein paar Monaten schon mit dem Roboter die Räume
> kartografieren können. Das hat geklappt. Dabei bin ich auch durch die
> Türen gekommen und die Nahbereichssensoren sind dabei aus, weil sie dann
> stören und ich ja alles im Blick habe. […] Vielleicht können wir die
> Bausteine, die damals funktioniert haben, jetzt nutzen, um ein Tool in der
> App zu bauen, wo ich dann draufklicke, Wohnung kartografieren und dann
> fahre ich mit der Fernbedienung und den Roboter einmal durch den Raum
> […] dann müssen wir überlegen, ob ich dann gleich die Räume benenne oder
> ob ich es dann im Nachhinein mache. Dafür gibt es ja auch schon
> Möglichkeiten in der App. […] Und Türen automatisch erkennen und Wohnung
> automatisch kartografieren legen wir jetzt erstmal auf Eis. Oder?“

Festgehalten:

1. **Auf Eis:** das automatische Erkennen von Türen und das automatische
   Kartieren. Die Hauptlinie ist seit 19.11.2026 geparkt, die KI-Erkundung
   seit 02.12.2026. Alles bleibt erhalten (Abschnitt 11).
2. **Neu:** die Handkartierung in der App, in Stufen nach diesem Konzept.
3. **Verhältnis zum Produktziel:** MASTERPLAN §1 verlangt, dass Amadeus eine
   unbekannte Wohnung selbst kartiert; „manuelles Vorkartieren […] erfüllt
   dieses Ziel nicht“. Die Handkartierung ersetzt dieses Ziel nicht und
   begründet keine Abnahme der Wohnungserkundung. Sie ist ein eigenes
   Werkzeug, solange die Automatik ruht.

## 2. Bestand (gelesen am 02.12.2026)

„Belegt“ heißt: Ein Eintrag nennt Datum und Ergebnis eines echten Laufs.
„Nur Code“ heißt: vorhanden, aber kein Lauf am Roboter belegt.

### 2.1 Was am Roboter belegt ist

| Baustein | Wo | Beleg |
|---|---|---|
| Karte aus dem Laser bei Handfahrt (`slam_toolbox`, LiDAR STL-27L, Radsensoren) | `src/amadeus_lidar_bringup/launch/slam_lidar.launch.py`, `tools/kartierung/start_lidar_slam.sh` | 14.08.2026: zwei vollständige Handrunden in einem Zimmer, die zweite mit offener Zimmertür; 18,49 m² frei bei 3 cm Raster; kein Antriebsfehler. Mit damals noch gespiegeltem Laser (2.4); gespeichert nicht über den Kartenspeicher |
| Fernbedienung (DualShock über Bluetooth, Steuerkreuz) | `src/robot_bringup/launch/teleop_joy.launch.py`, `config/teleop_joy.yaml` | 28.07. und 14.08.2026; 0,12 m/s und 0,40 rad/s, Schnellgang mit R1; ohne Totmann-Taste |
| Kartenspeicher (speichern, auflisten) | `src/robot_map_manager/` | ab 27.07.2026 mit Kamera-Karte und im App-Start; Ablage `~/.local/share/amadeus/maps/NAME/VERSION/`. Für die Laser-Handkarte nicht belegt |
| Raumeditor der App (Fläche antippen, Name, Fahrziel) und Raumspeicher | App `Views/RobotMapView.swift`, `src/semantic_map_manager/` | 14.08.2026 mit iPhone und Jetson an der festen Testkarte: speichern, Raum anlegen, Neustart |
| Raum auf der Handkarte, Wiederfinden, Fahrt zum Raum | `tools/kartierung/start_lidar_lokalisierung.sh`, `src/mission_manager/` | 15./16.08.2026 auf der Karte vom 14.08.: Raum „Arbeitszimmer“, drei Kaltstarts an derselben Stelle (höchstens 3 cm und 1° Streuung), Fahrt rund 1 m. Mit Handgriffen (Schwellwert der Kartendatei berichtigt, Raum von Hand neu gebunden); nie durch eine Tür |

### 2.2 Was die Erinnerung des Projektinhabers stützt

- **Die Wohnungskarte vom 24.08.2026** (Ordner
  `~/.local/share/amadeus/lidar_maps/wohnung_referenz_manuell_2026-08-24/`,
  gefunden in K-0): Zwischenstände nach Räumen um 18:49 (Arbeitszimmer),
  18:54 (Flur), 19:11 (Bad), 19:29 (Küche), 19:40 (Wohnzimmer), Endstand
  19:45 mit fortsetzbarem Graphen (gut 300 MB) und Protokoll. Die für die
  Navigation berichtigte Fassung (`final_nav.yaml`, 20:23) besteht die
  Kartenprüfung: 437 × 575 Zellen bei 3 cm, 115,97 m² frei, 95,52 m²
  unbekannt. Die freie Fläche ist eine Kennzahl, kein Beleg für die Güte.
  In K-2a (05.12.) urteilte Christopher: „es gibt noch keine richtige karte
  von der Wohnung“ (2.6). Danach am selben
  Abend der Nachscan der Küche (verworfen, 2.3). Dieselbe Karte wurde am
  28.08. in den Kartenspeicher übernommen (`amadeus/…-0f8c38e2c9ad`); Räume
  wurden darauf nie angelegt.
- Die Befehle stehen weder im Repository noch im Shellverlauf des Jetson;
  die Protokolle in den Kartenordnern wurden in K-0 nicht durchsucht.
- **Nahbereichssensoren aus bei beaufsichtigter Fahrt** ist mehrfach belegt:
  Der Laser-Start enthält sie nicht, die Fernbedienung fährt dort direkt auf
  den Antrieb. Am 13./14.08. wurde „mit Not-Aus in der Hand“ ohne Schutz
  gefahren (damals war er ausgefallen, nicht abgewählt). Am 15./16.08. wurden
  sie für die Raumfahrt „auf ausdrücklichen Wunsch“ abgeschaltet. Am 28.08.
  heißt es „die vom Nutzer bewusst unerwünschte VL53-Kette“.
- Seit dem 14.08. verweigert `start_lidar_slam.sh` den Start mit scharfem
  Antrieb ohne laufenden Nahbereichsschutz, außer mit der Angabe
  `AMADEUS_OHNE_NAHBEREICH=1`, die bei jedem Aufruf neu zu setzen ist.

### 2.3 Was nur Code ist oder fehlschlug

Drei belegte Störungen beim Kartieren der Wohnung von Hand:

1. **Fliesen (24.08.2026):** Der Nachscan eines gefliesten Bereichs (in der
   Fassung vom 28.08.: Küche und Bad) wurde verworfen; die Wände fächerten
   in der Karte auf. Die Ursache ist am 10./11.09.2026 gemessen: Über den
   Fugen dreht sich Amadeus, ohne dass die Radsensoren es merken (Rundblick:
   Radsensoren 4,06° je Umdrehung neben Kreisel und Laser). Dagegen wurde der
   **Kreisel HWT601** eingebaut; die Laborfahrten laufen seither mit ihm
   (Entscheidung vom 22.10.2026). Von Hand ist damit nie kartiert worden.
2. **Erster Stop-and-go-Versuch** (vor dem 28.08., angesagte Halte P1 bis
   P21): ebenfalls verworfen.
3. **WLAN-Wechsel (30.08.2026):** Während einer Wohnungsfahrt wechselte der
   Jetson in den Hotspot des iPhones: 164.407 fehlgeschlagene Sendungen, die
   Fernbedienung war mehrere Minuten getrennt.

Dazu:

- **Stop-and-go als Baustein** (Commit `60212ba` vom 28.08., auf
  `origin/feature/stationary-scan-gate` und
  `origin/codex/fix/stationary-mapping-local-dds`; auf keinem Stand von
  `main` und nicht im Arbeitsbranch): Der Laser misst nur im bestätigten
  Stillstand; mit eingebauter Fernbedienung, ausdrücklich ohne
  Nahbereichssensoren; Karte und Graph speichern und fortsetzen. Nur ohne
  scharfen Antrieb geprüft. Er braucht die Kamera (deren Lagesensor), läuft
  seit `966d03a` absichtlich ohne Netzwerk und speichert am Kartenspeicher
  vorbei.
- **Position des Roboters auf der App-Karte** (Commit `55055a3`, nur auf
  Nebenbranches): ohne Abnahme am iPhone und an das Wiederfinden gebunden,
  das beim Kartieren nicht läuft.
- **Wiederfinden auf der Wohnungskarte:** am 28.08.2026 in zwei Kaltstarts
  als mehrdeutig abgelehnt (Abstand zum zweitbesten Ort 1,045 und 1,052
  statt mindestens 1,15).
- **Kartieren mit der Kamera** (RTAB-Map, Juli 2026): Die Handfahrt vom
  28.07. ergab eine unbrauchbare Karte; die Kamera sitzt heute außerdem
  waagerecht. Dieser Weg ist keine Vorlage.
- **Die App** zeigt die zuletzt empfangene Karte auch ohne Verbindung
  (Stand vom 20.08.), aber ohne Raumbearbeitung. Die App-Stände vom 20.08.
  und 03.10.2026 sind nicht am iPhone abgenommen.
- **Die ganze Kette** Karte → Speichern → Räume → Neustart → Fahrt zum Raum
  ist mit einer neu kartierten Wohnung nie gelaufen (festgehalten 05.11.).

### 2.4 Was sich seit den Belegen vom August geändert hat

- **Laser-Drehrichtung berichtigt (16.08.2026, abends).** Vorher war der
  Scan gespiegelt; `slam_toolbox` sah eine gemessene Drehung von −96,9° als
  etwa +97°. Die Handrunden vom 14.08. und die Läufe vom 15./16.08. stammen
  von davor und taugen nicht als Vergleich; die Wohnungskarte vom 24.08.
  entstand danach. In allen installierten Ständen auf dem Jetson ist die
  Richtung berichtigt (K-0).
- **Kreisel HWT601** für die Drehung (2.3); eigene Startdatei
  `slam_lidar_hwt601.launch.py`, die einen bestätigten Stillstand beim Start
  verlangt.
- **Raster 1 cm statt 3 cm** (06.10.), bei weiter einem Graphknoten je 1 cm
  Weg. In einer 20-Minuten-Fahrt der Hauptlinie stieg `slam_toolbox` damit
  auf 85 bis 95 % eines Kerns, verwarf Scans und lieferte die Lage zu spät
  (SH-3). Die entschärften Werte stehen nur in der Datei der Selbstheilung.
- Fahrtor und Glätter im App-Start; Anfahrzeit 100 ms in den Läufen der
  KI-Linie (für die Handfahrt im August 2000 ms, Vorgabe in
  `base_hardware_params.yaml`).
- Welcher Softwarestand unter `~/roboter_ws/install` auf dem Jetson liegt,
  ist widersprüchlich dokumentiert; `start_lidar_slam.sh` lädt genau diesen
  Ordner.

### 2.5 Ergebnis K-0 (Jetson, 05.12.2026, nur gelesen)

Archiv: [archiv/20261205-k0-nachsehen](archiv/20261205-k0-nachsehen/).

- **Karten:** Handkarten unter `~/.local/share/amadeus/lidar_maps/` (Zimmer
  14.08.; Wohnung 24.08.; Küche Stop-and-go 25.08.; Stillstands-Kartierung
  30.08. in mehreren Sitzungen, zuletzt „wohnung_stillstand_komplett“ mit
  59,24 m² frei). Die mit `map_saver` gespeicherten Fassungen tragen
  `free_thresh 0.25` und fallen in der Prüfung durch (unbekannt würde frei);
  daneben liegen berichtigte `_nav`-Fassungen, die bestehen. Im
  Kartenspeicher 23 Fassungen unter vier Namen (`amadeus` 17, `wohnung` 3,
  zwei Testnamen 3), weit unter den Grenzen (100 je Name, 16 Namen).
- **Räume:** nur auf den Zimmerkarten vom 14./15./17.08. („Arbeitszimmer“)
  und an einer Testkarte; auf der Wohnungskarte keine.
- **Fernbedienung:** „Wireless Controller“ gekoppelt und vertraut, nicht
  verbunden; Bluetooth am Jetson „Powered: no“; kein `/dev/input/js*`. Der
  Dienst `amadeus-dualshock-keepalive.service` ist eingerichtet und läuft
  (nicht im Repository).
- **Pakete:** `joy`, `teleop_twist_joy`, `rosbridge_server`,
  `nav2_map_server`, `slam_toolbox` installiert, dazu das eigene
  `slam_toolbox` unter `~/amadeus_slam_toolbox_ws`. Der zuletzt genutzte
  Release (`kif8-20261123_2138`) enthält beide Laser-Startdateien,
  Kartenspeicher und Raumspeicher. Geräte: `/dev/ttyUSB_BASE`,
  `/dev/ttyUSB_HWT601`, LiDAR über CP210x.
- **`~/roboter_ws`:** `main` `23928d9` (25.08.) mit 5 nicht eingecheckten
  Dateien; Laser-Richtung berichtigt.
- **Netzwerk:** `ROS_DOMAIN_ID=42`, CycloneDDS über die WLAN-Schnittstelle
  mit zwei festen Gegenstellen und Multicast für die Suche,
  `ROS_LOCALHOST_ONLY=0`.
- **Shellverlauf:** nichts zum Kartieren (77 Zeilen).

### 2.6 Ergebnis K-2a (Jetson, 05.12.2026, ohne Antrieb)

Archiv: [archiv/20261205-k2a-karte-in-app](archiv/20261205-k2a-karte-in-app/).

- **Kette unter Humble:** 16 Tests bestanden; die Probe mit künstlicher
  Karte und echtem Kartenserver „wie erwartet“ (gleicher Fingerabdruck nach
  dem Laden, Raum angelegt und nach dem Neustart ohne neues Speichern wieder
  da, Vorhersage bei Gier 0,7 richtig).
- **Wohnungskarte vom 24.08.:** Der Kartenserver veröffentlicht sie mit dem
  gespeicherten Fingerabdruck (`0f8c38e2c9ad`); Kartenspeicher und
  Raumspeicher binden, der Raumspeicher ist bearbeitbar. Die App war vier
  Minuten verbunden. Es lief kein Antrieb.
- **Christopher, wörtlich:** „es gibt noch keine richtige karte von der
  Wohnung“. Räume hat er keine angelegt. Woran die Karte scheitert, steht
  nicht im Bericht.
- **Beenden:** Ein SIGINT an `ros2 launch` beendete alle Knoten ohne
  SIGTERM-Nachhilfe, weil der Start ohne Terminal lief (nicht interaktiv,
  dann reicht launch das SIGINT weiter); die Proben starteten interaktiv und
  brauchten die Nachhilfe nach 5 s. Beides endet sauber.
- **Folge:** Die Wohnung wird neu von Hand kartiert, von Anfang an mit dem
  Kreisel. Die Kartiersitzung ist gebaut (K-1 Teil B, Abschnitt 6).

### 2.7 Ergebnis K-2b (Jetson, 05.12.2026, ohne Antrieb)

Archiv: [archiv/20261205-k2b-kartiersitzung-ohne-antrieb](archiv/20261205-k2b-kartiersitzung-ohne-antrieb/).

- **Kette unter Humble:** 53 Tests; beide Proben „wie erwartet“ (das
  gepatchte `slam_toolbox` aus dem Release `ap06-20261010T070231Z`, ohne
  Lebenszyklus).
- **Sitzung ohne Antrieb:** Netz vor dem Start frei; Laserstart und
  `teleop_joy.yaml` der Umgebung gleich diesem Stand; nur der Leser der
  Radsensoren lief. `--zustand` nach 46 s BEREIT. App verbunden; Christopher:
  „gespeichert, ich sehe Arbeitszimmer“. Raum „Labor“ angelegt, nach dem
  Neustart noch da und bearbeitbar.
- **Radsensoren:** Der Antrieb antwortete über RS485 nicht („No response
  received“), der Leser sperrte sich nach 31 s; `/odom` lief nur aus dem
  Kreisel weiter, `--zustand` meldete trotzdem BEREIT. Jetzt prüft
  `--zustand` den Eingang der Radsensoren mit. Ursache offen.
- **Funkabriss:** Bluetooth am Jetson ausgeschaltet, während „hoch“ gehalten
  wurde: Befehle bis zum Abriss, dann ein Nullbefehl, danach nichts. Der
  DualShock ließ sich mit der PS-Taste nicht ausschalten. Ein echter Abriss
  durch Entfernung oder Wände ist nicht geprüft.
- **Bluetooth** war per `rfkill` gesperrt; `bluetoothctl power on` schlug
  fehl; Christopher schaltete es selbst ein.

### 2.8 Ergebnis K-2c (Jetson, 05.12.2026, ohne Antrieb)

Ausgeführt ab 18:12 auf `9a91fea`; Einzelheiten im
[Archiv](archiv/20261205-k2c-knopf-ohne-antrieb/). Amadeus fuhr nicht: App-Betrieb
mit `antrieb_erlaubt:=false`, Not-Halt gelöst, nur der Leser der
Radsensoren lief.

- Unter Humble 97 Tests und drei Proben „wie erwartet“; rosbridge 2.0.8;
  die Begrenzung wirkt (Parameter gelesen; abgelehnt im Betrieb genau die
  fünf Themen des Reiters „Steuerung“).
- Knopf: „Bereit (ohne Antrieb)“ 41 s nach dem Druck; Antwort auf „Starten“
  nach 13 s (die frühere Wartezeit von 12 s wäre abgelaufen). Radsensoren
  20,2/s, `/odom` 30,2/s, Laser 9,8/s, Karte 3 cm.
- „Fertig“ in 10 s: gespeichert und genau diese Fassung bereitgestellt;
  Christopher legte den Raum „labor“ an. Karte schließen, neu starten, App
  verlassen und wieder öffnen, Abbrechen ohne Speichern: wie gebaut.
- Ende mit einem SIGINT, SIGTERM 0, SIGKILL 0, nichts übrig.

### 2.9 Ergebnis K-3 (Jetson, 07.12.2026, mit Antrieb)

Einzelheiten im [Archiv](archiv/20261207-k3-wohnung-kartiert/). Der erste
Lauf wurde abgebrochen (Bericht steht aus); die Wiederholung K-3b lief auf
Christophers Wahl „Ja, wie K-3 fahren“ mit seiner Freigabe vom 05.12.

- Knopf → „Bereit zum Fahren“ nach 55 s (Kreisel zuerst noch nicht bereit);
  Anfahrprobe „alles io.“, Befehle nur beim Drücken.
- Ganze Wohnung in einem Zug, etwa 18 Minuten; Prüfung durchgehend BEREIT,
  Antrieb ohne Sperre und Fehler, `slam_toolbox` 10,8 % CPU, einzelne Scans
  verworfen („queue is full“ 6-mal während der Fahrt).
- „Fertig“ in 10 s: 3 cm, 395 × 436 Zellen, frei 60,56 m², unbekannt
  86,43 m²; sechs Räume (Schlafzimmer, Wohnzimmer, Flur, Bad, Labor, Küche).
- Christopher, wörtlich: „Die Karte sieht gut aus, wir können
  weitermachen!“

### 2.10 Ergebnis K-6a (Jetson, 07.12.2026, ohne Antrieb)

Einzelheiten im [Archiv](archiv/20261207-k6a-wiederfinden-messen/). Mit
demselben Vollscan-Abgleich und denselben Grenzen wie die automatische
Initialisierung, an 12 Stellen (Schlafzimmer nicht zugänglich):

- eindeutig und im richtigen Raum an 8 Stellen (Labor 2/2, Küche 2/2,
  Wohnzimmer 2/2, Bad 1/2, Flur 1/4); an keiner Stelle eine Freigabe im
  falschen Raum;
- der Flur ist schwach: ein gleich guter zweiter Ort (Abstand 1,06) oder ein
  schlecht passender Scan (Score 0,79 bis 0,80);
- Suche 3,1 bis 4,6 s je Versuch auf dem Jetson;
- kein Raum hat ein Fahrziel.

### 2.11 Ergebnis K-6b (Jetson, 08.12.2026, ohne Antrieb)

Einzelheiten im [Archiv](archiv/20261208-k6b-raumfahrt-start/). Neuer
Release `k6b-20261208_1826`, Build und Tests unter Humble wie in der Cloud
(619 bestanden). Am echten Stapel ohne Antrieb:

- `raumfahrt_pruefen.py --zustand`: alles wie vorgesehen (Wiederfinden,
  Kreisel, Montage des Lasers, Kollisionsmonitor nur mit dem Laser,
  Glättergrenzen, begrenzte App-Verbindung, je genau ein Sender, keine
  unbekannten Knoten, `/cmd_vel` ohne Abnehmer);
- Punkt und Blickrichtung in der App stimmen (Christopher);
- NOT-AUS der App gedrückt und gelöst, danach keine neue Fahrt;
- der Kollisionsmonitor hielt, als Christopher vor Amadeus stand; der
  Gegentest ohne Hindernis fehlt;
- **Fahrziele kamen nicht an:** Bedienung, Fehlermeldungen und Ergebnis
  stehen in der App über der Karte, getippt wird auf der Karte darunter.
  Nur ein Fahrziel kam an, genau an Amadeus' Platz; jede Raumfahrt war
  sofort „angekommen“, der NOT-AUS während einer laufenden Fahrt blieb
  ungeprüft.

### 2.12 Ergebnis K-6b2, erster Versuch (Jetson, 09.12.2026, ohne Antrieb)

Einzelheiten im [Archiv](archiv/20261209-k6b2-wiederfinden-abgelehnt/). An
der gewählten Stelle im Labor fand sich Amadeus nicht eindeutig wieder
(Abstand zum Zweitbesten 1,12 < 1,15); ohne Wiederfinden schaltet sich Nav2
bewusst nicht ein, weil die globale Kostenkarte auf `map` → `base_link`
wartet. Der Startplatz einer Raumfahrt muss also eine Stelle sein, an der das
Wiederfinden eindeutig ist; das prüft bisher kein Werkzeug vorab.

### 2.13 Ergebnis K-6b2, Wiederholung (Jetson, 09.12.2026, ohne Antrieb)

Einzelheiten im [Archiv](archiv/20261209-k6b2w-fahrziele-notaus/). In der
Mitte des Labors fand sich Amadeus eindeutig wieder; Fahrziele für Labor,
Küche und Wohnzimmer kamen mit der neuen App an; der NOT-AUS der App beendete
eine laufende Raumfahrt, Lösen setzte nichts fort; ohne Bewegung endete eine
Raumfahrt nach 30 s als „fehlgeschlagen“; der Kollisionsmonitor hielt mit
Hindernis und ließ ohne durch. Damit sind die Voraussetzungen aus 10.6 für
die erste Raumfahrt erfüllt.

### 2.14 Ergebnis K-6c (Jetson, 10.12.2026, mit Antrieb)

Einzelheiten im [Archiv](archiv/20261210-k6c-erste-raumfahrt/). Amadeus
fuhr im Labor dreimal selbst zum Fahrziel, jede Fahrt von Christopher in
der App ausgelöst, ohne Berührung; der NOT-AUS der App hielt ihn (0,4 s,
kein Nachlauf), aber nur aus 0,01 m/s. Er kroch mit etwa 1 cm/s, weil die
Raumfahrt den Antrieb mit 2000 ms Anfahrzeit startete; seit 15.11.2026 ist
für autonome Fahrten 100 ms Standard (AT-1b/AT-2). Nächster Schritt: 100 ms
für Raumfahrten, dann Tempo und Halt aus voller Fahrt messen.

### 2.15 Ergebnis K-6d (Jetson, 10.12.2026, mit Antrieb)

Einzelheiten im [Archiv](archiv/20261210-k6d-flur/). Mit 100 ms
Anfahrzeit fuhr Amadeus bis 0,10 m/s und zum ersten Mal selbst durch eine
Tür: durch die Labortür (78 cm) in den Flur, ohne Berührung, 4,40 m. 1,20 m
vor dem Ziel hielt der Kollisionsmonitor vor der Jackengarderobe; hängende
Jacken auf Laserhöhe reichten danach bis an das Gehäuse (137 Laserpunkte in
der eigenen Kontur), die Fahrt endete „fehlgeschlagen“. Nicht gemessen: der
Halt aus voller Fahrt (Bremstest auf Christophers Entscheidung
ausgelassen; ein NOT-AUS in einer Laborfahrt lief ohne Beobachtung) und
die Rückfahrt. Zweimal startete eine Fahrt aus der App, bevor der Agent
darum gebeten hatte; die App bietet jede Raumfahrt an, die Grenzen eines
Auftrags stehen nur im Text. Nach dem Halt ging der Wächter für Räder und
Kreisel einmal in HOLD (Ursache nicht im Bericht); ohne Erkunder bleibt
das Fahrtor dann bis zum Neustart zu. Folgerungen: Fahrziele im Flur nicht
an die Garderobe setzen; Aufträge mit Antrieb beobachten durchgehend,
statt jede Fahrt einzeln zu erbitten; Rückfahrt und Halt aus voller Fahrt
vor der Küchentür nachholen.

### 2.16 Ergebnis K-6e (Jetson, 10./11.12.2026, mit Antrieb)

Einzelheiten im [Archiv](archiv/20261211-k6e-umfahren-flur/). Mit
Umfahren Schritt a (Laser in der Planung, Baum mit Neuplanen) drehte sich
Amadeus in beiden Fahrten etwa 80 % der Zeit auf der Stelle (über drei
Umdrehungen je Fahrt, 24 bzw. 12 Neuplanungen) und kam im Flur nicht an
(fehlgeschlagen schräg in der Labortür, ohne Berührung). In der Simulation
plante er einmal neu und drehte 121°. Der NOT-AUS hielt ihn aus 0,06 m/s
nach 0,9 s und 0,04 m. Folgerung: Schritt a ist am Roboter so nicht
tauglich; die Ursache des ständigen Neuplanens wird zuerst gemessen.
Entschieden am 11.12.2026 (wörtlich „B“): eine Messfahrt mit Antrieb und
Aufzeichnung (K-6f), gleiche Software, dazu das Werkzeug
`tools/kartierung/raumfahrt_messung.py` (nur lesend; Auswertung nur mit
Zahlen).

### 2.17 Ergebnis K-6f (Jetson, 11.12.2026, mit Antrieb, Messfahrt)

Einzelheiten im [Archiv](archiv/20261211-k6f-messfahrt/). Eine Fahrt im
Labor, angekommen, ohne Berührung: 1253° Drehung auf 2,19 m, 66 % auf der
Stelle, **ohne jede Neuplanung** (ein Weg); der Zielpunkt des Reglers lag
40 % der Zeit hinter Amadeus. Lokalisierung, Passung des Lasers und
Drehskala der Odometrie unauffällig. Folgerung: Das Drehen entsteht beim
Folgen des Wegs (RPP), nicht beim Neuplanen; die Deutung „24
Neuplanungen“ aus K-6e war falsch. Nächster Schritt K-6g: dieselbe
Aufzeichnung mit erweiterter Auswertung (Drehphasen, Bahn, Form des Wegs,
Drehrate der Odometrie, Takt des Reglers), ohne Antrieb.

### 2.18 Ergebnis K-6g (Jetson, 11.12.2026, ohne Antrieb)

Einzelheiten im [Archiv](archiv/20261211-k6g-neu-ausgewertet/). Der Weg war
fast gerade und frei; Amadeus lag im Median 21 cm daneben, blickte 48 % der
Zeit gegen ihn und drehte auf der Stelle nie rechts herum, auch wenn Nav2
nach rechts wollte. Verdacht: Der Servo wechselt seine Drehrichtung nicht,
solange er läuft (Startimpuls nur aus dem Stillstand). Die Simulation mit
diesem Antriebsverhalten kreiselt wie Amadeus. Nächster Schritt: eine
Antriebsprobe zum Richtungswechsel, eigene Freigabe; „Umfahren“ selbst ist
damit nicht als Ursache belegt.

### 2.19 Antriebsprobe aufgebockt (Entscheidung 11.12.2026, Auftrag K-6h)

Christopher wählte auf die Frage „Kannst du Amadeus so aufbocken, dass beide
Räder frei in der Luft drehen, oder machen wir die Probe am Boden?“ wörtlich
„aufgebockt“. Der Diagnosebericht vom 24.07.2026 ist nicht mehr auffindbar;
belegt ist nur die Vorzeichenregel für 0x001D. Die Probe läuft mit der Basis
der Raumfahrt allein (`raumfahrt_basis.launch.py`, Antrieb, 100 ms), ohne
Nav2 und Kollisionsmonitor. Das Werkzeug sendet auf `/cmd_vel` und liest je
Rad Soll und Ist aus der Encoderstellung; Register 0x000C nur zur Kontrolle:
- H: Kontrolle mit Halt;
- W, U, F: Wechsel ohne Halt als Sprung, der den Mechanismus klärt;
- R, A: derselbe Wechsel mit der Rampe des Glätters, wie unter Nav2.

Abbruch, wenn der Kreisel eine Drehung misst. Nach dem Antriebsmodell holt
ein Rad nach einer Glätter-Rampe auch bei richtigem Wechsel erst nach
1,7–2,4 s auf; R und A melden diese Zeit. Bestätigt die Probe den Verdacht,
folgt eine getrennte Korrektur in `base_hardware`: Startimpuls bei
Vorzeichenwechsel oder kurzer Halt, Motorsteuerung mit eigenem Test.

### 2.20 Ergebnis K-6h (Jetson, 11.12.2026, aufgebockt)

Einzelheiten im [Archiv](archiv/20261211-k6h-antriebsprobe/). In drei
Durchgängen wechselte jedes Rad die Richtung auch im Lauf, ohne
Startimpuls: Der Verdacht aus K-6g ist widerlegt, `base_hardware` braucht
dafür keine Korrektur. Ein Sprung im Lauf wirkt nach 0,5 s. Ein Wechsel mit
der Rampe des Glätters, wie Nav2 ihn sendet, braucht am Rad 1,25–3 s; so
lange läuft das Rad in der alten Richtung weiter. Die Ursache des Drehens
in K-6e/K-6f ist damit offen. Nächster Schritt: die Befehlskette während
einer Raumfahrt messen (Regler, Glätter, `/cmd_vel`, Soll und Ist je Rad).

### 2.21 Ergebnis K-6i (Jetson, 11.12.2026, mit Antrieb, Messfahrt)

Einzelheiten im [Archiv](archiv/20261211-k6i-befehlskette/). Die Fahrt (zum
Flur, 188,9 s, 1939°, fehlgeschlagen) zeichnete erstmals die Fahrbefehle
jedes Glieds und Soll und Ist der Räder auf. Fahrtor, Glätter,
Kollisionsmonitor und Basis geben den Drehbefehl treu weiter. Zwei Ursachen
wirken zusammen. (1) Der Antrieb folgt feinen Schritten nur langsam (Verzug
1,6 s, Richtungswechsel am Rad 1,8 bis 2,4 s; Bremszeit 400 ms je Schritt);
Amadeus dreht dadurch über die Wegrichtung hinaus. (2) Der Regler von Nav2
begrenzt beim Drehen auf der Stelle seinen Befehl auf die gemessene
Drehrate ± 0,1 rad/s je Takt (`max_angular_accel` 2,0). Beim
Richtungswechsel läuft der Befehl deshalb der alten Drehung hinterher (35 %
der Zeit vom Zielpunkt weg, immer an dieser Grenze), Amadeus bremst nur
langsam (abgeschätzt 0,015 bis 0,04 rad/s²), der Zielpunkt wandert hinter
ihn, und er dreht ganze Runden. Das Kreiseln gab es seit dem 15.11.2026
(100 ms Anfahrzeit; W-1, SH-9), es wurde damals anders gedeutet. Die
Simulation hatte es am 10.12.2026 mit der reinen AT-1b-Regel gezeigt; die
Bremsannahme, die sie ersetzte, passt nicht zu K-6i. Mit angepasster
Bremsrate trifft die Simulation die Größenordnung des Drehens (Labor
747–879°), nicht das Bild am Roboter. **Abhilfe in K-6j, beide Ursachen in
einer Fahrt (Entscheidung 10.12):** Drehgrenze des Reglers 20,0
(`nav2_raumfahrt.yaml`) und Bremszeit des Antriebs 100 ms nur für die
Raumfahrt (`raumfahrt_basis.launch.py`).

### 2.22 Ergebnis K-6j (Jetson, 11.12.2026, mit Antrieb, neuer Build)

[Archiv](archiv/20261211-k6j-regler-und-antrieb/). **Das Kreiseln ist
behoben:** Der Regler befiehlt in keiner Fahrt mehr vom Zielpunkt weg (0 %,
K-6i 35 %), die Räder folgen mit 0,15 s Verzug (K-6i 1,60 s), die
Laborfahrt dauerte 38 s mit 212° (K-6f 115 s und 1253°). Der Antrieb nimmt
die Bremszeit 100 ms an. Amadeus fuhr erstmals selbst durch die ganze
Wohnung (Labor, Flur, Wohnzimmer, Küche durch die 66-cm-Tür); von den
ersten acht Fahrten kamen sechs an. 15 der 16 Fahrten löste der
Projektinhaber ohne Bitte aus, überwiegend außerhalb der festgehaltenen
Freigabe. Wie Amadeus mit 100 ms anhält, ist nicht beobachtet.

Drei Befunde, im Code geprüft (ohne Fahrt, mit Gegenprüfung):
1. **An der Küchentür hängen geblieben (Rückweg).** Bekannte Grenze (10.9):
   Der Regler prüft die gepolsterte Kontur (0,50 m breit) im 5-cm-Raster;
   in 66 cm Öffnung bleiben 3 bis 8 cm je Seite und 5 bis 16° Schräglage.
   Der Planer rechnet mit einem Kreis und plant auch schräg hindurch. Nach
   1,5 s „collision ahead“ gibt der Regler auf, der Baum beendet die Fahrt;
   liegt die Kontur an, ist auch Drehen gesperrt. Freikommen (10.11 b) und
   die gerade Anfahrt (10.9) sind nicht gebaut.
2. **Versetzen von Hand bleibt unbemerkt.** Die Odometrie sieht es nicht
   (Räder stehen), AMCL rechnet ohne Odometriebewegung nicht neu, und der
   Wächter prüft nach der ersten Freigabe nur AMCLs Unsicherheit und die
   Ruhe der Korrektur, nie den Laser gegen die Karte. Er gab mit falscher
   Lage weiter frei: eine Sicherheitslücke (einzige Sperre „nur mit
   bestätigter Lage fahren“). Eine neue Suche gibt es nur beim Start.
3. **„Kein Weg“.** Drei Viertel der Fälle sind Folge von 2. Sonst: Eine
   einzelne Lasermarke sperrt für den Planer eine Scheibe von 57 cm, also
   jede Tür; Fahrt 5 (Wohnzimmer → Küche) ist nicht erklärt.

Folgerung: zuerst die Aufzeichnung von K-6j neu auswerten (ohne Fahrt),
dann die Lage laufend prüfen und eine neue Suche ohne Neustart; die
Küchentür (gerade Anfahrt, Freikommen) danach. **Regel bis dahin:** Amadeus
bei laufendem Start nicht von Hand versetzen. (Ausnahme seit 12.12.2026: „braucht
Hilfe“ mit Wiederfinden `suchen`, Abschnitt 10.17.)

### 2.23 Ergebnis K-6k (Jetson, 11.12.2026, ohne Antrieb)

[Archiv](archiv/20261211-k6k-neu-ausgewertet/). Die Aufzeichnung von K-6j
mit der Auswertung 4 neu gerechnet, gegengeprüft:
1. **Küchentür:** Gehalten hat der Regler, nicht der Kollisionsmonitor;
   rechts 4 cm, links 8 cm zur gepolsterten Kontur, der Haltebereich nur
   2 cm frei, die Lage gut. Dieselbe Tür gelang in der Gegenrichtung mit
   5 cm; eine Zelle der lokalen Kostenkarte entscheidet. Der geplante Weg
   lief mit 0,28 m an der Sperre vorbei (Inkreis 0,275 m). Das ist der Fall
   des Pakets Freikommen; die Reserve zum Haltebereich ist klein.
2. **Versetzen:** Die Odometrie zählte nur die Drehung (Kreisel), 0,00 m
   Weg; Lagefehler danach 1,2 bis 2,0 m. Das Maß des Starts trennt: in
   guten Fahrten nie unter 85 % (tiefstes 89 %), nach dem Versetzen 38–50 %.
   Im Stand mit etwas dicht vor dem Laser fiel es bei richtiger Lage
   zweimal unter 85 %, und die Suche war dann nicht eindeutig. Die neue
   Suche fand alle drei Orte nach dem Versetzen eindeutig; in der engen Tür
   ist keine Suche möglich (Freiraum unter 0,40 m).
3. **Fahrt 13:** Bei 1,68 m falscher Lage drehte Amadeus 52° mit Antrieb;
   angehalten hat der Regler, ohne Laserpunkt näher als 29 cm (vermutlich
   alte Marken in der lokalen Kostenkarte). Die Lücke aus 2.22 Nr. 2 ist
   damit auch mit Bewegung belegt.
4. **„Kein Weg“:** 24 von 33 Folge der falschen Lage; Fahrt 5 (NavFn
   scheitert bei offener Kostenkarte an der Wegbildung) bleibt offen.

Folgerungen für die Pakete stehen in 10.16.

### 2.24 Ergebnis K-6l (Jetson, 13.12.2026, ohne Antrieb)

Nachrechnung an den Aufzeichnungen K-6i und K-6j und ein Start mit der
Stufe `suchen` ohne Antrieb (Archiv `archiv/20261213-k6l-wiederfinden-ohne-antrieb/`):

- `bewegung_scharf` löste bei befohlener Fahrt nie aus; die Lageprüfung
  verlor die Lage ohne Anlass nie; das Versetzen nach Fahrt 9 hätte sie
  nach 2,6 s bemerkt.
- Der Halt an der Küchentür (Ende Fahrt 8) kam nach 0,39 m gerader
  Anfahrt; die gerade Spurregel hätte 0,40 m erlaubt, der Haltebereich war
  frei. Der Auslöser des Freikommens (Nullfolge des Reglers ab 1,25 s) hätte
  ihn nicht erkannt: Der Regler schwieg dort 1,6 s, statt null zu senden
  (genauer erst mit der Zeitreihe vor „Controller patience exceeded“).
- Die gebogene Spurregel hätte an keinem Halt mehr erlaubt als die gerade.
- Kreiseldrift im Stand 2°/h (Pausen K-6j bis 10°/h); keine eigenen
  Laserpunkte im Umriss.
- Die Stufe `suchen` blieb beim Drehen von Hand richtig (nie widerlegt,
  kein Suchauftrag nötig); gerades Schieben und Tragen sind nicht gemessen,
  weil der Auftrag Christopher keine klaren Handgriffe nannte.

### 2.25 Ergebnis K-6m (Jetson, 14.12.2026, ohne Antrieb)

Start mit `suchen` und `bewegung_scharf`, Christopher versetzte Amadeus nach
einer festen Liste (Archiv `archiv/20261214-k6m-versetzen-nach-liste/`):

- Alle fünf Handgriffe (drehen, gerade schieben, in einen anderen Raum
  tragen, dort drehen, zurücktragen) entzogen sofort die Freigabe; Amadeus
  suchte im Stand neu und fand sich 4 bis 11 s nach dem Absetzen wieder,
  nie „braucht Hilfe“; der Punkt in der App stimmte jedes Mal.
- Gerades Schieben von Hand dreht Amadeus etwas (14° laut Odometrie); das
  reichte für `bewegung_scharf`. Drehfreies Schieben bleibt ungemessen.
- Die Lageprüfung bemerkte das Tragen zusätzlich (Verlust nach 7 s).
- Die Räume haben keine Fahrziele mehr: Christopher hat sie während K-6l
  selbst in der App entfernt (Antwort vom 14.12.2026); kein Fehler.

### 2.26 Ergebnis K-6n (Jetson, 14.12.2026, mit Antrieb)

Raumfahrten mit `suchen` und `bewegung_scharf`, freies Erproben, drei Läufe
(Archiv `archiv/20261214-k6n-raumfahrten-suchen-scharf/`):

- Vier Fahrten im zweiten Lauf: Flur angekommen (4,94 m); die Fahrt ins
  Wohnzimmer scheiterte nach 0,39 m, Amadeus stand danach 7 cm vor einem
  Hindernis, und die Fahrten ins Bad und in die Küche hielt der
  Kollisionsmonitor vorn sofort an (der Fall für das gerade Freikommen).
- Die Lage blieb in jeder Fahrt bestätigt (1594 Proben, nie widerlegt);
  `bewegung_scharf` löste in keiner Fahrt aus.
- Gesperrt wurde der Auftrag dreimal von der HWT-Prüfung
  (`awaiting_explore_resume`, `raw_driver_not_ready`,
  `wheel_missing_stale_or_invalid`) und zweimal von der Startplatzgrenze
  0,50 m (0,44 m und 0,41 m frei). Folgen: 10.21 (Startplatz 0,20 m) und
  10.22 (Sperre nach HOLD in der Raumfahrt lösbar); die Ursache der HOLDs
  zeigt das Prüfwerkzeug jetzt in der Zeile „HWT-Verlauf“.

### 2.27 Ergebnis K-6o (Jetson, 14.12.2026, mit Antrieb, neuer Build)

Selbstheilung nach Sensor-Halt, Startplatz 20 cm, 14 Raumfahrten (Archiv
`archiv/20261214-k6o-selbstheilung-raumfahrten/`):

- Angekommen 3 von 14 (Flur zweimal, Labor). Schlafzimmer 0 von 6 (kein
  Weg: das Fahrziel ist auf der gespeicherten Karte allein für den Planer
  getrennt, Kreis 0,28 m), Bad 0 von 2 und Küche 0 von 2 (in Türen um
  66 cm meldete der Regler „collision ahead“ und gab auf).
- **An der Fahrsoftware hat sich seit K-6j nichts geändert** (Nav2-Profile,
  Baum und Kollisionsmonitor gleich; die neuen Parameter nur mit
  `freikommen`). Schlechter wirkte K-6o, weil 8 von 14 Fahrten zu
  Schlafzimmer und Bad gingen, die in K-6j kein Fahrziel hatten. Zu Labor
  und Flur fuhr er wie in K-6j.
- Selbstheilung griff einmal ohne Neustart; Wiederfinden bemerkte beide
  Drehungen von Hand; Lage in allen Fahrten gut.
- Der Kollisionsmonitor hielt in K-6o nie (Haltebereich leer); gehalten hat
  die Konturprüfung des Reglers. Für die Wahl Weg A/B (10.23) heißt das:
  Eine Änderung nur am Kollisionsmonitor hätte in K-6o keine Fahrt
  gerettet.

### 2.28 Grundlinie der Familie G4 (Simulation, 14.12.2026)

Vier erfundene Flurwohnungen (10.25, `tools/simulation/raumfahrt_familie.py`),
je sechs Fahrten, heutiger Stand mit allen Schaltern auf Vorgabe, je ein
Lauf (Einzelheiten: `tools/simulation/README_RAUMFAHRT.md`, Abschnitt
„Familie G4“).

- **Angekommen 6 von 24, keine Berührung.** Tür am Flurende bei gerader
  Anfahrt 3 von 4; enge Tür im Bogen am Flurende 3 von 8; heraus und
  hinein im Bogen 0 von 4; durch den Gang zwischen Möbeln hinein oder
  heraus 0 von 8.
- **Je Türbreite:** 0,66 m nie durchfahren (6-mal davor hängen geblieben),
  0,69 m 4-mal durch und 6-mal davor, ab 0,72 m durch jede erreichte Tür
  außer einmal (0,87 m, Halte des Kollisionsmonitors, nicht untersucht).
- **Wie er hängen bleibt:** vor engen Türen meist 30- bis 94-mal
  „collision ahead“ des Reglers, dann Abbruch von Nav2; in 3 Läufen fand
  schon der Planer keinen Weg durch eine 0,66- oder 0,69-m-Tür.
- **Einordnung:** dieselben Arten wie in K-6o (2.27), an vier verschiedenen
  Wohnungen: ein allgemeines Verhalten des heutigen Stands, kein Merkmal
  der echten Wohnung. Engster Abstand des Gehäuses 5 bis 28 cm.
- Nebenbei behoben: Seit 10.22 schlug in der Simulation eine Vorbedingung
  (`produkt_wie_abzug`) in jedem Lauf fehl; Grund war der neue Parameter
  der Selbstheilung, nicht das Fahren.

### 2.29 Reihe mit Freikommen auf G4 (Simulation, 14.12.2026)

Dieselben 24 Fahrten mit den Schaltern wie am Roboter (Wiederfinden
`suchen` mit `bewegung_scharf`) und `freikommen` (Christopher:
„Freikommen-Reihe fahren“).

- **Gerades Freikommen greift im Bogen fast nie:** 21 Anfragen, 2
  Rückfahrten; 12-mal lehnte das Fahrtor ab, weil vor dem Halt kein
  gerader, eben gefahrener Rückweg lag (`spur_zu_kurz`). Das bestätigt
  10.24: Im Bogen hilft erst das gebogene Zurücksetzen.
- **Absturz des Knotens `freikommen` gefunden und behoben:** Nach der
  ersten gelungenen Rückfahrt starb er an einer Regel von rclpy (eine
  Protokollstufe je Aufrufstelle, auch unter Humble). Am Roboter wäre die
  erste Raumfahrt mit `--freikommen` mit „Zurücksetzen antwortet nicht“
  geendet. Behoben in `1285388`; jeder Build für Raumfahrten mit
  `--freikommen` muss diesen Stand enthalten. K-6p und FK-L sind nicht
  betroffen (eigenes Werkzeug).
- Angekommen 3 statt 6 wie in der Grundlinie; in jeder dieser Fahrten
  brach Nav2 selbst ab, das Freikommen kam erst danach. Dieselbe Fahrt
  streut von Lauf zu Lauf stark; ob die Schalter Ankünfte kosten, zeigen
  erst wiederholte Läufe.
- **Abbruch `ecke` geklärt und behoben (`f62ed4b`):** Nachgespielt mit
  den Funktionen des Fahrtors. Die Spurregel ließ Spurlagen aus dem Bogen
  vor der Geraden zu (Gier bis 15,3°, hier bis 14°) und erlaubte 0,36 m.
  Die Eckenprüfung misst jede Ecke gegen den Weg derselben Ecke; im
  Bogenstück liegt der neben der geraden Rückfahrt (8,7 mm bei 0,307 m,
  Grenze 8,0 mm), obwohl Amadeus exakt gerade fuhr (Ausschwenken 0,0 mm).
  Jetzt erlaubt das Fahrtor nur so viel, wie die Eckenprüfung zulässt (an
  derselben Stelle 0,30 m, größte Abweichung 6,2 mm). Nur strenger: Nach
  Bögen mit Halbmesser 2 bis 5 m bleibt keine gerade Rückfahrt; die
  Eckenprüfung hätte sie nach 6 bis 18 cm ohnehin abgebrochen. Die
  Auswertung (`raumfahrt_messung.py`, Stand 10) rechnet ebenso.
- **Offen (Entscheidung, gehört zum gebogenen Zurücksetzen):** Weil die
  Eckenprüfung gegen den Weg derselben Ecke misst, bleibt nach Bögen unter
  etwa 5 m Halbmesser keine gerade Rückfahrt; die Spurregel war für ab etwa
  2 m gedacht. Gegen die Gerade der Startlage gemessen (nur Ausschwenken)
  blieben Rückfahrten nach flachen Bögen möglich. Das wäre eine Änderung
  der Schutzregel.
- Dafür nötig war: Die Simulation sendet seit `7b667e6` die Raddrehung
  wie base_hardware (nur mit `freikommen=true`); vorher sperrte das
  Fahrtor in der Simulation jede Rückfahrt.
- **Zweiter Lauf beider Reihen** (Christopher: „Zweiten Lauf fahren“; 96
  Fahrten, keine Berührung): Grundlinie 6 und 5 von 24, mit Freikommen 3
  und 6 von 24 (zusammen 11 gegen 9 von 48). Dieselbe Reihe kippt von Lauf
  zu Lauf bei 3 von 24 Fahrten, die Reihen unterscheiden sich nicht mehr
  als das: Die Schalter kosten messbar keine Ankünfte. Mit dem berichtigten
  Fahrtor 18 Anfragen, keine Rückfahrt. Fazit: Gerades Freikommen schadet
  nicht, hilft an Türen im Bogen aber praktisch nie; die Hebel sind das
  gebogene Zurücksetzen und das Durchfahren enger Türen.

### 2.30 Planer-Versuch auf G4 (Simulation, 15.12.2026)

Christopher: „dann ist das problem doch klar, es muss die grenze im planer so
verändert werden damit er bei schmalen türen links und rechts noch genug
platz hat“. Versuch in der Cloud, nicht im Produkt (eigene Arbeitszweige,
nicht gepusht): dieselben 24 Fahrten der Familie G4 mit geändertem Planer der
Raumfahrt (`nav2_raumfahrt.yaml`, globale Kostenkarte).

| | angekommen | Regler „collision ahead“ vor der Tür | Planer ohne Weg (vor / während der Fahrt) | Berührung |
|---|---|---|---|---|
| heute, Lauf 1 und 2 | 6 und 5 | 13 und 14 | 3+1 und 3+2 | 0 |
| V1: Radius 0,25 statt 0,28 m | 2 | 20 | 2+0 | 0 |
| V2: dazu Aufblähung 0,60 m, Abfall 2,0 (Weg zur Türmitte) | 3 | 21 | 0+0 | 0 |

- Der Planer findet mit kleinerem Radius öfter einen Weg durch enge Türen,
  dann bleibt aber der Regler davor hängen, auch vor Türen ab 0,72 m, die
  vorher gingen (davor hängen geblieben, je Breite 0,66/0,69/0,72–0,87 m:
  heute 6/6/1 und 6/7/0, V1 5/6/6, V2 4/9/3).
- **Folgerung:** Die Grenze nur im Planer zu senken hilft nicht; der
  Engpass ist der Regler mit seiner Kontur und seiner Kollisionsprüfung.
  Das ist Vorarbeit für die Aufgabe „enge Türen“ (10.26), nichts davon geht
  ins Produkt.
- **Fehler der Simulation gefunden und behoben (`67d7602`):** Seit `7b667e6`
  zeichnete die Anlage den Fahrweg nur mit `freikommen=true` auf. In der
  zweiten Grundlinie, der zweiten Freikommen-Reihe nur teilweise (20 statt
  50 Hz), und in V1/V2 fehlen deshalb Türdurchfahrten und der engste
  Abstand während der Fahrt; Ankunft, Ursachen und Berührung stammen aus
  der Welt und gelten.

### 2.31 Erste Reihe mit gebogenem Zurücksetzen auf G4 (Simulation, 15.12.2026)

Gebaut nach [ENTWURF_GEBOGEN.md](ENTWURF_GEBOGEN.md) (G1b bis G5 auf dem
Arbeitszweig, G6/G7 und der Schalter der Simulation lokal bis nach K-6p).
Dieselben 24 Fahrten der Familie G4 mit `freikommen` und
`freikommen_gebogen` (Reihe FG), alle Vorbedingungen erfüllt.

| | GL1 | GL2 | FK1 | FK2 | FG | FG3 |
|---|---|---|---|---|---|---|
| angekommen | 6 | 5 | 3 | 6 | 4 | 5 |
| Anfragen Freikommen | 0 | 0 | 21 | 18 | 26 | 24 |
| Rückfahrten in der Welt | 0 | 0 | 2 | 0 | 13 | 7 |
| Berührung | 0 | 0 | 0 | 0 | 0 | 0 |

FG3 ist die dritte Reihe nach allen Abhilfen und der Gegenprüfung (FG2 ist
ungültig, siehe unten).

- **Das Zurücksetzen selbst geht:** 13 echte Rückfahrten (gerade Reihe: 0
  und 2), längste 0,36 m Gehäuseweg, Tempo höchstens 0,034 m/s, Gehäuse
  höchstens 3 mm und Achse höchstens 2 mm neben dem eben Befahrenen, keine
  Berührung. Eine Fahrt (`g4s1_nordb_sueda`) kam nach einer Rückfahrt erstmals
  an (in keiner der 96 Fahrten vorher).
- **Ankommen wird dadurch nicht häufiger** (4 gegen 3 bis 6, die Streuung
  zwischen zwei gleichen Reihen ist so groß): Amadeus kommt frei, bleibt an
  der engen Tür aber wieder hängen. Der Engpass bleibt der Regler vor engen
  Türen (2.30).
- **Befunde und Abhilfen:**
  1. Ein Ende `gleichlauf` vor einem Radwechsel: Der Rückfolger bremste
     feinstufig mit bis 0,08 m/s² je Rad; der Servo folgt feinen Stufen nur
     mit halber Rate (Antriebsmodell der Simulation, aus K-6i). Das Rad lief
     dem Band des Fahrtors davon. Abhilfe: Folgegrenze aus den gemessenen
     Radtempi, Bremsen in Stufen, früher und sanfter bremsen
     (ENTWURF_GEBOGEN.md 6). Im ROS-freien Modell mit dem Servo: vorher 14
     von 60 Zufallswegen `gleichlauf`, nachher keiner (1 von 40 mit Ende
     `zeit`: ein sehr enger Bogen, siehe 11 im Entwurf).
  2. Ein Ende `haltebereich_belegt` nach 8 cm: Beim Zurückdrehen kam eine
     Wand bis auf 1 bis 2 cm an StopVorne heran; das Rauschen des Lasers
     legte Punkte hinein. Abhilfe: Saum von 2 cm in der Vorschau des Knotens
     für Punkte, die herankommen (`66bcf19`).
  3. Die Simulation las den Stand v2 des Fahrtors nicht (`fe1a948`) und
     zählte eine Rückfahrt mit Kriechen am Radwechsel doppelt (`4f7c11b`).
     Das Kriterium `rueckwaerts_nur_im_freikommen` fiel deshalb in 9 Fahrten
     durch, obwohl jede Rückfahrt im aktiven Fenster lag.
  4. Zweimal entzog der Wächter danach die Standortfreigabe
     (`map->odom korrigiert die Position noch zu stark`, 3 und 16 s nach
     einer Rückfahrt), in 146 Fahrten der anderen Reihen nie. Ursache
     offen; die Lage selbst war gut (2 bis 7 cm). Beobachtet in der
     zweiten Reihe.
  5. Zweimal fehlte in der Mitschrift der Simulation zu einer Ausgabe des
     Glätters der Vorläufer am Ausgang des Fahrtors (87 und 78 ms später
     mitgeschrieben, jedes Mal am Beginn einer Drehung von Nav2, ohne
     Freikommen). Der Glätter gibt ohne Eingang nichts aus; gewertet als
     Verzug der Mitschrift unter Last. Beobachtet in der zweiten Reihe.
  6. Eine zweite Anfrage nach einer Rückfahrt und 12 cm neuer Fahrt lehnte
     das Fahrtor mit `lage_neben_spur` ab. Ursache (Befund der
     Gegenprüfung, an dieser Fahrt nachgemessen): Amadeus wurde vor dem Halt
     langsamer als 1 cm/s; diese letzten Millimeter nimmt die Aufnahme nicht
     auf, und die jetzige Lage lag mehr als 1 cm neben dem jüngsten
     Spurpunkt. Das gerade Paket hätte zurückgesetzt. Abhilfe: Die Aufnahme
     nimmt langsames Vorwärtskriechen auf (`1840f1c`).
- **Zweite Reihe FG2 ungültig:** Sie lief, während im selben Rechner
  schwere Tests liefen. Die Simulation lief etwa halb so schnell, 13-mal
  fehlte die Raddrehung (`raeder_fehlen`), keine Rückfahrt, zwei Läufe ohne
  bereiten Stapel. Nicht vergleichbar und nicht gewertet. Lehre: Während
  einer Reihe läuft daneben nichts Schweres.
- **Gegenprüfung (15.12.2026, sechs unabhängige Prüfer für Regel, Fahrtor,
  Knoten und Rückfolger):** alle Befunde bestätigt, keiner unsicher (jeder
  endete in einem sicheren Abbruch oder einer falschen Meldung). Behoben
  die wichtigen: enge Bögen (der Rückfolger verwarf die eigene Wegrichtung
  und pendelte mit Radwechseln), ein Rad unter der Nullgrenze nach einem
  Wechsel (Ende `anlauf`), ein spät erkannter Radwechsel (Ende `rampe`), die
  Fortschrittsuhr im Anlauf (Ende `ohne_fortschritt` bei langem
  Servoverzug), zwei Befehlsschritte in einem Takt des Tors, zwei
  Radwechsel in einer Frist, Kriechen vor dem Halt. Behoben die kleinen:
  Mindestweg 0,20 m, Reserve für Gierdrift, eine Wegpunkt-Lage mehr, Null
  aus anderen Rückrufen als Bezug der Rampe, Anfrage während einer
  Rückfahrt, Grund bei verworfenem Weg, `keine_spur` wie beim geraden
  Paket, Klartext `keine_antwort`, Stückwechsel des Tors und Grenze der
  ganzen Anfrage im Knoten, acht Lücken der Tests am Fahrtor
  (Mutationsprobe). Als Grenze dokumentiert (ENTWURF_GEBOGEN.md 11):
  Odometrie-Lücken bis 0,35 s und die Kürzung für die Frist.
- **Reihe FG3 (allein auf dem Rechner):** 24 gültige Fahrten, 5 angekommen,
  keine Berührung, alle Grenzen gehalten (Weg höchstens 0,347 m Gehäuseweg,
  Tempo 0,034 m/s, Überstand 4 mm, Achse 1 mm neben der Spur). Sechs der
  sieben Rückfahrten endeten regulär (`zurueckgesetzt`); eine beendete das
  Fahrtor mit `raeder_alt` (siehe Offen 2). Kein Ende mehr mit
  `gleichlauf`, `anlauf`, `rampe`, `ohne_fortschritt` oder `zeit`.
- **Weniger Rückfahrten als in FG (7 statt 13):** Die Vorschau mit Saum
  lehnte viermal ab (`haltebereich_belegt`, Untergrund `wuerde_belegt`; FG
  einmal), der Mindestweg 0,20 m dreimal (`weg_zu_kurz`; FG einmal). Beides
  ist gewollt streng: lieber nicht zurücksetzen als mitten in der Rückfahrt
  in StopVorne stehen bleiben oder mit zu wenig Weg den Halt des Reglers
  nicht lösen. Auf das Ankommen hatte es keinen sichtbaren Einfluss.
- **Offen 1 – Standortfreigabe nach einer Rückfahrt:** Wieder einmal
  (`g4s1_ost_norda`, nach einer Rückfahrt von 0,32 m) sperrte der Wächter
  die Lage („map->odom korrigiert die Position noch zu stark“) und beendete
  die Fahrt. Zusammen nach 3 von 20 gebogenen Rückfahrten (FG 2, FG3 1), in
  146 Fahrten ohne gebogene Rückfahrt nie. Ursache offen; vor einer Fahrt
  mit gebogenem Zurücksetzen am Roboter zu klären.
- **Offen 2 – Lücken der Raddrehung:** In 3 von 24 Fahrten leerte die
  Aufnahme die Spur mit `raeder_fehlen` (Raddrehung älter als 0,25 s),
  einmal endete eine Rückfahrt so (`raeder_alt`). Nichts Schweres lief
  daneben; die Simulation (zwei Stränge auf vier Kernen) hat solche
  Lücken. Die gerade Spur braucht die Raddrehung nicht. Am Jetson misst
  P-G4 die Lücken, bevor etwas geändert wird.

### 2.32 Türmessung: woran der Regler vor engen Stellen anhält (Simulation, 15.12.2026)

Auftrag 10.27. Grundlinie auf G4 (24 Fahrten, alle Schalter auf Vorgabe) mit
Mitschrift der Kollisionsprüfung des Reglers (`regler.npz`), ausgewertet mit
`tools/simulation/raumfahrt_tuermessung.py`. Angekommen 6 von 24.

- **31 Halte an Engstellen** (22 vor Türen: 0,66 m 8-mal, 0,69 m 10-mal,
  0,72 m 2-mal, 0,78 und 0,81 m je einmal; 9 an anderen Engstellen, etwa dem
  Möbelgang von 0,66 m). Bei **keinem** berührte die gepolsterte Kontur
  wirklich etwas: Sie hatte noch 4,5 bis 10,5 cm Platz (Median 7,0 cm), das
  Gehäuse 6,5 bis 12,5 cm.
- **Was der Regler sah:** Unter dem Umriss lag jedes Mal eine tödliche
  Zelle der lokalen Kostenkarte (5-cm-Felder im Rahmen odom, also schräg zu
  den Wänden, wenn Amadeus schräg losgefahren ist). 205 dieser Zellen
  enthielten eine echte Wand, 463 lagen direkt davor (0 bis 3,5 cm, Median
  0,9 cm): Dort hatte das Rauschen des Lasers (1 cm) einen Treffer vor die
  Wand gelegt. Eine Wand wirkt für den Regler so bis zu eine Zellbreite und
  etwas mehr näher, als sie ist.
- In 16 der 31 Halte war schon die **jetzige Lage** „belegt“ (RPP prüft sie
  zuerst und gibt dann gar keinen Befehl, auch nicht zum Drehen); in 15 die
  Lage 5 cm voraus. Weiter schaut RPP bei 0,10 m/s nicht (Schritt
  Auflösung/Tempo, höchstens 1 s); langsamer prüft er nur die jetzige Lage.
- **Anfahrt:** Vor den Türen stand Amadeus im Median 8 cm neben der
  Türmitte und 20 Grad schräg (die Türen liegen im Bogen, der Regler kürzt
  ab); nur 3 der 22 Halte waren mittig (bis 4 cm) und gerade (bis 10 Grad).
  Die 13 gelungenen Durchfahrten (0,69 m 4-mal, 0,72 m 3-mal, 0,78 m 6-mal)
  waren alle mittig (bis 3,7 cm) und gerade (bis 8,4 Grad), mit 4,5 cm und
  mehr Platz der gepolsterten Kontur. Durch eine Tür von 0,66 m kam Amadeus
  nie.
- **Folgerung:** Zwei Ursachen greifen ineinander. Der Regler hält wegen
  Wänden, die in seiner Karte bis zu etwa 5 bis 10 cm näher erscheinen
  (Zellbreite, schräges Gitter, Rauschen), obwohl Amadeus noch Platz hat; und
  Amadeus kommt schräg und versetzt an, sodass vom echten Platz (je Seite 8
  bis 9,5 cm mit Polster in 0,66- und 0,69-m-Türen) wenig bleibt.
- Bei einem Drittel der Meldungen zeigte der Abzug (2 Hz, bis 0,5 s alt)
  die belegte Zelle nicht mehr: Rauschzellen kommen und gehen. Die Zahlen
  oben stammen aus den Meldungen, deren Zelle im Abzug stand.

### 2.33 Versuch feinere Felder für den Regler (Simulation, 15.12.2026)

Auftrag 10.28. Dieselben 24 Fahrten auf G4 wie 2.32, nur in der lokalen
Kostenkarte (die nur der Regler nutzt) geändert, auf lokalen Versuchszweigen.
Eine ungültige Fahrt in V3 (Start lief in eine Zeitgrenze) wurde einmal
wiederholt, wie das Manifest es vorgibt.

| | GL1 | GL2 | GL3 | V3: 2,5-cm-Felder | V4: dazu ohne Polster |
|---|---|---|---|---|---|
| angekommen (von 24) | 6 | 5 | 6 | 11 | 13 |
| Berührung | 0 | 0 | 0 | 0 | 0 |
| kleinster Gehäuseabstand in der Fahrt | 5,2 cm | – | 4,9 cm | 5,3 cm | 3,5 cm |
| Meldungen „collision ahead“ | 660 | 1002 | 850 | 772 | 308 |
| Halte an Engstellen | – | – | 31 | 16 | 14 |
| Durchfahrten Tür 0,66 / 0,69 m | 0 / 4 | – | 0 / 4 | 2 / 8 | 3 / 9 |

- **Feinere Felder wirken:** fast doppelt so viele Ankünfte, zum ersten Mal
  durch 66-cm-Türen, ohne Berührung. Mit Polster (V3) kommt Amadeus Wänden
  nicht näher als heute; ohne Polster (V4) bis 3,5 cm. Der Unterschied
  zwischen V3 und V4 (11 gegen 13) liegt in der Streuung (die Grundlinie
  schwankt zwischen 5 und 6).
- **Was bleibt:** In V3 hielt der Regler noch 16-mal an Engstellen, jetzt
  meist dort, wo es auch in Wirklichkeit eng wurde: An der vorausgeschauten
  Lage hatte die gepolsterte Kontur im Median nur noch 3,5 cm Platz. Amadeus
  kam dabei im Median 7 cm versetzt und 18 Grad schräg an. Die Anfahrt
  (Türanflug) ist damit die nächste Stellschraube.
- Gelungene Durchfahrten in V3: 22 (Grundlinie 13), bis 4,7 cm versetzt und
  11 Grad schräg.
- **Nicht geprüft:** andere Grundriss-Familien, Rechenlast am Jetson
  (viermal so viele Felder in der lokalen Kostenkarte), der Laser am Roboter.

### 2.34 Gegenüberstellung Türanflug und feinere Felder (Simulation, 15.12.2026)

Auftrag 10.29. Je dieselben 24 Fahrten auf G4; je eine ungültige Fahrt in V3
und V6 (Start lief in eine Zeitgrenze) wurde einmal wiederholt.

| | Grundlinie (3 Reihen) | V3 feinere Felder | V5 Türanflug | V6 beides |
|---|---|---|---|---|
| angekommen (von 24) | 6, 5, 6 | 11 | 6 | 13 |
| Berührung | 0 | 0 | 0 | 0 |
| kleinster Gehäuseabstand in der Fahrt | 4,9–5,2 cm | 5,3 cm | 5,7 cm | 6,0 cm |
| Kollisionsmonitor hält (Meldungen) | 15–45 | 73 | 12 | 3 |
| Regler „collision ahead“ (Meldungen) | 660–1002 | 772 | 1235 | 244 |
| Planer ohne Weg (Meldungen) | 31–42 | 40 | 26 | 47 |
| Durchfahrten Tür 0,66 / 0,69 m | 0 / 4 | 2 / 8 | 0 / 4 | 3 / 7 |
| Schräglage bei Durchfahrten (Median) | 4,5 Grad | 4,5 Grad | 2,9 Grad | 2,5 Grad |

- **Türanflug allein hilft nicht:** gleich viele Ankünfte wie die
  Grundlinie, nie durch 66 cm, mehr Halte des Reglers (er dreht jetzt öfter
  vor Türen auf der Stelle und sieht dabei mit 5-cm-Feldern Wände). Die
  Durchfahrten sind gerader. Das bestätigt 2.32: Mit 5-cm-Feldern bleibt in
  66- und 69-cm-Türen auch bei guter Anfahrt zu wenig Rand.
- **Feinere Felder tragen den Gewinn:** V3 verdoppelt fast die Ankünfte.
- **Beides zusammen** kommt so oft an wie V3 (13 gegen 11, das liegt in der
  Streuung von etwa ±1 bis 2), fährt aber ruhiger: Der Kollisionsmonitor
  musste nur 3-mal halten (V3: 73), Amadeus blieb mindestens 6 cm von
  Wänden weg, Durchfahrten gerader. Mehr Meldungen „Planer ohne Weg“ (47)
  kommen auch aus den Teilplänen des Zwischenknotens.
- **Aufwand und Risiko:** Feinere Felder sind eine Einstellung der lokalen
  Kostenkarte (Rechenlast am Jetson prüfen). Der Türanflug ist ein neuer
  Knoten, ein geänderter Baum und zwei Einstellungen des Reglers, die auf
  der ganzen Fahrt wirken; Drehen auf der Stelle ab 7 Grad heißt am Roboter
  mehr Drehen, und Drehen war dort schon schwierig (K-6g bis K-6j).
- Je Variante nur eine Reihe; am Roboter, auf anderen Grundrissen und mit
  echtem Laser nicht geprüft.

### 2.35 Prüfreihe enge Türen: Optionen, Alternativen, Kombinationen (Simulation, 15./16.12.2026)

Auftrag 10.30; alle Zahlen und Tabellen im
[Prüfbericht](PRUEFBERICHT_ENGE_TUEREN.md), Daten unter
`archiv/20261215-pruefreihe-enge-tueren/`. 27 Reihen, 632 gültige Fahrten
auf acht erfundenen Grundrissen (vier davon neu und nie zum Einstellen
benutzt), keine Berührung. Zwei unabhängige Prüfer haben den Bericht
gegengelesen: Die Zahlen stimmen, mehrere Schlüsse waren zu stark und sind
berichtigt (Bericht 8.4).

- **Feine Felder sind gesichert besser als heute:** 19 statt 9 Ankünfte von
  46, auf jedem der acht Grundrisse. Ohne sie brachte weder der Türanflug
  noch die Planer-Grenze etwas (je 6 von 24, wie heute; vier Grundrisse, je
  eine Reihe).
- **Mit feinen Feldern wiegt der Planer schwerer:** Der Regler scheitert
  seltener, „Weg versperrt“ bleibt (12 von 46, heute 13). „Weg versperrt“
  heißt dabei nicht immer „Planer findet keinen Weg“ (Bericht 2).
- **Vier Kombinationen kamen auf 29 bis 30 von 46** (Regler-Einstellung mit
  Zielpunkt 0,25 m und Drehen ab 7°; Türanflug-Weg mit Planer-Grenze 0,25 m;
  und beide Mischungen). Gegen „nur feine Felder“ ist das ein deutlicher
  Hinweis (+10 bis +11), je Grundriss gerechnet aber an der Grenze.
  Untereinander sind sie nicht zu unterscheiden (ein Unterschied bis etwa 8
  von 46 bleibt möglich) und lösen zum Teil verschiedene Strecken.
- **Kosten:** Die Regler-Einstellung kostet 13 bis 25 % Fahrzeit und 27 bis
  53 % Drehweg (16 bis 30 s und rund 90 bis 190° je Fahrt); der Türanflug-Weg
  mit Planer-Grenze kostet davon nichts, braucht aber einen neuen Knoten.
- **Abstand:** Mit feinen Feldern kommt Amadeus Wänden an der engsten Stelle
  bis rund 1 cm näher als heute (3,8 bis 5,0 statt 4,9 cm), ohne Polster bis
  2,9 cm. Die unbeabsichtigte Reserve der groben Felder entfällt.
- **Einzelteile:** Die Planer-Grenze ohne Türanflug-Weg brachte weniger
  Ankünfte; mit ihm schadet sie nicht, ihr Gewinn stammt aber aus einem
  einzigen Grundriss. 2,0 cm statt 2,5 cm bringt nichts, 3,5 cm ist zu grob.
- **Was bleibt:** Durch 66-cm-Türen kommt auch die beste Kombination nur
  etwa jedes zweite Mal (7 von 14).
- **Lehre zum Vorgehen:** Die ersten vier Grundrisse allein hätten die
  Regler-Einstellung als wirkungslos gezeigt, die neuen zeigen sie als
  stark. Ein Urteil aus einem Satz Grundrisse trägt nicht (10.14, 10.25).
  Und: Je Fahrt gerechnete Bereiche sind zu eng, wenn Fahrten desselben
  Grundrisses zusammenhängen; je Grundriss rechnen.
- **Empfehlung des Berichts:** zuerst feine Felder; die zweite Stufe erst
  wählen, wenn die Fahrt mit feinen Feldern am Roboter zeigt, woran Amadeus
  noch scheitert. Entscheidung beim Projektinhaber.
- **Nachprüfungen (Bericht 5.8), laufen am 16.12.2026:** vorhandene
  Szenarien mit den neuen Werten (10.25 Nr. 2), Bestätigung auf vier
  unbenutzten Grundrissen, Wiederholung der Reihe „nur feine Felder“.

### 2.36 Nachprüfungen und Neubau des Türwegs (Simulation, 16.12.2026)

Nach der Gegenprüfung (2.35) und der Entscheidung 10.31; alle Zahlen im
[Prüfbericht](PRUEFBERICHT_ENGE_TUEREN.md), Abschnitte 5.8 und 5.9. Dazu vier
neue Grundrisse (10 bis 13), an keiner Auswahl beteiligt; insgesamt 37
Reihen, 868 gültige Fahrten, keine Berührung.

- **Feine Felder bestätigt:** auf allen zwölf Grundrissen 34 statt 18 von
  70, auf elf von zwölf öfter als heute; auf den unbenutzten 15 gegen 9.
  In den vorhandenen Szenarien bestehen alle Szenarien zum Schutz wie heute.
- **Regler-Einstellung nicht bestätigt:** auf den unbenutzten Grundrissen
  15 gegen 15 bei rund +20 s und +90 bis 150° Drehen je Fahrt.
- **Türweg, neu gebaut** (`robot_navigation/tuerweg.py`,
  `tuerweg_planer.py`; nur Türen der Karte, im Zweifel der Weg des Planers;
  95 Tests, Gegenprobe 42 Mutanten): kein Gewinn. Auf den Grundrissen 1 bis
  9 25 gegen 19 von 46 (nach einer Berichtigung: Wandrauschen an den
  Pfosten ist kein Hindernis, zwei Engstellen in einer Linie werden eine),
  auf den unbenutzten 11 gegen 15. Der Versuch aus der Prüfreihe (30 von
  46) ließ sich mit den Sicherungen nicht wiederholen. Mit der Kiste auf
  dem Weg kommt der Neubau zurecht (5 von 6), der Versuch nicht (1 bis 3).
- **Lehre:** Einzelne Reihen streuen stark (derselbe Stand auf demselben
  Grundriss 2 und 5 von 6). Erst die Bestätigung auf unbenutzten
  Grundrissen trennt Wirkung von Zufall; zwei von drei Kandidaten fielen
  dort durch.
- **Fertig auf lokalen Zweigen (nicht gepusht, K-6p):** `bau/feine-felder`
  (ein Wert im Profil, Vertragstest) und darauf `bau/tuerweg-start`
  (Schalter `tuerweg` in Start, Startskript, Prüfung und Simulation).

### 2.37 Einparken vor engen Türen (Simulation, 16.12.2026)

Nach der Entscheidung 10.32; alle Zahlen im
[Prüfbericht](PRUEFBERICHT_ENGE_TUEREN.md), Abschnitte 5.10 und 5.11.

- **Befund vorher (5.10):** Mittig und gerade vor einer engen Tür kommt
  Amadeus fast immer durch (33 von 37), er kommt aber fast nie so an (37
  von 217), auch mit dem Türweg nicht: RPP schneidet die Ecke vor der Tür ab.
- **Gebaut:** Regel `einparken.py`, Knoten `tuerweg_planer` mit `art
  einparken` (Etappe bis zum Parkpunkt auf der Türachse, dort Drehen und
  Warten auf Stillstand, dann gerade hindurch; Prüfdienst `is_path_valid`
  als Zwischenstelle, damit die beendete Etappe zur nächsten führt), Bäume
  mit Etappen bis zum echten Ziel. Tests mit Gegenprobe.
- **Ergebnis (Fassung E4):** An engen Türen im Median 2 cm neben der Mitte
  und 2° schräg; auf allen zwölf Grundrissen 46 statt 33 von 69 mit feinen
  Feldern (gesichert, auch auf den unbenutzten vorn: 17 gegen 15), durch
  66-cm-Türen 15 statt 6 von 21, keine Berührung in 282 Fahrten mit
  Einparken; Schutzszenarien wie bisher; rund +12 s und +29° je Fahrt.
- **Was die Simulation lehrte:** Der Antrieb läuft nach einer Drehung auf
  der Stelle nach (erster Probelauf: 15° Überdrehen, Halt vor der Tür) –
  darum das Warten auf Stillstand. Der Parkpunkt darf beim Neuplanen nicht
  wandern. Eine Prüfung der geraden Strecke am Planer vorbei (E5) nahm den
  zweiten Versuch in der Tür und wurde zurückgenommen.
- **Offen:** Neuplanen mitten in einer 66-cm-Tür durch die Wegprüfung des
  Baums mit dem Kreis des Planers; Einparken nur mit Platz zum Drehen
  (Flure ab rund 1,10 m); „Weg versperrt“, wenn der Planer die nächste
  enge Tür für zu hält.
- **Fertig auf dem lokalen Zweig `bau/einparken-start`** (nicht gepusht,
  K-6p): feine Felder und Schalter `einparken` in Start, Startskript,
  Prüfung und Simulation; in der Simulation über den echten Start geprüft
  (Schalter wirksam in 12 von 12 Fahrten).

### 2.38 K-6q: feine Felder und Einparken am Roboter (18./19.12.2026)

Zahlen und Wortlaut im
[Archiv](archiv/20261218-k6q-feine-felder-einparken/); hier, was daraus
folgt. Deutungen sind als solche gekennzeichnet.

**Gemessen:**

- **Der neue Stand läuft unter Humble** (2279 Tests bestanden; Knoten
  `tuerweg_planer`, Baum mit Etappen, Prüfung mit `--einparken`). Die
  feinen Felder kosten keinen Takt (Regler und Kostenkarte 0-mal verfehlt);
  die Last lag wie in K-6o bei 9 bis 17.
- **Das Einparken griff in dieser Wohnung nie** (2 Planungen im Stand, 21
  in Fahrten, immer „Weg des Planers“). Vor den drei engen Stellen der
  gespeicherten Karte (0,75 m, 0,62 m, 0,61 m) fand die Regel keinen
  Parkpunkt: „kein Platz zum Drehen davor“ oder „kein freier Punkt
  dahinter“; stand Amadeus schon an der Tür, „nah an Start oder Ziel“. Die
  Regel verlangt um den Parkpunkt einen freien Kreis von 0,53 m (die Ecke
  des Haltebereichs des Kollisionsmonitors beim Drehen), also gut 1,10 m
  Breite. Die Probe im Stand zeigte das vor der ersten Fahrt.
- **Feine Felder allein:** Küche 2 von 8 Starts angekommen (K-6o: 0 von 2),
  einmal ohne ein einziges „collision ahead“. Vier Fahrten endeten weiter
  an der Tür im Regler (bis 155-mal „collision ahead“ aus dem Stand).
  Christopher: Amadeus schneidet die Kurve zur Küchentür und kommt schräg
  an; von weiter weg gestartet, kommt er durch.
- **Der Kollisionsmonitor hielt diesmal in der Tür** (Durchgang 1: 7-mal;
  auf dem Rückweg aus der Küche 10 bis 13 Laserpunkte im Haltebereich,
  Nav2 wollte fahren). Christopher: An der Türschwelle driftet Amadeus weg,
  dann geht der „Kollisionswarner“ an. Nachgerechnet (Teil D): Mit dem
  Verfahren „Annäherung“ und der gepolsterten Kontur statt des
  Haltebereichs wäre der Befehl von Nav2 in 9 von 11 Halten frei gewesen;
  gerade zurück war in 22 von 22 Halten frei.
- **Sensor-Aussetzer beenden Fahrten.** In Durchgang 2 endeten 5 von 9
  Fahrten, weil das Fahrtor etwa 10 s zurückhielt (Kreisel- oder Raddaten
  veraltet), nicht an einer Tür; in Durchgang 1 waren es 2 von 13. An zwei
  Tagen 7 Selbstheilungen, dazu ein Start, der nicht bereit wurde, und am
  Ende die Verriegelung (`wheel_recovery_attempt_limit`). Nach 10.22 gibt
  das Fahrtor erst wieder frei, wenn keine Fahrt mehr läuft: Jeder
  Aussetzer kostet also die laufende Fahrt.
- **Freikommen, wie gebaut, hätte nicht geholfen:** Rückfahrt zugelassen 0
  von 22 Halten. Meist beginnt die Fahrt schon im Stand an der Tür (keine
  Spur in dieser Fahrt), oder der Haltebereich ist belegt.
- **Der Planer fand dreimal keinen Weg.** Die engen Türen sind auf der
  gespeicherten Karte 0,61 bis 0,62 m breit; Christopher maß 68 cm, der
  Laser in der Fahrt 58 bis 65 cm.
- **Wiederfinden:** bemerkte jedes Versetzen von Hand (4-mal) und fand sich
  3-mal selbst wieder, einmal nach „braucht Hilfe“.

**Folgerungen (Agent):**

1. Das Einparken ist für diese Wohnung in der gebauten Form wirkungslos.
   Die erfundenen Grundrisse (Familie G4) hatten vor den meisten engen Türen
   mehr Platz als eine Wohnung mit schmalem Flur. Das ist ein Mangel der
   Familie, kein Wert dieser Wohnung: Eine Familie für enge Türen braucht
   auch Flure unter 1,10 m und Türen dicht an Raumecken (10.14, 10.25).
2. Drei Dinge hängen am Haltebereich des Kollisionsmonitors: der Halt in
   der Tür bei leichtem Schrägstand, der Platzbedarf beim Drehen (und damit
   der Parkpunkt) und die Sperre des Zurücksetzens. Weg B aus 10.23
   („Annäherung“) ist damit durch eine Messung am Roboter gestützt, aber
   nicht entschieden; er ändert einen Schutzbereich.
3. Christophers Wunsch („seine Position korrigieren, statt nicht mehr
   weiterzufahren“) ist das Zurücksetzen. Dafür fehlen die Antriebsprobe
   rückwärts (K-6p, zurückgestellt) und ein Auslöser, der auch aus dem
   Stand an der Tür greift.
4. Die Sensor-Aussetzer sind eine eigene Baustelle. Ihre Ursache ist nicht
   gemessen (Bus, Kabel, Last). Solange sie so häufig sind, verdecken sie
   jede Messung an den Türen.

**Nicht geprüft:** das Einparken in Fahrt am Roboter (es plante nie einen
Parkpunkt); feine Felder ohne Sensor-Aussetzer; Ursache der Aussetzer;
warum die Türen auf der Karte schmaler sind als gemessen.

### 2.39 Gegenprobe an der Karte der Laborwohnung: Einparken und Haltepunkt (19.12.2026)

Seit 10.36 liegt die gespeicherte Karte der Cloud-Sitzung vor (nur im
Arbeitsordner). Gerechnet wurde auf ihr, gefahren nicht. Abstände und
Zählwerte stehen hier, Koordinaten nicht.

**Die Rechnung in der Cloud trifft den Roboter.** Mit der alten Regel des
Einparkens und einem eigenen Weg auf dem Raster kommt für Labor nach Küche
wortgleich die Meldung aus K-6q heraus („0,75 m kein Platz zum Drehen
davor; 0,90 m breit genug ohne Einparken; 0,62 m kein Platz zum Drehen
davor“).

**Was die Karte zeigt:** Der Flur ist etwa 1,35 m breit. An seinem Ende
liegt die Badtür geradeaus. Die Küchentür liegt seitlich am Ende einer
kurzen Nische von der Breite der Tür: Wände auf beiden Seiten der Anfahrt,
davor ein freier Bereich des Flurs.

**Umgebaute Regel des Einparkens (10.34):** findet jetzt einen Parkpunkt
vor der Labortür (0,75 m, vorher keiner) und vor der Badtür. Vor der
Küchentür findet sie weiter keinen: Ihre gerade Strecke entlang der
geschätzten Achse streift in der Nische die Karte.

**Geht es überhaupt?** Suche im Raum der Lagen (vorwärts fahren, Bögen ab
0,3 m, Drehen auf der Stelle; frei ist eine Lage, wenn die Form nichts
berührt): Vom Fahrziel im Flur sind Küche und Bad erreichbar, auch mit dem
heutigen Haltebereich des Kollisionsmonitors (0,43 m nach vorn). Das
Schlafzimmer ist mit gepolsterter Kontur vorwärts nicht erreichbar (wie
10.24). Der gefundene Weg in die Küche ist ein Linksbogen, der auf der
Türlinie endet, ohne Halt.

**Regel für den Haltepunkt** (`robot_navigation/haltepunkt.py`, ohne ROS):
prüft Stehen (gepolsterte Kontur, nicht die 0,50 m des Fahrziels),
Durchfahrt voraus, gerade Strecke bis 0,50 m hinter die Engstelle, seitliches
Spiel und aus welchen Richtungen Amadeus ankommen und sich zur Durchfahrt
drehen kann (dieselbe Prüfung wie Einparken und Knoten, mit Haltebereich
und Rand). `einrasten` rückt einen grob gesetzten Punkt in die Mitte und
richtet den Blick aus. An der Karte:

| | Küche | Bad |
|---|---|---|
| grob getippter Punkt (einige cm daneben, wenige Grad schief) | „streift“ | „streift“ |
| nach dem Einrasten | „gut“ | „gut“ |
| seitliches Spiel auf der Karte | 4 cm je Seite | 4 bis 5 cm je Seite |
| Zone „gut“ auf der Türlinie | 0,80 bis 1,30 m vor der Mitte der Engstelle | weit in den Flur hinein |
| näher an der Tür | nur ausgerichtet (kein Platz zum Drehen) | – |
| Ankunft mit Blick nach links gedreht | bis 150 Grad | bis 180 Grad |
| Ankunft mit Blick nach rechts gedreht | bis 65 Grad, und nur 1,05 bis 1,30 m vor der Mitte | bis 180 Grad |

**Folgerungen (Agent):**

1. Der Haltepunkt trägt: Auf der Türlinie gibt es vor beiden Türen eine
   Zone, in der Amadeus steht, sich drehen und gerade hindurchfahren kann,
   auch mit dem heutigen Haltebereich. Die alte Regel suchte dort nicht.
2. Ohne Einrasten geht es nicht. Das Spiel beträgt auf der Karte wenige
   Zentimeter (die Türen sind dort 0,61 bis 0,62 m breit, gemessen 0,68 m);
   ein Finger auf dem Telefon trifft das nicht.
3. Vor der Küche kommt es auf die Ankunftsrichtung an. Den Flur entlang
   kommt Amadeus mit dem Blick gut 80 Grad nach rechts gedreht an; frei
   sind höchstens 65 Grad. Halt und Drehung aus dieser Richtung gehen dort
   also nicht (eine Wandecke gegenüber gerät in den Haltebereich), wohl aber
   eine schräge Anfahrt aus dem freien Bereich des Flurs oder der Bogen
   ohne Halt. Das muss die Fahrt zum Haltepunkt können: die Ankunft aus dem
   freien Winkelbereich wählen, sonst im Bogen ankommen. Ein allgemeiner
   Fall (Tür in einer Nische), kein Wert dieser Wohnung.
4. Die Zieltoleranz des Reglers (0,15 m) ist gröber als das Spiel. Ob die
   gerade Strecke von 0,8 bis 1,3 m vor der Tür reicht, damit der Regler auf
   die Linie findet, ist nicht gemessen.

**Nicht geprüft:** jede Fahrt. Die Simulation kann noch keine Welt aus
einem Raster bauen; Knoten, Ablage und App für den Haltepunkt gibt es noch
nicht.

### 2.40 Haltepunkt, Einparken und Zurücksetzen auf der Karte der Laborwohnung (Simulation, 19.12.2026)

Ausführlich im [Prüfbericht Laborwohnung](PRUEFBERICHT_LABORWOHNUNG.md); hier
das Wichtigste. Gefahren in der Simulation auf der gespeicherten Karte
(RasterWelt, Wände 2 cm zurückgesetzt), 103 gültige Fahrten, dazu 40 auf zwei
erfundenen Grundrissen; keine Berührung.

**Gemessen:**

- **Die Simulation trifft den Roboter:** Küche und Bad scheitern meist, an
  denselben Stellen und mit denselben Meldungen wie in K-6q („collision
  ahead“, „Planer fand keinen Weg“, Einparken nie vor diesen Türen,
  Zurücksetzen fast nie zugelassen); Labor und Wohnzimmer gelingen immer.
- **Küche und Bad, 8 Fahrten je Variante:** heute 2, Einparken 1,
  Zurücksetzen 1, Haltepunkte 1, Kombinationen je 1 von 4. Labor und
  Wohnzimmer je 4 von 4.
- **Haltepunkt:** Für alle zehn engen Stellen (je Richtung) gibt es einen
  guten Vorschlag, sieben sind aus jeder Richtung anfahrbar. Am Haltepunkt
  steht Amadeus genau (43 Ankünfte: seitlich Median 2,4 cm, höchstens
  6,2 cm; Blick Median 1,6°, höchstens 5°).
- **Warum Küche und Bad trotzdem scheitern:** Auf der geraden Linie bleiben
  der Kontur an der Küche 8,0 cm, am Bad 6,8 cm (Labor, Wohnzimmer 12 bis
  14,5 cm); beim Anfahren schwenkt Amadeus bis 9° aus und läuft bis 5,6 cm
  neben die Linie, dann hält der Regler („collision ahead“). In die Küche
  wird der Haltepunkt nie freigegeben: Vor der Nische ist nirgends Platz
  für den Drehkreis mit Haltebereich (0,43 statt 0,53 m); ohne den
  Haltebereich beim Drehen wäre er aus jeder Richtung anfahrbar.
- **Zurücksetzen:** 29 Anfragen, eine Rückfahrt (0,19 m gerade, sauber).
- **Gegenprobe:** Auf zwei erfundenen Grundrissen kam Amadeus mit Einparken
  allein 9- von 11-mal an, mit Haltepunkten an allen engen Stellen 5- von
  12-mal. Haltepunkte vor Durchgängen, die er ohnehin schafft, führten ihn in
  Ecken.
- **Drei Fehler im neuen Code**, erst in der Fahrt sichtbar, behoben mit
  Tests: Einfahrt nah am Start (`0a786d6`), Blickrichtung über π (`d67e565`),
  Neuplanung während „gerade hindurch“ schickte Amadeus zurück zum Parkpunkt
  oder Haltepunkt (`f562a77`, betrifft jedes Einparken).

**Folgerungen (Agent):**

1. Der Haltepunkt ist richtig gebaut und allgemein, aber ein gezieltes
   Werkzeug: nur an Stellen, die sonst scheitern, und nur, wo die gerade
   Linie genug Luft hat (in der Simulation um 12 cm je Seite). Die App soll
   das vor dem Speichern zeigen.
2. Für Küche und Bad dieser Wohnung liegt der Hebel in der Schutzkette: der
   Haltebereich beim Drehen (Weg B „Annäherung“, 10.23) und die
   Kollisionsprüfung des Reglers in der geraden Durchfahrt. Eigene
   Entscheidung, eigener Commit, eigene Prüfung; die Simulation auf dieser
   Karte ist dafür der Prüfstand.
3. Befund 3 gehört vor der nächsten Fahrt mit Einparken auf den Jetson.

**Nicht geprüft:** am Roboter; die App für den Haltepunkt; „Annäherung“ im
Kollisionsmonitor; ob die Badecke in Wirklichkeit so eng ist wie auf der
Karte.

### 2.41 Angelernte Durchfahrt, Stufe D-1: Fahren auf einem vorgefahrenen Weg (Simulation, 19.12.2026)

Entwurf: [ENTWURF_DURCHFAHRT.md](ENTWURF_DURCHFAHRT.md). Gebaut ist das Fahren
auf einem angelernten Weg (Regel, Ablage je Karte, Etappen im Knoten, eigener
Regler „Durchfahrt“ mit 0,05 m/s und 0,20 m Vorausblick). **Kein Schutz ist
geändert:** dieselbe Kollisionsprüfung des Reglers, dasselbe Fahrtor,
derselbe Kollisionsmonitor. Die Lehrfahrt fuhr in der Simulation ein
Rechenverfahren vor (Lehrer 1: ein glatter Bogen; Lehrer 2: Bogen, dann
gerade und mittig durch die Engstelle); eine Aufnahme von Christopher gibt es
noch nicht. 35 gültige Fahrten, keine Berührung (kleinster Abstand 4,9 cm).

**Gemessen auf der Karte der Laborwohnung** (je Richtung, zwei Rauschmuster,
zwei Lehrer):

| | vorher (heute, 2.40) | mit angelernter Durchfahrt |
|---|---|---|
| Küche (hinein und hinaus) | 1 von 4 | **7 von 8** |
| Bad (hinein und hinaus) | 1 von 4 | 1 von 8 |
| Labor, Wohnzimmer (keine Durchfahrt angelernt) | 4 von 4 | 6 von 7 |

- **Küche:** In den sieben Fahrten hielt der Kollisionsmonitor nie; der
  Regler meldete 2- bis 112-mal „collision ahead“ und fuhr weiter. Der Bogen
  beginnt dort, wo Platz ist; das Drehen vor der Nische entfällt. Eine Fahrt
  blieb nach 0,9 m stehen (Standort 3 bis 5 cm daneben, Körper 5,6 cm vor
  der Wand).
- **Bad:** Der angelernte Weg hat dort 5,5 cm (Lehrer 1) bzw. 6,8 cm (Lehrer
  2, mehr geht nicht) Luft. Nach 0,4 bis 0,8 m hält der Regler („collision
  ahead“, bis 144-mal) oder der Kollisionsmonitor. Einmal kam Amadeus hinein.
  Hinaus scheitert zweimal schon die Ankunft am Anfang (im Bad ist dafür zu
  wenig Platz).
- **Spurtreue:** Auf 15 angelernten Etappen lag Amadeus im Mittel (Median je
  Fahrt) 0,1 bis 3,5 cm neben dem Weg, höchstens 6,2 cm. Am Anfang steht er
  bis 6 cm daneben (Zieltoleranz der Anfahrt) und läuft dann auf die Linie.
- **Der größte Fehler ist der Standort, nicht das Lenken:** Die
  Lokalisierung lag in diesen Fahrten im Mittel 1,4 bis 3,2 cm neben der
  Wahrheit, höchstens 5,4 cm. Auf den erfundenen Grundrissen waren es bis
  8,0 cm im Mittel und 11,5 cm höchstens.
- **Dauer:** rund 100 s für Flur–Küche (heute 75 s, wenn es gelingt).

**Gegenprobe auf zwei erfundenen Grundrissen** (Durchfahrten nur an Türen
unter 0,75 m, 4 und 7 Lehrfahrten): 8 von 12 angekommen, mit Einparken allein
9 von 11. Auf dem einen Grundriss 6 von 6, auf dem anderen 2 von 6: Dreimal
meldete die Regel „Durchfahrt belegt“, obwohl nichts im Weg stand (Standort
7 bis 9 cm daneben, dann sieht eine Wand wie ein neues Hindernis aus),
einmal hielt der Kollisionsmonitor.

**Fehler im neuen Code, in den Tests gefunden und behoben:** Die
Standmeldung mit dem angelernten Weg brach die Planung ab.

**Folgerungen (Agent):**

1. Das Wiederholen eines vorgefahrenen Wegs funktioniert und löst in der
   Simulation die Küche, ohne einen Schutz zu ändern. Der Gewinn kommt vom
   Bogen ohne Halt vor der Nische, vom Schritttempo und vom kurzen
   Vorausblick.
2. Für das Bad reicht das nicht: Bei 5,5 bis 6,8 cm Luft hält der heutige
   Schutz. Dafür ist Stufe D-2 da.
3. **Die Führung am Laserbild vom Anlernen ist nötig, nicht nur „falls
   nötig“** (Entwurf Abschnitt 5): Der Standort der Lokalisierung ist mit 2
   bis 5 cm (erfunden bis 11 cm) zu ungenau für Stellen mit 6 bis 8 cm Luft,
   und die eigene Prüfung auf neue Hindernisse gibt falschen Alarm, sobald
   der Standort 7 cm daneben liegt. Korridorprüfung und Spurtreue aus D-2
   müssen sich auf das beziehen, was der Laser beim Anlernen sah, nicht auf
   die Karte.
4. Durchfahrten bleiben ein gezieltes Werkzeug (wie 2.40): nur an Stellen,
   die sonst scheitern.

**Nicht geprüft:** am Roboter; unter Humble (Wahl des Reglers im Baum); eine
echte Lehrfahrt von Hand (sie zittert mehr und ist weniger mittig als die
gerechnete); das Anlernen selbst (Aufnahme, App); wie genau die
Lokalisierung am Roboter ist.

### 2.42 Angelernte Durchfahrt, Stufe D-2a: Führung am Laserbild (Simulation, 19.12.2026)

Gebaut nach 2.41: Zu einer Durchfahrt gehört jetzt das **Laserbild** (was der
Laser beim Anlernen entlang des Wegs sah). In der Fahrt legt Amadeus den
Laser darauf, kennt so seinen Standort zum angelernten Weg und setzt den Weg
für den Regler danach (`laserbild.py`, Knoten `tuerweg_planer`). **Der
Schutz ist weiter unverändert.** In der Simulation erzeugt der Lehrer das
Laserbild; die Aufnahme beim Anlernen ist nicht gebaut. 28 gültige Fahrten,
keine Berührung (kleinster Abstand 4,5 cm).

**Gemessen auf der Karte der Laborwohnung** (je Richtung zwei Rauschmuster):

| | D-1 (ohne Führung) | D-2a, Lehrer 1 (Bogen) | D-2a, Lehrer 2 (Bogen, dann gerade und mittig) |
|---|---|---|---|
| Küche hinein | 3 von 4 | 0 von 2 | **2 von 2** |
| Küche hinaus | 4 von 4 | 2 von 2 | **2 von 2** |
| Bad hinein | 1 von 4 | 0 von 2 | **2 von 2** |
| Bad hinaus | 0 von 4 | 0 von 2 | 0 von 2 |

- **Die Führung wirkt:** Amadeus lag im Mittel (Median je Fahrt) 0,1 bis
  0,5 cm neben dem angelernten Weg (D-1: 0,1 bis 3,5 cm). Die Führung
  berichtigte den Standort im Mittel um 1,0 bis 3,8 cm, höchstens 5,3 cm; 96
  bis 100 % der Laserpunkte passten zum Laserbild. Der Weg wurde je Fahrt
  rund achtmal neu gesetzt.
- **Kein falscher Alarm mehr:** „Durchfahrt belegt“ 0-mal (D-1 auf erfundenen
  Grundrissen: 9-mal in drei Fahrten).
- **Jetzt entscheidet die Linie der Lehrfahrt:**
  - Lehrer 2 (im Freien einbiegen, dann gerade und mittig durch die
    Engstelle): Küche in beiden Richtungen und Bad hinein gelingen, in der
    Küche ohne ein einziges „collision ahead“ und ohne Halt des
    Kollisionsmonitors.
  - Lehrer 1 (ein Bogen bis in die Nische): Genau auf dieser Linie hält der
    Kollisionsmonitor in der Küche nach 0,73 m, mit dem Körper 10,1 cm vor
    der Wand (sein Haltebereich reicht 12 cm vor die Kontur). In D-1 kam
    Amadeus dort durch, weil er wegen des Standortfehlers eine andere Linie
    fuhr. Im Bad lässt diese Linie 5,5 cm; dort hält der Regler.
- **Bad hinaus** gelingt mit keinem Lehrer: Im Bad ist für Anfang und
  Ausrichten zu wenig Platz (einmal „Ankunft am Anfang nicht frei“, sonst
  Halt nach 0,65 bis 0,85 m).

**Gegenprobe auf zwei erfundenen Grundrissen** (dieselben Lehrfahrten wie in
2.41, jetzt mit Laserbild): 9 von 12 angekommen (D-1: 8 von 12; Einparken
allein: 9 von 11). Berichtigt wurden dort bis 8,4 cm. Von den drei
gescheiterten Fahrten hatte eine keine angelernte Durchfahrt auf dem Weg;
zwei endeten nach einem Halt von Regler oder Kollisionsmonitor.

**Nachgelesen in den Quellen von Nav2 Humble** (nicht am Roboter geprüft):
Der Baum kennt dort den Knoten zur Wahl des Reglers, und `FollowPath`
übernimmt einen Wechsel des Reglers während der Fahrt. Der Kollisionsmonitor
kennt die Aktion `approach` (mit der Kontur aus `footprint_topic`) und kann
ein Feld im Betrieb ein- und ausschalten (`<Feld>.enabled`).

**Folgerungen (Agent):**

1. Mit Führung am Laserbild und einer Lehrfahrt, die im Freien einbiegt und
   dann gerade und mittig durch die Engstelle geht, gelingen in der
   Simulation Küche (beide Richtungen) und Bad hinein, ohne einen Schutz zu
   ändern.
2. Ob ein angelernter Weg mit dem heutigen Schutz fahrbar ist, lässt sich aus
   Weg und Laserbild vorhersagen (liegt eine Wand im Haltebereich oder zu nah
   an der gepolsterten Kontur?). Das gehört in die Prüfung beim Anlernen,
   damit die App sagen kann: „hier würde Amadeus anhalten, gerader und
   mittiger fahren“.
3. Der Durchfahrtmodus des Schutzes (10.37) bleibt nötig für Stellen, an
   denen auch die beste Linie nicht reicht (Bad hinaus, Bögen dicht an
   Wänden). Technisch ist er unter Humble machbar; er ist nicht gebaut.
4. Die größte offene Frage ist jetzt die Wirklichkeit: ein echter Laser, eine
   von Hand gefahrene Lehrfahrt, die Lokalisierung am Roboter.

**Nicht geprüft:** am Roboter; mit einer echten Lehrfahrt und einem echten
Laserbild; Störfälle in der Durchfahrt (Mensch im Streifen, Tür anders als
beim Anlernen) nur im Knotentest, nicht in der Fahrt.

### 2.43 Anlernen vorbereitet: Aufnahme, Vorschau des Schutzes, Messung im Stand (19./20.12.2026)

Gebaut in der Cloud, am Roboter nichts gelaufen (10.38).

**Aufnahme (`durchfahrt_aufnahme`, Knoten):** Er hört zu, während ein Mensch
fährt: Lage auf der gespeicherten Karte (TF) und Laser. Drei Dienste
(beginnen, fertig, verwerfen), Stand als Thema. Bei „fertig“ bereitet er den
Weg auf, baut das Laserbild, prüft (2.41) und speichert zur Karte, wenn das
Urteil gut ist. **Er hat keinen Ausgang für Fahrbefehle** (im Test geprüft).
Er beginnt nur mit gebundener Karte, bekannter Lage, frischem Laser und
sicherem Standort (`/localization/ready`). War der Standort unterwegs einmal
nicht sicher oder fehlte die Lage länger als 1 s, speichert er nicht. Das
Laserbild nimmt er mit der Lage **zum Zeitstempel des Scans** auf: Im ersten
Test lagen Bildpunkte bis 38 cm neben der Wand, weil beim Drehen der Scan
mit der jetzigen statt der damaligen Lage verrechnet wurde.

**Vorschau des Schutzes (Stufe D-2b):** Aus Weg und Laserbild sagt die
Prüfung vorher, wo der heutige Schutz hielte: eine Wand im Haltebereich vor
Amadeus (Kollisionsmonitor) oder näher als Polster und ein Feld der
Kostenkarte an der Kontur (Regler, 4,5 cm). Gegen die acht gerechneten
Lehrfahrten aus 2.42 traf sie die Simulation: Bogen in die Nische der Küche
„Kollisionsmonitor nach 0,7 m“ (dort hielt er), Bad „Regler nach 0,6 bis
0,7 m“; für die geraden, mittigen Linien nichts. Bad hinaus sagt sie nicht
vorher (dort scheitert der enge Anfang, nicht der Weg).

**Messung im Stand (`tools/kartierung/laserbild_messen.py`):** Liest nur.
Aus den ersten Scans entsteht ein Laserbild der Stelle, jeder weitere Scan
wird darauf ausgerichtet. Amadeus steht, also ist jede Korrektur Zittern.
Dazu: Rauschen des Lasers je Strahl, Dauer eines Umlaufs, Rechenzeit,
Schwanken der Ortung auf der Karte und der Fangbereich (dieselben Scans mit
absichtlich falscher Schätzung). Ergebnis nur als Streuungen, ohne
Koordinaten.

**Befund beim Bauen (Grenze der Führung aus 2.42):** Mit einer Schätzung,
die bis 6 cm und 3° falsch ist, findet die Führung auf 1,5 mm zurück. Mit
13 cm und 6° rastet sie in einem erfundenen Flur rund 11 cm längs der
Flurwände falsch ein und meldet trotzdem „gilt“: Im Flur halten nur die
Türpfosten und der Raum dahinter die Richtung längs der Wände. In der Fahrt
fiele das in den meisten Fällen auf (der verschobene Weg läge im Türrahmen:
Streifen belegt, kein Weg), sicher ist das nicht. Festgehalten als Test, der
umschlägt, sobald es behoben ist. **Offen vor der ersten Fahrt (D-4):** die
Führung so ändern, dass sie in einer Richtung ohne Halt nicht berichtigt
oder nicht gilt.

**Nicht geprüft:** alles am Roboter (Build unter Humble, echter Laser,
echte Ortung, Rechenzeit am Jetson); ein Scan wird nicht nach der Bewegung
während seines Umlaufs entzerrt (bei 0,1 s Umlauf und langsamer Fahrt
wenige Millimeter, beim schnellen Drehen mehr); der Anlern-Start
(Fernbedienung mit Ortung auf der gespeicherten Karte) und der Teil in der
App sind nicht gebaut.

### 2.44 Anlern-Start gebaut, Anlernen in der Simulation geprüft (20.12.2026)

Auf Christophers Wunsch („baue jetzt schon den anlern-start“) vor K-6t
gebaut. Am Roboter nichts gelaufen.

**Der Start (`tools/kartierung/start_anlernen.sh`, `anlernen.launch.py`)**
setzt nur vorhandene Teile zusammen: die Basis der Raumfahrt, die
gespeicherte Fassung als Karte (App im Modus handkartierung, ohne
Fahrbefehle), die Ortung wie in der Raumfahrt (Stufe pruefen: die laufende
Lageprüfung entscheidet mit, ob der Standort sicher ist), die Fernbedienung
direkt an den Antrieb wie in der Kartiersitzung und die Aufnahme. **Kein
Nav2, kein Fahrtor, kein Kollisionsmonitor**: Wie in der Kartiersitzung ist
der Mensch mit der Fernbedienung die Sicherung. Der Schnellgang ist so
schnell wie der normale Gang (0,12 m/s; bis dahin ist die laufende
Lageprüfung aus den Raumfahrten belegt). Mit `--antrieb` startet er nur mit
der datierten Freigabe im Auftrag, dieselbe Regel wie die Raumfahrt.
Bedient wird die Aufnahme mit `tools/kartierung/anlernen.py` (`--zustand`,
`--beginnen --kennung …`, `--fertig`, `--verwerfen`, `--liste`); das
Werkzeug sendet nie Fahrbefehle. Die App-Bedienung fehlt noch.

**In der Simulation geprüft** (Karte der Laborwohnung, Weg vom Flur ins
Labor): Statt der Hand fuhr Nav2; ein gespielter Mensch begann die Aufnahme,
als Amadeus geradeaus losfuhr, und beendete sie bei der Ankunft. Die
Aufnahme lief mit der echten Ortung der Simulation (AMCL, Wächter Stufe
pruefen):

| | |
|---|---|
| Aufgenommen | 4,25 m, 351 Lagen, 41 Laserbilder, Standort durchgehend sicher |
| Urteil | gut (engste Stelle 10 cm laut Karte, engste Kurve 0,64 m), Vorschau des Schutzes ohne Halt |
| Weg neben der wahren Spur | Median 1,0 cm, höchstens 2,5 cm |
| Laserbild neben den Wänden der Karte | Median 1,5 cm, 95 % unter 4,2 cm (die Wände der Simulation stehen 2 cm zurück) |

Danach fuhr Amadeus in einem neuen Lauf (Einparken an) **selbst auf diesem
angelernten Weg**: angekommen, ohne Berührung, Führung am Laserbild mit
100 % passenden Punkten und Berichtigungen von 0,6 bis 1,9 cm; die wahre
Spur lag im Median 1,2 cm und höchstens 2,8 cm neben dem angelernten Weg.
Damit ist die Kette Anlernen → Speichern → Fahren einmal ganz durchlaufen.

Ein erster Versuch, bei dem die Aufnahme schon im Stand begann, endete mit
„Kurve zu eng (0,23 m)“: Nav2 drehte am Start fast auf der Stelle. Das ist
die gewollte Prüfung; ein Mensch beginnt die Aufnahme, wenn er geradeaus
losfährt.

**Nicht geprüft:** der Start selbst (braucht Geräte und Humble); eine echte
Handfahrt (Ruckeln, Stillstände, Korrekturen); die engen Türen beim
Anlernen; ob die laufende Lageprüfung bei der Handfahrt sicher bleibt; eine
Gegenprobe auf einem erfundenen Grundriss.

### 2.45 Versuch „Grenzen zurücknehmen“ auf der Karte der Laborwohnung (Simulation, 20.12.2026)

Anlass: Christopher nach dem dritten Versuch von K-6u (10.40). Versuch nur in
der Cloud, auf lokalen Arbeitsbäumen (nicht gepusht): dieselben acht Wege
wie in 2.40, je zwei Saaten (16 Fahrten je Variante).

| Variante | angekommen | Küche und Bad | Planer ohne Weg (Meldungen) | Regler „collision ahead“ | Berührung |
|---|---|---|---|---|---|
| heute (2.40, a) | 6 von 12 | 2 von 8 | 42 | 344 | 0 |
| Einparken (2.40, b) | 5 von 12 | 1 von 8 | 42 | 411 | 0 |
| WB1: „Annäherung“ statt Haltebereich | 8 von 14 | 1 von 8 | 26 | 255 | 0 |
| WB2: dazu Einparken, Drehkreis aus der gepolsterten Kontur | 8 von 16 | 0 von 8 | 26 | 475 | 0 |
| WB3: dazu Planer-Kreis 0,25 statt 0,28 m | **11 von 16** | **3 von 8** | **0** | 266 | 0 |
| WB4: dazu Zurücksetzen (Freikommen) | 11 von 16 | 3 von 8 | 0 | 356 | 0 |

(Bei a und b fuhr die zweite Saat nur Küche und Bad; WB1 hat zwei
ungültige Läufe: Start unter Last nicht bereit.)

- **Annäherung** (Kollisionsmonitor, Aktion `approach` mit der gepolsterten
  Kontur, 2 s voraus) lädt unter Jazzy und bremst; in der Simulation hielt
  der Monitor danach nie mehr an. Allein bringt sie in der Simulation nichts,
  weil dort niemand an einer Schwelle wegdriftet; am Roboter hielt der
  Haltebereich in K-6q siebenmal in der Tür (2.38).
- **Planer-Kreis 0,25 m** (halbe Breite plus Polster): Der Planer fand immer
  einen Weg, das Einparken fand wieder Parkpunkte (6 Etappen).
- **Was danach scheitert:** der Regler (prüft seine gepolsterte Kontur 2,5 s
  voraus und verweigert jede Bewegung, sobald das Polster ein Hindernis
  berührt, auch das Drehen) und zwei Regeln des Einparkens: „kein Platz zum
  Drehen davor (höchstens 0,43 m frei)“ bei 0,44 m Bedarf (gepolsterte
  Ecke plus 3 cm Laserrauschen) und „kein freier Punkt dahinter“ (der Punkt
  hinter der Tür muss außerhalb der Aufblähung von 0,45 m liegen).
- **Zurücksetzen, wie gebaut, fuhr nie:** 5 Anfragen, 0 Rückfahrten.

**Folgerungen (Agent):** Die Grenzen zurückzunehmen hilft, reicht aber
allein nicht. Was fehlt, ist das, was Christopher mit dem Controller tut:
an der Tür neu ansetzen (ein Stück zurück, zur Türmitte drehen, gerade
hindurch). Dazu die zwei Regeln des Einparkens aus der echten Kontur statt
aus Haltebereich und Aufblähung. Nicht geprüft: am Roboter; auf erfundenen
Grundrissen (Gegenprobe gegen Überanpassung).

### 2.46 Paket Annäherung gebaut und in der Simulation geprüft: Grenzen aus der Kontur, Mittellinie des Durchgangs (20.12.2026)

Anlass: Vorgabe 10.40 und der Versuch 2.45. Gebaut auf dem Branch, alles
nur mit dem Schalter `annaeherung` (Startargument `annaeherung:=true`,
`start_raumfahrt.sh --annaeherung`, nur zusammen mit `--einparken`;
Vorgabe aus, ohne ihn startet alles wie vorher). Drei Commits:

- **Teil 1 (2649b1f), Grenzen aus der Kontur:** Kollisionsmonitor
  `kollisionsmonitor_annaeherung.yaml`: Annäherung (Aktion `approach`) an
  der gepolsterten Kontur der lokalen Kostenkarte statt des Haltebereichs
  12 cm davor; dazu ein fester Rückhalt `StopKontur` (genau die gepolsterte
  Kontur, hält, falls die Kontur der Kostenkarte fehlt; nie früher als die
  Annäherung). Planer-Kreis 0,25 statt 0,28 m. Einparken mit Drehkreis und
  Punkt dahinter aus der gepolsterten Kontur; die gerade Strecke durch die
  Tür ist eine eigene Etappe mit dem Regler „Gerade“ (dreht schon ab 5,7°
  Abweichung auf der Stelle, statt im Bogen in die Zarge zu ziehen).
  `raumfahrt_pruefen.py --annaeherung` erwartet den Monitor mit Annäherung
  und zählt Laserpunkte in der gepolsterten Kontur (ab 3 hält die
  Annäherung jede Bewegung an: Grund).
- **Teil 2 (9217b37), Mittellinie des Durchgangs:** Die Achse durch die
  Tür ist die Mittellinie des ganzen Durchgangs, nicht die Mitte der
  engsten Stelle: der seitliche Versatz (Schritt 1 cm), bei dem die
  gepolsterte Kontur auf der ganzen geraden Strecke frei bleibt, mittig im
  freien Bereich. Bei der geraden Etappe misst der Knoten diese Linie mit
  dem Laser (Lücke zwischen den Laserpunkten im Durchgang), fährt zuerst
  über 20 cm auf sie und dann auf ihr hindurch; misst der Laser 2 cm
  anders, setzt er den Weg neu. Der Punkt hinter der Tür liegt dort, wo
  Amadeus sich wieder frei drehen kann (danach übernimmt der normale Regler
  und biegt ab).
- **Regler „Gerade“ ohne eigene Kollisionsprüfung (4cd398a, eigener
  Commit, Schutzbereich):** Nur dieser Regler, nur auf der geraden Strecke.
  Die Strecke prüfen weiter der Türweg-Knoten (zweimal je Sekunde gegen
  Karte und neue Hindernisse) und als letzte Instanz der Kollisionsmonitor
  (Annäherung, Rückhalt). FollowPath und Durchfahrt prüfen weiter selbst.

**Gemessen** (Simulation, Karte der Laborwohnung, dieselben acht Wege wie
2.40, Saaten 7 und 11; Starts, die unter Last nicht bereit wurden, einmal
wiederholt):

| Fassung | angekommen | Küche und Bad | Berührung |
|---|---|---|---|
| heute (2.40, a) | 6 von 12 | 2 von 8 | 0 |
| nur Einparken (2.40, b) | 5 von 12 | 1 von 8 | 0 |
| Teil 1 | 9 von 16 | 1 von 8 | 0 |
| Teil 1 und Zurücksetzen (Freikommen) | 9 von 16 | 1 von 8 | 0 |
| Teil 2, Regler „Gerade“ prüft noch selbst | 9 von 15 | 3 von 8 | 0 |
| Teil 2, „Gerade“ ohne eigene Prüfung | 14 von 16 | 6 von 8 | 0 |
| **Teil 2 vollständig** (dazu Punkt dahinter mit Platz) | **14 von 16** | **6 von 8** | **0** |

In der vollständigen Fassung kamen Küche hin und zurück 4 von 4, Flur →
Bad 2 von 2, Labor und Wohnzimmer 8 von 8 an. Offen ist allein **Bad →
Flur** (0 von 2).

**Was die Messung zeigte (Reihenfolge der Schritte):**

1. **Teil 1 allein** brachte Labor und Wohnzimmer auf 8 von 8 (Parkpunkt,
   Drehen, gerade hindurch), Küche und Bad nur auf 1 von 8. Dort hatte die
   gerade Strecke 1 bis 2 cm Spielraum: Die Achse lag in der Mitte der
   engsten Stelle, an der Küchentür ragt auf der Flurseite ein Wandstück
   6 cm näher an sie heran; die Ortung lag 2 bis 6 cm daneben (Median
   3 cm); nach dem Parken stand Amadeus bis 6 cm neben der Achse und fuhr
   parallel versetzt los.
2. **Mittellinie aus der Karte:** An drei der vier Durchfahrten durch
   Küchen- und Badtür lag die beste Linie 1 bis 2 cm neben der Mitte der
   engsten Stelle. Statt an fünf findet die Regel jetzt an allen acht Wegen
   einen Parkpunkt (statisch auf der Karte gerechnet).
3. **Mit dem Laser gemessen** wurde die Linie in 66 von 74 geraden Etappen
   (sonst galt die Karte).
4. **Der Regler brach trotzdem ab**, obwohl Amadeus mittig in der Tür stand
   (±1 cm, am Gehäuse 5,6 bis 6,8 cm frei): Er prüft die gepolsterte Kontur
   (+2 cm) gegen Felder von 2,5 cm aus dem verrauschten Laser. Ohne diese
   Prüfung im Regler „Gerade“: Küche und Bad von 3 auf 6 von 8, keine
   Berührung.
5. **Nach der Tür übernahm der normale Regler zu früh** (Heck noch neben
   dem Wandstück hinter der Küchentür) und brach ab. Seit der Punkt dahinter
   dort liegt, wo Amadeus sich frei drehen kann, kamen Küche hin und zurück
   immer an.
6. **Zurücksetzen** (Paket Freikommen) wurde in keiner Fahrt gebraucht
   (null Rückfahrten); darum ist kein Zurücksetzen unter Annäherung gebaut.
7. **Offen, Bad → Flur:** Amadeus steht im Bad mit dem Rücken zur Tür, gut
   1 m davor und 22 cm neben der Achse. Nach der Wende führt der kurze Weg
   zum Parkpunkt schräg auf die Wand neben der Tür zu („Ankunft am
   Parkpunkt nicht frei“); dann bleibt der Weg des Planers, und der normale
   Regler bricht in der Tür ab. Nächster Baustein wäre „Ansetzen von der
   Stelle“: auf der Stelle zur Linie drehen, auf sie fahren, gerade
   hindurch, ohne eigenen Parkpunkt.

**Erfundene Grundrisse (Familie G4, Saaten 5 und 10, je sechs Wege, Gegenprobe
gegen Überanpassung):** mit dem Schalter 10 von 12 angekommen, ohne ihn
(nur Einparken, dieselbe Fassung) 9 von 10 gültigen (zwei Starts unter Last
nicht bereit), beide ohne Berührung. Derselbe Weg scheitert in beiden
Fassungen (Saat 10, West → NordB, der Regler vor der Tür). Der zweite
Fehlschlag mit dem Schalter (Saat 10, West → SüdB) kam durch drei enge
Türen und endete 0,74 m vor dem Ziel, weil der Wächter die Ortung entzog,
nicht an einer Tür. Die Türen von G4 sind breiter (0,69 bis 0,78 m); der
Laser maß dort nie eine Linie (zu viel Spielraum für einen engen Gang), es
galt die Linie der Karte ohne Versatz. Das Paket verschlechtert dort
nichts.

**Nicht geprüft:** am Roboter; die Annäherung unter Humble (in der
Simulation läuft Jazzy; der Quelltext von Humble 1.1.20 ist gelesen, die
Datei für Humble geschrieben); wie viele Laserpunkte Amadeus selbst in der
gepolsterten Kontur erzeugt (Eigenkörper: ab 3 hielte die Annäherung jede
Bewegung an; zu messen mit `raumfahrt_pruefen.py --zustand --einparken
--annaeherung` im Stand).

### 2.47 Ergebnis K-6v (Jetson, 21.12.2026, mit Antrieb, Paket Annäherung)

Vier Läufe, 31 Raumfahrten, **4 angekommen** (Labor 2, Küche 1, Flur 1),
keine Berührung gemeldet. Neu gegenüber K-6u: Amadeus fuhr erstmals mit dem
Paket Annäherung selbst **durch die Küchentür hin und zurück** (Lauf 3; 19
gerade Etappen, davon 14 auf der mit dem Laser gemessenen Linie; der
Kollisionsmonitor bremste 7-mal). Christopher dazu: „wow er ist durch die
Küchentür und hat sich dabei selber nachgeregelt nachdem er auf der
türleiste gedriftet ist, sehr gutes ergebniss“. An dieser Durchfahrt wird
nichts geändert (10.42).

Die anderen Fahrten scheiterten nicht an Türen, sondern an drei Dingen, die
Amadeus anhalten und danach nicht wieder losfahren lassen:

| Ursache | Fahrten | Was belegt ist |
|---|---|---|
| **A. Radsensoren:** Die Sensorprüfung des Fahrtors hält an, das Tor bleibt für den Rest der Fahrt zu; beim dritten Mal bis zum Neustart | etwa 13 | gemessen: Der Antrieb meldete seine Radsensoren durchgehend gesund, aber im Fahrtor war die letzte Radmessung älter als 0,18 s (sie kommt alle 60 ms). Verriegelt in Lauf 1, 2 und 4 (`wheel_recovery_attempt_limit`). |
| **B. „Hindernis voraus“ obwohl frei** (Lauf 3, nach den Küchenfahrten) | 10 | gemessen: 309-mal „collision ahead“, dabei 0 Laserpunkte in der gepolsterten Kontur. Vermutet, nicht belegt: alte Marken in der lokalen Kostenkarte im Bereich hinter dem Mast, den der Laser nie sieht und deshalb nie löscht. |
| **C. Angelernte Durchfahrt** `labor_hinaus` (K-6u) | 2 bis 3 (Lauf 1) | gemessen in Fahrt 2: Nach einer Person im Weg wuchs die Abweichung zwischen Laserbild und Standort binnen 8 s von 1 auf 25 cm, während die Räder nichts Seitliches meldeten. Ab 25 cm verweigert der angelernte Weg („Berichtigung zu groß; kein Weg“). Sehr wahrscheinlich drehten die Räder, während Amadeus stand. |

Dazu zwei Verluste des Standorts: Lauf 1 (+491 s, „ohne Fahrbefehl
bewegt“, nach 33 s selbst wiedergefunden) und der erste Start vor Lauf 4
(Laserbild im Stand nicht eindeutig, Bestenabstand 1,11 statt 1,15, fünf
Ablehnungen, „braucht Hilfe“).

**Warum die Radmessung zu spät kam.** Der Verdacht von Christopher („CPU
Last zu Hoch oder timings zu streng“) passt zu den Zahlen; beides zusammen:
Last meist 9 bis 16 auf 6 Kernen, der Regler hatte Lücken bis 0,93 und
einmal 3,15 s, und die Frist lässt nur drei Messungen Luft. Zwei Verbraucher
fanden sich im eigenen Code: Die Lageprüfung rechnete in Fenstern 347 ms,
alle 0,5 s (bis etwa 70 % eines Kerns), und der mission_manager sendete
seinen ganzen Status bis zu 100-mal je Sekunde. Ein einziges Mal antwortete
ein Motor wirklich nicht (Lauf 2).

**Dabei gefunden, sicherheitsrelevant:** Antwortete ein Motor auf den
Stopp-Befehl nicht, sendete base_hardware ihn nicht noch einmal; der ESS23
dreht dann mit dem letzten Sollwert weiter. Behoben (13fbe97, ohne
Schalter): Der Stopp wird wiederholt, bis beide Motoren ihn bestätigt haben.

Die Auswertung von Lauf 3 brach mit einem Fehler im Werkzeug ab (behoben,
Auswertung 11); die Aufzeichnung (612 MB) liegt am Jetson und wird mit K-6w
zuerst ausgewertet.

### 2.48 Selbstheilung, Weiterfahren und eigene Standortsuche in der Simulation (22.12.2026)

Die Simulation schaltete die Sensorprüfung des Fahrtors bisher ab; die
Ursache A aus K-6v (2.47) konnte sie deshalb nicht zeigen. Jetzt spielt sie
die ganze Sensorkette nach (`tools/simulation/README_RAUMFAHRT.md`), mit
Aussetzern der Radmessung, einem NOT-AUS am Gerät und alten Marken im blinden
Bereich hinter dem Mast. Alle Fahrten mit Einparken und Annäherung wie in
K-6v; „neu“ heißt dazu `--sensorheilung --weiterfahren --wiederfinden selbst
--heck-bestaetigt`.

**Je Störung eine Fahrt** (erfundener Grundriss G1, Endstand nach beiden
Gegenprüfungen, alle 15 wie vorab festgelegt):

| Störung | mit den Schaltern von K-6v | neu |
|---|---|---|
| Radmessung setzt aus | ein Aussetzer von 0,4 s: Tor bleibt zu, Fahrt endet nach 26 s | vier Aussetzer, 13 s Halt zusammen; angekommen nach 199 s durch zwei enge Türen |
| Person geht voraus und bleibt 25 s stehen | – | Nav2 wartet selbst, fährt weiter, angekommen nach 113 s |
| Tür 45 s versperrt | Fahrt endet nach 44 s („Weg versperrt …“) | wartet, fährt nach dem Freiwerden weiter, angekommen nach 117 s |
| alte Marken hinter dem Mast | Fahrt endet nach 5 s, 31-mal „collision ahead“, „Controller patience exceeded“: genau das Bild aus Lauf 3 | dieselben 31 Meldungen, dann Marken gelöscht, angekommen nach 93 s |
| Startplatz nicht eindeutig | „braucht Hilfe“ (so in K-6v vor Lauf 4) | dreht sich um 91°, Standort 38 s nach dem Start gefunden, Raumfahrt angekommen |
| von Hand versetzt | – | bemerkt es, sucht, dreht sich um 91°, findet sich nach 35 s, der nächste Auftrag kommt an |
| Tür bleibt zu | – | wartet siebenmal, endet nach 3 min ohne Fortschritt mit Klartext |
| NOT-AUS am Gerät (Motoren 6 s stumm) | – | Fahrt beendet, danach keine Bewegung bis zum neuen Auftrag |
| NOT-AUS in der App bzw. „Fahrt abbrechen“, während er wartet | – | Fahrt beendet, nichts fährt mehr |
| NOT-AUS im Stand, gelöst, dann von Hand versetzt | – | merkt, dass sein Standort nicht mehr stimmt, sucht nur im Stand; 72 s lang keine Bewegung (bis zum Ende der Beobachtung) |
| „Fahrt abbrechen“, während er sich umsieht | – | hält nach 49° an und bewegt sich nicht mehr; 7 s später findet er sich im Stand |

**Dabei gefunden und behoben (4e0f146):** Beim nicht eindeutigen Start stand
Amadeus zuerst („Drehen blockiert“). Nav2 schaltet seine Knoten nacheinander
ein, und der Planer wartet auf den ersten Standort; der Glätter kam danach
und war noch aus. Mit der Stufe `selbst` wird er jetzt zuerst eingeschaltet.
Am Roboter wäre es genauso gewesen (Nav2 1.1.20 wartet ohne Frist).

**Vergleich mit zufälligen Aussetzern** (alle 15 bis 45 s eine Lücke von 0,25
bis 0,9 s in der Radmessung, zwei Saaten; je Strecke eine Fahrt; „Halte“
zählt die Halte der Sensorprüfung):

Karte der Laborwohnung:

| Strecke (Saat) | Schalter von K-6v | mit den neuen Schaltern |
|---|---|---|
| Bad → Flur (s7) | nicht 27 s, 1 Halt | angekommen 162 s, 5 Halte |
| Flur → Bad (s7) | nicht 48 s, 1 Halt | angekommen 68 s, 2 Halte |
| Flur → Küche (s7) | nicht 18 s, 2 Halte | angekommen 97 s, 3 Halte |
| Flur → Labor (s7) | nicht 14 s, 1 Halt | angekommen 118 s, 3 Halte |
| Flur → Wohnzimmer (s7) | nicht 44 s, 1 Halt | angekommen 215 s, 8 Halte * |
| Küche → Flur (s7) | nicht 46 s, 1 Halt | angekommen 114 s, 3 Halte |
| Labor → Flur (s7) | nicht 48 s, 1 Halt | angekommen 129 s, 4 Halte |
| Wohnzimmer → Flur (s7) | nicht 26 s, 1 Halt | angekommen 178 s, 6 Halte |
| Bad → Flur (s11) | nicht 34 s, 1 Halt | angekommen 219 s, 7 Halte |
| Flur → Bad (s11) | nicht 47 s, 1 Halt | angekommen 66 s, 1 Halt |
| Flur → Küche (s11) | nicht 53 s, 1 Halt | angekommen 93 s, 2 Halte |
| Flur → Labor (s11) | nicht 33 s, 1 Halt | angekommen 138 s, 6 Halte |
| Flur → Wohnzimmer (s11) | nicht 39 s, 1 Halt | angekommen 198 s, 6 Halte |
| Küche → Flur (s11) | nicht 36 s, 1 Halt | angekommen 101 s, 3 Halte |
| Labor → Flur (s11) | nicht 47 s, 1 Halt | angekommen 121 s, 4 Halte |
| Wohnzimmer → Flur (s11) | nicht 45 s, 1 Halt | angekommen 173 s, 5 Halte |

Erfundene Grundrisse (Familie G4 mit Engstellen):

| Strecke (Saat) | Schalter von K-6v | mit den neuen Schaltern |
|---|---|---|
| Nord A → West (s5) | nicht 38 s, 2 Halte | angekommen 157 s, 9 Halte |
| Nord B → Süd A (s5) | nicht 45 s, 3 Halte | angekommen 179 s, 8 Halte |
| Ost → Nord A (s5) | nicht 30 s, 3 Halte | angekommen 230 s, 11 Halte |
| Süd A → Ost (s5) | nicht 41 s, 2 Halte | angekommen 178 s, 6 Halte |
| West → Nord B (s5) | nicht 50 s, 2 Halte | angekommen 166 s, 7 Halte |
| West → Süd B (s5) | nicht 29 s, 2 Halte | angekommen 161 s, 8 Halte |
| Nord A → West (s10) | nicht 37 s, 1 Halt | angekommen 171 s, 7 Halte |
| Nord B → Süd A (s10) | nicht 28 s, 1 Halt | angekommen 168 s, 6 Halte |
| Ost → Nord A (s10) | nicht 17 s, 3 Halte * | angekommen 206 s, 11 Halte |
| Süd A → Ost (s10) | nicht 41 s, 2 Halte | angekommen 262 s, 16 Halte |
| West → Nord B (s10) | nicht 47 s, 3 Halte | angekommen 213 s, 9 Halte |
| West → Süd B (s10) | nicht 39 s, 1 Halt | angekommen 203 s, 7 Halte |

Mit den Schaltern von K-6v kam keine der 28 Fahrten an, mit den neuen alle 28
(Karte der Laborwohnung 16, erfundene Grundrisse 12). Die Sensorprüfung hielt
dabei 173-mal an, heilte jedes Mal und verriegelte nie; 19-mal wartete eine
Raumfahrt und versuchte es neu. Keine Berührung; kleinster Abstand 4,5 cm
(Karte) und 6,4 cm (erfunden). Am Ende stand er höchstens 17 cm neben dem
Fahrziel. Den Standort verlor er in diesen Fahrten nie, die eigene
Standortsuche zeigen nur die gezielten Fahrten oben. Zwei Fahrten sind
wiederholt (mit * markiert): Beim ersten Mal kam der Prüfstand nicht hoch,
weil AMCL dem Lifecycle-Manager beim Start unter Last nicht binnen 2 s
antwortete (so in 3 von 169 Starten).

**Bad → Flur gelingt jetzt auch**, beide Male erst nach fünf bis sieben
selbständigen Anläufen (162 und 219 s). Der Weg zum Parkpunkt führt dort sehr
dicht an die Wand neben der Tür (2.46, Punkt 7). In den zwei Reihen davor
scheiterte es drei von vier Mal; es bleibt die schwächste Strecke.

**In der Reihe davor gefunden und behoben:** Nach Küche → Flur pendelte
Amadeus einmal fünf Minuten lang 16 cm vor dem Ziel um die Zielrichtung.
- *Simulation (49e431f):* Der Regler von Jazzy rastet am Ziel ein, der von
  Humble 1.1.20 auf dem Roboter nicht. Jetzt verhält er sich wie am Roboter;
  alle 28 Fahrten mit den neuen Schaltern sind danach neu gefahren. Die
  Fahrten mit den Schaltern von K-6v sind älter; sie enden alle mindestens
  1,1 m vor dem Ziel, dort wirkt der Unterschied nicht.
- *Produkt (55ef6ca):* Solange Nav2 selbst fuhr, galt die Grenze „3 min ohne
  Fortschritt“ nicht. Jetzt endet auch so eine Fahrt mit Klartext.

**Einzelne Programme angehalten** (kein Rechnen für 0,4 bis 2,5 s, mitten in
der Fahrt: Wächter, Fahrtor, Missionsdienst, Lokalisierer, Glätter): alle
drei Fahrten kamen an. Keine der 14 Pausen galt als Schieben oder als stumme
Motoren; zweimal gab Nav2 kurz auf, er wartete etwa 4 s und fuhr weiter.

**Gesehen, nicht geändert:** Fällt ein Auftrag genau auf eine ausgesetzte
Lageprüfung (etwa jede hundertste Probe), lehnt der Missionsdienst ihn ab;
noch einmal antippen genügt (so in einer Fahrt der Reihe davor).

**Was die Simulation nicht zeigt:** warum die Radmessung am Jetson zu spät
kommt (Last), wie stark die Türleiste ihn versetzt, niedrige Gegenstände und
die Selbstheilung des Antriebsknotens. Die Aussetzer sind häufiger als am
Roboter gewählt (dort etwa drei je Lauf).

### 2.49 Ergebnis K-6w (Jetson, 22./23.12.2026, mit Antrieb): Selbstheilung trägt, die Küchentür scheitert vor der Tür

Zahlen und Wortlaut im
[Archiv](archiv/20261222-k6w-selbst-heilen-weiterfahren-suchen/); hier, was
daraus folgt. Deutungen sind als solche gekennzeichnet.

**15 Raumfahrten, 9 angekommen** (K-6v: 4 von 31), keine Berührung gemeldet.
Von den sechs übrigen brach Christopher eine auf freier Strecke ab; die
anderen fünf gehören zu drei Klemmen an der Küchentür. Labor und Wohnzimmer
gelangen 4 von 4.

**Was die neuen Schalter gebracht haben:** Die Sensorprüfung hielt viermal an
und heilte jedes Mal nach 1,1 s; keine Verriegelung (K-6v: in drei von vier
Läufen). Nach dem Verschieben von Hand fand Amadeus seinen Standort mit einer
eigenen Drehung wieder, nach einem Verlust in der Küchentür im Stand.

**Küchentür, alle Durchfahrten mit dem Paket Annäherung** (K-6v und K-6w):

| Lage | Fahrten | durch |
|---|---|---|
| eingeparkt, zuletzt auf der mit dem Laser gemessenen Linie | 6 (3 hinein, 3 hinaus) | 6 |
| eingeparkt, zuletzt auf der Linie der Karte | 2 (hinein) | 0 |
| nicht eingeparkt („Weg des Planers“) | 1 (hinein) | 0 |

**Wo er hing** (Lage aus Abstand zum Ziel, Blick und Laserabständen an der
gespeicherten Karte nachgerechnet, auf etwa 3 cm genau):

1. **Zweimal an derselben Stelle vor der Tür** (aus Wohnzimmer und Labor
   kommend): 33 cm nach dem Parkpunkt, die Achse noch 65 cm vor der Türmitte,
   vorn links an dem Wandstück vor der Tür, rechts gut 20 cm frei. Die Räder
   hatten die Schwelle noch nicht erreicht. **Die Schwelle war hier nicht die
   Ursache.**
2. **Einmal in der Tür** (aus dem Flur): Er parkte nicht ein, folgte dem Weg
   des Planers auf 1,3 cm genau und stand mit 2 und 5 cm Luft gerade in der
   Tür, geradeaus 2,3 m frei. Der normale Regler verweigerte jede Bewegung
   („collision ahead“). Warum die Regel nicht einparkte, steht nur im
   Protokoll am Jetson; auf der gespeicherten Karte parkt sie von dort immer
   ein. Möglich ist eine Person neben der Tür: Stand sie in der Nachrechnung
   höchstens 0,6 m neben dem Parkpunkt, fand die Regel in 5 von 11 Fällen
   „kein Platz zum Drehen davor“, und dann fährt der normale Regler.

**Ursache zu 1 (Fehler im eigenen Code).** Dass er zuletzt auf der Linie der
Karte fuhr, steht im Protokoll. Warum die Messung dort ausfiel, steht nicht
darin; nachgerechnet ist es und sehr wahrscheinlich: Die Mittellinie wird mit
dem Laser gemessen; misst er sie nicht, gilt die Linie der Karte. Die Regel
sucht die Wände nur in einem Fenster von 10 cm Spielraum neben der Linie der
Karte (`LASER_VERSATZ_MAX_M`) und verwirft die Messung, sobald ein **Rand**
der Lücke außerhalb liegt; gemeint war diese Grenze für die **Mitte**. Ist die
Tür breiter als auf der Karte (Christopher maß 68 cm, die Karte hat 62) und
liegt die Ortung ein paar Zentimeter daneben, fällt die Messung also gerade
dann weg, wenn sie gebraucht wird. Nachgerechnet an der Karte (Parkpunkt, 40
Proben je Feld):

| Ortung quer daneben | Tür wie Karte | je Seite 1 cm breiter | 2 cm | 3 cm |
|---|---|---|---|---|
| 0 cm | 100 % gemessen | 100 % | 100 % | 100 % |
| 3 cm | 100 % | 98 % | 80 % | 30 % |
| 4 cm | 98 % | 80 % | 30 % | 0 % |
| 5 cm | 80 % | 30 % | 0 % | 0 % |
| dieselben Felder, Fenster berichtigt | 100 % | 100 % | 100 % | 100 % |

Die Ortung lag in der Simulation beim Anfahren 4 bis 5 cm daneben, am Roboter
wichen gemessene Linie und Linie der Karte bis zu 7 cm voneinander ab. Auf
der Linie der Karte fährt er dann genau auf das Wandstück zu.

**Warum er nicht zurückgefahren ist:** Zurücksetzen war in K-6w nicht
eingeschaltet, und in den zwei Klemmen vor der Tür hätte es auch eingeschaltet
nicht gegriffen. (a) Nav2 darf in der Raumfahrt nur vorwärts fahren und
drehen; zurück kann nur das Paket Freikommen (Schalter `--freikommen`), das
mit Antrieb noch gesperrt ist. (b) Es verweigert die Rückfahrt, sobald vor ihm
etwas im alten Haltebereich (12 cm) liegt; dort lagen 28 bis 36 Laserpunkte.
(c) An das Paket Annäherung wurde es nicht angepasst, weil es in der
Simulation nie gebraucht wurde (2.46, Punkt 6); dort hatte kein Lauf die
Anfahrt aus Labor oder Wohnzimmer. „Weiterfahren“ wiederholt nur denselben Weg
von derselben Stelle, in den drei Klemmen zusammen 41-mal ohne einen
Zentimeter Bewegung.

Möglich wäre es gewesen: Nach der Karte war in allen drei Klemmen gerade
zurück mindestens 60 cm frei, nach 10 cm konnte er sich in den zwei Klemmen
vor der Tür wieder drehen; und 40 cm gerade zurück mit 2 mm Versatz hat er am
19.12.2026 am Boden gezeigt (K-6s). Zu beachten: In einer Klemme lagen 5
Laserpunkte in der gepolsterten Kontur; ab 3 hält der Kollisionsmonitor auch
das Zurücksetzen an.

**Was die Schwelle tut:** Sie versetzt ihn und lässt die Räder durchdrehen,
hat ihn an diesem Abend aber nicht festgesetzt. Beim Verlassen der Küche
(Lauf 2) stand er etwa 20 s an der Schwelle, während die Räder rund 35 cm Weg
zählten; darauf verlor er den Standort und fand ihn 29 cm weiter hinten
wieder. In drei der sechs gelungenen Durchfahrten lag die langsamste Stelle
dort, wo die Antriebsräder die Schwelle erreichen.

**Rechenmodell** (keine volle Simulation: echte Regeln für Messung und Weg,
vereinfachter Regler, Monitor und Nachlauf; Türen in Wirklichkeit je Seite 0
bis 3 cm weiter als auf der Karte; Ortung im Mittel um den genannten Wert quer
daneben). Anteil der Anfahrten, die hindurchkommen:

| Fassung | Küchentür, Ortung 2 cm | 4 cm | 6 cm | erfundene, gleich enge Türen, 4 cm |
|---|---|---|---|---|
| heute (K-6w) | 95 % | 73 % | 25 % | 72 % |
| heute und Zurücksetzen (höchstens 3-mal) | 98 % | 82 % | 35 % | 86 % |
| Messung berichtigt | 100 % | 100 % | 100 % | 100 % |

(Küchentür je 60 Anfahrten, erfunden 29.) Versetzt zusätzlich die Schwelle
Amadeus zufällig um einige Zentimeter und Grad (Annahme, am Roboter nicht
gemessen; Ortung 4 cm):

| Fassung | Schwelle 0 cm | 2 cm | 4 cm |
|---|---|---|---|
| heute (K-6w) | 73 % | 65 % | 53 % |
| Messung berichtigt | 100 % | 100 % | 88 % |

Am Roboter kamen bisher 3 von 5 eingeparkten Einfahrten durch; das passt zu
„heute“. Reihenfolge der Hebel im Modell: erst die Messung, dann die Schwelle.
**Zurücksetzen allein hilft wenig:** Er setzt zurück und fährt dieselbe falsche
Linie noch einmal. Es ist das Netz für alles, was dann noch schiefgeht (Klemme
in der Tür, etwas steht im Weg). Das Modell zeigt den Hebel, nicht die Quote am
Roboter: Durchdrehende Räder, die Anfahrt zum Parkpunkt und Fahrten ohne
Einparken enthält es nicht.

**Volle Simulation** (mit Nav2, Karte der Laborwohnung, erstmals die Anfahrten
Labor → Küche und Wohnzimmer → Küche): Hängen geblieben ist Amadeus dort nicht,
mit der heutigen Messung kamen 8 von 8 Anfahrten durch, mit der berichtigten 4
von 4 (Versuchsstand außerhalb des Repositorys), keine Berührung. Den Mechanismus
zeigt sie aber: Ist die Tür in der Simulation 68 cm breit und liegen die 6 cm
mehr auf einer Seite, springt die Linie mit der heutigen Regel dreimal
zwischen Karte (−2 cm) und Laser (−7 cm) hin und her, so wie im Protokoll des
Roboters; Amadeus schwenkt vor der Tür zwischen +8° und −15° und kommt mit
4,0 cm Luft durch. Mit der berichtigten Regel bleibt sie auf dem Laser (−6
bis −9 cm), er schwenkt dort höchstens 7° und hat 6,2 cm Luft (je eine Fahrt).
Die Fahrten zur Küche in 2.46 und 2.48 begannen alle am damaligen Fahrziel im
Flur, dicht vor der Tür.

**Folgerungen (Agent, nicht entschieden):**

1. Die Durchfahrt selbst ist gut; geändert werden sollte nur, was vor ihr
   geschieht: Messung berichtigen, erst mit gemessener Linie losfahren, in der
   Klemme zurücksetzen und neu ansetzen, und eine enge Tür nie mit dem
   normalen Regler.
2. Das Gummi auf der Schwelle ist sinnvoll gegen Versatz und Durchdrehen; die
   zwei Klemmen vor der Tür hätte es sicher nicht verhindert, für die dritte
   gibt es keinen Hinweis auf die Schwelle. Es muss über die ganze Breite und
   beide Kanten gehen, sonst greift ein Rad besser als das andere und dreht
   ihn. Für das Produkt darf es keine Voraussetzung sein (10.14).
3. Referenzfahrten erst danach, mit vorher festgelegter Grenze. 30 Durchfahrten
   ohne Fehlschlag belegen mit 95 % Sicherheit mindestens 90 %, 10 nur 74 %.
   Startpunkte mischen (Labor, Wohnzimmer, Flur): Der Fehler zeigte sich nur
   aus zwei Richtungen.

### 2.50 Türpaket: Nachrechnung und Simulation (Cloud, 23.12.2026, ohne Roboter)

Zum Paket aus 10.44. Am Roboter ist davon nichts gelaufen.

**Vorher nachgerechnet** (Rechenmodell aus 2.49; heutige Messung, Ortung 5 bis
6 cm daneben; je 22 bis 29 Anfahrten). Anteil der Anfahrten, die durchkommen:

| Zurücksetzen | Küchentür, zwei Reihen | erfundene Türen, zwei Reihen |
|---|---|---|
| keins | 21 %, 38 % | 59 %, 59 % |
| Flächenregel, Rand 8 mm, danach versetzt | 50 %, 79 % | 90 %, 82 % |

Wer zurücksetzt und dieselbe Linie noch einmal fährt, gewinnt kaum etwas (59 %
auf 59 bis 69 %); erst der Versatz hilft. Mit der berichtigten Messung kamen in
diesem Modell alle Anfahrten ohne Zurücksetzen durch; versetzt ihn die Schwelle
zusätzlich zufällig um etwa 4 cm, noch 76 % (erfunden) und 88 % (Küchentür), und
das Zurücksetzen änderte daran nichts.

**Volle Simulation** (Nav2, je Zeile eine Fahrt je Software, gleicher
Laserrausch-Startwert). Die Küchentür ist in der Welt 6 cm breiter als auf der
Karte (auf einer Seite). „Rutschen“ versetzt und dreht Amadeus an einer festen
Stelle, ohne dass die Räder es merken; wie weit er am Roboter rutscht, ist
nicht gemessen.

| Fahrt | Software K-6w | Türpaket |
|---|---|---|
| Labor → Küche, 6 cm / 4° vor der Tür | **nicht an**, 336 s, 3,5 cm | an, 237 s, 1,7 cm, 1-mal zurück |
| dasselbe, bis zu dreimal | **nicht an**, 347 s, 3,5 cm | an, 222 s, 2,7 cm, 1-mal zurück |
| Wohnzimmer → Küche, 6 cm / 4° vor der Tür | **nicht an**, 372 s, 3,5 cm | an, 256 s, 3,1 cm, 1-mal zurück |
| Flur → Küche, 4 cm / 4° in der Tür | an, 85 s, 2,7 cm | an, 90 s, 3,6 cm |
| dasselbe, rechts / links (zweiter Startwert) | an, 98 s, 2,3 cm / an, 180 s, 2,5 cm | an, 85 s, 3,1 cm / an, 96 s, 5,9 cm |
| dasselbe, rechts / links (dritter Startwert) | **nicht an**, 198 s, 3,5 cm / an, 100 s, 3,1 cm | an, 92 s, 3,1 cm / an, 99 s, 4,6 cm |
| Flur → Küche, 3 cm rechts / links | an, 96 s, 3,6 cm / **nicht an**, 214 s, 3,1 cm | an, 85 s, 3,5 cm / an, 87 s, 5,6 cm |
| Flur → Küche, 2 cm rechts / links | an, 101 s, 3,5 cm / an, 97 s, 3,5 cm | an, 103 s, 4,0 cm / an, 91 s, 4,0 cm |
| Küche → Flur, 5 cm / 4° vor der Tür | **nicht an**, 250 s, 4,5 cm | an, 107 s, 4,5 cm |
| Labor → Küche, ohne Rutschen | **nicht an**, 341 s, 2,7 cm | an, 212 s, 4,5 cm |
| Wohnzimmer → Küche, ohne | **nicht an**, 372 s, 3,5 cm | an, 244 s, 5,8 cm |
| Flur → Küche, ohne | an, 90 s, 5,3 cm | an, 87 s, 6,5 cm |
| Küche → Flur, ohne | an, 102 s, 6,2 cm | an, 107 s, 7,1 cm |
| erfundene Wohnung 1, West → Nord (5 cm / 4° vor jeder engen Tür) | an, 133 s, 5,1 cm | an, 129 s, 9,1 cm |
| erfundene Wohnung 1, Nord → Süd (5 cm / 4° vor jeder engen Tür) | **nicht an**, 352 s, 5,0 cm | **nicht an**, 212 s, 8,2 cm, 1-mal zurück |
| erfundene Wohnung 1, Süd → Ost (5 cm / 4° vor jeder engen Tür) | an, 151 s, 8,2 cm | an, 195 s, 6,5 cm |
| erfundene Wohnung 1, West → Süd (5 cm / 4° vor jeder engen Tür) | **nicht an**, 258 s, 5,3 cm | an, 128 s, 6,6 cm |
| erfundene Wohnung 2, West → Nord (5 cm / 4° vor jeder engen Tür) | an, 260 s, 3,9 cm | an, 183 s, 6,3 cm |
| erfundene Wohnung 2, Nord → Süd (5 cm / 4° vor jeder engen Tür) | an, 167 s, 4,6 cm | an, 168 s, 5,3 cm |
| erfundene Wohnung 2, Süd → Ost (5 cm / 4° vor jeder engen Tür) | **nicht an**, 222 s, 3,2 cm | an, 153 s, 5,3 cm |
| erfundene Wohnung 2, West → Süd (5 cm / 4° vor jeder engen Tür) | an, 148 s, 5,9 cm | an, 180 s, 6,4 cm |

„cm“ ist der kleinste Abstand des Gehäuses zu irgendetwas während der Fahrt.
**Angekommen: Software von K-6w 14 von 25, Türpaket 24 von 25; an der
Küchentür 9 von 17 gegen 17 von 17.** Eine zweite Reihe mit dem Türpaket ohne
den zweiten Rechenweg kam an der Küchentür ebenfalls 17-mal von 17 an. Keine
Berührung, in keinem Lauf. Dreimal klemmte er vor der Küchentür (zweimal aus
dem Labor, einmal aus dem Wohnzimmer), setzte jedes Mal von selbst 22 bis 23 cm
zurück (rund 13 s) und kam beim nächsten Anlauf durch.

**Die eine Fahrt, die nicht ankam** (Wohnung 1, Nord → Süd), ist eine der
Ausnahmen aus 10.44: Das Startzimmer ist vor der Tür nur 0,9 m breit, kein
Parkpunkt lässt dort Ankunft und Drehung zu, also fuhr der normale Regler
schräg auf die 0,66-m-Tür zu, setzte einmal zurück und kam dann nicht mehr
weiter. In der zweiten Reihe gelang dieselbe Fahrt. Dasselbe gilt in der
Laborwohnung für **Bad → Flur** (2.46, 2.48), nicht für die Küche.

**Der Fehler von K-6w steckt jetzt in der Simulation.** Aus Labor und
Wohnzimmer bleibt die Software von K-6w dort auch ohne Rutschen vor der
Küchentür hängen, wie am Roboter am 22.12.2026. Sonst sagte eine bestandene
Reihe wenig.

**Rutschen in der Tür, viele Durchgänge** (schnelles Rechenmodell mit den echten
Regeln, vereinfachtem Regler und Kollisionsmonitor; Tür 9 cm breiter als die
gepolsterte Kontur, je Feld 48 Fahrten an drei Stellen, beide Seiten). Anteil,
der ohne Zurücksetzen durchkommt:

| Lenken in der Tür | 2 cm | 3 cm | 4 cm | 5 cm |
|---|---|---|---|---|
| geradeaus halten (verworfen) | 88 % | 67 % | 35 % | 4 % |
| immer nur zur Mitte | 100 % | 92 % | 40 % | 6 % |
| **ab 1 cm doppelt gegen, soweit 1 cm Luft bleibt (gebaut)** | 100 % | 100 % | 96 % | 31 % |

5 cm sind die Grenze: Mehr Platz ist je Seite nicht da.

**Personen** (Flur → Küche; die Person ist plötzlich da und nach 40 bis 45 s
wieder weg). In allen fünf Fällen kam er danach an, ohne Berührung und ohne
einmal zurückzusetzen:

| Wo steht sie | was er tut | kleinster Abstand Gehäuse zur Person |
|---|---|---|
| in der Tür, bevor er losfährt | wartet vor der Tür | 61 cm |
| mitten in der Tür, er ist schon auf dem geraden Stück | hält sofort, wartet | 16 cm |
| an der Zarge, er ist schon auf dem geraden Stück | hält sofort, wartet | 23 cm |
| vor der Tür, 5,5 cm vor seinem Bug | hält sofort, wartet | 3 cm |
| neben der Anfahrt | fährt langsam vorbei | 7 cm |

**Was die Simulation am Paket geändert hat:**

1. **Nach dem Rutschen gilt der Laser, nicht die Karte.** Die Ortung lag danach
   6 bis 16 cm daneben. Die erste Fassung maß die Tür richtig und lehnte die
   Linie dann ab, weil sie nicht in die Tür der Karte passte; auch die Wände
   selbst sahen in der Kostenkarte wie ein neues Hindernis aus, und er wartete
   für immer.
2. **In der Tür sofort und kräftig gegenlenken.** Bei 4 cm Rutschen mitten in
   der Tür blieben die ersten Fassungen hängen, die Software von K-6w kam durch:
   Sie hielt den Weg durch einen Fehler dauernd für versperrt, setzte ihn alle
   0,6 s neu und zielte dabei abwechselnd auf die Linie der Karte; das lenkte
   zufällig in die richtige Richtung (in zwei der neun Fahrten mit Rutschen in
   der Tür hing sie trotzdem).
3. **Aus einer Klemme mitten in der Tür hilft Zurücksetzen nicht.** Dort steht er
   wenige Millimeter neben der Grenze, kommt 16 bis 22 cm zurück und ist noch
   zwischen den Zargen; das Laserrauschen (1 cm) hält ihn fest. Um frei zu
   drehen, müsste er fast 50 cm zurück. **Gegen Rutschen in der Tür hilft das
   Gummi, nicht das Zurücksetzen.** Vor der Tür hilft es (Labor → Küche).
4. **Er wartete am Start für immer.** In beiden erfundenen Wohnungen fand der
   Planer von Nav2 von einer Stelle aus nie einen Weg, 23-mal nacheinander.
   Jetzt fragt der Türplaner sofort den zweiten Rechenweg (10.44); damit kam er
   dort an.

**Eine ganze Runde in einem Start (nachgeholt am 23.12.2026, abends).** Bis
dahin war jede Fahrt einzeln gestartet. Für K-6x fuhr die Simulation die Runde
des Auftrags am Stück: sechs Fahrten, bei jeder Durchfahrt 2 cm / 2° Rutschen an
der Schwelle, dazu zweimal 6 cm / 4° vor der Küchentür. Alle kamen an, aber
Küche → Labor stand gleich hinter der Küchentür zwei Minuten lang still. Neunmal
verweigerte der normale Regler dort („collision ahead“): Er hatte zu früh
übernommen (10.44). In meinen Einzelfahrten kam diese Strecke nicht vor; hinaus
aus der Küche ging es in drei von sechs Fahrten so, 15 bis 128 s lang.

| Fahrt der Runde | vorher | nach der Behebung |
|---|---|---|
| Labor → Küche | 226 s, 1-mal zurück | 237 s, 1-mal zurück |
| Küche → Wohnzimmer | 248 s | 290 s |
| Wohnzimmer → Küche | 260 s | 262 s |
| Küche → Flur | 106 s, davon 15 s verweigert | 101 s |
| Flur → Küche | 100 s | 90 s |
| Küche → Labor | 298 s, davon 128 s verweigert, 10 Anläufe | 186 s |

Dazu eine zweite Reihe, dreimal Flur → Küche und zurück mit 3 cm Rutschen: 6 von
6 in 88 bis 102 s. Zusammen 16 enge Türen, keine Weigerung, kein Warten, keine
Berührung, kleinster Abstand 2,7 cm. Die erste Fassung der Behebung (gerade
weiter, aber mit neuer Messung) war schlechter: Er drehte hinter der Tür bis zu
90 s hin und her. **Lehre:** Was am Roboter als Reihe läuft, auch hier als Reihe
fahren.

In den erfundenen Wohnungen kam der behobene Stand 7 von 8 Mal an, wie vorher,
ohne Berührung (kleinster Abstand 4,3 cm). Nord → Süd in Wohnung 1 scheiterte
wieder am zu schmalen Startzimmer. Süd → Ost kam an, brauchte aber 389 statt
193 s. **Offen:** Vor der dritten Tür (0,72 m) fand er unterwegs keinen freien
Parkpunkt, nahm den normalen Weg und stand davor drei Minuten; dieselbe Meldung
gab es schon in einer Reihe ohne diese Änderung. Das betrifft Türen von 0,72 bis
0,80 m, in der Laborwohnung also Labor und Wohnzimmer; dort trat es in keiner
der Runden auf.

**Grenzen:** Rutschen ist angenommen, nicht gemessen. Durchdrehende Räder im
Stand und gehende Personen zeigt die Simulation nicht (eine Person steht
plötzlich da und ist plötzlich weg). Je Fall eine oder wenige Fahrten; das sind
Belege für den Ablauf, keine Quoten. Der Rechner in der Cloud war überlastet:
In drei Läufen sendete das Fahrtor einzelne Befehle 0,3 bis 0,4 s
verspätet weiter (die Reihenfolge stimmte), und drei Läufe starteten gar
nicht, weil der Startverwalter von Nav2 einen Knoten nicht erreichte; sie
wurden wiederholt.

### 2.51 Antrieb nur alle 100 ms ansteuern: Rechnung und Simulation (Cloud, 23.12.2026, ohne Roboter)

**Anlass:** Vorschlag aus einer anderen Sitzung (HomeMY-Fahrsimulation), von
Christopher weitergegeben und mit „In Simulation prüfen“ beauftragt. An der
Software, am Roboter und am Auftrag K-6x ist nichts geändert.

**Worum es geht.** Der Antrieb verteilt jede neue Drehzahl auf 100 ms (AT-1b).
`base_hardware` schickt ihm die nächste aber schon vorher: eingestellt sind
50 ms (`modbus_write_period_s`), wegen der 20-ms-Schleife werden daraus 60 ms.
Jeder Schritt wird abgebrochen, bevor er fertig ist, und die Räder laufen dem
Befehl hinterher, am stärksten beim Richtungswechsel. Kommt der nächste Schritt
erst nach 100 ms, ist der vorige fertig.

**Passt das Antriebsmodell zum Roboter?** Dieselben Messgrößen wie am Roboter,
aus dem Modell gerechnet (Fahrten: alte Fahrbefehle der Simulation; aufgebockt:
Programm und Auswertung von K-6h):

| Größe | am Roboter gemessen | Modell, 60 ms (heute) | Modell, 100 ms |
|---|---|---|---|
| Richtungswechsel am Rad in Fahrten, Median (K-6j) | 0,50 bis 1,05 s | 0,71 s (0,55 bis 1,05) | 0,33 s (0,30 bis 0,55) |
| Verzug der Drehung in Fahrten (K-6j) | meist 0,15 s | 0,20 s | 0,20 s |
| aufgebockt, Bremszeit 400 ms: Drehrichtung wechseln (K-6h) | 2,60 bis 3,05 s | 2,80 s | – |
| aufgebockt, Bremszeit 400 ms: vom Drehen ins Fahren (K-6h) | 1,25 bis 2,45 s | 1,75 s | – |
| aufgebockt, Bremszeit 100 ms wie heute: Drehrichtung wechseln | nicht gemessen | 1,90 s | 1,00 s |

Mit 60 ms trifft das Modell die Messungen. Für die Fahrten gilt das nur, wenn die
Drehbefehle leicht zittern (0,03 rad/s angenommen, nicht gemessen); ohne Zittern
sagt es 0,50 s Verzug. Mit den bisher simulierten 50 ms ist es zu träge.

**Volle Simulation**, heutige Software, Karte der Laborwohnung, Rutschen wie in
2.50; Median je enger Tür, vom Beginn der geraden Etappe bis zur Übergabe:

| | heute, 50 ms simuliert (15 Türen) | heute, 60 ms (6 Türen) | 100 ms (16 Türen) |
|---|---|---|---|
| Pendeln um die Türachse (quadratisches Mittel) | 5,5° | 7,2° | **3,5°** |
| größter Ausschlag | 19° | 24° | 11° |
| Umkehrungen | 7 | 8 | 4 |
| Dauer | 55 s | 55 s | 47 s |
| kleinster Abstand des Gehäuses | 4,5 cm | 4,0 cm | 4,5 cm |

Zufall ist beim Pendeln unwahrscheinlich (Mann-Whitney p = 0,010 gegen 50 ms,
0,002 gegen 60 ms). Die Runde dauerte 979 statt 1166 s, dreimal Flur ↔ Küche 533
statt 561 s (50 ms) und 590 s (60 ms). Auf dieser Strecke allein pendelte er 6,0°
(50 ms), 7,2° (60 ms) und 3,7° (100 ms). Alle Fahrten kamen an, ohne Berührung.

**Zwei erfundene Wohnungen** (je vier Fahrten, dieselben mit 50 und 100 ms):
Pendeln 5,7° → 4,5°, Umkehrungen 5,5 → 2 (14 und 11 Türen). Das zeigt in dieselbe
Richtung, beweist für sich allein aber nichts (p = 0,57 und 0,05). Sieben von
acht kamen an, wie bisher, jede gleich schnell oder schneller. Nord → Süd in
Wohnung 1 scheiterte beide Male am zu schmalen Startzimmer (2.50); der kleinste
Abstand war dabei mit 100 ms 2,4 statt 5,4 cm, ohne Berührung. **Alle Türen
zusammen:** 5,5° → 3,7° (p = 0,02), Umkehrungen 6 → 3 (p = 0,001).

**Schnelles Rechenmodell** (Türen 62 und 68 cm, 0 bis 4 cm Rutschen, je 16
Fahrten): 11 bis 28 % weniger Pendeln als mit 60 ms, alle Fahrten durch. 120 ms
ist gleich gut wie 100 ms; ebenso 60 ms mit 60-ms-Rampe. Es kommt also darauf an,
dass der Schreibtakt nicht kürzer ist als die Rampe.

**Nachteile:** keine gefunden.
- **Anhalten:** Ein Nullbefehl wartet nicht auf den Schreibtakt. Nur das
  Abbremsen auf ein kleineres Tempo kommt bis zu 40 ms später, bei 5 cm/s 2 mm.
- **Zurücksetzen:** Die Gleichlaufprüfung des Fahrtors lässt die Rückfahrt mit 50,
  60, 100 und 120 ms durch (gerechnet, je 40 von 40, auch wenn ein Rad 1,2 s
  später anläuft). In der vollen Simulation kam es mit 100 ms nicht vor: Auch
  nach 6 bis 14 cm Rutschen vor der Tür klemmte er in sechs Fahrten nie; mit
  60 ms einmal in zwei Fahrten.

**Nebenbefund, unabhängig vom Schreibtakt:** In dieser einen Klemme brach das
Fahrtor das Zurücksetzen sofort ab („anlauf“). Der Kollisionsmonitor hatte kurz
davor für einen Takt eine Drehung durchgelassen, und die Räder zuckten noch, als
die Prüfung begann. Er wartete 3 s, fuhr von selbst weiter und kam an. Das kann
auch in K-6x vorkommen. Abhilfe wäre, vor dem Zurücksetzen kurz auf ruhige Räder
zu warten; Schutzbereich, eigene Änderung, erst nach K-6x.

**Grenze:** Vorschlag und Simulation beruhen auf demselben Antriebsmodell. Es
stimmt beim heutigen Takt; wie der Motor auf 100 ms reagiert, hat niemand
gemessen. Wie stark Amadeus in der Tür wirklich pendelt, ist auch nicht gemessen;
das ließe sich aus den Aufzeichnungen von K-6x ablesen.

**Prüfung am Roboter, in dieser Reihenfolge** (Vorschlag, erst nach K-6x):
1. **Ohne zusätzliche Fahrt:** Der Bericht von K-6x nennt den Richtungswechsel am
   Rad ohnehin (`messung.txt`). Das Modell erwartet für diese Fahrten im Median
   etwa 0,8 s, mit 100 ms wären es 0,35 s. Liegt der echte Wert unter 0,5 s, ist
   wenig zu gewinnen, und der Vorschlag ist erledigt.
2. **Aufgebockt**, mit eigenem Auftrag und eigener Freigabe: Werkzeug von K-6h,
   je drei Durchgänge mit heutigem Takt und mit 100 ms, sonst alles gleich.
   Vorhersage für den Wechsel der Drehrichtung (Phase R): 1,9 s heute, 1,0 s mit
   100 ms; K-6h streute um 0,45 s. Bleibt er über 1,4 s, ist der Vorschlag
   erledigt. Einzustellen wären 90 ms, weil die 20-ms-Schleife aus 100 ms mal
   100, mal 120 ms macht, und nur im Start der Raumfahrt, wie die Bremszeit
   (10.12).
3. Danach eine eigene Fahrt mit genau dieser Änderung (Motorsteuerung).

**Für die Simulation:** Der Schreibtakt steht dort auf 50 ms; am Roboter sind es
60 ms. Nach K-6x anpassen.

**Entschieden am 24.12.2026: erledigt, nicht weiterverfolgen.** In K-6x brauchte
das Rad für den Richtungswechsel im Median **0,45 s** (16 Werte aus acht Fahrten,
0,35 bis 0,97 s; nach Anzahl gewichtet 0,40 s, 182 Wechsel), also weniger als die
vorher festgelegte Grenze von 0,5 s. Mit 100 ms wären es rechnerisch 0,35 s. Der
aufgebockte Versuch entfällt. Zugleich ist das Antriebsmodell der Simulation zu
träge (es erwartete 0,8 s): Dort pendelt er mehr als in Wirklichkeit.

### 2.52 Zwischenergebnis K-6x, Sitzung 1 (Jetson, 24.12.2026, mit Antrieb): Bis zur Schwelle allein, darüber nur mit Anheben

Neuer Build mit dem Türpaket, ein Start mit Antrieb, dann acht Durchfahrten in
25 Minuten (vier hinein, vier hinaus). Danach beendete Christopher die Sitzung.

**Berichtigt am 24.12.2026 (nachmittags).** Der Bericht und die erste Fassung
dieses Abschnitts zählten „8 von 8 geschafft, ohne Hilfe“. Auf die Frage nach dem
Gummi schrieb Christopher (wörtlich): „Ja, der Gummi klebte schon an der
Türschwelle und ich habe auch weniger Drift gesehen. Das Problem ist nur, dass
jetzt mit Gummi die Leiste so hoch ist, dass die winzigen Stützräder nicht mehr
darüber kommen und ich ihn bei jeder Fahrt ein Stückchen anheben musste. Dann hat
es geklappt. Bedeutet, es ist ein reiner konstruktiver Mangel. […] Aber von der
Software her sah das schon mal top aus.“ Nach der Zählregel (10.45, „ohne dass ihm
jemand geholfen hat“) zählt damit **keine der acht Durchfahrten als geschafft**.
Die Reihe ruht.

**Belegt ist der Teil bis zur Schwelle:**
- Alle acht Anfahrten parkten ein und fuhren gerade an die Tür, 89 von 90 geraden
  Etappen auf der mit dem Laser gemessenen Linie. Keine Klemme, kein Zurücksetzen.
  In K-6w hing er zweimal genau dort, 65 cm vor der Türmitte.
- Der kleinste Abstand des Gehäuses war in der Tür 4 bis 7 cm.
- Die Messung trägt an der echten Tür: 98 % der Scans, auch an den Aufzeichnungen
  von K-6v und K-6w (dort maß die Regel von K-6w 36 %). „Dort steht etwas“ meldete
  sie an der leeren Tür nie.
- Dreimal setzten die Radsensoren kurz aus, dreimal ging dieselbe Fahrt weiter.
  In Fahrt 4 lag die Ortung nach 61 s auf der Schwelle (Räder 67 cm zu viel) 29 cm
  daneben; er hielt an, fand sich nach 8 s wieder und fuhr weiter.

**Nicht belegt:**
- eine Durchfahrt ohne Hilfe;
- die Anfahrten, an denen K-6w scheiterte: aus dem Labor erst eine, aus dem
  Wohnzimmer keine (dreimal war Flur statt des Raums der Liste getippt);
- **alles, was die Auswertung an der Schwelle misst.** Das Anheben steckt in den
  Zahlen: seitlich 2 bis 9 cm (Median 4,9 cm, früher 2,2 cm), gerade Etappe hinaus
  76 s gegen hinein 47 s. Daraus folgt nichts über das Gummi oder die Richtung.
  Christopher sah weniger Drift als ohne Gummi.

**Rechenlast:** im Stand laufen neben dem Roboter `rustdesk` (40 % eines Kerns)
und `claude-desktop` (22 %); die Last lag in den Fahrten meist bei 13 bis 18, bei
sechs Kernen. Geschadet hat es hier nicht sichtbar.

**Weiter:** Stützräder und Schwelle, 10.46. An der Software ändert sich nichts.

### 2.53 K-7: vier kleine Verbesserungen, Tests und Simulation (Cloud, 24.12.2026, ohne Roboter)

Zum Paket aus 10.48. Am Roboter ist davon nichts gelaufen.

**K-7.1, mittelbreite Türen.** Die alten Aufzeichnungen zeigen, wann es geschieht: genau
hinter der vorigen Tür. Beim Planen wenige Sekunden vorher ging das Einparken an der
nächsten Tür noch, kurz danach auch wieder; nur an dieser einen Stelle lehnte die Regel
ab, und danach fragte niemand mehr. Er fuhr rund 50 s mit dem normalen Regler weiter und
stand dann vor der Tür, je nach Zufall 0 bis 165 s.

Weil das nicht in jeder Fahrt auftritt, wurde es erzwungen: Zwei Versuchskopien (alt, neu)
lehnen das Einparken an Türen von 0,70 bis 0,80 m ab, solange mehr als 2,0 m Weg davor
liegen.

| Fahrt (Saat des Laserrauschens) | alt | neu |
|---|---|---|
| Wohnung 1, Süd A → Ost (7) | an, 157 s, einmal 3 s Halt vor der Tür | an, 157 s, kein Halt, 5-mal nachgesehen |
| dasselbe (11) | an, 160 s, einmal 6 s Halt | an, 153 s, kein Halt |
| dasselbe (13) | an, 138 s, kein Halt | an, 163 s, kein Halt |
| Wohnung 2, West → Süd B (7) | an, 134 s, kein Halt, durch alle drei Türen mit dem normalen Regler | an, 192 s, kein Halt, vor allen drei Türen eingeparkt |

Alle acht ohne Berührung (kleinster Abstand alt 4,2 cm, neu 4,8 cm). **Bewertung:** Das neue
Programm sieht wie gewollt nach, parkt ein und hält nie vor der Tür. Es ist aber nicht
schneller: Wo das alte ohne Halt durchkommt, kostet das Einparken rund 25 s je Tür. **Das
minutenlange Stehen trat hier auch beim alten Programm nicht auf.** Die 165 s stammen aus
einer Fahrt mit dem alten, zu trägen Antrieb der Simulation (siehe K-7.4). Der Rückfall
selbst ist selten: in 180 gespeicherten Simulationsfahrten fünfmal, immer mit diesem
Grund; in den Berichten vom Roboter K-6v bis K-6x an keiner Tür dieser Breite. K-7.1 ist
damit eine Absicherung für einen seltenen Fall, kein großer Gewinn. Sie greift auch an
schmaleren Türen, wenn schon die Karte das Einparken von seinem Planungsort aus nicht
hergibt: Im letzten Paar fuhr das alte Programm so mit dem normalen Regler durch die
0,69-m-Tür.

In der Gegenprobe unten trat der Rückfall in Wohnung 1 einmal **von selbst** auf: Er sah
zweimal nach, parkte ein und kam nach 160 s ohne Halt an.

**Beifund:** Die Grenze zwischen „nur gerade“ und „mittelbreit“ liegt bei 0,72 m. Eine
Tür, die genau so breit ist, misst die Regel je nach Weg knapp darunter oder darüber;
Amadeus verhält sich dort von Fahrt zu Fahrt verschieden. Beides ist sicher, aber bei
Vergleichen zu beachten.

**K-7.2, erst zurücksetzen, wenn die Räder ruhig sind.** Neuer Test mit dem Knoten, dem
echten Fahrtor und einem trägen Antrieb (`test_freikommen_annaeherung_zusammen.py`): Lässt
der Kollisionsmonitor direkt vor der Anfrage noch einen Takt eines Drehbefehls durch,
zucken die Räder 0,1 bis 0,15 s später mit 2,2 cm/s. Ohne die Änderung hat das Fahrtor
die Rückfahrt da schon freigegeben und bricht mit „anlauf“ ab, wie in der Simulation (2 bis
2,9 cm/s). Mit ihr gelingt dieselbe Anfrage, sie beginnt etwa 0,5 s später. In der vollen
Simulation klemmte er nach 8 cm Rutschen in der engen Tür, setzte 22 cm zurück, setzte 2 cm
versetzt neu an und kam an; in derselben Fahrt war das Zurücksetzen vorher mit „anlauf“
abgebrochen worden (2.51).

**K-7.3:** Die Prüfung vor dem Start misst eine Sekunde und nennt Programme ab 10 % eines
Kerns, je Name zusammengezählt, höchstens fünf. Sie sperrt nie (Tests).

**K-7.4, der größte Gewinn.** Volle Simulation, dieselbe Auswertung wie am Roboter:

| | Simulation bisher (0,05 s, vier Fahrten) | Simulation K-7 (0,07 s, vier Fahrten) | Roboter K-6x (acht Fahrten) |
|---|---|---|---|
| Richtungswechsel am Rad, Median (Spanne je Rad) | 1,12 s (0,48 bis 1,47) | 0,60 s (0,55 bis 0,75) | 0,45 s (0,35 bis 0,97) |
| längster Wechsel | 4,9 s | 1,7 s | 2,2 s |
| Verzug der Drehung, Median | 0,53 s | 0,32 s | 0,25 s |

Mit dem gemessenen Takt folgt der Antrieb der Simulation fast wie der echte, ohne eine
angepasste Zahl. **Folge für ältere Ergebnisse:** Bis auf die Versuche in 2.51 fuhren alle
Reihen vor K-7 mit einem zu trägen Antrieb. Pendeln, Halte und Klemmen in engen Türen waren dort eher zu schlecht
dargestellt; Vergleiche alt gegen neu in derselben Reihe gelten weiter.

**Gegenprobe über alles** (volle Simulation, neue Software, je Zeile eine Fahrt):

| Fahrt | bisher (r10, 0,05 s) | K-7 (0,07 s) |
|---|---|---|
| Wohnung 1, Nord B → Süd A | nicht an (zu schmales Startzimmer) | nicht an, derselbe Grund |
| Wohnung 1, Süd A → Ost | an, 391 s, bis 165 s Halt | an, 160 s, kein Halt |
| Wohnung 1, West → Nord B / Süd B | an, 141 s / 135 s | an, 125 s / 121 s |
| Wohnung 2, vier Wege | alle an, 149 bis 203 s | alle an, 150 bis 171 s |
| Laborkarte, Runde aus sechs Fahrten | 6 von 6 an, 1160 s | 6 von 6 an, 1040 s |
| Laborkarte, sechsmal Flur und Küche im Wechsel | 6 von 6 an, 554 s | 6 von 6 an, 605 s, einmal zurückgesetzt |

Keine Berührung; kleinster Abstand in den erfundenen Wohnungen 4,8 cm, auf der Laborkarte
2,7 cm (Küchentür, wie bisher). Alle drei Rückfahrten dieser Fahrten endeten nach dem
geplanten Weg, keine mit „anlauf“. In der Runde wartete er einmal gut 23 s an einer
0,73-m-Tür, weil er darin ein neues Hindernis sah (vermutlich die Zarge selbst, die Ortung
lag etwas daneben); das gab es vor K-7 auch (10 bis 109 s) und gehört nicht zu den vier
Punkten. Der wahre Abstand
zum Ziel bleibt gleich (Median 12,5 statt 12,4 cm); wie bisher liegen einzelne Fahrten
knapp über der Grenze von 15 cm (höchstens 17,2 cm, bisher 17,1 cm). Zeitvergleiche
zwischen den Spalten messen vor allem den flinkeren Antrieb (K-7.4), nicht K-7.1.

**Volltests** (Cloud, Python 3.12): 6038 bestanden. Acht scheitern hier auch auf dem Stand
vor K-7: Sieben gehören zur alten AP-06-Strecke und brauchen besondere Rechte des Rechners,
einer hängt an der Python-Version (mit 3.11 bestanden; der Jetson hat 3.10). Drei Prüfungen
schrieben den alten Takt oder den alten Wortlaut fest und sind angepasst. Mit dem alten Takt
stimmt das Befehlsprofil weiter auf 1e-9 mit der Referenz überein: Die Rechnung der
Simulation ist unverändert, geändert ist nur der Takt.

**Nicht geprüft:** nichts davon am Roboter; ob K-7.1 dort hilft, zeigt sich nur an Türen von
0,72 bis 0,80 m, und die gibt es in der Laborwohnung an Labor und Wohnzimmer.

### 2.54 Ergebnis K-7 (Jetson, 31.12.2026, mit Antrieb): mit der Rampe allein durch die Küchentür

[Archiv](archiv/20261231-k7-kuechentuer-rampe/). Neuer Build, alle Tests unter Humble bestanden,
ein Start, drei Fahrten, alle angekommen: Labor → Küche (203 s), Küche → Wohnzimmer (280 s),
Wohnzimmer → Labor (199 s, zählt nicht, weil sie nicht durch die Küche führt). Dann beendete
Christopher die Sitzung: „Wir können die Fahrt beenden ich bin voll und ganz zufrieden“. Hilfe:
„Nein, keine Hilfe“.

**Die Rampe löst das Problem an der Küchenschwelle.** Zum ersten Mal kam er mit Gummi ohne
Anheben hinüber, einmal hinein und einmal hinaus, und er rutschte fast nicht mehr:

| Schwelle der Küchentür | ohne Gummi (K-6v, K-6w) | mit Gummi, angehoben (K-6x) | mit Rampe (K-7) |
|---|---|---|---|
| seitlich gerutscht, Median (höchstens) | 2,2 cm (11,6 cm) | 4,9 cm (9,2 cm) | **0,5 cm (1,0 cm)** |
| Räder zählten zu viel, höchstens | 49 cm | 67 cm | **5 cm** |

**Belegt ist außerdem:**
- Sechs von sechs engen Türen, 32 von 35 geraden Etappen auf der Linie des Lasers, die übrigen
  drei das letzte Stück geradeaus. Keine Klemme, kein Zurücksetzen, kein „collision ahead“.
- Er kam flüssiger voran: 4,9 cm/s im Schnitt samt Stehen (K-6x 4,2; K-6w 4,0) und 58° Drehung je
  Meter (K-6x 86°; K-6w 77°). Die Wege waren andere, ein strenger Vergleich ist es nicht.
- Nach zwei Halten in Fahrt 2 und drei Aussetzern der Radsensoren fuhr er von selbst weiter.

**Nicht belegt:**
- **Zuverlässigkeit.** Zwei Durchfahrten sind ein guter Anfang; die Reihe aus 10.45 verlangt 27
  von 30.
- **K-7.1** sah an der Wohnzimmertür einmal neu nach, fand aber keinen freien Parkpunkt; er fuhr
  mit dem normalen Weg in 20 s hindurch. **K-7.2** wirkt nur bei einer Klemme, die gab es nicht.
- Ob die Rampe danach noch fest lag.

**Beobachtungen:**
1. **Geklärt: Er wartete vor einem Menschen in der Tür und fuhr von selbst weiter.** An der
   Wohnzimmertür (0,73 m) sah der Laser in Fahrt 2 in 22 von 208 Scans etwas, das nicht zur Karte
   gehört; er wartete zweimal kurz. Christopher (01.01.2027): „Ja, ich stand kurz in der Tür im
   Wohnzimmer, weswegen der Roboter richtig erkannt hat, dass der Weg dort kurz gesperrt war.“
   Rund eine Minute vorher war links dicht an der Kontur etwas (0,8 s, zwei Halte des
   Kollisionsmonitors); was das war, ist nicht bekannt.
2. **An der Labortür (0,75 m) rutschte er in Fahrt 1 um 16 cm zur Seite**, ähnlich wie früher (bis
   14 cm in K-6v und K-6w). Er glich es aus und kam in dieser Fahrt nirgends näher als 5 cm an
   etwas heran. Dort liegt kein Gummi.
3. Die Radsensoren setzten in 15 Minuten fünfmal kurz aus, wie schon früher unter hoher Last.

## 3. Was fehlt

1. **Ein Start, der Handfahrt und App verbindet.** Der belegte Handweg hat
   weder Kartenspeicher noch Raumspeicher noch die Verbindung zur App. Der
   Start mit App (`app_mapping.launch.py`) bringt die ganze automatische
   Kette mit (Nav2, Erkunder, Fahrtor) und hat keinen Eingang für die
   Fernbedienung; dort sendet außerdem der Glätter 20-mal je Sekunde „Halt“
   (gemessen 15.11.2026 mit einem Messwerkzeug, für die Fernbedienung nur
   abgeleitet).
2. **Starten und Beenden aus der App.** Es gab keinen Dienst dafür. Die
   App erreicht den Roboter nur über die Verbindung `rosbridge`, und die
   lief nur innerhalb eines schon gestarteten Starts. *Gebaut 05.12.2026:*
   App-Betrieb mit Kartierdienst (Abschnitt 6, Punkt 4).
3. **Einfrieren.** Räume hängen am Fingerabdruck der gespeicherten Karte.
   `slam_toolbox` veröffentlicht die Karte jede Sekunde neu; ändert sich
   danach eine Zelle, sperrt der Raumspeicher und die App verwirft den Raum,
   der gerade gezeichnet wird. Einen Weg zum Einfrieren gibt es im Bestand
   nicht.
4. **Gespeicherte Karte samt Räumen ohne Fahrt bereitstellen.** Der
   Kartenspeicher lädt nichts. Endet der Start, sind Karte und Räume für die
   App nicht mehr bearbeitbar.
5. **Position auf der Karte** während der Fahrt. Die Quelle
   `/robot_map_manager/robot_pose` gibt es; unter `slam_toolbox` ist sie
   nicht belegt und braucht die Lage aus Karte und Antrieb, höchstens 1 s alt.
6. **Zustand in der App:** ob kartiert wird, ob der Antrieb scharf ist, dass
   die Nahbereichssensoren aus sind. Ob die Fernbedienung verbunden ist,
   lässt sich erst anzeigen, wenn dafür eine verlässliche Quelle feststeht
   (Abschnitt 7).
7. **Prüfung der fertigen Karte:** heute nur am Terminal. Die freie Fläche
   und die Schwellwerte prüft `karte_fuer_nav2_pruefen.py`. Türen zählt
   nichts; `karte_engstelle.py` misst nur an einem vorgegebenen Punkt und hat
   am 16.11.2026 an einer 1-cm-Karte eine falsche Engstelle gemeldet.
8. **Kleinere Lücken der App:** Kartenname fest „wohnung“, keine Liste der
   Karten, Räume lassen sich nicht umbenennen (nur löschen und neu anlegen).

## 4. Der Ablauf in der App (Zielbild)

Im Reiter „Karte“, über dem Bereich „Räume“:

1. **„Wohnung kartografieren“.** Ein Hinweis „Nahbereichssensoren aus, du
   fährst mit der Fernbedienung“, dann „Start“.
2. **Fahren.** Die App zeigt die wachsende Karte, die Position von Amadeus
   („laut Kartierung“) und eine Zeile zum Zustand: „Kartierung läuft ·
   Antrieb scharf · Nahbereichssensoren aus“. Gefahren wird nur mit der
   Fernbedienung; die App sendet keine Fahrbefehle. Der Not-Aus-Knopf der
   App wird in diesem Bereich nicht gezeigt, weil er bei Handfahrt nichts
   anhält.
3. **„Fertig“.** Amadeus muss stehen. Dann nacheinander: Karte speichern,
   prüfen, Kartiersitzung beenden (der Antrieb ist danach nicht mehr scharf),
   genau diese gespeicherte Fassung wieder bereitstellen. Die App meldet nur,
   was sich messen lässt: „Karte gespeichert · 62 m² frei · bitte ansehen“.
   Ob die Karte gut ist, entscheidet der Mensch am Bild.
4. **Räume benennen** mit dem vorhandenen Editor: Ecken antippen, Name,
   Fahrziel. Das geht sofort oder später, ohne Fahrt.
5. **Später:** „Fahr in die Küche“ auf dieser Karte (Stufe K-6).

## 5. Räume benennen: während der Fahrt oder danach?

| | danach, auf der fertigen Karte | während der Fahrt |
|---|---|---|
| Geht mit dem Bestand | ja, Editor und Speicher sind da | nein |
| Bedienung | Karte ansehen, Ecken antippen, Namen eingeben | in der Küche stehen, „Hier ist: Küche“ antippen |
| Fahrziel | wird von Hand auf die Karte gesetzt; niemand prüft, ob es frei ist | die Stelle, an der Amadeus wirklich stand, also erreichbar |
| Schwäche | man muss die Räume auf der Karte wiedererkennen | die Karte verschiebt sich während der Fahrt noch; die Marke muss am Ende gegen die fertige Karte geprüft werden |

**Vorschlag:** mit „danach“ beginnen, weil dafür nichts Neues gebaut werden
muss und die Reihenfolge schon am 05.11.2026 so festgelegt wurde. „Hier ist:
Küche“ ist eine spätere, eigene Ergänzung und mehr als ein Knopf: Der
Raumspeicher verlangt zu jedem Raum eine Fläche mit mindestens drei Ecken,
in der das Fahrziel liegt. Das Werkzeug müsste also eine kleine Fläche um
die Marke anlegen, oder der Raumspeicher wird in einer eigenen Änderung um
Räume ohne Fläche erweitert.

## 6. Technischer Aufbau (Vorschlag)

Die App hat genau einen Zugang zum Roboter (`rosbridge`, Port 9090). Soll
sie eine Kartierung starten können, muss dieser Zugang schon vorher laufen.
Daraus folgt die Aufteilung:

1. **Dauerteil, ohne Antrieb:** Verbindung zur App, Kartenspeicher,
   Raumspeicher. Er läuft, solange die App gebraucht wird, und überlebt das
   „Fertig“. Vorhandene Knoten, neuer gemeinsamer Start.
   *Gebaut 05.12.2026:* `src/robot_bringup/launch/app_dienste.launch.py`.
   Von Hand gestartet bringen „Karte ansehen“ und die Kartiersitzung ihn
   jeweils selbst mit (`app_dienste:=true`). Für den Knopf läuft er als
   **App-Betrieb** dauerhaft: `src/robot_bringup/launch/app_betrieb.launch.py`
   (App-Dienste und Kartierdienst); Sitzung und „Karte ansehen“ starten dann
   mit `--dauerteil` ohne eigene App-Dienste.
2. **Kartiersitzung:** Antrieb, LiDAR, `slam_toolbox`, Fernbedienung. Ohne
   Nav2, ohne Erkunder, ohne Fahrtor, ohne Kamera, ohne
   Nahbereichssensoren. Neue Startdatei und eigene Einstellung für die
   Kartierung; die Fernbedienung läuft mit ihrer vorhandenen Einstellung
   (`teleop_joy.yaml`, unverändert). Vorhandene Startdateien bleiben
   unverändert.
   *Gebaut 05.12.2026 (K-1 Teil B):* `src/robot_bringup/launch/kartiersitzung.launch.py`
   bindet `slam_lidar_hwt601.launch.py` (Laser, Kreisel, Radsensoren, EKF,
   `slam_toolbox`) und `teleop_joy.launch.py` unverändert ein, die
   Fahrbefehle gehen direkt auf `/cmd_vel` an den Antrieb. Eigene Einstellung
   `src/robot_bringup/config/slam_toolbox_handkartierung.yaml`: 3 cm, sonst
   die gemessenen Werte aus dem Selbstheilungsbetrieb (Knotenabstand SL-1,
   Ringschluss X7). Vorgabe motorlos (`antrieb:=false`, Radsensoren nur
   gelesen); `stillstand_bestaetigt:=true` Pflicht. Start über
   `tools/kartierung/start_kartiersitzung.sh`, Prüfungen und Speichern über
   `tools/kartierung/kartiersitzung.py`, Probe ohne Roboter
   `tools/kartierung/kartiersitzung_probe.py` (gespielte Geräte, echtes
   `slam_toolbox`, echter Kartenspeicher, danach „Karte ansehen“).
3. **Karte bereitstellen:** die gespeicherte Fassung über den vorhandenen
   Kartenserver veröffentlichen, ohne Antrieb. Zugelassen sind nur Fassungen,
   die der Kartenspeicher geschrieben hat; die Fassung wird ausdrücklich
   angegeben und vorher geprüft. Vorlage für diesen Teil:
   `src/robot_map_manager/launch/map_manager_smoke.launch.py` (ohne dessen
   feste Test-Lage und ohne die Testwohnung als Vorgabe).
   *Gebaut 05.12.2026:* `src/robot_bringup/launch/karte_ansehen.launch.py`,
   gestartet über `tools/kartierung/start_karte_ansehen.sh` nach der
   Vorprüfung `tools/kartierung/karte_ansehen_pruefen.py`. Die Vorprüfung sagt
   den Fingerabdruck voraus, mit dem der Kartenserver die Fassung
   veröffentlichen wird, und bricht ab, wenn er nicht der gespeicherte ist.
   Gefunden bei der Probe: Die Rasterweite reist in der ROS-Nachricht als
   float32; die Vorhersage rundet genauso. *Am Jetson unter Humble geprüft
   (K-2a):* Probe bestanden, die Wohnungskarte vom August mit unverändertem
   Fingerabdruck veröffentlicht.
4. **Kartierdienst** (gebaut 05.12.2026, vor der ersten Fahrt): startet
   und beendet 2 und 3 auf Befehl aus der App. Seine Grenzen:
   - reiner Prozessstarter; er veröffentlicht nie auf Fahrthemen und hat
     keinen Zugriff auf Nav2;
   - er selbst läuft ohne Antrieb; nach einem Neustart oder Absturz startet
     er nie von selbst eine Sitzung und stellt nie eine Fahrfreigabe wieder
     her; es gibt genau eine Instanz;
   - vor jedem Start prüft er, dass kein anderer Start läuft, und nach jedem
     Beenden, dass wirklich alle Knoten weg sind (am 12.08.2026 überlebten
     Knoten das Beenden des Startprozesses, danach liefen zwei Antriebsknoten
     auf einem Bus). Beendet wird mit genau einem Signal an den Startprozess,
     nie an die Prozessgruppe (`tools/kartierung/README.md`);
   - „Abbrechen“ ist kein Sicherheitshalt;
   - „gespeichert“ meldet er nur, wenn der Kartenspeicher Erfolg meldet und
     der gespeicherte Fingerabdruck der gezeigten Karte entspricht.
   Er ist kein Navigator und kein Aufseher über eine Fahrt. Weil LAB-1 §5
   einen „zweiten Sitzungsmanager“ untersagt, ist diese Ausnahme im
   MASTERPLAN §11 festgehalten (Nachtrag 05.12.2026), samt Ort auf dem Jetson
   und Rückfall.
   *Gebaut 05.12.2026:* `tools/kartierung/kartierdienst.py`, gestartet nur im
   App-Betrieb. Befehle der App auf `/kartierdienst/command_json`
   (`starten` nur mit bestätigtem Stillstand, `fertig`, `abbrechen`,
   `karte_schliessen`), Status auf `/kartierdienst/status_json` (bei jeder
   Änderung, sonst alle 2 bis 3 s, auch während langer Schritte). Er ruft
   nur `start_kartiersitzung.sh --dauerteil` bzw. `start_karte_ansehen.sh
   --dauerteil` auf, also dieselben Prüfungen wie von Hand, und meldet
   „Bereit“ erst, wenn `--zustand` BEREIT sagt. „Fertig“: speichern (nur
   gültig, wenn die gespeicherte Fassung die gezeigte Karte ist), Sitzung mit
   einem SIGINT beenden, prüfen, dass nichts übrig ist, Fassung
   bereitstellen. Ob mit Antrieb, legt nur `antrieb_erlaubt` beim Start des
   App-Betriebs fest (Vorgabe false). Jeder Start bekommt höchstens ein
   SIGINT; reagiert er nicht, meldet der Dienst das und wartet. Probe ohne
   Roboter: `tools/kartierung/kartierdienst_probe.py`.

**Einfrieren** heißt in diesem Aufbau: speichern, Kartiersitzung beenden,
dieselbe Fassung bereitstellen. Der Fingerabdruck wird aus Größe, Raster,
Ursprung und Zellen gebildet, ohne Zeit; nach dem Code bleibt er beim
Neuladen gleich, wenn die Karte nur frei, belegt und unbekannt kennt. Am
echten Kartenserver ist das belegt (hier unter Jazzy, am Jetson unter Humble
mit einer echten Karte, K-2a). Räume an einer echten Karte über einen
Neustart sind mit dem iPhone noch nicht belegt.

In der App: ein Bereich im Reiter „Karte“ (Anschluss in
`Views/RobotMapView.swift` über dem Bereich „Räume“), die Zustandszeile und
die Position. Speichern und Raumeditor werden weiterverwendet.
*Gebaut 05.12.2026 (ohne Position):* Bereich „Wohnung kartografieren“ mit
Satz und Kennzeichen des Dienstes („mit/ohne Antrieb“), Knöpfe nur, wenn der
Dienst sie anbietet und sein Status höchstens 6 s alt ist; „Wohnung
kartografieren“ verlangt drei Bestätigungen (steht still, Not-Halt gelöst und
in Reichweite, DualShock an); „Fertig“ und „Abbrechen“ fragen nach; während
der Kartierung speichert nur „Fertig“. Der NOT-AUS-Knopf der App erscheint
in beiden Reitern nur, wenn sich ein Sicherheitsknoten gemeldet hat; sonst
steht dort „wirkt hier nicht … Steuerkreuz loslassen … Not-Halt am Roboter“.
Hier geprüft: Protokolltests und Ablauf des Controllers unter Linux; der
Xcode-Build fürs iPhone noch nicht.

Was gemessen statt angenommen wird:

- **Drehung aus dem Kreisel,** weil das der gemessene Ausweg aus dem
  Fliesenproblem ist; Radsensoren allein nur als Vergleich.
- **Raster und Abstand der Graphknoten zusammen,** in einer eigenen Datei für
  die Handkartierung (der Schalter `slam_params_overlay` nimmt genau eine
  Datei). Zuerst 3 cm; 1 cm zeigt enge Türen genauer (dieselbe Tür 66 cm bei
  3 cm, 68 cm bei 1 cm) und zählt für K-6.
- **Größe:** Kartenspeicher und App nehmen höchstens 4.000.000 Zellen. Bei
  1 cm sind das 400 m² umschließendes Rechteck einschließlich allem, was der
  Laser durch Türen und Fenster sieht. Wird die Grenze überschritten, behält
  der Kartenspeicher stillschweigend die letzte gültige Karte.
- **Last** von `slam_toolbox`, verworfene Scans und Alter der Lage über die
  ganze Fahrt; Last der wachsenden Karte in der App.
- **Anfahrzeit 2000 ms** (am 14.08. vom Projektinhaber als „gut sanft“
  bewertet).

## 7. Sicherheit bei der Handfahrt

Der Mensch fährt und sieht alles; das ist der Kern dieses Werkzeugs.

**Entscheidung des Projektinhabers (02.12.2026):** „Totmannschalter und
Nahbereichssensoren brauchen wir nicht. Handfahrt mit dem DualShock hat
bisher gut funktioniert, habe ich die Taste los gelassen ist der Roboter
auch gestoppt! Das verkomplizieren wir nicht weiter.“ Daraus folgt:

- Die Fernbedienung bleibt, wie sie ist: Steuerkreuz, 0,12 m/s und
  0,40 rad/s, Schnellgang mit R1, keine Totmann-Taste.
- Die Kartiersitzung startet keine Nahbereichssensoren und keinen
  Kollisionsmonitor. Ohne sie bremst nichts von selbst; der Laser sieht nur
  auf 75 cm Höhe und nach hinten gar nichts (Mast). Die Person mit der
  Fernbedienung ist die Sicherung, der Halt in Reichweite (`AGENTS.md` §2.3).
- Die App zeigt in der Zustandszeile „Nahbereichssensoren aus“.

**Freigabe.** LAB-1 deckt Handfahrt ohne Nahbereichssensoren mit direktem
Fahrbefehl an den Antrieb nicht (LAB-1 §4). Die Entscheidung oben ist die
Grundlage; die Freigabe mit dem Bereich (zuerst der Laborraum, dann die
Wohnung) wird mit dem jeweiligen Fahrauftrag festgehalten (K-3, K-4).
**Erteilt (05.12.2026)** auf den Vorschlag für den Laborraum, wörtlich:
„Ja, wir haben wieder die allgemeine Laborbedingung. Wir können auch gleich die ganze Wohnung anfahren und es ist alles safe und abgesichert.“ Bereich damit die ganze Wohnung; K-3 und K-4 laufen als ein
Auftrag, der Laborraum zuerst, Küche und Bad zuletzt nach Zwischenständen.
Die Freigabe gilt nur für diesen Auftrag (MASTERPLAN §11 Grenze 5).

**Funkabriss.** Der Empfang der Fernbedienung wiederholt den letzten Zustand
20-mal je Sekunde, damit der Wächter des Antriebs (0,25 s ohne Befehl) nicht
anspricht. Loslassen hält Amadeus an, das ist erprobt. Ob der Empfang nach
einem Funkabriss mit gedrückter Taste aufhört zu senden, steht nirgends. In
K-2 gibt es dazu eine kurze Probe ohne scharfen Antrieb (Taste halten,
Fernbedienung ausschalten, schauen, ob die Fahrbefehle aufhören), ohne neue
Software. Das Ergebnis wird berichtet; was daraus folgt, entscheidet der
Projektinhaber. *K-2b (05.12.2026):* Bluetooth am Jetson ausgeschaltet, während
„hoch“ gehalten wurde: Die Befehle endeten in derselben Sekunde mit einem
Nullbefehl. Ein Abriss durch Entfernung (Bluetooth hält die Verbindung dann
eine Weile) ist nicht geprüft; bis dahin würde der letzte Befehl
wiederholt. **Entschieden (05.12.2026):** keine weitere Probe („Wir lassen es
so, wie es ist.“).

**Netzwerk.** Die Verbindung zur App war offen: ohne Anmeldung, ohne
Verschlüsselung, ohne Themenliste. Der Antrieb nimmt jeden Sender an; auch
ein anderes Gerät mit ROS im WLAN könnte Fahrbefehle senden. *Gebaut
05.12.2026 (eigene Änderung, eigener Test, `AGENTS.md` §2.7):* Die
App-Verbindung ist auf die nötigen Themen begrenzt (lesen: Karte und die
Statusthemen; senden: die Befehlsthemen von Kartenspeicher, Raumspeicher und
Kartierdienst; keine Aktionen; Dienste nur unter `/rosapi/*`, das rosbridge
immer anhängt, und vor dem Start der Sitzung darf kein rosapi laufen). Der
Start prüft vorher, dass rosbridge die Begrenzung kennt (ab 2.0.7). Im
App-Betrieb ist sie fest, auch gegen die Kommandozeile. **Schutz des
Startbefehls:** Eine Anmeldung gibt es weiter nicht; jedes Gerät im WLAN
kann den Knopf drücken. Ob dabei der Antrieb startet, entscheidet nur, wer
den App-Betrieb am Jetson startet (`antrieb_erlaubt`, nur mit festgehaltener
Freigabe). Offen bleibt der WLAN-Wechsel des Jetson während der Fahrt (2.3).
Fahrbefehle aus dem Netz am Antrieb vorbei (ein anderes Gerät mit ROS in
derselben Domäne) verhindert die Begrenzung nicht; das prüft die Sitzung vor
dem Start und vor jeder Fahrt (`--vor-start`, `--zustand`).

**Prüfungen der Kartiersitzung (nach der Gegenprüfung vom 05.12.2026):**

- *Vor dem Start* ohne ROS: Geräte vorhanden und von keinem eigenen Prozess
  geöffnet, Fernbedienung verbunden (mit Antrieb Pflicht), kein anderer
  Start, kein `ros2 run` und kein `ros2 topic pub`. Mit ROS im ganzen Netz:
  Niemand sendet oder empfängt `/cmd_vel`, `/joy`, `/cmd_vel_smoothed` oder
  `/map`, kein Knoten einer Sitzung läuft. Der Antrieb nimmt jeden Befehl an,
  sobald er läuft; deshalb muss das vor dem Start feststehen.
- *Vor jeder Fahrt* (`--zustand`): die Fernbedienung als einzige Quelle
  (`/joy` nur von `joy_node` an `teleop_twist_joy_node`, `/cmd_vel` nur von
  dort an den Antrieb), der Kreisel hat seinen Nullpunkt gemessen (etwa 25
  bis 30 s nach dem Start; bis dahin Amadeus nicht bewegen), Laser, Lage und
  Karte (3 cm, nur von `slam_toolbox`) laufen.
- *Mit Antrieb* nur mit begrenzter App-Verbindung (unten, Netzwerk); die
  Startdatei lehnt Antrieb mit offener App-Verbindung ab, gleich in welcher
  Schreibweise (`true`/`1`/`True`).
- *NOT-AUS der App:* In der Handkartierung läuft kein Sicherheitsknoten; der
  Knopf hätte keine Wirkung. Die App zeigt ihn deshalb nur, wenn sich ein
  Sicherheitsknoten gemeldet hat, sonst den Hinweis auf Steuerkreuz und
  Not-Halt.
- *Starten und Beenden* im Hintergrund ohne Terminal; ein Abbruch der
  SSH-Verbindung beendet die Sitzung dann nicht (SIGHUP würde den Antrieb
  ohne Stoppbefehl beenden).

**Was nicht behauptet wird:** Die Software kennt nur „Antrieb scharf“ oder
„nicht scharf“, keine elektrische Sperrstellung.

## 8. Kartenqualität

- **Fliesen:** Die Handkartierung fährt von Anfang an mit dem Kreisel. Ob
  Küche und Bad damit sauber werden, zeigt erst K-4. Küche und Bad kommen
  dort zuletzt; vorher wird ein Zwischenstand gespeichert, weil sich ein
  verdorbener Teil nicht zurücknehmen lässt. Bleibt die Karte unscharf, ist
  Stop-and-go der nächste Versuch. Ihn zu übernehmen heißt: auf den Kreisel
  statt die Kamera umstellen, an den Kartenspeicher anschließen und scharf
  prüfen.
- **Hinsehen statt zählen:** Eine Kennzahl allein beweist nichts
  (`AGENTS.md` §3). Die Wanddicken-Kennzahl wurde am 24.08. durch Hinsehen
  widerlegt. Am Ende jeder Fahrt wird die Karte angesehen.
- **Prüfung beim „Fertig“:** Schwellwerte der Kartendatei (unbekannt darf
  nicht als frei geladen werden; so geschehen am 15.08.), freie Fläche,
  Zellenzahl. Türbreiten nur an Stellen, die der Mensch antippt.
- **Enge Türen:** Durch die 68,5 cm breite Küchentür fährt der Mensch mit
  der Fernbedienung. Für die spätere Fahrt nach Karte ist sie die engste
  Stelle. An der 78 cm breiten Labortür fuhr Amadeus am 08.11.2026 in zwei
  von drei Fahrten mit Nav2 hindurch und scheiterte am 15.11. mit späterem
  Softwarestand, sobald er neben dem 22 cm breiten Streifen stand. Das
  gehört zu K-6.
- **Eine Sitzung, eine Karte.** Fortsetzen über einen Neustart kann der
  heutige Stand nicht.

## 9. Stufen

Jede Stufe ist ein eigener Auftrag mit Kriterien und Rückfall; am Roboter
läuft immer nur ein Auftrag. Für Fahrten gilt die Arbeitsregel aus MASTERPLAN
§9.1: je Realtest genau eine Neuerung. Was Motorsteuerung, Netzwerk oder den
Halt berührt, wird getrennt geändert und getrennt geprüft, bevor gefahren
wird.

| Stufe | Inhalt | Bewegung | Zeigt |
|---|---|---|---|
| **K-0** (ausgeführt 05.12.2026, 2.5) | Nachsehen am Jetson, nur lesen: Karten und Protokolle vom August (`~/maps`, `~/.local/share/amadeus/lidar_maps`, `maps`, `logs`); wie viele Fassungen unter `maps/wohnung` liegen (Grenze 100); woher der Raum „Arbeitszimmer“ kam; Fernbedienung gekoppelt, Bluetooth oder USB, laufende Dienste; installierte Pakete (Verbindung zur App, Fernbedienung, Kartenserver) und Softwarestände; Netzwerkeinstellung von ROS. Dazu von Christopher: welcher App-Stand auf dem iPhone ist | keine | wie die Wohnungskarte damals entstand und worauf gebaut werden kann |
| **K-1** | **Teil A gebaut 05.12.2026** (ohne Fahrt): `app_dienste.launch.py` (Dauerteil), `karte_ansehen.launch.py` (Karte bereitstellen), Vorprüfung `karte_ansehen_pruefen.py`, Startskript `start_karte_ansehen.sh`, Probe `karte_ansehen_probe.py`; hier mit echtem Kartenserver (Jazzy) geprüft, am Jetson unter Humble (K-2a). **Teil B gebaut 05.12.2026** (Abschnitt 6): `kartiersitzung.launch.py`, Einstellung 3 cm, Startskript, Werkzeug `kartiersitzung.py`, Probe mit gespielten Geräten und echtem `slam_toolbox` „kartieren → speichern → bereitstellen → gleicher Fingerabdruck“ (hier unter Jazzy bestanden); gegengeprüft (drei Blickwinkel, neun echte Befunde behoben). Verbindung zur App und Fernbedienung lassen sich hier nicht prüfen | keine | die Kette Kartierung → Kartenspeicher → Raumspeicher → Kartenserver |
| **K-2** | Am Jetson ohne scharfen Antrieb: **K-2c (ausgeführt 05.12.2026, 2.8):** der Knopf ohne Antrieb mit dem iPhone: Starten, Bereit nach 41 s, Fertig mit derselben Fassung, Raum, Abbrechen, Verlassen und Wiederöffnen der App; Radsensoren 20/s mit gelöstem Not-Halt. **K-2a (ausgeführt 05.12.2026, 2.6):** Probe unter Humble bestanden; die Wohnungskarte vom 24.08. bereitgestellt, App verbunden; laut Christopher keine richtige Wohnungskarte, keine Räume angelegt. **K-2b (ausgeführt 05.12.2026, 2.7):** Proben unter Humble bestanden, Sitzung ohne Antrieb BEREIT, App zeigt und speichert die Karte, Raum „Labor“ überlebt den Neustart; Funkabriss per Bluetooth-Abschaltung endet mit Nullbefehl; Radsensoren antworteten nicht (Prüfung ergänzt). Last bei 1 cm erst während einer Fahrt sinnvoll. Die App-Verbindung ist seit 05.12.2026 begrenzt (eigene Änderung, Bereich Netzwerk) | keine (Not-Halt in K-2c gelöst, kein Antriebsknoten) | die Kette App–Karte–Räume an einer echten Karte; Räume überleben den Neustart |
| **K-3** (ausgeführt 07.12.2026 mit K-4 zusammen, 2.9: ganze Wohnung kartiert, sechs Räume; erster Lauf abgebrochen) | Handfahrt mit eigener Freigabe (erteilt für die ganze Wohnung, Abschnitt 7). Mit dem Knopf: App-Betrieb mit `antrieb_erlaubt:=true`, „Wohnung kartografieren“, Anfahrprobe, Laborraum, Zwischenstand, übrige Räume, Zwischenstand, Küche und Bad, „Fertig“; Karte ansehen, Räume benennen | Handfahrt, ein Raum | die erste Handkarte mit berichtigtem Laser und Kreisel |
| **K-4** | Die ganze Wohnung, Küche und Bad zuletzt, vorher Zwischenstand. Reichweite der Fernbedienung durch die Wände; Last über die ganze Fahrt | Handfahrt, alle Räume | eine brauchbare Karte der Wohnung; ob Fliesen ein Problem bleiben |
| **K-5** | Knopf in der App: Kartierdienst, Zustandszeile, Position, Prüfung und Meldung beim „Fertig“; Schutz des Startbefehls. **Vorgezogen und gebaut 05.12.2026** (Entscheidung 10.2): Kartierdienst, App-Betrieb, begrenzte App-Verbindung, Bereich in der App; ohne Position und ohne Flächenmeldung beim „Fertig“; geprüft ohne Antrieb in K-2c, mit Fahrt ab K-3 | wie K-4 | „antippen, fahren, fertig“ ohne Terminal |
| **K-6** (K-6a ausgeführt 07.12.2026, 2.10; K-6b gebaut 08.12.2026; K-6c erste Fahrten mit Antrieb 10.12.2026, 2.14; K-6d erste Türfahrt in den Flur 10.12.2026, 2.15; Umfahren Schritt a gebaut 10.12.2026, 10.11; K-6e damit am Roboter fast nur Drehen, 2.16; K-6f Messfahrt: Drehen ohne Neuplanen, 2.17; K-6g: Verdacht Richtungswechsel im Antrieb, 2.18; Antriebsprobe aufgebockt, K-6h, 2.19: Servo wechselt im Lauf, Verdacht widerlegt, 2.20) | Auf der gespeicherten Karte wiederfinden und zu einem benannten Raum fahren, zuerst im selben Raum, dann durch eine Tür. Braucht einen eigenen Start (Wiederfinden mit Kartenspeicher, Raumspeicher und App). Das Fahrtor sperrte Raumfahrten ohne Nahbereichssensoren; entschieden 07.12.2026 (10.6): Raumfahrten ohne sie, mit eigenem Schalter | autonom, mit eigener Freigabe | wofür die Karte da ist |

**K-6 in Teilen (Bestand gelesen 07.12.2026).** Vorhanden ist der Weg vom
16.08.: Vollscan-Abgleich (`global_scan_localizer`, Grenzen Score und
Wandtreffer ≥ 0,85, Abstand zum Zweitbesten ≥ 1,15, zwei Scans einig), AMCL
mit Wächter (`nav_localized.launch.py`), `go_to_room` im `mission_manager`,
Fahrziel je Raum im Raumspeicher, Fahrtor. Dieser Start bringt weder Kreisel
noch Kartenspeicher, Raumspeicher, `safety_monitor` oder `mission_manager`
mit; das Fahrtor lässt Raumfahrten nur mit gesunden Nahbereichssensoren durch;
neue Hindernisse sehen die Kostenkarten dort nur über Nahbereichssensoren
und Kamera (deren Neigung in `nav_real` nicht stimmt, also `oak:=false`).
*Berichtigt 07.12.2026:* Was der Laser beim Kartieren sah, steht in der
Karte, und die globale Kostenkarte plant mit Abstand darum herum
(`static_layer`); im Erkundungsprofil sieht der Laser seit 09.11.2026 auch
neue Hindernisse live (`lidar_layer`). Nur der August-Start hat diese
Live-Schicht nicht. Der Kollisionsmonitor hört nur auf die
Nahbereichssensoren.
- **K-6a (gebaut 07.12.2026, ohne Antrieb):** Wiederfinden messen:
  `wiederfinden_messen.launch.py` (Karte ansehen plus nur der Laser),
  `start_karte_ansehen.sh --laser`, `tools/kartierung/wiederfinden_messen.py`
  (derselbe Abgleich, dieselben Grenzen, meldet den Raum des besten Treffers
  und prüft die Fahrziele; keine Koordinaten), Probe
  `wiederfinden_messen_probe.py`. Christopher schiebt Amadeus an zwei Stellen
  je Raum.
- **K-6b (gebaut 08.12.2026; als Nächstes am Jetson ohne Antrieb zu prüfen).** Nur
  neue Dateien; die geparkten Startdateien und Profile bleiben unverändert.
  - **Start** `raumfahrt.launch.py` aus zwei Teilen:
    `raumfahrt_basis.launch.py` (Laser, Kreisel, Radsensoren, EKF; den
    Antrieb nur mit `antrieb:=true`) und `raumfahrt_kern.launch.py`
    (gespeicherte Fassung mit Kartenspeicher und Raumspeicher; Wiederfinden
    mit Vollscan-Abgleich, AMCL und Wächter; Nav2 mit `nav2_raumfahrt.yaml`:
    lokale Kostenkarte mit dem Laser, globale aus der Karte, keine
    Ausweichmanöver; Kollisionsmonitor; Fahrtor; `safety_monitor`;
    `mission_manager`). Dazu die App-Verbindung im Modus `raumfahrt`
    (zusätzlich NOT-AUS, Missionsstatus und Standortfreigabe). Der Kern
    verweigert den Start mit einem Fahrtor oder `mission_manager`, der älter
    ist als die Sicherheitsänderungen unten.
  - **Werkzeuge:** `start_raumfahrt.sh` (verlangt `--steht-still` und
    `--fassung`; `--antrieb` nur mit einem Auftrag, dessen Titel mit K-6
    beginnt und auf „(mit Antrieb, freigegeben am TT.MM.JJJJ)“ endet, die
    Freigabe höchstens 14 Tage alt; seit 09.12.2026, vorher genügte
    „(mit Antrieb)“), `raumfahrt_pruefen.py` (`--vor-start`, `--zustand`;
    nennt seit 09.12.2026 beim Wiederfinden die Ursache und rät einen
    Neustart erst, wenn der Abgleich nach 5 Versuchen aufgegeben hat),
    `raumauftrag.py` (Raumauftrag, Abbrechen, Beobachten; seit 09.12.2026
    mit Weg der Odometrie und Nachlauf nach dem NOT-AUS). Keines gibt
    Koordinaten aus.
  - **Sicherheitsänderungen, je eigener Commit und eigene Tests:** Schalter
    `room_motion_without_near_field` im Fahrtor (Vorgabe aus, nur beim Start
    setzbar; gilt nur für Nav2-Befehle einer Raumfahrt und nur bei frischem,
    plausiblem Laserscan); der Laser als einzige Quelle des
    Kollisionsmonitors der Raumfahrt (`kollisionsmonitor_raumfahrt.yaml`:
    Haltebereich 0,31 bis 0,43 m vor der Achse, ±0,25 m; ein Halt sperrt
    auch das Drehen); der NOT-AUS beendet eine Raumfahrt, Lösen setzt nichts
    fort (`cancel_go_to_room_on_estop`); die App-Verbindung im Modus
    `raumfahrt` (Netzwerk). Am 08.12. dazu: Das Fahrtor schickt seinen
    Nullbefehl bei „lokalisiert“ nur noch beim Übergang (vorher fünfmal je
    Sekunde zwischen die Fahrbefehle; in der Simulation gefunden).
  - **App:** Amadeus als Punkt mit Blickrichtung (nur bei bestätigtem
    Standort), Fahrziel je Raum (auf der Karte gewählt), „Hinfahren“ und
    NOT-AUS im Reiter Karte; ohne Verbindung zeigt die App, dass der NOT-AUS
    nicht wirkt.
  - **Regel 50 cm** (seit 10.12.2026, Entscheidung 10.8; vorher 60 cm):
    Fahrziel und Startplatz brauchen ringsum 0,50 m Freiraum. Ein Halt des
    Kollisionsmonitors sperrt auch das Drehen, und beim Drehen streicht
    Amadeus bis etwa 0,50 m um seine Achse.
  - **Grenzen:** Ohne Antrieb sperrt das Fahrtor jede Ausgabe (Prüfung des
    Kreisels: `readonly_preflight_no_motion`); ob es eine Raumfahrt ohne
    Nahbereichssensoren durchlässt, zeigen nur die Simulation und die erste
    Fahrt. Nach einem Halt des Kreisel-Wächters (HOLD) hilft nur ein
    Neustart. Was unter etwa 75 cm liegt und nicht in der Karte steht, sieht
    Amadeus nicht: Gegen ein festes niedriges Hindernis drückt er, bis die
    Fortschrittsprüfung nach 30 s abbricht; ein leichtes würde er schieben.
    Die 66-cm-Küchentür gelingt in der Simulation nur gerade angefahren;
    kommt Amadeus schräg an, hält er ohne Berührung davor an, und die Fahrt
    scheitert (Ergebnisse im [STATUS](STATUS.md)).
  - **Nach K-6b (08.12.):** Fahrziele kamen in der App nicht an (Abschnitt
    2.11). Die App hat jetzt eine Kartenleiste unter der Karte (Anleitung,
    Fehler, Speichern mit Rückmeldung, Knöpfe des angetippten Raums,
    Fortschritt und Ergebnis einer Raumfahrt, „steht schon am Fahrziel“);
    der Nachtest K-6b2 ohne Antrieb prüft sie mit dem NOT-AUS während einer
    laufenden Raumfahrt.
  - **Danach** Fahrten mit eigenem Auftrag: K-6c zuerst im selben Raum
    (Labor; Auftrag festgehalten 09.12.2026: Start in der Labormitte, erste
    Fahrt mit dem NOT-AUS der App bei voller Fahrt, Nachlauf aus der
    Odometrie, dann eine Fahrt bis zum Ziel; freigegeben erst mit
    Christophers „Fahrt freigegeben“), dann durch eine breite Tür; die
    Küchentür (66 cm) erst, wenn die Türfahrt in der Simulation
    nachgebessert ist.

Spätere Ergänzungen, einzeln: „Hier ist: Küche“ während der Fahrt; Karte
in mehreren Sitzungen fortsetzen; Kartenliste und Umbenennen in der App;
Stop-and-go; eine zweite Wohnung als Prüfung, dass nichts auf diese eine
zugeschnitten ist.

## 10. Entscheidungen des Projektinhabers

1. **Handfahrt ohne Nahbereichssensoren: entschieden (02.12.2026),** keine
   Nahbereichssensoren (Abschnitt 7). Der Bereich wird mit dem jeweiligen
   Fahrauftrag festgehalten. *Erteilt 05.12.2026 für die ganze Wohnung*
   (Abschnitt 7; K-3 und K-4 in einem Auftrag).
2. **Darf die App den Antrieb scharf starten,** oder startet man am Roboter
   und die App begleitet nur? Vorschlag der Stufen: bis K-4 Start am Jetson,
   ab K-5 aus der App. *Wunsch des Projektinhabers (05.12.2026):* „Ich brauche
   dann in der App einen Button/Funktion, wo ich dann halt dem Roboter sagen
   will, jetzt möchte ich die Wohnung erkunden mit meinem DualShock und er
   soll eine Karte dabei aufnehmen.“ Vorschlag: den Knopf vor der ersten
   Fahrt bauen (Kartierdienst, der nur startet und beendet; Begrenzung der
   App-Verbindung; Knopf in der App), zuerst ohne Antrieb prüfen.
   **Entschieden (05.12.2026):** „Ja, baue vor der ersten Fahrt den Button in
   der App“. Die Stufe K-5 (Knopf) rückt damit vor K-3 (erste Fahrt).
   *Gebaut 05.12.2026;* ob die App den Antrieb scharf starten darf, bleibt
   beim Start am Jetson (`antrieb_erlaubt`), nicht in der App.
3. **Totmann-Taste: entschieden (02.12.2026),** bleibt aus; die
   Fernbedienung bleibt, wie sie ist.
4. **Räume danach benennen** (Vorschlag) oder „Hier ist: Küche“ früh
   mitbauen?
5. **Einordnung:** eigene Linie neben den geparkten Linien, mit eigenem
   Stand und Auftrag in `docs/handkartierung/` (Änderung gegenüber MASTERPLAN
   §2, wie bei der KI-Linie). Sie darf neue Startdateien, Einstellungen und
   später einen Dienst anlegen und die App ändern.
6. **Raumfahrten ohne Nahbereichssensoren: entschieden (07.12.2026),**
   wörtlich: „Die Nahbereichssensoren bleiben erstmal deaktiviert. Wir befinden uns im abgesicherten Labormodus. Das heißt, ich muss auch nicht mit Nothalten mitgehen, sondern der Roboter kann sich frei in der Wohnung bewegen, da sie speziell präpariert wurde für den Roboter.“
   Rahmen der Raumfahrten von K-6: die ganze Wohnung, ohne
   Nahbereichssensoren, Christopher geht nicht mit; jeder Fahrauftrag
   zitiert ihn. Folge (Agent): Weil niemand mitgeht, muss der NOT-AUS der
   App vor der ersten Raumfahrt wirken; neue Hindernisse sieht der Laser
   live wie im Erkundungsprofil, und er wird Quelle des Kollisionsmonitors.
   Grenze: Der Laser misst etwa 75 cm über dem Boden; Niedrigeres sieht
   Amadeus dann gar nicht (Abschnitt 9, MASTERPLAN §11 Nachtrag 07.12.2026).
7. **Verbindungsabriss der App während einer Raumfahrt: entschieden
   (08.12.2026),** wörtlich: „nein Amadeus soll bei Verbindungsabriss nicht anhalten!“
   Folge: Amadeus fährt dann weiter bis zum Ziel oder bis zu einem Halt durch
   Kollisionsmonitor, Fahrtor oder Nav2; der NOT-AUS der App erreicht ihn
   nicht (die App zeigt „keine Verbindung“), es bleibt der Not-Halt am
   Roboter. Kein Lebenszeichen der App, kein Halt bei Abriss.
8. **Freiraum um ein Fahrziel: entschieden (10.12.2026),** wörtlich:
   „Setze die Grenze nur auf 50cm und gut ist!“ Vorher 0,60 m (seit
   08.12.2026; davor 0,45 m). Anlass: Mit 0,60 m ließ sich auf der Karte
   kaum ein Fahrziel setzen. Gilt für App, `raumfahrt_pruefen.py`
   (Fahrziel; für den Startplatz bis 14.12.2026, seither 0,20 m nach
   10.21) und `raumauftrag.py`. Folge (Agent): Hält
   Amadeus am Ziel bis zu 0,15 m daneben und dreht in die Blickrichtung,
   kann ein Hindernis im überstrichenen Ring (bis 0,50 m) das Drehen über den
   Kollisionsmonitor sperren; die Fahrt scheitert dann nach 30 s. Seitlich
   gibt es keinen Halt; seine Ecken reichen 0,39 m um die Achse. Der Kopf von
   `kollisionsmonitor_raumfahrt.yaml` nennt noch 0,60 m (`src/` bleibt bis
   zum nächsten Build unverändert).
9. **Küche ist ein Hauptziel: festgehalten (10.12.2026),** wörtlich:
   „durch die schmalere Küchentür muss er Perspektive immer fahren weil da
   die Wichtigsten Gegenstände in der küche liegen“. Folge (Agent): Die
   Fahrt durch die 68,5 cm breite Küchentür ist das nächste große Ziel nach
   K-6d. In der Simulation gelingt die (dort 66 cm breite) Tür bisher nur
   gerade angefahren; schräg hält Amadeus ohne Berührung davor an. Bevor
   Amadeus real durch sie fährt, wird die Anfahrt in der Simulation
   nachgebessert (MASTERPLAN §9: parallel in der Simulation).
   **Türmitte selbst finden: entschieden (10.12.2026).** Auf die Frage, ob
   Amadeus die Türmitte selbst findet, und den Vorschlag (Türmitte und
   Richtung aus der gespeicherten Karte als engste Stelle auf dem Weg
   zwischen den benannten Räumen, Haltepunkt etwa 60–80 cm davor, dort
   Feinausrichtung an beiden Türkanten mit dem Laser, gerade hindurch; bei
   Unsicherheit keine Durchfahrt, sondern Meldung, dann Markieren von Hand;
   nur bekannte Türen auf der Karte, keine Suche in unbekannten Räumen)
   wörtlich: „ja baue es wenn der entsprechende Meilenstein dran kommt“.
   Damit ist das auf Eis gelegte automatische Türerkennen (02.12.2026) nur
   für diesen engen Fall aufgehoben. Gebaut wird es als eigene Stufe nach
   K-6d, zuerst in der Simulation (68,5 cm, schräge Anfahrten), dann ohne
   Antrieb am Jetson, dann die Fahrt Flur → Küche. Bausteine aus der
   geparkten KI-Linie (Selbstausrichtung, Tür wiederfinden, gerade
   Durchfahrt; in KI-F12 dreimal am Roboter gelungen) dürfen dafür
   übernommen werden.
10. **Wiederfinden durch Umsehen: Vorschlag des Projektinhabers
   (10.12.2026),** wörtlich: „Ich habe noch eine Idee, damit er sich in Zukunft sicherer und stabiler wiederfindet, kann er ja, wenn er sich unsicher ist, zum Beispiel wenn er nur 1,12 oder so hat, kann er einmal sich auf der Stelle drehen oder vielleicht auch ein Stück nach vorwärts oder ein Stück rückwärts fahren, je nachdem wo frei ist, um so seine Position genauer zu bestimmen. Das wäre doch eine Strategie, oder?“
   Bewertung (Agent): tragfähig („aktives Wiederfinden“). Nach einer
   Bewegung mit bekanntem Weg (Odometrie) passt die richtige Lage weiter zum
   neuen Laserbild, eine falsche meist nicht; Drehen füllt zudem den vom Mast
   verdeckten Sektor (146–214°). Bausteine aus dem August: der eng begrenzte
   Suchmodus des Fahrtors (`allow_localization_search`, eigener Eingang
   `/cmd_vel_localization_raw`, höchstens 0,15 rad/s, 0,04 m/s, 0,35 m,
   110 s; Vorgabe aus) und `tools/kartierung/amcl_lokalisierungsdrehung.py`.
   Bedingungen: zuerst nur Drehen, wenn der Laser den Drehbereich frei
   zeigt; vor/zurück nur 20–30 cm in freie Richtung; Kollisionsmonitor
   bleibt; niedrige Hindernisse sieht der Laser nicht; ausgelöst nur durch
   eine Handlung Christophers, nicht von selbst beim Start. Erst in der
   Simulation (dort sind die Fahrziele Küche und Wohnzimmer mit 1,115 bzw.
   1,126 nicht eindeutig), dann mit eigener Freigabe am Roboter.
11. **Neue Hindernisse umfahren: Anforderung des Projektinhabers
   (10.12.2026, nach K-6d),** wörtlich: „Das ist aber sehr wichtig, dass der Roboter auf neue Hindernisse reagieren kann und diese zum Beispiel umfahren kann. Es kann ja sein, dass mal ein Stuhl im Weg ist oder ein Karton oder was anderes. Dann muss er ja das Hindernis erkennen und umfahren und darf dann nicht davor stehen bleiben. So was hatten wir ja schon mal gebaut vor einigen Monaten mit in dem Projekt Selbstheilung, dass er halt versucht, möglichst selber aus Situationen sich immer zu befreien“
   Bestand (Agent, nachgelesen): Die Raumfahrt plant nur auf der
   gespeicherten Karte (globale Kostenkarte ohne Laser), der Laser wirkt nur
   in der lokalen Kostenkarte und im Kollisionsmonitor, der Baum hat keine
   Recovery (`nav2_raumfahrt.yaml`, `navigate_to_pose_no_recovery.xml`).
   Die Selbstheilung hatte drei Dinge, die hier fehlen: eine live
   entstehende Karte (der Planer kannte neue Hindernisse), die
   Nahbereichssensoren in beiden Kostenkarten (auch niedrige Hindernisse;
   Simulationsfall `hindernis_im_weg`, 10 cm hoch, nur die VL53 sehen es)
   und die Heilungsleiter H0–H5 (Warten, Neu rechnen, Ziel zurückstellen,
   lokale Befreiung, Spur zurück bis 0,4 m, Hilfe in der App;
   `docs/wohnungserkundung/KONZEPT_SELBSTHEILUNG.md` §5). Grenze ohne
   Nahbereichssensoren (10.6): Der Laser misst nur etwa 75 cm über dem
   Boden; einen niedrigeren Karton oder Stuhlbeine und Sitzfläche sieht
   Amadeus nicht und kann sie weder umfahren noch davor halten.
   Vorschlag (Agent): eigene Stufe „Umfahren“ vor der Küchentür, in
   Schritten, jeder erst in der Simulation, dann ein Realtest:
   (a) der Planer sieht den Laser (Laser auch in der globalen
   Kostenkarte; der Baum plant schon jede Sekunde neu, sobald der Weg
   blockiert ist), bei versperrtem Weg kurz warten, neu planen und in der
   App „Weg versperrt“ melden; erster Realtest der Flur mit der Garderobe,
   dazu Rückfahrt und NOT-AUS aus voller Fahrt; (b) Befreien nach der
   Heilungsleiter, angepasst an die Raumfahrt; (c) für niedrige Hindernisse
   die Nahbereichssensoren – das hebt 10.6 auf und entscheidet Christopher.
   **Entschieden (10.12.2026),** wörtlich: „Genau, baue so wie besprochen und danach geht es mit der Küchentür und dem Umsehen weiter, immer schön Schritt für Schritt. Die Nahbereichssensoren lassen wir wieder komplett weg, sondern nutzen nur den Laser. Los geht es.“
   Folge: gebaut werden (a) und danach (b), je erst Simulation, dann ein
   Realtest; (c) entfällt, 10.6 bleibt. *Schritt (a) gebaut und in der
   Simulation geprüft am 10.12.2026* (STATUS; Realtest K-6e): Warten nur
   bei versperrtem Weg, Laserebene der Planung je Fahrt leer; Grenze: Steht
   ein Hindernis im Haltebereich vorn (StopVorne), hält der
   Kollisionsmonitor auch das Drehen an, Amadeus bleibt ohne Berührung
   stehen – das löst erst (b). Bekannte Grenze bleibt: Was
   niedriger als etwa 75 cm ist (Karton, Sitzfläche, Stuhlbeine), sieht
   Amadeus nicht; er kann es weder umfahren noch davor halten. Die Wohnung
   bleibt dafür präpariert (10.6). Danach die Küchentür (10.9), dann
   Umsehen (10.10).
12. **Regler und Bremszeit des Antriebs zusammen in einer Fahrt:
   entschieden (11.12.2026, nach K-6i).** Zur Wahl stand, die zwei
   Einstellungen nacheinander zu prüfen (MASTERPLAN §9.1: eine
   Verhaltensänderung je Realtest) oder zusammen. Auf die Frage „Soll ich
   die Bremszeit (100 statt 400 ms) mit in den Auftrag K-6j aufnehmen,
   sodass die nächste Fahrt beide Änderungen enthält?“ antwortete
   Christopher wörtlich: „ja baue es neu und gib mir den Promt, prüfe ob es
   noch optimalere einstellungen für den Regler gibt welcher auf mein
   Antrieb abgestimmt ist“. Davor: „ja baue es so“ (Fahrt mit der
   Drehgrenze) und „Das stimmt mich aber nicht Glücklich! Wir waren doch so
   weit schon das der Roboter Räume selbstständig befahren kann, und jetzt
   kann er nicht mal richtig navigieren.“ Folge: K-6j ändert zwei Dinge,
   abweichend von §9.1 und nur für diesen Test: die Drehgrenze des Reglers
   (20,0) und die Bremszeit des Antriebs für die Raumfahrt (100 ms; Amadeus
   hält damit auch härter an, bei jedem Stopp). Die Aufzeichnung trennt
   beide Wirkungen (Befehlsrichtung des Reglers, Umkehrzeit der Räder).
   Weitere Reglereinstellungen werden in der Simulation verglichen und
   kommen erst nach der Messung von K-6j an den Roboter (Vergleich vom
   11.12.2026: kein Kandidat belegt besser, `tools/simulation/README_RAUMFAHRT.md`).
   **Was dabei offen ausgesprochen bleibt (Gegenprüfung 11.12.2026):**
   (a) Die Bremszeit ändert die Motorsteuerung und geht ohne eigene
   Vorprobe in die Fahrt; das weicht auch von AGENTS.md §2 Regel 7 ab
   („separat geändert und separat getestet“; eigener Commit `6dd1713` und
   eigener Vertragstest, aber kein eigener Realtest) und von der Lehre aus
   AT-1b (Änderungen der Motorsteuerung mit den Befehlsformen prüfen, die
   im Betrieb vorkommen). Ausgleich im Auftrag: erste Fahrt in der
   Labormitte, in den Flur nur nach gelungener Laborfahrt mit ruhigem Halt.
   (b) Das Halten mit 100 ms ist nur gerechnet (etwa 0,1 s statt 0,4 s aus
   0,10 m/s), nicht gemessen. (c) Christopher hat beim Fahren von Hand
   250 ms als „zu ruppig“ beurteilt und 400 ms gewählt
   (`base_hardware_params.yaml`; Tempo damals nicht festgehalten). Ein Halt
   des Kollisionsmonitors (Sprung auf null) mit 100 ms kann ebenso hart
   oder härter sein. Nachricht A des Auftrags nennt ihm das vor der
   Freigabe; seine Antwort „Fahrt freigegeben“ gilt in Kenntnis davon.
   **Ergebnis nach K-6j (Christopher, 11.12.2026, wörtlich):** „Und die
   kurze Bremszeit ist kein Problem. Er ruckt und nickt nicht, das können
   wir auch so belassen.“ Die Bremszeit 100 ms bleibt für die Raumfahrt;
   Punkt (b) ist damit durch Beobachtung beantwortet (zehn Halte des
   Kollisionsmonitors in K-6j), eine Messung des Halts gibt es weiter
   nicht.
13. **Freies Erproben statt einzeln erbetener Fahrten: entschieden
   (11.12.2026, nach K-6j).** In K-6d, K-6i und K-6j liefen Fahrten, um
   die der Agent nicht gebeten hatte; in K-6j 15 von 16. Auf die Frage
   nach dem Ablauf antwortete Christopher wörtlich:
   „Zu deinen offenen Fragen. Du formulierst die Aufträge immer zu konkret. Ich will halt mal 'n bisschen mehr erfahren und mal 'n bisschen frei entscheiden und nicht genau, was der Agent sagt. Und auch nicht immer nur genau 2 oder 3 Phasen, sondern das entscheide ich dann selber im Ablauf. Und die kurze Bremszeit ist kein Problem. Er ruckt und nickt nicht, das können wir auch so belassen. Wir müssen aber jetzt bei der Software aufpassen, dass wir nicht overfitten. Das heißt, so wie es auch im globalen Auftrag steht, nicht zu sehr die Software an die Wohnung anpassen, sondern global bleiben und allgemein bleiben, sodass wir ja auch für andere Wohnungen den Roboter fahren lassen können und nicht nur auf unsere Wohnung jetzt alles fein optimieren. Das soll halt nicht so sein.“
   Folge für Fahraufträge ab jetzt:
   - **Christopher entscheidet im Ablauf**, wohin Amadeus fährt, wie oft
     und in welcher Reihenfolge; der Agent bittet nicht mehr um jede
     einzelne Fahrt und gibt keine feste Zahl von Fahrten oder Phasen vor.
   - **Was bleibt** (Sicherheit, nicht Ablauf): eine festgehaltene Freigabe
     je Sitzung („Fahrt freigegeben“) mit Bereich und Bedingungen. Der
     Bereich sind die Räume der gebundenen Karte mit Fahrziel (die
     präparierte Wohnung, 10.6); die Bedingungen wie bisher (niemand sonst
     in den Räumen, NOT-AUS der App und Not-Halt griffbereit, nichts
     Niedriges im Weg). Der Agent baut, prüft, startet und meldet „BEREIT“
     wie bisher.
   - **Der Agent liest während der ganzen Sitzung mit** (Beobachtung und
     Aufzeichnung laufen durchgehend) und meldet sich nur noch, wenn etwas
     gefährlich ist oder die Messung nicht mehr läuft: Bewegung ohne
     Mission, Antrieb oder Zustand nicht mehr in Ordnung, Aufzeichnung
     beendet. Die Sitzung endet mit Christophers Wort („fertig“).
   - **Nicht gedeckt:** Handfahrt mit der Fernbedienung, Räume ohne
     Fahrziel, Änderungen an Schutz oder Tempo, und **Versetzen von Hand
     bei laufendem Start** (2.22; dafür Start beenden und neu starten, bis
     die Lage laufend geprüft wird).
   - Die Auswertung danach bleibt bei Zahlen aus der Aufzeichnung.
   Die Einzelheiten dieses Rahmens stammen aus der Cloud-Sitzung und
   gelten, bis Christopher sie ändert; jeder Fahrauftrag druckt sie ab.
14. **Allgemein bleiben, nicht an diese Wohnung anpassen: festgehalten
   (11.12.2026).** Aus derselben Antwort (10.13): nicht „overfitten“, „so
   wie es auch im globalen Auftrag steht“ (MASTERPLAN §1: eine vorher
   unbekannte Wohnung; eine bestandene Wohnung ist noch keine allgemeine
   Zuverlässigkeit). Folge für alles, was nach K-6j gebaut wird:
   - **Keine Werte dieser Wohnung in Code oder Profilen:** keine Lagen,
     keine Sonderbehandlung einzelner Türen oder Räume, keine Fahrziele
     oder Wegpunkte als Abhilfe für eine Engstelle. Raumnamen und Fahrziele
     bleiben Daten des Nutzers, nicht Teil der Software.
   - **Grenzen und Einstellungen aus Gründen, die überall gelten:** Maße
     und Kontur von Amadeus, Eigenschaften von Laser und Antrieb,
     Kartenraster, Takt. Messungen aus dieser Wohnung dienen dazu, Fehler
     zu finden und eine allgemeine Lösung zu prüfen, nicht dazu, Zahlen
     einzupassen, bis genau diese Fahrt gelingt.
   - **Prüfen an mehr als einem Grundriss:** Was in der Simulation
     gebaut wird, muss auf verschiedenen Grundrissen und Türbreiten
     bestehen (schmale und breite Türen, andere Raumfolgen), nicht nur auf
     der gespielten Wohnung.
   - **Für die drei Befunde aus K-6j heißt das:** die Lage laufend prüfen
     mit demselben Maß und derselben Grenze wie beim Start (kein
     wohnungseigener Schwellwert); enge Durchgänge allgemein erkennen und
     gerade durchfahren (aus Karte und Laser, nicht für die Küchentür
     eingerichtet); kein Verschieben von Fahrzielen auf Türachsen als
     Abhilfe.
15. **Selbst wiederfinden und sich selbst befreien: Anforderung des
   Projektinhabers (11.12.2026, nach K-6j),** wörtlich: „Genau, wir müssen immer schön allgemein bleiben. Was mir noch aufgefallen ist, dass er halt, wenn er sich nicht selber wiederfindet, muss er halt eine kurze Drehung machen oder kurz umherfahren, um die Position zu ermitteln. Das hatten wir ja schon mal so festgelegt. Und das mit den Türen ist halt auch etwas das Problem von der Konstruktion, dass er an den Türschwellen manchmal etwas driftet und somit halt wahrscheinlich auch zu nah an die Zake kommen kann, ohne dass er was dafür kann. Aber das können wir jetzt in der Software nicht ändern. Das ist nun mal ein konstruktiver Mangel meinerseits. Damit müssen wir leben. Aber er muss sich auf jeden Fall selber wiederfinden und er darf nicht weiter so feststecken, sondern muss dann halt schauen, dass er rückwärts fahren kann oder rückwärts fährt, um sich zu befreien. Wir bleiben ja immer auf der Laserebene von 75 und dafür ist die Wohnung auch so hergerichtet und ausgebaut. Das könnten wir dann zum Beispiel in den nächsten Auftrag mit einbauen. Oder wie ist deine Vorgehensweise? Evaluiere.“
   („Zake“: die Zarge.)
   **Neu daran:** (1) Amadeus soll sich **von selbst** wiederfinden, nicht
   erst auf eine Handlung Christophers (das ändert die Bedingung aus
   10.10). (2) **Türschwellen:** An ihnen driftet Amadeus manchmal
   (Konstruktion); er kann dadurch der Zarge nahekommen. Das wird nicht in
   der Software „weggeregelt“, sondern hingenommen; die Software muss damit
   umgehen können. (3) Rückwärtsfahren zum Befreien ist gewollt (bestätigt
   10.11 Schritt b).
   **Bewertung und Vorgehen (Agent):**
   - **Paket Wiederfinden**, in dieser Reihenfolge gebaut: (a) die Lage
     laufend gegen den Laser prüfen, mit Maß und Grenze des Starts
     (schließt die Lücke aus 2.22; bei Verlust hält das Fahrtor); (b) im
     Stand von selbst neu suchen wie beim Start, mit denselben Grenzen und
     zwei übereinstimmenden Scans; (c) ist die Suche nicht eindeutig: auf
     der Stelle drehen („Umsehen“, 10.10), nur wenn der Laser den
     Drehbereich frei zeigt; kurzes Vor- oder Zurückfahren zum Umsehen erst
     danach als eigener Schritt.
   - **Paket Freikommen:** Nach einem Halt des Reglers an einer Engstelle
     einmal kurz und langsam auf der eigenen, eben gefahrenen Spur zurück
     (Vorbild H4: höchstens 0,4 m mit 0,05 m/s), neu ausrichten, neu
     versuchen; begrenzte Zahl von Versuchen, dann ehrliche Meldung.
   - **Die Pakete brauchen einander:** In einer Tür kann Amadeus weder
     drehen noch sich suchen (die Suche verlangt 0,40 m Freiraum). Steht er
     dort fest, muss er zuerst zurück.
   - **Türschwellen:** Der Drift selbst bleibt. Die laufende Prüfung der
     Lage fängt den Fehler der Odometrie, das Freikommen den Halt an der
     Zarge. K-6k zeigt aus der Aufzeichnung, wie er an der Küchentür stand.
   - **Allgemein (10.14):** nichts davon wird für die Küchentür
     eingerichtet; geprüft wird in der Simulation an mehreren Grundrissen
     und Türbreiten.
   - **Ablauf:** beide Pakete je mit eigenem Schalter (Vorgabe aus), so
     dass sie in einer Sitzung des freien Erprobens (10.13) nacheinander
     eingeschaltet werden können und die Aufzeichnung ihre Wirkung trennt;
     jedes zuerst in der Simulation, jedes mit eigener Gegenprüfung
     (Fahrtor, Wächter und Kollisionsmonitor sind Schutzbereiche: eigene
     Änderung, eigener Test).
   - **Was offen ausgesprochen werden muss:** Die Laserebene schützt
     **nicht nach hinten**. Der Mast verdeckt 146 bis 214°, also genau den
     Bereich hinter Amadeus; der Kollisionsmonitor hält nur vorn. Beim
     Rückwärtsfahren schützt allein, dass er nur über Boden zurückfährt,
     den er eben selbst befahren hat, kurz und langsam. Steht inzwischen
     etwas oder jemand dahinter, sieht er es nicht. Das braucht die
     ausdrückliche Bestätigung des Projektinhabers, bevor es an den Roboter
     kommt.
   **Bestätigt (11.12.2026),** auf die Frage „Bist du damit einverstanden,
   dass Amadeus zum Befreien bis zu 40 cm rückwärts fährt, obwohl er nach
   hinten nichts sieht?“ wörtlich: „Ich bin einverstanden und wie du gesagt
   hast, er kann dann halt nur rückwärts fahren, wenn er zuvor den Bereich
   passiert hat und somit weiß, dass da frei ist.“ Bedingung damit
   festgelegt: rückwärts **nur über eben selbst befahrenen Boden** (die
   eigene Spur), höchstens 0,4 m, langsam; ohne solche Spur (etwa direkt
   nach dem Start oder nach einem Versetzen) kein Rückwärtsfahren.

### 10.16 Bauauftrag: Simulation und beide Pakete (11.12.2026)

**Auftrag des Projektinhabers** (wörtlich): „Ja, passe die Simulation an
und baue dann beide Pakete.“ Für jedes der drei Teile gibt es einen
Entwurf mit Gegenprüfung und Überarbeitung (Arbeitsunterlagen in der Cloud,
nicht im Repository). Festgelegt vom Agenten (Integrator), soweit es keine
Entscheidung des Projektinhabers braucht:

- **Reihenfolge:** Simulation zuerst (erst was Wiederfinden braucht), dann
  Wiederfinden, dann Freikommen. Jeder Schalter Vorgabe aus, „aus“ verhält
  sich wie heute (mit Referenzen und einer Grundlinie der heutigen
  Simulation geprüft). Fahrtor, Wächter, Kollisionsmonitor, der
  Missionsdienst und das Prüfwerkzeug werden je einzeln geändert und
  getestet.
- **Simulation:** eigene Odometrie getrennt von der wahren Lage (Schlupf,
  Kreisel, Türschwelle), Versetzen von Hand (auch in laufender Mission),
  Laserstörungen, Karte ungleich Welt, mehrere Aufträge je Lauf, mehrere
  erfundene Grundrisse mit Türen von 0,66 bis 0,90 m, darunter zwei gleich
  aussehende Zimmer; Bewertung in der Welt, die bestätigten Grenzen
  (0,4 m, 0,05 m/s) ohne Zuschlag.
- **Wiederfinden** in Stufen hinter einem Schalter
  (`aus`, `beobachten`, `pruefen`, `suchen`, `umsehen`): `beobachten` rechnet
  nur und handelt nicht (zuerst so am Roboter); `pruefen` hält bei Verlust
  über den Wächter; `suchen` sucht im Stand neu; `umsehen` dreht auf der
  Stelle, aber **nur mit einem eigenen, bestätigten Zusatzschalter**, weil
  der Laser direkt hinter Amadeus nichts sieht (Frage an den
  Projektinhaber, noch offen). Nach K-6k zusätzlich: Strahlen, die im
  kartierten Freiraum an etwas Neuem enden, zählen nicht gegen die Lage;
  eine Suche, die an etwas dicht vor dem Laser scheitert, meldet nicht
  „verloren“, solange nichts für ein Versetzen spricht; nach erkanntem
  Verlust wird die lokale Kostenkarte geleert; eine Lage in einer belegten
  Zelle der Karte gilt als widerlegt; wo die Suche nicht möglich ist (enge
  Stelle), sagt Amadeus das. Nach dem Wiederfinden bleibt die Fahrt
  beendet; der Nutzer beauftragt neu. Kein Umsehen vor der ersten Freigabe
  nach dem Start. `pruefen` kommt nur zusammen mit `suchen` an den Roboter.
- **Freikommen:** Die Spur führt und prüft das Fahrtor. Zurück nur, wo die
  Räder eben vorwärts waren und das Gehäuse die Fläche eben überstrichen
  hat (2 cm Rand, das Polster des Fußabdrucks); nach einer Wende, einem
  engen Bogen oder mehr als etwa 3° Drehen keine Rückfahrt. Höchstens
  0,4 m mit befohlenen 0,049 m/s (der Antrieb rundet 0,05 auf 0,0503),
  zwei Rückfahrten je Stelle (die zweite beendet die Fahrt frei stehend),
  vier je Fahrt, Spur nur in derselben Fahrt und höchstens 25 s alt. Nur
  mit `wiederfinden` ab `pruefen` (ohne bestätigte Lage keine Rückfahrt,
  auch nicht in der Tür). Ist der Haltebereich belegt, fährt Amadeus nicht
  zurück; der Kollisionsmonitor bleibt unverändert die letzte Instanz (die
  „Weiche“ an ihm vorbei ist verworfen). Vor dem ersten Start mit Antrieb
  steht eine Antriebsprobe rückwärts (aufgebockt, dann freies Labor), je
  mit eigener Freigabe.
- **Am Jetson ohne Antrieb vorab:** Die Lageprüfung und die Spurregel
  werden offline an der Aufzeichnung von K-6j nachgerechnet (Fehlalarme in
  guten Fahrten; hätte die Spurregel den Halt an der Küchentür befreit?).
- **Fragen an den Projektinhaber** (einzeln, wenn das jeweilige Paket so
  weit ist): Umsehen trotz unsichtbarem Heckbereich (beantwortet am
  12.12.2026: ja, Abschnitt 10.18); die 2 cm Rand und die Strenge der
  Spurregel.
- **Nachtrag 12.12.2026 (nachts, Agent):** Freikommen ist gebaut, mit
  Vorgabe aus (Stand im STATUS). Strenger als oben: Das Fahrtor beendet
  jede Rückfahrt auch selbst nach 3,5 s ohne Fortschritt und nach einer
  festen Frist. In der Simulation fuhr Amadeus damit kein einziges Mal
  rückwärts: Gerade Anfahrten kamen durch die engen Türen, gehalten hat
  der Regler nur nach Drehen auf der Stelle, und dort erlaubt die strenge
  Spurregel keine Rückfahrt. Das stützt die Rechnung oben (die meisten
  Halte nach Drehen befreit sie nicht) und gehört zur offenen Frage an den
  Projektinhaber. Ob sie echte Halte befreit hätte, rechnet zuerst die
  Auswertung an der Aufzeichnung K-6j nach (am Jetson, ohne Start).
  Beantwortet am 13.12.2026: auch die gebogene Spur rückwärts (10.19).

### 10.17 Schieben bei laufendem Start (12.12.2026)

**Frage des Agenten:** Wenn Amadeus mit Wiederfinden auf Stufe `suchen`
zweimal vergeblich gesucht hat, meldet die App „braucht Hilfe“. Darf er
dann bei laufendem Start von Hand an eine freie Stelle geschoben werden,
damit er selbst weitersucht, oder bleibt es bei „Start beenden, schieben,
neu starten“?

**Antwort des Projektinhabers** (wörtlich): „Ja er darf während laufendem
Start von Hand verschoben werden“.

Umsetzung (Agent):

- **Wirksam bei „braucht Hilfe“** in einem Stand mit Wiederfinden ab
  Stufe `suchen`. Der Wächter erkennt das Schieben als Bewegung ohne Befehl,
  beginnt einen neuen Fall und sucht nach dem Stillstand neu, mit neuen
  Versuchen. Das ist mit der Stufe `suchen` gebaut und getestet; neu sind
  nur die Texte. App: „… braucht Hilfe: an eine freie Stelle schieben (etwa
  in die Mitte des Raums) und dabei etwas drehen, dann sucht er von selbst
  neu. Sucht er nicht neu: Start beenden und neu starten.“ Das
  Prüfwerkzeug rät dasselbe.
- **Grenze:** Beim Schieben stehen die Räder; die Odometrie sieht nur die
  Drehung (K-6k: 0,00 m Weg, Drehung über den Kreisel). So bewegt der
  Projektinhaber Amadeus seit Beginn von Hand (Angabe vom 12.12.2026): Er
  hebt ihn etwas an und bewegt ihn nur über die Stützräder, weil die
  Antriebsmotoren gesperrt sind. Gerades Schieben
  ohne Drehung (unter etwa 3°) bemerkt der Wächter nicht. Dann bleibt er
  bei „braucht Hilfe“, ohne Freigabe; daher „dabei etwas drehen“ und der
  Neustart als Rückfall.
- **Zu anderen Zeiten** gilt die Erlaubnis noch nicht. Gemeint ist: Die
  Lage gilt als bestätigt (etwa nach einem Halt vor einer Tür), oder die
  erste Suche nach dem Start läuft. Dann bemerkt der Wächter mit `suchen`
  ein Schieben nur, wenn die laufende Lageprüfung danach widerspricht.
  Kleine Verschiebungen und solche längs eines Flurs können unbemerkt
  bleiben; die Drehung allein läuft dort nur als Schatten mit. Gelten wird
  die Erlaubnis dort erst, wenn die Bewegung ohne Befehl die Freigabe
  entzieht: der Zusatz „Bewegung ohne Befehl scharf“, noch nicht gebaut,
  vorher an Aufzeichnungen nachgerechnet. Bis dahin: Start beenden,
  schieben, neu starten.
- **Am Roboter heute:** Sein Stand hat kein Wiederfinden. Dort gilt
  „Amadeus bei laufendem Start nicht von Hand versetzen“ unverändert, bis
  ein Auftrag einen Stand mit `suchen` startet.
- **Nachtrag 12.12.2026 (abends, Agent):** Der Zusatz „Bewegung ohne Befehl
  scharf“ ist gebaut (`wiederfinden_bewegung_scharf`, Vorgabe aus) und in
  der Simulation geprüft (STATUS 12.12.2026 abends). Schieben mit Drehung
  entzieht die Freigabe nach etwa 0,1 s. Gerades Schieben ohne Drehung
  bemerkt er nicht; dort widerspricht nur die Lageprüfung, in der
  Simulation nach 0,4 bis 0,8 s, und so lange könnte ein Auftrag noch
  angenommen werden. Vor der ersten Freigabe nach dem Start wertet nichts
  eine Bewegung von Hand. Die Bedingung „die Software bemerkt jedes
  Schieben“ ist damit nicht erfüllt: **Zu anderen Zeiten gilt die
  Erlaubnis weiter nicht.** Am Roboter eingeschaltet wird der Zusatz erst
  nach der Nachrechnung in Aufzeichnungen echter Missionen und mit einem
  festgehaltenen Auftrag, zuerst ohne Antrieb.

### 10.18 Umsehen trotz unsichtbarem Heckbereich (12.12.2026)

**Frage des Agenten** (offene Frage aus 10.16): Direkt hinter Amadeus sieht
der Laser nie etwas (der eigene Mast verdeckt). Beim Drehen auf der Stelle
schwenken die hinteren Ecken genau durch diesen Bereich. Eine Wand oder
einen Schrank dahinter erkennt er, einen Menschen, eine Stuhllehne oder ein
Stuhlbein direkt dahinter nicht. Schutz: langsam (Heckecke etwa 4 cm/s),
Abbruch, wenn die Drehung stockt, höchstens drei Vierteldrehungen je
Verlust. Eine leichte Berührung ist damit nicht ausgeschlossen. Soll sich
Amadeus zum Wiederfinden trotzdem selbst auf der Stelle drehen dürfen?

**Antwort des Projektinhabers** (wörtlich): „Ja das darf er“.

Umsetzung (Agent):

- Das ist die Bestätigung, die der Entwurf für die Stufe `umsehen`
  verlangt. Gebaut wird sie wie geplant mit dem eigenen Zusatzschalter
  (`wiederfinden_heck_bestaetigt`, Vorgabe aus), damit die Bedingung im
  Start, im Prüfwerkzeug und in den Tests sichtbar bleibt.
- Gebaut ist `umsehen` noch nicht; es kommt nach der Simulation zu
  `suchen`. Am Roboter läuft es zuerst ohne Antrieb. Mit Antrieb nur in
  einem Auftrag mit eigener festgehaltener Freigabe (unverändert).
- **Für den Ablauf am Roboter:** Gedreht wird erst, wenn die Suche im Stand
  gescheitert ist, also frühestens einige Sekunden nach dem Absetzen.
  Steht jemand seitlich näher als 0,50 m, dreht Amadeus nicht, weil der
  Laser ihn sieht. Direkt hinter ihm sieht er niemanden. Deshalb nach dem
  Absetzen einen Schritt zur Seite oder nach vorn treten und nicht direkt
  hinter ihm stehen bleiben.
- **Nachtrag 12.12.2026 (spät, Agent):** `umsehen` ist gebaut und in der
  Simulation geprüft, mit beiden Schaltern auf aus (Stand und Zahlen im
  STATUS). Zwei Punkte gehen über die Frage oben hinaus:
  - Der Abbruch „Drehen blockiert“ greift nur bei einem **festen**
    Gegenstand hinter Amadeus. Einen leichten (Tasche, Stuhlbein, Fuß)
    würde er mit etwa 4 cm/s weiterschieben, bis der Schritt von etwa 90°
    endet, in bis zu drei Schritten. Wie der Antrieb bei blockiertem Rad
    reagiert, wird aufgebockt gemessen. Das Ergebnis geht vor der ersten
    Fahrt mit `heck_bestaetigt` an den Projektinhaber.
  - Strenger als gefragt: Auch ein Gegenstand bis 2 cm neben der eigenen
    Kontur sperrt das Drehen (wie beim Start, höchstens 3 Laserpunkte).

### 10.19 Freikommen: auch die gebogene Spur rückwärts (13.12.2026)

**Frage des Agenten** (offene Frage aus 10.16, nach Bau und Simulation des
Pakets Freikommen): „Wenn Amadeus an einer engen Stelle hängt, darf er
heute nur gerade zurücksetzen, höchstens 40 cm, und höchstens 2 cm neben
der Spur, die er gerade vorwärts gefahren ist. In der Simulation hat ihn
das nie befreit: Er blieb nur nach Drehen auf der Stelle hängen, und dann
ist gerades Zurücksetzen nicht erlaubt. Wie soll es weitergehen?“
Angeboten: erst an der Aufzeichnung messen (empfohlen); die strenge Regel
so lassen; „Auch gebogen zurück: Neues Folgepaket: Er fährt seine eigene,
auch gebogene Spur rückwärts nach und lenkt dabei. Hilft öfter, braucht
aber einen eigenen Sicherheitsentwurf und deutlich mehr Bauzeit.“

**Antwort des Projektinhabers** (Auswahl im Dialog): „Auch gebogen
zurück“.

Umsetzung (Agent):

- Ein Folgepaket zum Freikommen: Amadeus macht seine eben gefahrene
  Bewegung rückwärts rückgängig, auch Bögen und Drehen auf der Stelle, und
  lenkt dabei. Die Bedingung vom 11.12. bleibt: nur auf der eigenen Spur,
  höchstens 0,4 m, langsam; nur in laufender Fahrt mit bestätigter Lage;
  der Kollisionsmonitor bleibt die letzte Instanz.
- Der Rand von 2 cm neben der eigenen Spur bleibt (die Frage nannte ihn,
  der Projektinhaber hat ihn nicht beanstandet).
- Zuerst ein eigener Sicherheitsentwurf mit Gegenprüfung in der Cloud,
  dann der Bau mit eigenem Schalter (Vorgabe aus) und eine Simulation, in
  der Amadeus wirklich zurücksetzt (Engstelle nach Drehen auf der Stelle
  und aus dem Bogen). Das gerade Freikommen bleibt erhalten.
- Die Auswertung „was wäre gewesen“ an den Aufzeichnungen rechnet dann
  beide Regeln, damit der Auftrag ohne Antrieb am Jetson beide vergleicht.
- Am Roboter ändert sich nichts: kein Auftrag, alle Schalter aus; mit
  Antrieb erst nach der Antriebsprobe rückwärts und mit eigener
  festgehaltener Freigabe.
- **Nachtrag 13.12.2026 (Agent): Entwurf und Gegenprüfung liegen vor**
  (Arbeitsunterlage in der Cloud). Die Leitidee „Bewegung rückgängig
  machen“ trägt: Amadeus folgt der eben gefahrenen Bewegung rückwärts, auch
  Bögen und Drehen; jede Ecke bleibt höchstens 15 mm neben dem Weg, das
  Gehäuse höchstens 2 cm außerhalb der Fläche, die es eben überstrichen
  hat, kein Gehäusepunkt schneller als 0,05 m/s. Die 0,4 m zählen als Weg
  der schnellsten Ecke; danach kann er etwa 30° zurückdrehen und noch
  19 cm zurückfahren. Im Modell einer Tür erlaubt das an 64 bis 97 % der
  Halte beim Drehen eine Rückfahrt (gerade Regel 14 bis 75 %); danach ist
  die gewollte Drehung nur in 25 bis 58 % frei. Durch die Tür kommt er
  damit also nicht sicher. Umfang: etwa 18 Commits.
- **Befund am gebauten geraden Freikommen** (Entwurf und Gegenprüfung):
  Läuft beim Zurücksetzen ein Rad verzögert an, schwenkt Amadeus um das
  stehende Rad, und eine Ecke kommt im Modell 17 bis 57 mm außerhalb der
  eben überstrichenen Fläche und bis 0,067 m/s schnell. Außerdem kann das
  Wegdriften des Kreisels im Stand die Spur in der Welt verschieben.
  **Bedingung vor jeder Fahrt mit `freikommen` und Antrieb:** ein eigener
  Fix im Fahrtor und im Knoten (Anlauf und Gleichlauf je Rad, gemessenes
  Tempo, Eckenabstand) und eine aus der gemessenen Drift begrenzte
  Spurdauer. Heute sperrt der Start `freikommen` mit Antrieb ohnehin, bis
  die Antriebsprobe belegt ist.
- **Reihenfolge (Agent, nach „erst messen, dann erklären“):** Zuerst nur
  die Werkzeuge zum Messen (Regelbaustein und Auswertungen: wie viele echte
  Halte in K-6i und K-6j kamen nach Drehen oder im Bogen, und welche Regel
  hätte sie befreit; Kreiseldrift im Stand; Drehung laut Rädern gegen
  Kreisel), dann ein Auftrag ohne Antrieb am Jetson zusammen mit der
  Stufe `suchen`. Erst mit diesen Zahlen folgen der Fix am geraden Paket
  und der Bau des gebogenen. Danach kommt die eine Frage an den
  Projektinhaber: ob das Zurückdrehen zu den 40 cm zählt.
- **Nachtrag 13.12.2026 (abends, Agent): Messung K-6l** (Abschnitt 2.24).
  Der einzige echte Halt an einer Engstelle (Küchentür) kam nach gerader
  Anfahrt; das gebaute gerade Freikommen hätte dort 0,40 m erlaubt, sein
  Auslöser hätte den Halt aber nicht erkannt. Die gebogene Regel hätte an
  keinem Halt mehr erlaubt. Der Agent empfiehlt, das gebogene Paket
  zurückzustellen und zuerst das gerade zu berichtigen (Auslöser, Anlauf
  und Gleichlauf der Räder). Frage an den Projektinhaber gestellt; seine
  Rückfrage: „gäbe es einen vorteil des gebogenen zurücksetzen gegenüber
  des geraden zurückstellen?“

### 10.20 Gebogenes Zurücksetzen zurückgestellt, das gerade wird berichtigt (13.12.2026)

**Frage des Agenten** (nach K-6l, Abschnitt 2.24): Der einzige echte Halt
an einer Engstelle kam nach gerader Anfahrt; das gebaute gerade
Zurücksetzen hätte dort 40 cm erlaubt, aber nicht ausgelöst; das gebogene
hätte an keiner Stelle mehr geholfen. Auf die Rückfrage des
Projektinhabers nach dem Vorteil des gebogenen hat der Agent erklärt: Es
hilft nur nach Drehen auf der Stelle oder in einer Kurve, kam in den
Fahrten nicht vor, bringt ihn im Modell nur etwa in jedem zweiten Fall
durch, seine Prüfung Räder gegen Kreisel hätte fünfmal falsch gesperrt,
und es kostet etwa 18 Änderungen. „Soll ich das gebogene Zurücksetzen
vorerst zurückstellen und das gerade berichtigen?“

**Antwort des Projektinhabers** (wörtlich): „ja“.

Umsetzung (Agent):

- Das gebogene Zurücksetzen wird nicht gebaut. Entwurf (Arbeitsunterlage
  in der Cloud), Regelbaustein `freikommen_weg.py` und die Auswertung 6
  Teil B bleiben erhalten; jede künftige Aufzeichnung rechnet mit, ob es
  geholfen hätte. Zeigen sich Halte nach Drehen, wird neu entschieden.
- Das gerade Zurücksetzen wird berichtigt: (a) der Auslöser, der den Halt
  an der Küchentür nicht erkannt hätte – zuerst wird an K-6j gemessen, was
  der Regler dort wirklich sendete und wann der Auslöser rechnet; (b) die
  Sicherung, falls ein Rad verzögert anläuft (Anlauf und Gleichlauf je
  Rad, gemessenes Tempo, Eckenabstand; Befund vom 13.12.2026, 10.19). Beides
  ist Bedingung vor jeder Fahrt mit `freikommen` und Antrieb.

### 10.21 Startplatz: 20 cm statt 50 cm (14.12.2026)

**Anlass** (K-6n, 14.12.2026): Nach der gescheiterten Fahrt ins Wohnzimmer
und am Anfang des dritten Laufs meldete `raumfahrt_pruefen.py --zustand`
„Startplatz zu eng (Freiraum 0,44 m bzw. 0,41 m auf der Karte, mindestens
0,50 m)“, im zweiten Lauf zusätzlich 55 bis 61 Laserpunkte im Drehbereich
(bis 0,50 m um base_link). Damit war der Auftrag nicht bereit, obwohl
Amadeus im Flur stand.

**Vorgabe des Projektinhabers** (wörtlich): „diese beschissenen 50 cm
verhindern die Fahrt! So kann er in einem engen Flur überhaupt nicht
starten, diese Grenze muss auf 20cm herab gesetzt werden.“

Umsetzung (Agent):

- `raumfahrt_pruefen.py`: eigene Grenze `STARTPLATZ_FREIRAUM_M = 0.20`
  für den Freiraum am Startplatz auf der Karte (dieselbe Rechnung wie
  bisher). Zwischen 0,20 und 0,50 m nennt die Zeile einen Hinweis, kein
  Grund.
- Die Laserpunkte im Drehbereich (bis 0,50 m) sperren den Start nicht mehr,
  sie stehen nur noch als Hinweis da. Ein Ring von 0,20 m läge ganz in der
  eigenen Kontur und im Mastsektor (nachgerechnet mit `turn_area`: nie ein
  Punkt), eine Prüfung mit 0,20 m wäre also wirkungslos.
- Weiter sperren: weniger als 0,20 m frei auf der Karte, Punkte im
  Haltebereich ab der Grenze des Kollisionsmonitors (4), Punkte in der
  eigenen Kontur (mehr als 3).
- Fahrziele behalten 0,50 m (10.8; App, `raumauftrag.py`). Die Simulation
  prüft den Startplatz mit derselben neuen Grenze.

Folge (Agent): Unter 0,50 m kann der Haltebereich vorn beim Drehen auf der
Stelle ein Hindernis erfassen; dann hält der Kollisionsmonitor auch das
Drehen an, und die Fahrt scheitert. Unter 0,39 m können die vorderen Ecken,
unter 0,26 m die hinteren Ecken beim Drehen anstoßen; seitlich und hinten
hält nichts an. Fährt Amadeus vom Startplatz entlang des Flurs los, dreht
er meist nur wenig; ob er sich dabei festfährt, zeigt die Fahrt.

### 10.22 Selbstheilung nach einem Sensor-Halt in der Raumfahrt (14.12.2026)

**Anlass** (K-6n, Lauf 1): Nach einer kurzen Unterbrechung von Kreisel oder
Radsensoren (HOLD der HWT-Prüfung) meldete das Fahrtor bis zum Neustart
„awaiting_explore_resume“. Die Prüfung selbst hatte sich erholt; die Sperre
im Fahrtor löste nur der Erkunder mit RESUME, und der läuft in der
Raumfahrt nicht.

**Aussage des Projektinhabers** (wörtlich, auf die Frage nach einem neuen
Lauf): „Ich fahre gleich noch mal, brauche keinen neuen prompt, die
Selbstheilung sollte doch aber soleche probleme eigentlich beheben!“ und
nach dem dritten Lauf: „Und in der letzten Fahrt war er auch wieder nicht
bereit wegen irgend welche Sensoren!“

Umsetzung (Agent, Schutzbereich Fahrtor, eigener Commit und Test):

- Neuer Schalter des Fahrtors `hwt_release_without_explorer` (Vorgabe
  false, nur beim Start setzbar, nur ohne Erkunder, ohne alten Suchmodus
  und ohne Stage-3-Diagnose); `raumfahrt_kern.launch.py` setzt ihn true.
- Damit löst das Fahrtor die Sperre selbst, wenn eine Sekunde lang
  ununterbrochen gilt: Prüfung HEALTHY, kein verriegelter Fehler, Quellen
  gesund; Missionsdienst frisch, keine laufende Fahrt (idle, success,
  failed oder canceled), kein Abbruch anhängig; auf keinem Eingang des
  Fahrtors (Nav2, Umsehen, alte Suche, Freikommen, Stage 3) ein frischer
  Befehl ungleich null; letzte Radmessung frisch, gültig und in Ruhe
  (höchstens 0,01 m/s und 0,03 rad/s).
- Eine Fahrt, die der Halt unterbrochen hat, läuft nicht weiter: Nur
  Befehle nach der Freigabe zählen, die nächste Fahrt braucht einen neuen
  Auftrag aus der App. Ein Umsehen-Fenster aus der Zeit der Sperre ist mit
  der Freigabe verbraucht; drehen darf erst ein neues (Gegenprüfung vom
  14.12.2026). NOT-AUS, Lage, TF und alle anderen Bedingungen
  bleiben.
- Während das Fahrtor wartet, heißt der Grund `awaiting_idle_at_rest`.
- Nicht gelöst wird ein verriegelter Fehler (TERMINAL_FAULT): beim dritten
  Ausfall derselben Quelle, nach 5 s ohne Erholung oder bei einem Ausfall,
  den die Prüfung nicht für vorübergehend hält (etwa Radsensoren ohne
  laufende Neusynchronisierung, Kreiseltreiber mit 3 oder mehr Fehlern in
  Folge; `hwt601_fusion_health.py`, `_recoverable`). Dann bleibt nur ein
  Neustart; die Zeile „HWT-Verlauf“ im Prüfwerkzeug nennt die Ursache.

### 10.23 Auslöser des Freikommens: „Kollisionsmonitor hält vorn, Nav2 will fahren“ (14.12.2026)

**Anlass** (K-6n, Archiv): Vor der Stube fuhr Amadeus in einem Bogen
(0,40 m, 20°) an die Türzarge; danach 38 bis 39 Laserpunkte im
Haltebereich vorn. Der Regler wollte auf der Stelle weg drehen, der
Kollisionsmonitor ließ 10 s lang nichts durch, auch in den nächsten zwei
Fahrten. Der heutige Auslöser hätte nicht gegriffen (Anlass
`keine_engstelle` bzw. `kein_laserhindernis`, er verlangt Nullbefehle des
Reglers). Beobachtung des Projektinhabers: „So was darf halt nicht
passieren, dass er sich selber festfährt und dann jegliche Aktion
verweigert.“

**Entscheidung des Projektinhabers** (wörtlich): „Baue so und beachte
entsprechend beim jetzigen und bei den nächsten Aufträgen den neuen Befund:
Der Auslöser muss deshalb heißen: ‚Kollisionsmonitor hält vorn, Nav2 will
fahren‘.“

Umsetzung (Agent):

- Ab K-6o rechnet jeder Auftrag den neuen Auslöser an jedem Halt nach
  (`raumfahrt_messung.py`, Auswertung 6 Teil A: „Monitor hält vorn“ = mehr
  als 3 Punkte im Haltebereich, „Nav2 will fahren“ = letzter Reglerbefehl
  ungleich null und höchstens 1 s alt); der Bericht nennt je Halt „neuer
  Auslöser ja/nein“.
- Jeder künftige Bau des Freikommens nimmt diesen Auslöser statt des
  heutigen.

Folge (Agent, aus der Aufzeichnung K-6n, Auswertung 6): **Der neue Auslöser
allein befreit Amadeus nicht.**

- Der Kollisionsmonitor hält bei belegtem Haltebereich jede Bewegung an,
  auch rückwärts (Aktion `stop` kennt keine Richtung). Darum bricht das
  Freikommen heute in diesem Fall ab (`haltebereich_belegt`), und die
  Vorschau ergab an allen drei Halten 0,00 m.
- Beide Spurregeln fanden an der Türzarge keinen Rückweg (gerade und
  gebogen 0,00 m, `keine_spur`); warum, ist noch nicht geklärt.
- Damit Amadeus dort von selbst frei kommt, muss eine Bewegung weg vom
  Hindernis (gerade zurück) am Kollisionsmonitor vorbeikommen, während vorn
  etwas im Haltebereich steht. Das ist eine Änderung im Schutzbereich
  Kollisionsmonitor: eigener Entwurf, eigene Entscheidung, eigener Test.

Nachtrag (Agent, 14.12.2026, nach „Ja, fange mit der Ergänzung an“):

- Der Kollisionsmonitor des Roboters (`nav2_collision_monitor` 1.1.20,
  Humble; Quelltext gelesen) kennt beim Haltebereich (Aktion `stop`) keine
  Richtung: belegt heißt jede Bewegung null. Er kann einen Bereich zur
  Laufzeit ein- und ausschalten (Parameter `enabled`) und kennt die Aktion
  `approach` („Annäherung“: rechnet den Befehl 2 s voraus und bremst nur,
  was die Kontur in ein Hindernis führt; ab 3 Punkten schon in der Kontur
  hält auch sie alles an).
- An der Türzarge kam Amadeus im Bogen (Halbmesser etwa 0,8 m). Die gerade
  Spurregel erlaubt nach so einem Bogen 0 cm zurück (nachgestellt: nach
  gerader Anfahrt 0,38 m, nach Bogen mit 2 m Halbmesser 0,20 m).
- Zwei Wege: **A** – nur während einer Rückfahrt den Haltebereich aus,
  vorwärts alles wie heute; für die Türzarge zusätzlich das gebogene
  Zurücksetzen (10.19, zurückgestellt). **B** – Annäherung statt hartem
  Halt: bremst vor Hindernissen, lässt Wegdrehen und Zurückweichen zu,
  bremst beim Drehen auch an den Ecken; ändert das Bremsen jeder Fahrt.
- Vor der Wahl wird gemessen: Auswertung 6 Teil D rechnet an jedem echten
  Halt nach, was Weg B durchgelassen hätte (Projektinhaber: „ja“ auf
  „Soll ich die Auswertung für Weg B jetzt bauen?“).

### 10.24 Schlafzimmer außen vor, roter Faden Freikommen (14.12.2026)

**Anlass:** Auswertung K-6o (2.27): Schlafzimmer für den Planer nicht
erreichbar, Bad und Küche hinter engen Türen.

**Christopher** (wörtlich, nach dem Nachmessen): „Badtür und Küchentür sind
68 Zentimeter breit. Das Schlafzimmer lassen wir jetzt mal außen vor. Die
Tür ist breit genug, aber zwischen Bett und Ankleideschrank sind nur 60
Zentimeter. Deswegen lassen wir das Schlafzimmer als Problemstelle außen
vor. Lass uns erstmal strukturiert weiterarbeiten. Wir wollten doch erstmal
nochmal testen, in den nächsten Schritten selbst befreien durch
Zurückfahren und dann gebogenes Zurückfahren, soweit ich mich erinnern
kann. Also lass uns jetzt nicht überstürzen oder verhaspeln, sondern den
roten Faden erstmal weiter verfolgen.“

Umsetzung (Agent):

- Das Schlafzimmer ist bis auf Weiteres kein Ziel der Raumfahrten; es wird
  weder in Aufträgen angefahren noch bei Änderungen am Fahren
  berücksichtigt.
- Reihenfolge: (1) gerades Freikommen am Roboter prüfen und einschalten,
  (2) danach das gebogene Zurücksetzen (10.19, 10.20) neu entscheiden.
  Weg A/B (10.23) und Änderungen am Durchfahren enger Türen kommen erst
  danach.
- **Bedingung (a) aus 10.20 ist durch Messung erfüllt, ohne Codeänderung:**
  Teil C rechnet wie der Knoten zum Zeitpunkt der Frage des Baums. An der
  Küchentür in K-6j (Fahrt 8) sendete der Regler 1,50 s null, Anlass
  „regler“, gerade Spurregel 0,40 m; in K-6o alle vier Halte des Reglers
  „regler“. Die frühere Aussage (K-6l, nach Teil A), der Auslöser hätte
  nicht gegriffen, rechnete 2 s nach Beginn des Halts, als der Regler schon
  schwieg. Bedingung (b) (Anlauf-Sicherung) ist eingespielt.
- Vor der ersten Fahrt mit `freikommen` und Antrieb fehlt nur noch die
  Antriebsprobe rückwärts: FK-P aufgebockt, dann FK-L im freien Labor, je
  mit eigener Freigabe; danach setzt ein Commit `RUECKWAERTS_PROBE`,
  `ANHALTEWEG_M` und die Frist ohne Fortschritt.
- Erwartung: Gerades Freikommen hilft, wenn Amadeus gerade in die Enge
  gefahren ist (Küchentür K-6j). In K-6o kam er an Badtür und Küche im
  Bogen an (gerade Spurregel 0,00 m); dort hilft erst das gebogene
  Zurücksetzen. An der Türzarge (K-6n) hielt der Kollisionsmonitor auch das
  Zurücksetzen an (10.23, Weg A/B).

### 10.25 Echte Wohnung höchstens als Gegenprobe, nie zum Einstellen (14.12.2026)

**Anlass:** Nach K-6o fragte Christopher, ob die ganz kartierte Wohnung in
die Simulation der Cloud kommen kann.

**Christopher** (wörtlich): „Ja, schreibe K-6p, mach gleichzeitig auch eine
Vorüberlegung, ob es sinnhaft wäre, dass du meine Wohnung, die ja komplett
kartografiert wurde, in deine Simulation hochlädst und unsere
Softwareänderungen auch anhand der echten Wohnung einmal probierst. Würde
das gehen? Natürlich müssten wir sehr aufpassen, und das müsstest du dir in
dein Gedächtnis abspeichern, dass wir nicht overfitten wollen und eine
Feinabstimmung auf die Wohnung anstreben, sondern wir wollen ja
generalisieren, dass unsere Software dann auf x-beliebige Wohnungen
funktioniert.“ (Gemeint ist: keine Feinabstimmung auf die Wohnung.)

**Entschieden (Grundsatz, ergänzt 10.14):** Die Software wird für beliebige
Wohnungen gebaut, nicht auf diese abgestimmt. Für jeden Agenten gilt:

1. **Gegenprobe, nie Stellschraube.** Die echte Wohnung prüft höchstens
   eine schon entschiedene Änderung zusätzlich. Kein Wert, keine Grenze,
   kein Sonderfall und keine Erwartung eines Tests wird aus ihr abgeleitet
   oder so lange verändert, bis sie besteht.
2. **Erst die gespielten Grundrisse.** Jede Änderung am Fahren besteht
   zuerst auf mehreren gespielten Grundrissen (heute g0 bis g3 mit ihren
   Szenarien), erst danach kommt eine Gegenprobe. Hilft eine Änderung nur
   der echten Wohnung, nicht den gespielten Grundrissen, wird sie nicht
   übernommen.
3. **Aus einem Befund wird eine Art, keine Zahl.** Scheitert eine
   Gegenprobe, wird die Stelle in Worten beschrieben (etwa „enge Tür am
   Ende eines Flurs, im Bogen angefahren“), ohne Lagen dieser Wohnung. Maße
   gehen nur als Spanne ein, wie sie in Wohnungen allgemein vorkommt, nie
   als Einzelwert von hier. Die Stelle wird als gespielte Stelle mit
   Streuung nachgebaut (mehrere Breiten, Winkel, Seiten) und dort behoben;
   danach höchstens eine weitere Gegenprobe.
4. **Gegenproben zählen.** Jede Gegenprobe steht mit Anlass und Ergebnis im
   STATUS. Wer an der echten Wohnung so lange dreht, bis sie besteht,
   stimmt die Software auf Umwegen doch auf sie ab.
5. **Die Karte bleibt zu Hause, bis Christopher anders entscheidet.** Regel
   5 aus AGENTS.md gilt weiter: keine Karte der echten Wohnung im
   Repository, in Commits, im Chat oder in Berichten. Ergebnisse einer
   Gegenprobe kommen nur als Zählungen und Arten von Stellen zurück (keine
   Koordinaten, keine Bilder). Die 2D-Karte kommt auch für eine
   Gegenprobe in keine Cloud-Sitzung (entschieden am 14.12.2026, unten).
   Will Christopher das später anders, gälte: nur das 2D-Raster und die
   Raumumrisse, nie die RTAB-Map-Datenbank (sie enthält Kamerabilder); nur
   im Arbeitsordner der Sitzung, danach gelöscht.

**Vorüberlegung (Agent):**

- Machbar: `raumfahrt_sim.py` baut seine Welt heute aus einem Grundriss
  (Wände, Türen, Möbel) und rendert daraus die Karte. Für die echte Wohnung
  braucht es einen Welttyp „aus einer Karte“: belegte Zellen sind Wände, der
  Laser wird gegen das Raster gerechnet. Echter Kern, Antriebsmodell und
  Auswertung bleiben.
- Was das zeigt: Planer und Regler auf der echten Geometrie („kein Weg“,
  „collision ahead“, Auslöser des Freikommens), also die Fehlerarten aus
  K-6o.
- Was nicht: Die Welt wäre die Karte selbst. Unterschiede zwischen Karte
  und Wohnung (verschobene Möbel, Stuhlbeine, Spiegel, Glas) und Fehler der
  Lage fehlen; das bleibt Sache der Fahrten am Roboter.
- Wo: (a) in der Cloud, nur nach Christophers Entscheidung zu Regel 5;
  (b) am Jetson unter Humble, mit derselben Nav2-Fassung wie am Roboter,
  die Karte bleibt zu Hause. Dafür muss die Simulation unter Humble laufen
  (heute nur Jazzy in der Cloud), und zwar nur bei ruhendem Roboter, ohne
  `base_hardware`, in eigener ROS-Domäne.
- Vorschlag: zuerst eine Familie gespielter Grundrisse aus den gemessenen
  Arten von Stellen (enge Tür am Ende eines Flurs im Bogen, enge Tür hinter
  einer Ecke, schmaler Durchgang zwischen Möbeln, vorstehende Türzarge), je
  mit Streuung; das verlangt 10.14 ohnehin. Die echte Wohnung danach nur als
  Gegenprobe.

**Entschieden (14.12.2026):** Auf die Frage „Soll ich so vorgehen: erst
gespielte Grundrisse, deine Wohnung später nur als Gegenprobe am Jetson,
und die Karte bleibt zu Hause?“ antwortete Christopher wörtlich: „Ja so
vorgehen“. Damit gilt: Die Karte der echten Wohnung kommt in keine
Cloud-Sitzung. Zuerst entsteht in der Cloud eine Familie gespielter
Grundrisse aus den gemessenen Arten von Stellen, je mit Streuung (G4). Die
echte Wohnung kommt erst danach als Gegenprobe am Jetson dazu; dafür muss
die Simulation dort laufen (eigener Auftrag, eigene Freigabe des Bereichs:
nur bei ruhendem Roboter, ohne `base_hardware`).

### 10.26 Gebogenes Zurücksetzen wieder aufgenommen, enge Türen danach (15.12.2026)

**Zwischenfrage des Projektinhabers:** „Ich dachte, das gebogene
Zurücksetzen hast du jetzt schon getestet. Und warum sind wir insgesamt so
schlecht bei den Läufen?“ Der Agent hat erklärt: Es ist seit 10.20 nicht
gebaut; Hauptursache der Fehlschläge sind die engen Türen. Danach der
Planer-Versuch (2.30).

**Entscheidung des Projektinhabers** (wörtlich): „gehe nach der Auswertung
das gebogene zurücksetzen an und wenn das fertig ist überlegen wir uns was
für enge türen“.

Umsetzung (Agent):

- 10.20 ist damit aufgehoben: Das gebogene Zurücksetzen wird gebaut, nach
  dem Entwurf vom 13.12., der verloren ging und in
  [ENTWURF_GEBOGEN.md](ENTWURF_GEBOGEN.md) wiederhergestellt ist (Regel,
  Commitfolge G1b bis G13, neu: Ablauf Knoten–Fahrtor, Grenze je Rad, Frist
  aus dem Baum von heute).
- Eigener Unterschalter `freikommen_gebogen` (Vorgabe aus, nur mit
  `freikommen`); Simulation auf G4 mit echten Rückfahrten; am Roboter
  nichts, bis die Simulation trägt, mit Antrieb erst nach eigener
  Antriebsprobe und eigener festgehaltener Freigabe.
- Gebaut wird Lesart A (das Zurückdrehen zählt zu den 0,4 m); die Frage an
  den Projektinhaber dazu bleibt offen (ENTWURF_GEBOGEN.md 10).
- Danach, gemeinsam: was es für enge Türen braucht (2.30 als Vorarbeit).

### 10.27 Enge Türen: zuerst messen, woran der Regler scheitert (15.12.2026)

**Entscheidung des Projektinhabers** (wörtlich): „Ja, messe, woran der
Regler in den engen Türen genau scheitert.“ (Nach dem Ergebnis des
gebogenen Zurücksetzens, 2.31.)

Umsetzung (Agent):

- Nur Simulation, kein Produktcode. Die Simulation schreibt je Fahrt die
  Vorausschau der Kollisionsprüfung des Reglers (RPP veröffentlicht sie als
  `lookahead_collision_arc`) und die tödlichen Zellen der lokalen
  Kostenkarte mit (`regler.npz`).
- Je Halt „collision ahead“ vor einer Tür wird nachgerechnet: Lage zur Tür,
  echter Abstand der gepolsterten Kontur, welche Zelle unter dem Umriss lag
  und ob sie auf einer echten Wand liegt oder vom Rauschen des Lasers kommt.
- Danach gemeinsam: was gebaut wird (etwa eine feinere Karte nur für den
  Regler oder ein Türanflug).

### 10.28 Versuch: feinere Felder für den Regler (15.12.2026)

**Entscheidung des Projektinhabers** (wörtlich, auf die Frage, was zuerst in
der Simulation versucht wird): „Feinere Felder testen“.

Umsetzung (Agent), wie beim Planer-Versuch (2.30) nur in der Cloud auf
lokalen Versuchszweigen, nichts davon im Produkt:

- V3: lokale Kostenkarte (nur der Regler nutzt sie) mit 2,5 statt 5 cm
  Feldern, sonst alles wie im Produkt.
- V4: dazu ohne die 2 cm Polster der lokalen Kostenkarte.
- Je dieselben 24 Fahrten auf G4 wie die Grundlinie mit Mitschrift (2.32);
  verglichen werden Ankommen, Halte, Durchfahrten je Türbreite, Abstand zu
  Wänden und Berührung. Der Kollisionsmonitor bleibt unverändert.
- Am Roboter nichts; ob und wie etwas ins Produkt geht, entscheidet der
  Projektinhaber nach dem Ergebnis (Rechenlast am Jetson: viermal so viele
  Felder).

### 10.29 Versuch Türanflug, dann Gegenüberstellung (15.12.2026)

**Entscheidung des Projektinhabers** (wörtlich): „Versuche erst nochmal den
Türanflug und dann müssen wir beide Ergebnisse zueinander evaluieren. Also
Türanflug Gegenüberstellung zu verkleinerten Feldern.“

Umsetzung (Agent), wieder nur in der Cloud auf lokalen Versuchszweigen:

- Türanflug allgemein für jede Engstelle, nicht nur Türen: Ein
  Zwischenknoten vor dem Planer sucht auf dem geplanten Weg Stellen unter
  0,90 m lichter Breite (aus der globalen Kostenkarte), bestimmt ihre
  Mittelachse und legt den Weg so, dass Amadeus davor auf der Achse
  ankommt, gerade durch die Mitte fährt und erst dahinter weiterplant. Keine
  Werte einer Wohnung; Breite und Vorlauf aus Amadeus' Maßen.
- V5: Türanflug mit den heutigen 5-cm-Feldern; V6: Türanflug und 2,5-cm-Felder
  zusammen. Gegenübergestellt werden Grundlinie, V3 (feinere Felder), V5 und
  V6 auf denselben 24 Fahrten.
- Nachgeschärft nach Probefahrten: Der gerade Weg allein reichte nicht, der
  Regler schnitt die Kurve in die Türachse ab (Vorausschau 0,40 m) und fuhr
  ab 20 Grad Abweichung schon geradeaus. Zum Türanflug gehören deshalb im
  Versuch auch eine Vorausschau von 0,25 m und Drehen auf der Stelle bis 7
  Grad (`rotate_to_heading_min_angle` 0,12); beides wirkt auf der ganzen
  Fahrt. Die Änderungen liegen als Patch unter
  `tools/simulation/experimente/versuch_v5_tueranflug.patch` (V3:
  `versuch_v3_feinere_felder.patch`), nicht im Produkt.

### 10.30 Prüfreihe enge Türen: Optionen, Alternativen, Kombinationen (15.12.2026)

**Auftrag des Projektinhabers** (wörtlich): „Okay, evaluiere die beide
Optionen gegeneinander, überprüfe noch Alternativen und Kombinationen und
erstelle einen entsprechenden Prüfbericht und führe entsprechende Tests und
Simulationen durch, um das optimale Ergebnis zu finden.“

Umsetzung (Agent), nur Simulation auf lokalen Versuchszweigen:

- Zuerst die Ursachen der übrigen Fehlfahrten mit feinen Feldern (2.33,
  2.34): Die Mehrzahl scheitert nicht mehr am Regler, sondern am Planer, der
  durch 66-cm-Türen keinen Weg findet. Darum kommt die Grenze des Planers
  (0,25 statt 0,28 m, wie V1 in 2.30) als Stellgröße dazu.
- Vollständiger Versuchsplan mit feinen Feldern: Planer-Grenze × Weg des
  Türanflugs × Einstellung des Reglers (acht Varianten, je 24 Fahrten), damit
  die Wirkung jeder Stellgröße aus allen Reihen folgt und nicht aus einem
  Einzelvergleich in der Streuung.
- Danach Wiederholung der besten Varianten und Gegenprobe auf vier neuen
  Grundrissen der Familie (Saaten 5, 6, 7, 9), die nie zum Einstellen benutzt
  wurden (10.14, 10.25: nicht auf einzelne Wohnungen abstimmen).
- Ergebnis als Prüfbericht:
  [PRUEFBERICHT_ENGE_TUEREN.md](PRUEFBERICHT_ENGE_TUEREN.md).

### 10.31 Entscheidung: zuerst feine Felder, danach der Türweg, neu gebaut (16.12.2026)

**Frage des Projektinhabers** (wörtlich): „Okay, wie würdest du dich jetzt
schlussendlich entscheiden? Für welche Kombination und Wahl?“

Antwort des Agenten (Nacht zum 16.12.2026, die Nachprüfungen aus Bericht 5.8
liefen noch): zuerst nur die feinen Felder an den Roboter; als Ziel danach
feine Felder + Türanflug-Weg + Planer-Grenze; die Regler-Einstellung nicht,
sie bleibt Reserve. Gründe: Die feinen Felder sind das Einzige, was
gesichert ist. Die Regler-Einstellung kostet je Fahrt 16 bis 30 s und rund
90 bis 190° Drehen, und Drehen war am echten Amadeus die Schwachstelle; der
Türanflug-Weg kostet davon nichts, gewinnt auf beiden Grundriss-Sätzen und
setzt an der gemessenen Ursache an (schräge, versetzte Anfahrt, 2.32).
Vorbehalt: Die Versuchsfassung des Türanflug-Wegs blieb im Szenario „Kiste
erscheint auf dem Weg“ nach 0,46 m stehen, wo der heutige Stand und die
feinen Felder allein um die Kiste fuhren (ein Lauf).

**Entscheidung des Projektinhabers** (wörtlich, auf die Frage „Soll ich den
Türweg nach den Läufen sauber neu bauen?“): „Türweg neu bauen“.

Vorgaben für den Bau (Agent, in der Cloud; kein Auftrag am Roboter):

- **Nur Türen der gespeicherten Karte zählen.** Ein Hindernis, das der Laser
  neu sieht, ist keine Engstelle im Sinn des Türwegs; das Umfahren (10.11)
  bleibt, wie es ist.
- **Im Zweifel der Weg des Planers.** Ist der gerade Weg durch die Tür nach
  der aktuellen Kostenkarte nicht frei, oder ist etwas unklar, gibt der
  Knoten den Weg des Planers unverändert weiter.
- **Eigener Schalter, Vorgabe aus;** aus bleibt wie heute. Fällt der Knoten
  aus, plant Amadeus nicht und bleibt stehen (kein stilles Weiterfahren mit
  anderem Verhalten).
- **Allgemein (10.14):** keine Werte dieser Wohnung; jede Grenze aus einem
  Grund, der in jeder Wohnung gilt.
- **Läuft unter Humble (Roboter) und Jazzy (Simulation).**
- **Prüfung:** Tests und Gegenprobe; die vorhandenen Szenarien (darunter
  „Kiste erscheint auf dem Weg“); die Grundrisse der Familie G4
  einschließlich der unbenutzten; unabhängige Gegenprüfung.
- **Reihenfolge:** Profil und Start liegen in `robot_bringup`; sie kommen
  erst nach dem Bericht zu K-6p auf den Branch. Die feinen Felder am Roboter
  brauchen einen eigenen Auftrag nach K-6p.

Nachtrag 16.12.2026 (Agent): Gebaut und in der Simulation geprüft (2.36).
Der Türweg brachte gegen die feinen Felder allein keinen Gewinn, auch nicht
nach einer Berichtigung; er bleibt im Paket `robot_navigation`, verdrahtet
in keinem Start. Empfehlung des Agenten: zuerst nur die feinen Felder an
den Roboter, keine zweite Stufe jetzt, den Türweg ruhen lassen.
Entscheidung beim Projektinhaber.

### 10.32 Entscheidung: Einparken vor engen Türen bauen und simulieren, danach am Roboter erproben (16.12.2026)

**Anlass:** Die Nachauswertung (Prüfbericht 5.10) zeigte: Mittig und gerade
vor einer engen Tür kommt Amadeus fast immer durch, er kommt aber fast nie so
an, auch nicht mit dem Türweg. Der Regler schneidet die Ecke vor der Tür ab.
Vorschlag des Agenten: vor der Tür auf der Türachse halten, auf der Stelle
zur Tür drehen, dann gerade hindurchfahren („Einparken“).

**Entscheidung des Projektinhabers** (wörtlich): „Ja, ich baue und simuliere
das Einparken vor engen Türen und dann werde ich es, wenn du es fertig
simuliert hast, in der Praxis umsetzen. Dann werden wir feine Felder in der
Praxis fahren am Roboter und auch einparken vor engen Türen, auch in der
Praxis einparken, damit ich mal ein paar Praxiserkenntnisse gewinnen kann.
Vielleicht ist es danach wichtiger, die verschiedenen Schalter ein- und
auszuschalten, die wir gebaut haben, um zu prüfen, nicht nur was die
Simulation bei dir als Ergebnis erbracht hat, sondern auch was die
Wirklichkeit und Realität dann zeigt.“

Vorgaben für den Bau (Agent, in der Cloud):

- **Kein zweiter Fahrer.** Das Einparken geschieht in der vorhandenen Kette:
  Der Türweg-Knoten legt den Weg in Etappen (bis zum Parkpunkt, dann gerade
  durch die Tür), der Regler fährt und dreht, Fahrtor und Kollisionsmonitor
  prüfen wie bei jeder Fahrt. Der Baum fährt Etappe um Etappe, bis Amadeus
  am echten Ziel steht; ein Parkpunkt zählt nie als „Raumziel erreicht“.
- **Nur, wo es sicher geht.** Eingeparkt wird nur vor Engstellen der
  gespeicherten Karte unter 0,80 m und nur, wo am Parkpunkt Platz zum Drehen
  ist (Kontur und Haltebereich des Kollisionsmonitors) und die gerade
  Strecke frei ist; sonst der Weg des Planers.
- **Eigener Schalter, Vorgabe aus**; aus bleibt wie heute. Allgemein (10.14),
  Humble und Jazzy, Tests und Gegenprobe wie beim Türweg.
- **Prüfung:** die zwölf Grundrisse der Familie G4 gegen die feinen Felder
  allein, die Szenarien zum Schutz und „Kiste erscheint auf dem Weg“.
- **Danach am Roboter:** feine Felder und Einparken als Schalter, mit eigener
  Freigabe je Sitzung mit Antrieb, frühestens nach dem Bericht zu K-6p
  (Profil und Start liegen in `robot_bringup`). Am Roboter sollen die
  gebauten Schalter ein- und ausgeschaltet werden, um Simulation und
  Wirklichkeit zu vergleichen.

Nachtrag 16.12.2026 (Agent): Gebaut und auf allen zwölf Grundrissen
geprüft (2.37, Prüfbericht 5.11): 46 statt 33 von 69 gegen die feinen Felder
allein, gesichert. Der Schalter für den Roboter liegt fertig auf dem lokalen
Zweig `bau/einparken-start`; er kommt nach dem Bericht zu K-6p auf den
Branch, dann folgt der Fahrauftrag (feine Felder, Einparken an und aus).
Überholt durch 10.33 (Christopher: „Wir ziehen einparken vor!“): Der Schalter
liegt seit dem 16.12.2026 auf dem Branch, der Fahrauftrag ist K-6q.

### 10.33 Entscheidung: Einparken am Roboter vor K-6p (16.12.2026)

**Anlass:** Das Einparken ist in der Simulation geprüft (2.37, Prüfbericht
5.11). Der Agent legte zwei Wege vor: erst den Bericht zu K-6p abwarten
(die Probe läuft ohne Build auf dem Release von K-6o und verlangt, dass
`src/robot_bringup` unverändert ist) oder das Einparken vorziehen.

**Entscheidung des Projektinhabers** (wörtlich): „Wir ziehen einparken vor!
Wurde schon einparken mit kleineren Flächen getestet?“

Antwort auf die Frage (Agent): Ja. Alle Reihen mit Einparken liefen mit den
feinen Feldern (2,5 cm); Einparken mit den alten 5-cm-Feldern ist nicht
gefahren. Vor Türen in Fluren unter etwa 1,10 m Breite parkt Amadeus nicht
ein (kein Platz zum Drehen), dort bleibt der Weg des Planers.

Folgen (Agent):

- **Auf dem Branch** liegen seit dem 16.12.2026 die feinen Felder (Profil
  der Raumfahrt, gelten in jedem neuen Build) und der Schalter `einparken`
  (Vorgabe aus) in Start, Startskript, Prüfwerkzeug und Simulation.
- **K-6p ist zurückgestellt** und nicht mehr ausführbar, wie er geschrieben
  war ([Archiv](archiv/20261216-k6p-zurueckgestellt/)); die Antriebsprobe
  rückwärts wird nach K-6q für dessen Build neu geschrieben. Der rote Faden
  aus 10.24 (erst gerades Freikommen am Roboter, dann das gebogene) bleibt,
  rückt aber hinter das Einparken.
- **Auftrag K-6q** (AUFTRAG.md): neuer Build, Tests unter Humble, zwei
  Kurzstarts ohne Antrieb (beim zweiten plant das Einparken im Stand auf der
  echten Karte), dann mit eigener Freigabe zwei Durchgänge mit Antrieb –
  erst ohne, dann mit Einparken, möglichst dieselben Fahrten. So bleibt
  trotz zweier Neuerungen in einer Sitzung jede für sich messbar (MASTERPLAN
  §9.1).
- **Noch nie unter Humble gelaufen** sind der Knoten `tuerweg_planer`, der
  Baum mit Etappen und die Prüfung mit `--einparken`; K-6q prüft das, bevor
  etwas fährt. Beim Schreiben des Auftrags fiel auf, dass die
  Zustandsprüfung mit `--einparken` den Baum ohne Etappen erwartete und am
  Roboter jede Fahrt gesperrt hätte; behoben und live gegen die Simulation
  gelesen (`c91f8b5`).
- **Die echte Wohnung bleibt Gegenprobe** (10.14, 10.25): Aus K-6q kommen
  Zähler und Beobachtungen, keine Werte für Code oder Profile.

### 10.34 Entscheidung: zuerst das Zurücksetzen in der Praxis, das Einparken muss in der Wohnung greifen, dann beides zusammen (19.12.2026)

**Anlass:** Auswertung K-6q (2.38). Der Agent schlug vor, zuerst die
Sensor-Aussetzer zu messen und schmale Flure zu simulieren, und fragte, ob
stattdessen zuerst das Zurücksetzen am Roboter drankommen soll.

**Entscheidung des Projektinhabers** (wörtlich): „Ich würde jetzt einmal
erst zurücksetzen, gerne in der Praxis probieren. Und das stimmt,
einparken müsste er in meiner Wohnung locker können. Der Flur ist breit
genug, damit er sich auf der Stelle drehen kann und sich neu positionieren
kann. Das muss auf jeden Fall klappen. Und dann könnten wir mal beides
zusammen testen, also einparken und zurücksetzen als Kombination.“

Umsetzung (Agent):

- **Reihenfolge:** (1) Zurücksetzen am Roboter, (2) Einparken so, dass es
  in einer Wohnung mit diesem Platz greift, (3) beide Schalter zusammen.
- **Zu (1), sofort möglich:** Auftrag K-6r, die Antriebsprobe rückwärts am
  aufgebockten Amadeus (der zurückgestellte K-6p, jetzt auf dem Release von
  K-6q). Ohne ihren Beleg startet keine Raumfahrt mit `--freikommen` und
  Antrieb. Danach FK-L im freien Labor, dann die Konstanten per Commit.
- **Zu (1), in der Cloud:** Das Zurücksetzen, wie gebaut, hätte in K-6q
  0-mal von 22 gegriffen (2.38). Es muss auch aus dem Stand an der Tür
  auslösen (die Fahrt beginnt dort ohne eigene Spur) und darf nicht daran
  scheitern, dass vorn etwas im Haltebereich steht (10.23). Erst gebaut und
  auf Grundrissen mit schmalen Fluren geprüft, dann am Roboter.
- **Zu (2):** Christopher sieht, dass Amadeus im Flur auf der Stelle drehen
  kann. Die Regel verlangt mehr Platz, als das Gehäuse braucht: Sie rechnet
  mit der vorderen Ecke des Haltebereichs des Kollisionsmonitors (0,53 m),
  nicht mit der Ecke des Gehäuses (0,40 m), weil der Kollisionsmonitor das
  Drehen anhält, sobald eine Wand in seinen Haltebereich gerät. Dazu sind
  die Wände auf der gespeicherten Karte dicker als in Wirklichkeit (Türen
  dort 61 bis 62 cm, gemessen 68 cm). Ob der Platzbedarf sinken kann, hängt
  am Kollisionsmonitor (Weg A/B aus 10.23); das wird zuerst in der
  Simulation gemessen. Eine Änderung am Kollisionsmonitor ist ein
  Schutzbereich und kommt nur mit eigener Entscheidung an den Roboter.
- **Die Sensor-Aussetzer** (2.38) bleiben offen; K-6r zeigt nebenbei, ob sie
  auch im Stand auf dem Bock auftreten.

Nachtrag 19.12.2026 (Agent). Christopher auf die Frage nach der Flurbreite
vor der Küchentür (wörtlich): „ca. 1,4m wir wollen jedoch generalisieren und
nicht overfitten denke daran“. Das Maß ist nur Gegenprobe; kein Wert davon
steht im Code.

- **Nachgerechnet an erfundenen Fluren** (Türen 0,62 bis 0,70 m, Flure 0,8
  bis 2,0 m, Wände 0,10 bis 0,40 m dick): Die Regel fand in jedem freien
  Flur ab etwa 1,0 m einen Parkpunkt, auch bei dicken Wänden. Sie fand
  **keinen**, sobald neben der Öffnung etwas stand, etwa ein offenes
  Türblatt oder ein Möbel, und zwar bei jeder Flurbreite bis 1,6 m. Solche
  Dinge gibt es in jeder Wohnung; in der Familie G4 fehlten sie. Ob das in
  Christophers Wohnung der Grund war, ist nicht gemessen (die Karte bleibt
  zu Hause).
- **Zwei Ursachen in der Regel, beide allgemein:** Sie verlangte rundum
  einen freien Kreis von 0,53 m, obwohl Amadeus beim Drehen zur Tür nur
  einen Teil davon überstreicht (nach vorn 0,43 m, nach hinten 0,13 m, und
  nur zwischen Ankunftsrichtung und Achse); und sie suchte den Parkpunkt nur
  bis 0,80 m vor der Mitte der Tür, also nie hinter einem Türblatt.
- **Umgebaut** (`einparken.py`, Schalter `einparken`, Vorgabe aus): Geprüft
  wird die Fläche, die das Rechteck aus Kontur und Haltebereich beim Drehen
  von der Ankunft zur Achse überstreicht (am Anfang 20°, am Ende 10° weiter;
  ab 150° und ohne bekannte Ankunft weiter der volle Kreis). Gesucht wird
  bis 1,50 m vor dem Rand der Engstelle, aber nie über eine Wand hinweg.
  Der Knoten prüft mit der tatsächlichen Ankunftsrichtung des geplanten
  Wegs nach und sucht bei Abweichung einmal neu. Die Meldung nennt jetzt,
  wie viel Platz höchstens frei war.
- **Wirkung an den erfundenen Fluren:** Parkpunkt ab 0,90 m Flurbreite
  (vorher fand der Kreis dort keinen); mit einem Türblatt neben der Öffnung
  in Räumen ab etwa 2,0 m Tiefe (vorher nie). In Fluren unter etwa 1,7 m
  mit einem Türblatt, das in den Flur ragt, weiterhin kein Parkpunkt: Dort
  reicht der Haltebereich des Kollisionsmonitors (0,43 m nach vorn) beim
  Drehen an das Blatt oder die Wand gegenüber. Das ginge nur mit einer
  Änderung am Kollisionsmonitor (10.23, Weg B), also mit eigener
  Entscheidung.
- **Schutz unverändert:** Regler, Fahrtor und Kollisionsmonitor prüfen die
  Drehung wie bisher; irrt die Regel, hält der Kollisionsmonitor die
  Drehung an, und die Etappe endet wie gehabt. Kleiner geworden ist der
  Abstand, den die Regel seitlich und hinten verlangt (vorher der Kreis,
  jetzt Kontur plus etwa 5 cm).
- **Geprüft:** Tests der Regel und des Knotens (227 in der Liste des
  Einparkens), Gegenprobe mit 15 eingebauten Fehlern, alle gefangen.
  **Nicht geprüft:** Fahrten in der Simulation mit der neuen Regel;
  Grundrisse mit Türblättern und Möbeln in der Simulation (die Familie
  muss dafür wachsen); der Roboter.

Nachtrag 2 vom 19.12.2026 (Agent). Christopher (wörtlich): „Du kannst dir
ja meine Karte anschauen, aber direkt neben der Küchentür ist eine Wand,
Das heißt, nach der Türzage kommt direkt die Wand. Ist das vielleicht das
Problem?“

- **Ja, das ist ein allgemeiner Fall, und er erklärt die Meldung.** An
  erfundenen Fluren (1,2 bis 2,0 m breit) mit einer Querwand direkt neben
  der Öffnung („Tür in der Ecke“): kein Parkpunkt, solange die Wand näher
  als etwa 20 cm an der Zarge steht, bei jeder Flurbreite, auch mit der
  heute umgebauten Regel. Ab etwa 20 cm findet sie einen.
- **Grund:** Auf der Achse einer 68-cm-Tür bleiben zur Querwand 9 cm neben
  der Kontur. Parallel zur Wand passt Amadeus; drehen kann er dort nicht,
  weil der Haltebereich des Kollisionsmonitors 43 cm nach vorn reicht. Er
  müsste neben der Achse drehen (mindestens etwa 19 cm daneben) und sich
  dann auf rund 70 cm Anlauf seitlich einfädeln, immer wenige Zentimeter
  vor dem Haltebereich. Das ist rechnerisch knapp möglich und passt zu dem,
  was am Roboter zu sehen war: mal durch, meist nicht, und besser von
  weiter weg. Ohne den vorgezogenen Haltebereich (nur die Kontur, 33 cm)
  genügten etwa 10 cm neben der Achse.
- **Folge:** Für Türen in einer Ecke hilft das Einparken auf der Achse
  nicht. Es bleiben das Zurücksetzen (neu ansetzen statt stehen bleiben)
  und der Haltebereich des Kollisionsmonitors (10.23, Weg B; eigene
  Entscheidung). Die Familie für die Simulation bekommt „Tür in der Ecke“
  als eigenen Fall, neben Türblatt, Möbel und schmalem Flur.
- **Zur Karte:** Sie bleibt nach 10.25 zu Hause; für diese Frage war sie
  nicht nötig. Christophers Beschreibung ist eine Gegenprobe, kein Wert im
  Code.

### 10.35 Entscheidung: Zurücksetzen am Boden proben, danach der Haltepunkt in der App (19.12.2026)

**Anlass:** K-6q und K-6r (2.38, Archiv K-6r) und der Befund „Tür in der
Ecke“ (10.34, Nachtrag 2). Christopher schlug vor (wörtlich): „Meinst du es
wäre sinnvoller jetzt an solchen schwierigen Punkten einen Haltepunkt für
den Roboter vorzugeben damit er sicher die Durchfahrt schafft anstatt immer
mehr den code fine zu tunen? Das könnte man ja in der App festlegen und das
kann auch später der Kunde.“ Der Agent hielt das für den besseren Weg: Das
Wissen über die Wohnung steht dann in den Daten der Wohnung (wie Raumnamen
und Fahrziele), der Code bleibt allgemein (10.14).

**Entscheidung des Projektinhabers** (wörtlich): „Schreibe mir erst den
Prompt fürs Probefahren mit zurücksetzen und danach bauen wir das mit dem
Haltepunkt. Jedoch müssen wir aufpassen, dass wir den Haltepunkt recht nah
an die Wand bekommen. Nicht wie jetzt in der App, wenn ich ein Fahrziel
auswähle, bin ich sehr stark eingegrenzt, weil ich halt nicht zu nah an der
Wand den Punkt setzen kann. Das muss beim Haltepunkt anders sein, da er an
den schwierigen Stellen wie an Türen immer Wände oder irgendwas in der Nähe
ist, muss ich trotzdem den Punkt setzen können. Sonst bringt das Ganze ja
nichts.“

Umsetzung (Agent):

- **Zuerst K-6s** (AUFTRAG.md): das Zurücksetzen am Boden, Programm FK-L
  der Antriebsprobe: im freien Labor 0,40 m gerade rückwärts, höchstens
  drei Durchgänge. Nachricht A nennt Christopher, dass der Durchgang auf
  dem Bock (K-6r) mit einem Abbruch endete und kein Beleg ist; mit „Probe
  freigegeben“ lässt er die Probe am Boden trotzdem zu. Das selbständige
  Zurücksetzen an einer Tür ist damit noch nicht am Roboter: Es braucht den
  Beleg per Commit, den Umbau des Auslösers (10.34) und einen neuen Build.
- **Danach der Haltepunkt** in der App: ein Punkt mit Blickrichtung je
  schwieriger Durchfahrt. Führt ein Weg durch diese Durchfahrt, fährt
  Amadeus zuerst zum Haltepunkt, dreht in die Blickrichtung und fährt gerade
  hindurch (die Etappen des Einparkens, mit dem Punkt vom Menschen statt aus
  der Regel).
- **Vorgabe „nah an der Wand“:** Für den Haltepunkt gilt nicht die Grenze
  des Fahrziels (0,50 m Freiraum rundum). Setzbar ist er überall, wo
  Amadeus in der Blickrichtung steht, ohne mit der gepolsterten Kontur
  etwas zu berühren, und von wo die gerade Strecke durch die Durchfahrt
  frei ist. Ob er dort auch drehen kann, prüft die Software getrennt und
  sagt es in der App, mit dem Grund und dem fehlenden Platz. Die Prüfung
  darf nicht wegfallen (seitlich und hinten schützt Amadeus nichts), aber
  sie darf nicht strenger sein, als Amadeus Platz braucht.
- **Bleibt bestehen:** die Regel des Einparkens als Ergänzung für Türen ohne
  Haltepunkt; die Frage nach dem Haltebereich des Kollisionsmonitors (10.23,
  Weg B) für Stellen, an denen er nirgends drehen kann; die Sensor-Aussetzer.

### 10.36 Entscheidung: Die Karte der Laborwohnung darf in die Simulation (19.12.2026)

**Anlass:** Der Haltepunkt (10.35) soll in einer Umgebung geprüft werden,
bevor er an den Roboter kommt. Bisher galt 10.25: Die Karte bleibt zu
Hause.

**Entscheidung des Projektinhabers** (wörtlich): „um den code für den
Haltepunkt in einer umgebung zu simulieren, nutze doch die orginale Karte
die der Roboter vom meiner Laborwohnung aufgezeichnet hat. Du darfst sie
nutzen da es eine extra für Robotertests aufgebaute Umgebung ist und es
somit keinerlei Datenschutz bedenken gibt.“

Umsetzung (Agent):

- **Was sich ändert:** Für diese Laborwohnung ist „die Karte bleibt zu
  Hause“ aus 10.25 aufgehoben. Christopher lädt die gespeicherte Karte mit
  Räumen und Fahrzielen in die Cloud-Sitzung hoch; dort wird mit ihr
  gerechnet und simuliert.
- **Was bleibt (AGENTS.md 2.5):** Nichts davon kommt ins Repository: keine
  Karte, kein Bild, keine Koordinaten, weder in Dateien noch in
  Unterlagen, Tests oder Commit-Nachrichten. Die Exportdatei und alles
  Entpackte liegen nur im Arbeitsordner der Sitzung; `.gitignore` schließt
  die Namen zusätzlich aus, und das Werkzeug schreibt nie in die
  Arbeitskopie. Berichtet werden wie bisher Zählwerte, Abstände und
  Raumnamen.
- **Was auch bleibt (10.14, 10.25, Christopher am 19.12.2026: „wir wollen
  jedoch generalisieren und nicht overfitten“):** Die echte Karte ist eine
  Umgebung unter mehreren. Kein Wert aus ihr steht im Code oder in einem
  Profil; jede Änderung besteht zuerst auf erfundenen Grundrissen, die echte
  Karte ist die Gegenprobe. Haltepunkte dieser Wohnung sind Daten dieser
  Wohnung, kein Code.
- **Werkzeug:** `tools/kartierung/karte_export.py` (nur lesend, ohne ROS)
  packt `map.yaml`, das Kartenbild, `metadata.json` und die Raumdatei (ohne
  Anfrageprotokoll) einer Fassung in eine JSON-Datei und entpackt sie in der
  Cloud wieder. Am Jetson läuft es ohne Antrieb und ohne Start; LAB-1 deckt
  das.
- **Grenze der Aussage:** Die Karte ist das gespeicherte Raster auf Höhe
  des Lasers, nicht die Wohnung selbst. Türen sind darauf schmaler als
  gemessen (61 bis 62 cm statt 68 cm), Möbel und Türblätter stehen so, wie
  sie beim Kartieren standen. Eine Simulation darauf prüft Geometrie und
  Ablauf, nicht den Antrieb und nicht die Sensor-Aussetzer.
- **Nicht gebaut:** die Welt der Simulation aus einem Raster (bisher baut
  sie Welten nur aus erfundenen Grundrissen).

**Nachtrag 24.12.2026: Weitergabe an die HomeMY-Simulation.** Christopher
(wörtlich): „Kannst du dem Agenten in der folgenden Session die Karte meiner
Testwohnung schicken? Dann kann er mit dem neuen Roboter Projekt HomeMY dort auch
üben.“ Karte, Raumnamen und Fahrziele gingen als Nachricht direkt an die Session
„HomeMY Roboter Fahrsimulation“, dazu dieselben Regeln (nichts ins Repository,
kein Overfitting) und die Warnung, dass Küchen- und Badtür auf der Karte schmaler
sind als gemessen. Für alle anderen gilt 10.36 unverändert.

### 10.37 Entscheidung: Richtung „Durchfahrt anlernen“ (19.12.2026)

**Anlass:** Nach dem Prüfbericht Laborwohnung (2.40) gehen Küche und Bad mit
keiner Variante verlässlich. Beobachtung des Projektinhabers (wörtlich):
„aber wenn ich den Roboter mit dem Controller steuere komme ich immer zu 100%
durch die Türen!“ Der Platz reicht also; es scheitert daran, wie die
Software selbst fährt und prüft. (Am selben Tag genannt, nicht entschieden:
Ein späterer Roboter soll 62 cm breit sein und durch dieselbe Küchentür
müssen. Zuerst die Lösung für Amadeus.)

**Entscheidung des Projektinhabers** (wörtlich): „Ja die Durchfahren erlernen
wäre jetzt am sinnvollsten, wie würde man das am besten umsetzen? […]
Erstelle und bespreche ein gutes Konzept!“

**Umsetzung (Agent):** Entwurf in
[ENTWURF_DURCHFAHRT.md](ENTWURF_DURCHFAHRT.md): Der Mensch fährt die
schwierige Stelle einmal mit der Fernbedienung vor; Amadeus speichert den
Weg zur Karte, fährt später zum Anfang (dort ist Platz zum Drehen) und
wiederholt ihn im Schritttempo. Der Haltepunkt (10.35) ist der Sonderfall
„gerade Linie“ und bleibt.

**Schutz in der Durchfahrt, Grundsatz** (Entwurf Abschnitt 4: nichts
abschalten, aber in der angelernten Durchfahrt und nur im Schritttempo den
echten Körper prüfen statt 12 cm Puffer; Korridorprüfung, „Annäherung“,
Spurtreue). Frage des Agenten: „Bist du mit dem Schutz-Grundsatz
einverstanden […]?“ Antwort des Projektinhabers (wörtlich, 19.12.2026): „ja
passt soweit“. Das ist die Zustimmung zum Grundsatz und zur Reihenfolge der
Stufen. Der Bau des Durchfahrtmodus (Stufe D-2) bleibt ein eigener Commit
im Schutzbereich mit eigener Prüfung; Stufe D-1 ändert keinen Schutz. Eine
Fahrt am Roboter braucht wie immer eine eigene Freigabe.

### 10.38 Entscheidung: Anlernen am Roboter vorbereiten (19.12.2026)

**Anlass:** Nach Stufe D-2a (2.42) nannte der Agent drei mögliche nächste
Schritte. **Entscheidung des Projektinhabers** (wörtlich): „Anlernen am
Roboter“.

**Umsetzung (Agent), in dieser Reihenfolge:**

1. In der Cloud: Aufnahme beim Anlernen, Vorschau des Schutzes, Messung im
   Stand (2.43).
2. Am Jetson **ohne Antrieb** (Auftrag K-6t): neuer Build, Tests unter
   Humble, Raumfahrt-Start mit Einparken (lädt der Baum mit der Wahl des
   Reglers, gibt es beide Regler?), Messung im Stand vor den engen Türen,
   Aufnahme im Stand.
3. Der Anlern-Start: Fernbedienung wie in der Kartiersitzung, dazu Ortung
   auf der gespeicherten Karte und die Aufnahme; kein Nav2, kein Fahrtor,
   kein Kollisionsmonitor. **Der Mensch mit der Fernbedienung ist die
   Sicherung, wie in der Kartiersitzung; das braucht eine eigene,
   festgehaltene Freigabe mit Bereich und Bedingungen** (AGENTS.md §7) und
   ist nicht gebaut.
4. Danach erst Fahrten auf dem angelernten Weg (D-4), mit eigener Freigabe;
   vorher die Grenze der Führung aus 2.43.

**Nicht entschieden:** die Freigabe für die Handfahrt beim Anlernen; ob das
Anlernen später in der App oder zuerst über die Kommandozeile bedient wird.

### 10.39 Freigabe: Durchfahrten am Roboter anlernen (20.12.2026)

**Vorschlag des Agenten** (wörtlich, nach dem Bau des Anlern-Starts, 2.44):
„Für das Anlernen mit Antrieb brauche ich deine Freigabe mit Bereich und
Bedingungen. Mein Vorschlag: zuerst an der breiteren Labortür, erst danach
Küche und Bad; nur du fährst, mit dem Controller in der Hand und dem
Funk-Not-Halt in Reichweite; höchstens 0,12 m/s, niemand sonst auf dem
Weg; ich lese die ganze Zeit mit.“

**Antwort des Projektinhabers** (wörtlich, 20.12.2026): „bedingungen
passen, schreibe die Prompts jetzt“.

**Festgehalten als Freigabe für die Handfahrt beim Anlernen** (AGENTS.md
§7: Handfahrt ohne Nahbereichssensoren mit direktem Fahrbefehl braucht eine
eigene, festgehaltene Freigabe mit Bereich und Bedingungen):

- Bereich: Laborwohnung, nur Labor, Flur, Küche und Bad; zuerst die
  Labortür, Küche und Bad erst danach.
- Nur Christopher fährt, mit dem Controller; Funk-Not-Halt in Reichweite.
- Höchstens 0,12 m/s (der Anlern-Start lässt nicht mehr zu).
- Niemand sonst auf dem Weg.
- Der Agent liest durchgehend mit und sendet nie Fahrbefehle.

Sie gilt für den Auftrag K-6u (Überschrift mit „freigegeben am 20.12.2026“;
der Start prüft sie, höchstens 14 Tage). **Nicht freigegeben:** Amadeus
fährt selbst auf den angelernten Wegen (Raumfahrt mit Antrieb); das
braucht einen eigenen Auftrag und eine eigene Freigabe.

**Umsetzung (Agent):** K-6t (ohne Antrieb, nicht ausgeführt) geht ganz in
K-6u auf: erst Build, Tests und die Prüfung im Stand, dann das Anlernen mit
Antrieb, zum Schluss eine Probe im Stand, ob die Raumfahrt die angelernten
Durchfahrten findet.

### 10.40 Vorgabe: Amadeus soll selbst drehen und zurücksetzen, die Grenzen zurücknehmen (20.12.2026)

**Anlass:** Der dritte Versuch von K-6u (Bericht noch nicht in der Cloud).
Christopher (wörtlich): „Das mit dem Anlernen hat nicht richtig geklappt,
da er an den Türschwellen immer etwas wegdriftet und somit immer Fehler
auftauchen. Ich habe ihn jetzt mal per Controller drehen lassen und er dreht
ja so gut wie um seine eigene Achse. Deswegen, warum kann er nicht selber
während laufender Fahrmanöver sich drehen und ein Stückchen rückwärts
bewegen? Das muss er einfach können und wir müssen die Grenzen, die er um
sich einnimmt, zurücknehmen, damit er sich selber mehr Freiraum und Platz
gibt.“

Damit ist die offene Wahl aus 10.23 zugunsten von Weg B („Annäherung“
statt hartem Halt) gefallen, und die Grenzen des Planers und des Einparkens
sollen aus der echten Kontur kommen. **Umsetzung (Agent):** zuerst gemessen
(2.45); der Umbau betrifft den Schutzbereich (Kollisionsmonitor) und das
Fahrverhalten jeder Raumfahrt: eigener Schalter (Vorgabe aus), eigener
Commit, eigene Prüfung in der Simulation (auch auf erfundenen Grundrissen),
am Roboter mit eigener Freigabe.

**Stand (20.12.2026, abends):** gebaut und in der Simulation geprüft (2.46),
Schalter `annaeherung` (Vorgabe aus). „Drehen und gerade hindurch“ ist
gebaut (gemessene Mittellinie, Regler „Gerade“); das Zurücksetzen wurde in
keiner Fahrt gebraucht und ist unter Annäherung nicht gebaut. Am Roboter
noch nicht gefahren; dafür braucht es eine eigene Freigabe.

### 10.41 Freigabe: Probe des Pakets Annäherung am Roboter (20.12.2026)

Auf den Vorschlag des Agenten nach 2.46 („Gibst du die Probe am Roboter mit
diesen Bedingungen frei?“) hat Christopher am 20.12.2026 geantwortet
(wörtlich): „Probe freigeben“. Freigegeben ist damit dieser Vorschlag:

- **Bereich:** die Laborwohnung (die präparierte Wohnung, 10.6), Räume mit
  Fahrziel; zuerst Labor und Wohnzimmer, dann die Küche, das Bad zuletzt.
  Das Schlafzimmer bleibt außen vor (10.24).
- **Personen:** Christopher mit dem Funk-Not-Halt in Reichweite, der
  NOT-AUS der App bereit, sonst niemand auf dem Weg.
- **Tempo:** wie bei jeder Raumfahrt (Regler höchstens 0,10 m/s, der
  Glätter begrenzt auf 0,12 m/s), durch die enge Tür 0,05 m/s.
- **Ablauf:** zuerst neuer Build und Prüfung ohne Antrieb; sieht der Laser
  dabei 3 oder mehr Punkte von Amadeus selbst in seiner gepolsterten Kontur,
  fährt er nicht. Danach freies Erproben (10.13): Christopher entscheidet,
  wohin und wie oft; der Agent liest durchgehend mit.
- **Bewusst angenommen** (im Vorschlag genannt): Mit dem Schalter hält der
  Kollisionsmonitor erst etwa 2 cm vor dem Gehäuse (vorher bremst er); auf
  der geraden Strecke durch eine enge Tür prüft der Regler nicht selbst,
  dort wachen der Türweg-Knoten und der Kollisionsmonitor.

Die Freigabe gilt für eine Sitzung, den Auftrag K-6v, mit dem Schalter
`--einparken --annaeherung`. LAB-1 deckt diese Fahrt nicht. Wie in jedem
Auftrag mit Antrieb fährt Amadeus erst nach Christophers Antwort „Fahrt
freigegeben“ auf die Nachricht A des Auftrags.

### 10.42 Vorgabe: Amadeus hält an, heilt sich selbst und fährt von selbst weiter (21./22.12.2026)

Christopher hat den Bericht K-6v und den Befund zu den Radsensoren mit den
Worten übergeben: „Die Durchfahrt zur Küche hat mir gefallen, daran ändern
wir erst mal nichts weiter, die anderen probleme stehen im bericht und
benötigen eine dringende umsetzung.“ Im Bericht stehen dazu seine
Forderungen (wörtlich):

- „eine person ist vor amadeus gelaufen, der roboter ist angehalten, soweit
  so gut, jedoch ist er danach nicht wieder losgefahren als die person weg
  war“
- „dass muss dann unbedingt in den bereicht das sich die sensoren
  selbstheilen und nicht den roboter komplett sperren, so darf das bei einem
  kunden nicht passieren“
- „außerdem muss er bei verlust seines standortes nicht um hilfe fragen
  sonden ihn durch kurze fahrtwege versuchen selbstständig zu ermitteln“

**Unverändert bleiben** die Küchendurchfahrt (Einparken, Annäherung, Regler
„Gerade“) und jede Schutzprüfung: Altersgrenzen der Sensoren (0,20, 0,35
und 0,18 s), Fahrtor, Kollisionsmonitor, NOT-AUS, Standortprüfung. Geändert
wird nur, was **nach** einem Halt geschieht. Drei Schalter, Vorgabe aus,
jeder für sich zurücknehmbar:

**1. `--sensorheilung`: Sensoren heilen, statt zu sperren.** Fehlt eine
Messung oder ist sie zu alt, hält Amadeus wie bisher sofort an. Neu ist,
was danach gilt: Nach 1 s ununterbrochen gesunder Messungen geht das Tor
wieder auf, ab dem dritten Halt in 60 s nach 5 s; keine Höchstzahl, keine
Sperre bis zum Neustart. Die laufende Raumfahrt geht weiter. Das Tor holt
vor jeder Entscheidung die neueste Radmessung selbst ab, statt sie in seiner
Warteschlange alt werden zu lassen. Auch `base_hardware` heilt sich nach
einem Lesefehler selbst (Schalter `encoder_selbstheilung`). Bleibend gesperrt
wird nur, was keine Pause heilt (falsche Quelle, verlorene Kalibrierung, ein
Treiber, der sich selbst verriegelt).
Stockt nur der Rechner, beginnt die Heilung sofort: 0,2 s Stau halten ihn
0,3 s auf statt gut 2 s. Solange die Radmessung fehlt, meldet der Antrieb dem
Filter der Odometrie „Stillstand“. Ohne das rechnete der Filter mit dem
letzten Tempo weiter: in 6 s Pause 60 cm, die Amadeus nie gefahren ist (am
echten Filter gemessen); mit der Meldung sind es gut 2 cm. Die Sensorprüfung
des Fahrtors sieht diese Meldung nicht.

**2. `--weiterfahren`: dieselbe Raumfahrt geht weiter.** Gibt Nav2 auf,
bleibt der Auftrag bestehen (Phase „wartet“; das Tor lässt dann keinen
Fahrbefehl durch). Sobald Sensoren, Standort und Nav2 bereit sind, löscht
Amadeus alte Marken im Umkreis von 0,6 m aus der lokalen Kostenkarte,
wartet 1 s und schickt dasselbe Ziel wieder los; Pausen 2, 4, 6, 8, dann
10 s. **Beendet** wird die Fahrt bei NOT-AUS, „Fahrt abbrechen“, geänderter
Karte, Bewegung ohne Fahrbefehl (jemand schiebt ihn, auch während er seinen
Standort sucht oder sich dafür selbst bewegt), „braucht Hilfe“, stummen
Motoren, Rädern, die trotz Befehl stehen (er steht an etwas, das der Laser
nicht sieht), nach 3 min ohne Fortschritt (auch wenn er nur auf der Stelle
pendelt; Nav2 gibt dann nicht selbst auf, 55ef6ca), 15 min insgesamt, 40
Anläufen oder dem vierten Standortverlust. Die App sagt jeweils, worauf er
wartet oder was zu tun ist. Der Schalter
verlangt `--sensorheilung` und `--bewegung-scharf`: Nur damit merkt Amadeus,
dass ihn jemand bewegt hat.

*Warum das Löschen hinter dem Mast nichts Gefährliches verdeckt:* Der Laser
sieht alles außer dem Abschnitt von 146° bis 214° (hinten). Nav2 fährt nie
rückwärts, und beim Drehen auf der Stelle bewegt sich jede Ecke der Kontur
nur in Richtungen, die der Laser gerade gesehen hat (hintere Ecke bei
117,5°, also 28,5° vor dem blinden Abschnitt). Was der Laser sieht, steht
nach der Ruhe von 1 s wieder in der Karte; der Kollisionsmonitor prüft
ohnehin am Laser selbst.

**3. `--wiederfinden selbst`: den Standort selbst suchen** (schließt
`umsehen` ein, nur mit `--heck-bestaetigt`):

- Die Suche rechnet mehrere Ansichten zusammen (nach Drehungen) und nutzt
  den letzten bestätigten Ort. Sie gilt auch an schmalen Stellen, an denen
  nur der Umriss Platz hat (vorher erst ab 0,40 m Freiraum: das schloss je
  Grundriss 10 bis 48 % der möglichen Stellen aus).
- Findet er sich im Stand nicht, dreht er sich um 90° (höchstens 3-mal,
  0,15 rad/s) oder fährt 0,15 bis 0,30 m gerade vor (höchstens 3-mal,
  0,05 m/s, nur mit freiem Weg im Laser, nie rückwärts) und sucht neu. Wo der
  Laser gar nichts misst (schwarze oder spiegelnde Flächen, Glas), fährt er
  nicht hin. Neue Bewegungen gibt es erst, wenn der Standort 30 s am Stück
  bestätigt war. Danach sucht er im Stand alle 30 s weiter; „braucht Hilfe“
  ist kein Ende mehr.
- Im Stand rückt er einen verrutschten Standort nach (ab 8 cm oder 4°,
  höchstens 3-mal je Halt), statt auf die nächste Bewegung zu warten.

**Nach einem Halt durch einen Menschen bewegt sich nichts von selbst, bis ein
neuer Auftrag läuft.** Das gilt für NOT-AUS und „Fahrt abbrechen“ in der App
und für den Not-Halt am Gerät (die Motoren antworten länger als 3 s nicht,
auch schon beim Start). Wer ihn löst, rechnet nicht damit, dass Amadeus
losfährt oder sich umsieht. Auch ein wiedergefundener Standort hebt die
Sperre nicht auf; bis zum neuen Auftrag sucht er nur im Stand, und die App
nennt den Grund. Einen Auftrag, den ein NOT-AUS getroffen hat, lässt das
Fahrtor nie weiterfahren. Die Sperre des Umsehens gilt auch in der Stufe
`umsehen` ohne die anderen Schalter (nur in Richtung Stillstand).

**Das hebt frühere Entscheidungen auf, nur mit diesen Schaltern:** 10.22
(nach einem Sensor-Halt fährt nur ein neuer Auftrag) und aus 10.16 „Nach dem
Wiederfinden bleibt die Fahrt beendet; der Nutzer beauftragt neu“ und „Kein
Umsehen vor der ersten Freigabe nach dem Start“. **Mit `selbst` bewegt sich
Amadeus also auch gleich nach dem Start und ohne Auftrag**, wenn er seinen
Standort nicht erkennt. Der Laser sieht nur eine Ebene etwa
75 cm über dem Boden. Beim Start darf deshalb kein Ladekabel stecken und
nichts Niedriges und niemand dicht um ihn sein.

**Angelernte Durchfahrten** (K-6u) nutzt Amadeus mit `--annaeherung` nicht
mehr (Entscheidung des Integrators, bebf7e9): `labor_hinaus` hat in K-6v
zwei bis drei Fahrten den Weg versperrt, und die Mittellinie aus Karte und
Laser hat dieselbe Tür ohne Anlernen durchfahren. Die Aufnahmen bleiben
erhalten; ohne `--annaeherung` gilt alles wie vorher.

**Offen, für ein Kundenprodukt noch zu lösen:** niedrige Gegenstände,
Haustiere und Treppen (die Laserebene sieht sie nicht), ein steckendes
Ladekabel, Stellen ohne Platz zum Drehen und Vorfahren (etwa 100 von 300
gemessenen Stellen dicht an Wänden; dort bleibt die Suche im Stand), und
eine Lage, die über längere Zeit nur „gestützt“ oder „verdeckt“ ist, startet
noch keine Suche. **Nach einem Halt durch einen Menschen ohne Standort:** Die
App sendet ohne Standort keinen Auftrag. An einer nicht eindeutigen Stelle
kommt er dann nicht allein weiter (schieben oder neu starten). Vorschlag für
später: Die App erlaubt „Hinfahren“ auch ohne Standort, und dieser neue
Auftrag gilt als Erlaubnis, dass er sich zuerst umsieht (braucht eine neue
App-Fassung). Gerades Schieben ohne Drehung bemerkt er weiter nicht.

**Unabhängige Gegenprüfung (22.12.2026).** Ein zweiter Prüfer, der die
Änderungen nicht geschrieben hatte, fand acht Lücken, obwohl alle Tests grün
waren. Alle sind behoben, je mit Test:

| Befund | Abhilfe | Commit |
|---|---|---|
| Not-Halt am Gerät schon beim Start gedrückt: Lösen hätte eine wartende Fahrt in Gang gesetzt | Schweigen ab dem Start zählt; kein Auftrag, solange die Sensoren noch nie bereit waren | 9731a4d |
| „Fahrt abbrechen“ hielt das Umsehen nicht an; NOT-AUS bei bekanntem Standort sperrte es nicht | eine Regel für jeden Halt durch einen Menschen (oben) | 9731a4d |
| Lehnte Nav2 den Abbruch ab, fuhr die Raumfahrt weiter | nach „Fahrt abbrechen“ bleibt das Fahrtor zu | 9731a4d |
| Schieben während der Standortsuche beendete die wartende Fahrt nicht | Schieben ist dann die Ursache; `--weiterfahren` nur mit `--bewegung-scharf` | e02e8dc |
| `/odom` lief bei Pausen der Radsensoren weiter | Meldung „Stillstand“ an den Filter | 7eaf7ad |
| Strahlen ohne Echo galten beim Schritt vorwärts als frei | mindestens die Hälfte je 10° braucht ein Echo | 3195f41 |
| jede kurze Freigabe gab neue Bewegungen | erst nach 30 s am Stück | b46cb8f |

Nicht widerlegen konnte er: kein alter Fahrbefehl nach einer Heilung, die
Grenzen des Umsehens, kein Nav2-Befehl während des Wartens, die Wiederholung
des Stopps, und dass ohne die Schalter alles wie vorher läuft.

**Zweite Gegenprüfung, nur dieser Abhilfen (22.12.2026).** Sie fand sieben
weitere Punkte, vier davon wichtig. Drei der vier treten auf, wenn der
Rechner kurz stockt; damit ist am Jetson zu rechnen (2.47).

| Befund | Abhilfe | Commit |
|---|---|---|
| Stau über 0,18 s: Die Radmessung fehlte gut 2 s, `/odom` lief 13 bis 17 cm weiter, die Fahrt endete als „geschoben“ | die Heilung beginnt sofort | f89db82 |
| Stau im Wächter (0,9 s) oder im Fahrtor (0,7 s) galt als „geschoben“ | ein Fahrbefehl gilt noch 2 s, nach einer Lücke in der Odometrie ebenso | 78877d9 |
| Stau genau beim NOT-AUS: Derselbe Auftrag fuhr nach dem Lösen weiter | das Fahrtor merkt sich die Nummer des getroffenen Auftrags; der Missionsdienst meldet den NOT-AUS auch | bb7320a |
| Schieben, während er sich selbst umsieht, blieb unbemerkt | der Knoten vergleicht mit seinem eigenen Befehl (mehr als 10° oder 4 cm daneben) | b7a55ea |
| Die App kündigte gesperrte Bewegungen an und fragte beim Start nach dem Not-Halt, wenn nur der Kreisel noch rechnete | der Grund kommt durch | b7a55ea |
| Not-Halt schon vor dem Start gedrückt und in den ersten 3 s gelöst: zählt nicht als Halt | nicht geändert, bekannte Grenze; Amadeus bewegt sich frühestens nach der ersten erfolglosen Suche | – |

Die Nachprüfung dieser Abhilfen fand noch eine wichtige Stelle: Bei häufigem
kurzem Stau (0,35 s alle 2 s) hätte der Wächter Schieben nie bemerkt; mit
einer anderen Grenze (1,5 statt 0,3 s) merkt er es nach 0,2 bis 0,4 s
(e0451b4). In 560 nachgerechneten eigenen Schritten hielt er keine
eigene Bewegung für Schieben, auch nicht mit trägen Rädern und Aussetzern;
Drehen von Hand ab 20° blieb in keinem von 360 Fällen unbemerkt. Bekannte
Grenze: Fällt der Kreisel beim eigenen Drehen länger als etwa 1,6 s aus, gilt
das als Schieben und beendet die wartende Fahrt. In der Stufe `umsehen` nennt
die App bei gesperrter Bewegung noch „Drehen blockiert“.

**Am Roboter** läuft das erst mit einem neuen Auftrag (K-6w) und eigener
Freigabe (10.43); die Freigabe 10.41 galt nur für K-6v.

### 10.43 Freigabe: Probe von Selbstheilung, Weiterfahren und eigener Standortsuche am Roboter (22.12.2026)

Auf die Frage des Agenten „Gibst du die Probe K-6w am Roboter mit Antrieb
unter diesen Bedingungen frei?“ hat Christopher am 22.12.2026 geantwortet
(wörtlich): „ja“. Freigegeben ist damit dieser Vorschlag:

- **Ablauf:** zuerst neuer Build, Tests und ein Start ohne Antrieb; klappt das
  nicht, fährt nichts. Dann Lauf 1: Christopher fährt, wohin er will (10.13);
  nach einem Halt fährt Amadeus **von selbst weiter**. Dann Lauf 2: Er darf
  sich **auch ohne Antippen drehen oder ein Stück vorfahren** (höchstens
  30 cm je Schritt), schon gleich nach dem Start.
- **Bereich:** die präparierte Wohnung (10.6), Räume mit Fahrziel; das
  Schlafzimmer bleibt außen vor (10.24).
- **Bedingungen:** niemand außer Christopher, kein Tier; Türen gesichert;
  kein Ladekabel; im Umkreis von 1 m nichts Niedriges; Funk-Not-Halt in der
  Hand; 1 m Abstand, nie direkt hinter ihm.
- **Bewusst angenommen** (im Vorschlag genannt): Wie stark Amadeus drückt,
  wenn er beim Drehen hinten an etwas Festes stößt, ist nicht gemessen
  (10.18); er hört nach etwa 2,5 s auf. Vertretbar, solange hinter ihm nichts
  und niemand steht.

Die Freigabe gilt für eine Sitzung, den Auftrag K-6w, mit den Schaltern dort.
LAB-1 deckt diese Fahrt nicht. Amadeus fährt erst nach Christophers Antwort
„Fahrt freigegeben“ auf die Nachricht A des Auftrags. Zwei freiwillige Proben
des Auftrags standen nicht in der Frage und gelten erst mit dieser Antwort:
sich ihm in Lauf 1 höchstens zweimal in den Weg stellen, ihn in Lauf 2 einmal
im Stand von Hand versetzen.

### 10.44 Vorgabe: Türpaket bauen und in der Simulation prüfen (23.12.2026)

Auf die Frage des Agenten „Soll ich das Türpaket jetzt bauen und in der
Simulation prüfen (ohne Fahrt am Roboter)?“ hat Christopher am 23.12.2026
geantwortet (wörtlich): „Türpaket bauen“. Vorgeschlagen war: ein letztes
Paket für die Küchentür (Messung berichtigen, bei einer Klemme zurücksetzen
und neu ansetzen, nie ohne Einparken durch eine enge Tür); Christopher klebt
das dünne Gummiband über die ganze Breite der Schwelle und beide Kanten;
danach **30 Durchfahrten** aus Labor, Wohnzimmer und Flur. Ab 28 ohne Hilfe
ist die Tür erledigt; unter 25 hören wir an dieser Tür mit der Software auf
und ändern etwas Mechanisches. **Freigegeben ist damit nur Bau und
Simulation; jede Fahrt braucht eine neue Freigabe.**

Alle drei Teile wirken nur mit `--annaeherung`, der dritte nur zusammen mit
`--freikommen`. Keine Werte dieser Wohnung im Code (10.14).

**Teil 1, Messung (0b396ac, nachgebessert am 23.12.2026).** Die Grenze neben
der Karte gilt jetzt für die Mitte der Lücke, nicht mehr für ihre Ränder, und
beträgt 20 statt 10 cm. Am Parkpunkt misst er im Stand, bevor er losfährt
(höchstens 3 s). Fällt unterwegs eine Messung aus, gilt die zuletzt gemessene
Linie dieser Tür, nicht die der Karte. **Neu nach der ersten Simulation:**
Rutscht er an der Schwelle, merken es die Räder nicht, und die Ortung liegt
danach 6 bis 16 cm daneben (2.50). Der Laser misst die Tür dann trotzdem
richtig, aber jede Prüfung gegen die Karte schlägt fehl. Darum gilt auf der
gemessenen Linie **der Laser statt der Karte**; geprüft wird dort nur noch, ob
etwas im Weg steht, das nicht zur Karte gehört.

**Rutschen mitten in der Tür (neu, 23.12.2026).** In der Tür vergleicht er die
Linie des Wegs mit der gemessenen schon ab 1 cm (davor ab 2 cm) und lenkt
sofort gegen, ab 1 cm doppelt so weit, wie er daneben steht: Bei kleinen
Abweichungen greift der Regler sonst kaum zu. Wie weit das geht, rechnet er mit
den Laserpunkten nach: Liegt die Zarge noch neben dem Bug, ist die Drehung frei;
liegt sie neben dem Heck, drückte die Drehung es dagegen. Er lenkt so weit, wie
um die gepolsterte Kontur noch 1 cm bleibt. Der erste Versuch („Querlage
halten“) war schlechter als die alte Software und ist verworfen (2.50).

**Teil 2, enge Tür nur gerade (189faf1).** Durch Türen unter 0,72 m (Breite
laut Karte; darüber kam der normale Regler in der Simulation immer durch) fährt
er nur noch gerade auf der Türachse. Steht etwas im Weg, das nicht zur Karte
gehört, wartet er; steht er schon zur Tür gedreht darin oder dicht davor,
fährt er von dort gerade hindurch. **Ausnahmen, dort fährt der normale Regler:**
wenn schon die Karte kein Einparken zulässt (kein Platz zum Drehen, zwei Türen
dicht hintereinander, Ziel gleich hinter der Tür); und wenn er schon im
Türrahmen steht, dabei mehr als 20° schräg oder ohne brauchbare Messung (dort
kann er weder wenden noch gerade hindurch).

**Gerade, bis auch das Heck hindurch ist (neu nach der ersten ganzen Runde,
eigener Commit).** Sobald Amadeus an der engsten Stelle vorbei war, fehlte die
Tür auf seinem Weg, und der normale Regler übernahm schon 6 bis 25 cm hinter
ihrer Mitte: Das Heck steckte noch im Rahmen, er wollte drehen, und die eigene
Vorausschau verbot es ihm (2.50). Jetzt fährt er gerade weiter bis zum freien
Punkt hinter der Tür (an der Küchentür 53 bis 61 cm hinter der Mitte); bis dahin
darf er auch zurücksetzen. Sind seine Räder aus dem Rahmen,
misst er die Tür nicht mehr nach, sondern fährt parallel zu ihrer Achse, dort, wo
er steht: Die Zargen hinter ihm sieht der Laser schlecht, und so kurz vor dem
Ende der Strecke heißen wenige Zentimeter daneben große Winkel. Mit der Messung
drehte er dort bis zu 90 s hin und her. Rutschen an der Schwelle ist dann vorbei,
denn es entsteht unter den Rädern; im Rechenmodell kostet die Regel nichts.

**Woran er etwas Neues in der Tür erkennt.** Weil die Ortung bis zu 20 cm
daneben liegen darf, zählt in der Kostenkarte erst als neu, was mehr als 20 cm
von jeder Wand der Karte entfernt ist. Wer dicht an der Zarge steht, fällt
dort nicht auf. Den zeigt die **gemessene Breite** der Tür: An 27 leeren Türen
dreier Grundrisse war sie am Parkpunkt höchstens 6 cm kleiner als auf der Karte
und während der Anfahrt höchstens 6 cm kleiner als am Parkpunkt. Mehr als 8 cm
schmaler heißt: Dort steht etwas, er wartet. Wer schon dasteht, bevor er
misst, fällt im Vergleich mit der Karte auf. Passt er noch hindurch und bleibt
es 20 s so, fährt er (sonst wartete er an einer Tür, die schmaler ist als auf
der Karte, für immer), setzt dort aber nicht mehr zurück. Passt er nicht mehr
hindurch, wartet er ohne Frist. Eine Lücke, die mehr als 12 cm breiter ist als
die Tür der Karte, ist keine Messung (jemand davor verdeckt eine Zarge).
**Bleibt unerkannt:** wer vor der Tür dicht neben der Anfahrt steht und
höchstens 20 cm von einer Wand entfernt ist; dort hält nur der
Kollisionsmonitor.

**Zweiter Rechenweg des Planers (neu nach der Simulation, eigener Commit).**
Der Planer von Nav2 findet von einzelnen Stellen aus keinen Weg, obwohl es
einen gibt (am Roboter in K-6j, in der Simulation in 19 von 116 Läufen), und
zwar jedes Mal wieder, solange Amadeus dort steht. Bisher fuhr er dann einfach
auf dem normalen Weg los. Seit er an einer engen Tür wartet, statt dem normalen
Weg zu folgen, stünde er dort für immer; in der Simulation ist das zweimal
geschehen. Findet der erste keinen Weg, fragt der Türplaner jetzt sofort
denselben Planer ohne die Abkürzung A* (`GridBasedVoll` in
`nav2_annaeherung.yaml`). Der erste bleibt, wie er ist: Im August fand am
Roboter A* den Weg und der volle Rechenweg nicht, in der Simulation war es
umgekehrt.

**Teil 3, zurück aus der Klemme (Schutzbereich).** Hält der Kollisionsmonitor
Amadeus auf dem geraden Stück 2 s lang fast ganz an, obwohl Nav2 fahren will
(der Auslöser aus 10.23), und steht nichts Neues in der Tür, setzt er von
selbst gerade zurück und fährt neu an: 1 bis 4 cm versetzt, von der Seite weg,
an der es klemmte (zusammen höchstens 8 cm neben der gemessenen Linie; der
Versatz gilt erst, wenn er mindestens 3 cm zurückgekommen ist).

- **Nur an einer engen Tür:** Der Türplaner sagt mit jeder Antwort an den Baum
  dazu, ob Amadeus hier zurücksetzen darf (`/tuerweg/rueckzug_json`): Er fährt
  gerade durch eine Tür, vor der er eingeparkt hat (unter 0,80 m), oder steht
  höchstens 1,1 m vor oder 0,6 m hinter der Mitte einer Tür unter 0,72 m auf
  seinem Weg; und weder in der Tür noch bis 35 cm vor ihm steht etwas Neues.
  Ohne diese Erlaubnis, höchstens 6 s alt, setzt er nicht zurück. An anderen
  Stellen wartet er wie bisher.
- **Wohin er zurück darf:** Es gilt Christophers Bedingung aus 10.15 („nur
  rückwärts fahren, wenn er zuvor den Bereich passiert hat“). Bisher verlangte
  die Regel dafür eine gerade Kette hinter ihm. Er dreht aber am Parkpunkt und
  schwenkt unterwegs ein; von 127 nachgerechneten Klemmen vor einer Tür hätte
  sie 25-mal zurück gelassen. Jetzt zählt die **Fläche, die sein Gehäuse in den
  letzten 25 s wirklich überstrichen hat**: Das ganze Heck muss auf dem ganzen
  Rückweg darin bleiben, höchstens 2 cm daneben (geplant mit 0,85 cm, der Rest
  ist Reserve für Schräglauf und Anhalten). Damit geht es in 117 von 127
  Klemmen, im Mittel 12 bis 19 cm. **Die 2 cm gelten nach den Rädern.** Rutscht
  er an der Schwelle, merken sie es nicht; dieser Versatz kommt dazu, in der
  Simulation bis 4 cm. Drehen die Räder durch, kommt er weniger weit zurück,
  als sie zählen.
- **Wie:** nur gerade, 0,0196 m/s (halb so schnell wie bisher), mindestens 8,
  höchstens 24 cm (tatsächlich bis etwa 22, er hält vorher an); höchstens 2-mal
  an einer Stelle, 4-mal je Fahrt (10.15). Ohne solche Fläche oder mit etwas am
  Gehäuse setzt er nicht zurück. Mit `--weiterfahren` wartet er dann und
  versucht es wieder; ohne endet die Fahrt mit einer Meldung in der App.
- **Kollisionsmonitor:** Ab 3 Laserpunkten in der gepolsterten Kontur hält er
  jede Bewegung an, auch die vom Hindernis weg (in einer Klemme von K-6w lagen
  dort 5). Wiederverwendet wird die Lösung der Hauptlinie (Knoten
  `monitor_kontur`, am Roboter gelaufen in W-1 und SH-9): Nur während eines
  frischen Befehls „gerade rückwärts“ zählt allein, was hinter der Mitte
  liegt. Der zweite Schutz (`StopKontur`) reicht dafür **immer**, auch
  vorwärts, nur noch bis zum Gehäuse statt bis zum Polster; ein fester Bereich
  lässt sich nicht umschalten. Damit vorwärts nichts fehlt, sendet der
  Kollisionsmonitor mit jedem Fahrbefehl die Kontur, mit der er eben gerechnet
  hat (`/kollisionsmonitor_sicht`, so auch in W-1), und das Fahrtor lässt
  vorwärts und drehend nur durch, solange das frisch die **volle** ist. Fällt
  `monitor_kontur` oder der Monitor aus, oder kommt die Kontur bei ihm nicht
  an, bleibt Amadeus nach höchstens 0,5 s stehen.
- **Nach hinten sieht er nichts** (Mast; der Laser reicht seitlich bis 146°).
  Wer hinter ihm auf der eben befahrenen Fläche steht, wird nicht erkannt.
- Das gebogene Zurücksetzen (10.26) bleibt aus: am Boden nie geprüft, und in
  der Simulation zog der Wächter nach 3 von 20 gebogenen Rückfahrten die
  Standortfreigabe zurück (offen).
- Die Sperre „Freikommen nicht mit Antrieb“ (Entscheidung 4.10) ist gelöst: Die
  verlangte Probe rückwärts ist gefahren (aufgebockt K-6r, am Boden K-6s).

**Gegenprüfung (23.12.2026).** Ein unabhängiger Prüfer hat zweimal
durchgesehen. Zuerst neun Punkte, zwei davon ernst: Auf der gemessenen Linie
prüfte nichts, ob jemand zwischen Amadeus und der Tür steht, und niemand prüfte,
ob die Kontur beim Kollisionsmonitor auch ankommt. Beim zweiten Mal waren
Schutzteil, Vorzeichen und Rahmen in Ordnung; drei mittlere Punkte (nach 20 s
wäre er auf jemanden zugefahren, der die Tür versperrt; wer schon dastand,
zählte als Zarge; an Türen von 0,72 bis 0,80 m fehlte die Erlaubnis zum
Zurücksetzen) und kleinere sind behoben. Einer davon betrifft auch die
bisherige Messung: Der Scan, bis 0,5 s alt, wurde mit der jetzigen Lage
verrechnet; dreht Amadeus dabei, wandert die gemessene Tür mit (bei 0,3 s rund
5 cm auf 90 cm). Jetzt gilt die Lage zum Zeitpunkt des Scans. Der zweite
Rechenweg des Planers kam erst danach dazu; ihn prüfen Tests und Simulation,
der Prüfer hat ihn nicht gesehen.

**Bedingungen für eine spätere Fahrt** (Vorschlag, nicht freigegeben): Amadeus
setzt dann **von selbst** bis zu 24 cm zurück; niemand hinter ihm, nichts
hinter ihm abstellen, Funk-Not-Halt in der Hand. Vorher Build, Tests und ein
Start ohne Antrieb mit `--zustand`.

### 10.45 Auftrag: 30 Durchfahrten durch die Küchentür mit dem Türpaket (23.12.2026)

Auf die Frage des Agenten „Soll ich den Auftrag für diese Sitzung am Roboter
schreiben?“ hat Christopher am 23.12.2026 geantwortet (wörtlich): „ja“. In der
Frage stand dazu: „Mit dem Auftrag fährt noch nichts: Die Fahrten gibst du wie
beim letzten Mal erst vor Ort frei.“ **Beschlossen ist damit der Auftrag K-6x,
keine Fahrt.**

- **Freigabe vor Ort:** Die Überschrift des Auftrags endet mit „(mit Antrieb,
  Freigabe folgt vor Ort)“ und sperrt damit jeden Start mit Antrieb. Der Agent am
  Jetson trägt das Datum erst ein, wenn Christopher in dieser Sitzung auf die
  Nachricht A „Fahrt freigegeben“ geschrieben hat, und nimmt es an ihrem Ende
  immer wieder heraus. Jede weitere Sitzung braucht eine neue Freigabe. LAB-1
  deckt diese Fahrten nicht.
- **Ablauf:** neuer Build, Tests unter Humble, die Aufzeichnungen von K-6v und
  K-6w mit der neuen Messung nachrechnen (trägt sie an der echten Tür nicht,
  fährt nichts), ein Start ohne Antrieb mit allen Schaltern. Erst dann die
  Reihe.
- **Voraussetzung:** Das dünne Gummiband klebt auf der ganzen Breite der
  Küchenschwelle und über beiden Kanten.
- **Bereich und Bedingungen:** Küche, Wohnzimmer, Flur und Labor der
  präparierten Wohnung (10.6); Schlafzimmer (10.24) und Bad bleiben außen vor.
  Niemand außer Christopher, kein Tier; Türen gesichert; einen halben Meter vor
  und hinter den Türen von Küche, Labor und Wohnzimmer steht gar nichts; kein
  Ladekabel; Funk-Not-Halt in der Hand; ein Meter Abstand, **nie hinter ihm**: An
  diesen drei Türen (alle unter 0,80 m) setzt er von selbst bis zu 24 cm zurück
  und sieht nach hinten nichts. **Ein gedrückter Not-Halt bleibt gedrückt**, bis
  der Agent etwas anderes schreibt: Unter 3 s zählt er als Aussetzer, und
  Amadeus fährt nach dem Lösen von selbst weiter (10.42).
- **Die Reihe:** fünf Runden Küche, Wohnzimmer, Küche, Flur, Küche, Labor, also
  30 Durchfahrten, 15 hinein und 15 hinaus, aus drei Räumen.
  **Geschafft** heißt: ganz durch die Küchentür ohne Hilfe; eigenes
  Zurücksetzen und mehrere Anläufe in derselben Fahrt sind erlaubt.
  **Nicht geschafft:** Er war an der Tür, und die Fahrt endete davor oder darin,
  oder jemand half. Endet eine Fahrt, bevor er an der Küchentür war, zählt sie
  nicht und wird wiederholt.
- **Grenze, vorher festgelegt** (wie in 10.44): ab 28 ist die Tür erledigt. 25
  bis 27: Christopher entscheidet nach der Auswertung. Unter 25 endet an dieser
  Tür die Arbeit an der Software, und etwas Mechanisches ändert sich. Nach der
  sechsten nicht geschafften steht das fest, dann ist die Reihe zu Ende.
- **Was 28 von 30 heißt und was nicht:** Bei 30 Versuchen ist damit zu 95 %
  belegt, dass er mehr als 80 von 100 Durchfahrten schafft, nicht dass er immer
  durchkommt (30 von 30: mehr als 90 von 100).
- **Zwei Dinge ändern sich zugleich,** das Gummi und das Türpaket. Welches von
  beiden hilft, zeigt die Reihe allein nicht. Darum vergleicht
  `tuer_messung.py`, wie weit er an der Schwelle vorher und nachher rutscht.
- **Nach der ersten eigenen Rückfahrt** hält die Reihe an: Christopher sagt, ob
  er gerade fuhr, hinten Platz blieb und nichts wackelte. Sonst endet die
  Sitzung.

**Beim Proben der Werkzeuge gefunden** (Simulation, 23.12.2026), sonst hätte es
die Sitzung am Roboter gestoppt: `raumauftrag.py` zählte die beiden neuen
Mitleser auf `/cmd_vel` als fremde Empfänger, und ein Test ließ in der
Überschrift nur eine schon datierte Freigabe zu. Beides ist behoben. Neu ist
eine Prüfzeile im Stand: `--zustand` meldet jetzt, ob der Kollisionsmonitor
laufend mit der vollen Kontur rechnet. Fehlt diese Meldung, ließe das Fahrtor
Amadeus nicht losfahren, und das fiele sonst erst bei der ersten Fahrt auf.

**Unabhängig gegengelesen (23.12.2026):** zwölf Punkte am ersten Text, alle
eingearbeitet. Die wichtigsten: Schon die erste Klemme hätte die Sitzung beendet
(„NICHT BEREIT“ wegen Laserpunkten an der Kontur; in K-6w kam das 18-mal vor).
Nach einem vorzeitigen Ende wäre die Sperre 14 Tage lang offen geblieben. Nach
hinten frei bleiben müssen auch die Türen von Labor und Wohnzimmer. Und ein
abgebrochenes Zurücksetzen hätte nicht mitgezählt. Seither kennt der Auftrag nur
zwei Ausgänge, „Neuer Start“ und „Ende der Sitzung“; der zweite schließt die
Sperre immer.

### 10.46 Stützräder und Schwelle: vorerst nichts bauen (24.12.2026)

**Christopher** (wörtlich, nach K-6x): „Wenn ich jetzt größere Stützräder verbauen
würde, würde der Roboter sich neigen. Und dann würde der Leiter auch geneigt sein
und nicht mehr zu unserer Software passen. Entweder nehmen wir das hin oder wir
bauen größere Stützräder dran und müssen dann den Leiter neu einstellen.“ (Mit
„Leiter“ ist der Lidar gemeint.) **Entschieden am 24.12.2026: vorerst nichts bauen
(10.47).** Das Folgende gilt für später.

**Einschätzung (Agent), gerechnet, nicht gemessen:**
- **Nicht das größere Rad neigt ihn, sondern die größere Bauhöhe.** Bleibt der
  Abstand vom Boden bis zur Anschraubfläche gleich, steht er wie heute, und Lidar,
  Karte und Software bleiben unverändert. Das neue Rad muss also um so viel höher
  sitzen, wie es höher baut.
  Sitzen auch hinten Stützräder, gilt für sie dasselbe; sonst heben sie die
  Antriebsräder an.
- **Wie genau?** Die Antriebsachse liegt 11 cm vor dem Heck und 31 cm hinter dem
  Bug. Je 5 mm Unterschied neigt er sich um rund 1 Grad; der Laserstrahl liegt dann
  in 5 m Entfernung etwa 10 cm höher. Bis 1 Grad ist das für Wände belanglos
  (Entfernungsfehler unter 1 mm). Bei 20 mm wären es 4 bis 5 Grad und rund 40 cm:
  Er sähe über Küchenzeile und Kommoden hinweg, die auf der Karte stehen.
- **Den Lidar gerade stellen statt der Räder** löst nur die halbe Aufgabe: Mast und
  Schwerpunkt kippen nach hinten, und dort sitzt die Achse nah am Heck.
- **Wie groß?** Ein Rad mit Halbmesser r kommt langsam über eine Kante von
  r·(1 − 1/√(1+f²)), f = Schubkraft durch Last auf dem Rad. Grob: Durchmesser fünf-
  bis siebenmal so groß wie die Kante hoch; bei 10 mm also 50 bis 70 mm. Lenkrollen
  mit kurzem Nachlauf wählen: Beim Zurücksetzen klappen sie um und schieben ihn zur
  Seite.
- **Hinnehmen** heißt, dass an dieser Tür immer jemand dabei sein muss.
- **Zwischenlösung:** eine flache Rampe vor und hinter der Schwelle. Schnell, hilft
  aber nur hier; andere Wohnungen haben auch Schwellen.

**Vorschlag:** größere Stützräder, um den Höhenunterschied höher angeschraubt. Dafür
fehlen: Durchmesser der Stützräder heute, Höhe der Schwelle mit Gummi, Platz über
den Stützrädern. Danach, bevor etwas fährt: Wasserwaage an der Lidarplatte (höchstens
1 Grad), ausgeschaltet zehnmal über die Schwelle schieben, dann im Stand den Laser
gegen die Karte prüfen (in K-6x 3,2 bis 3,4 cm). Erst dann beginnt die Reihe K-6x neu
bei null, und der Agent fragt nach jeder Durchfahrt, ob jemand geholfen hat.

**Bis dahin Amadeus nicht anheben, während er fährt:** Die Räder drehen dabei, und er
fährt von selbst weiter.

**Nachtrag 24.12.2026: Maße.** Christopher (wörtlich): „Die Schwelle ist ca. 3,5mm
hoch und das Stützrad ist 5mm im Durchmesser“ und: „Amadeus-Roboter hat 5 mm
Rollen.“

**Berichtigt:** Eine frühere Fassung dieses Nachtrags (ed325a6) rechnete mit
30-mm-Rollen und 23,5 mm Platz unter der Bodenplatte. Die Zahlen stammten aus
CAD-Dateien auf den Zweigen `chore/cad-dateien` und `chore/cad-lidar`. **Die gehören
laut Christopher zu HomeMy, nicht zu Amadeus;** für Amadeus gilt daraus nichts. Für
seine Bodenfreiheit und die Lage der Rollen gibt es hier keine Maße.

- **Warum er hängen bleibt:** Die Mitte der Rolle liegt 2,5 mm über dem Boden, die
  Kante ist mit 3,5 mm höher. Darüber kann sie nicht rollen, egal wie stark die
  Antriebsräder schieben. Allein schafft eine 5-mm-Rolle nur Kanten bis etwa 0,3 bis
  0,5 mm (gerechnet).
- **Ein flacher Keil hilft auch hier,** 4 cm lang sind es 5 Grad und wenig Kraft
  (Schub 0,09 der Last auf den Rollen). Er muss aber sauberer sein als für große
  Räder:
  - vorn praktisch bei null beginnen, höchstens 0,3 mm (bei 0,5 mm schon 0,75 der
    Last, bei 1 mm 1,3);
  - oben genau so hoch wie Schwelle samt Gummi, Fuge unter 2 mm;
  - harte, glatte Oberfläche: In weiches Gummi sinken so kleine Rollen ein. Das gilt
    auch für das Gummi auf der Schwelle dort, wo die Rollen laufen.
- **Größere Rollen:** Für 3,5 mm wären 30 bis 50 mm nötig. Ob die unter Amadeus
  passen, ohne dass er sich neigt, entscheidet der Abstand vom Boden zur
  Bodenplatte; der ist nicht gemessen.

**Empfehlung (Agent) für später:** zuerst der Keil vor und hinter der
Schwelle, über die ganze Türbreite; die Tür muss noch darüber gehen. Prüfung:
ausgeschaltet zehnmal in jede Richtung darüber schieben, ohne Hängenbleiben. Danach
beginnt die Reihe K-6x neu bei null. Der Keil hilft nur an dieser Tür.

### 10.47 Entscheidung: Software eingefroren, Hardware unverändert (24.12.2026)

**Entscheidung des Projektinhabers** (wörtlich): „An der Hardware baue ich erst mal
nichts und die Software können wir auf diesem guten Stand erst einmal einfrieren.“

**Was eingefroren heißt** (wie Hauptlinie und KI-Erkundung): kein Auftrag, keine
Weiterentwicklung, alles bleibt erhalten. `src/` und `tools/` ändern sich für diese
Linie erst wieder nach einer neuen Entscheidung von Christopher. Ohne Auftrag lehnt
das Startskript jede Raumfahrt mit Antrieb ab.

**Der eingefrorene Stand:** `src/` und `tools/` wie in `45d8e82` (Zweig
`claude/blissful-pasteur-s1eivj`; spätere Commits ändern nur Unterlagen), am Jetson
das Release `k6x-20261224_1111` mit `k6x.env`. `main` ist älter (20.11.2026) und
enthält ihn nicht.

| Was er kann | Nachweis am Roboter |
|---|---|
| Wohnung mit der Fernbedienung kartieren, Räume in der App benennen | K-3: ganze Wohnung, sechs Räume |
| Raum antippen, Amadeus fährt selbst hin (Labor, Wohnzimmer, Flur, Küche) | K-6w: 9 von 15; K-6x: 8 von 8 angekommen, an der Küchenschwelle jedes Mal angehoben |
| enge Türen mit dem Laser vermessen und gerade anfahren | K-6x: 8 von 8 bis zur Schwelle, ohne Klemme |
| nach Sensoraussetzern und Halten selbst weiterfahren, den Standort selbst wiederfinden | K-6w und K-6x: 7 von 7 Sensorhalten geheilt, Standort 3-mal wiedergefunden |
| an engen Türen selbst zurücksetzen | nur Simulation; in K-6x nie gebraucht |

**Bekannte Grenzen:** Küchenschwelle mit Gummi nur mit Anheben (5-mm-Rollen, 10.46);
Küche aus dem Wohnzimmer mit diesem Stand nie gefahren, aus dem Labor einmal;
Schlafzimmer (10.24) und Bad außen vor; er sieht nur in 75 cm Höhe und nach hinten
nichts.

**Nachtrag vom selben Tag:** Mit K-7 (10.48) hat Christopher die vier Punkte aus
Schritt 3 unten vorgezogen. Eingefroren ist seitdem der Stand mit K-7; am Jetson liegt
weiter der von K-6x.

**Wenn es weitergeht, in dieser Reihenfolge:**
1. Schwelle lösen (Keil oder größere Rollen, 10.46), ausgeschaltet von Hand prüfen.
2. K-6x neu bei null, archivierter Auftrag als Vorlage. Der Agent fragt nach jeder
   Durchfahrt, ob jemand geholfen hat, und achtet auf die Reihenfolge der Räume.
3. Erst danach Software, je Änderung einzeln: vor dem Zurücksetzen auf ruhige Räder
   warten („anlauf“, 2.51); Türen von 0,72 bis 0,80 m ohne freien Parkpunkt (2.50);
   Simulation: Schreibtakt 60 ms und flinkerer Antrieb (2.51); Rechenlast durch
   `rustdesk` und `claude-desktop` (2.52). *Alle vier sind mit K-7 in der Cloud
   erledigt (10.48).*

### 10.48 Entscheidung und Entwurf: K-7, vier kleine Verbesserungen (24.12.2026)

**Entscheidung des Projektinhabers** (wörtlich): „Du Darfst die vier Punkte an der
Software noch ändern und das wird dann die K-7 okay?“ Das ist eine einmalige Ausnahme
vom Einfrieren (10.47), nur in der Cloud: kein Auftrag für den Roboter, keine Fahrt.
Danach gilt das Einfrieren wieder, mit K-7 als neuem Stand.

| Nr. | Anlass | Änderung | Wirkt mit |
|---|---|---|---|
| K-7.1 | Türen von 0,72 bis 0,80 m: Lehnte die Regel das Einparken an seinem Planungsort ab („Ankunft am Parkpunkt nicht frei“), fuhr er mit dem normalen Regler bis dicht davor und stand dort in der Simulation bis zu 165 s (2.50, 2.51) | Er sieht unterwegs nach jeweils 0,30 m Fahrt neu nach, solange die Tür mindestens 1,0 m weg ist. Der Türweg-Planer meldet den Weg dann als ungültig, der Baum plant neu, ohne anzuhalten. Geht es jetzt, parkt er ein | `--annaeherung` |
| K-7.2 (Schutzbereich) | Das Fahrtor beendete ein Zurücksetzen gleich am Anfang mit „anlauf“: Der Kollisionsmonitor hatte 0,1 s vorher noch einen Fahrbefehl durchgelassen, und die Räder zuckten erst danach (2.51) | `freikommen` beginnt erst, wenn der letzte Fahrbefehl an den Antrieb 0,4 s alt ist (Laufzeit 0,13 s, Schreibtakt bis 0,07 s, Rampe 0,1 s, Rand). Höchstens 2 s, dann endet die Anfrage wie bisher | `--annaeherung --freikommen` |
| K-7.3 | In K-6x liefen `rustdesk` (40 % eines Kerns) und `claude-desktop` (22 %) mit, Last 13 bis 18 auf sechs Kernen (2.52) | Die Prüfung vor dem Start nennt Programme ab 10 % eines Kerns. Sie sperrt deswegen nie und beendet nichts | immer |
| K-7.4 | Die Simulation schrieb den Antrieb alle 50 ms. Am Roboter lief die Schleife von `base_hardware` in K-6n bis K-6x mit 41 bis 45 statt 50 Durchgängen je Sekunde, und erst der dritte Durchgang nach der Sperre von 50 ms schreibt | Schreibtakt der Raumfahrten 0,07 s, gemessen 66 bis 73 ms (`antriebsmodell.wirklicher_schreibtakt`). Die Regel des Motormodells bleibt | nur Simulation |

**Was sich nicht ändert:** Fahrtor, Kollisionsmonitor, Tempo, alle Abstände und
Grenzen des Zurücksetzens, der Regler der geraden Durchfahrt und das Verhalten ohne die
Schalter. Türen unter 0,72 m fährt er weiter nur gerade oder wartet; nur wenn schon die
Karte kein Einparken hergibt, gilt wie bisher der Weg des Planers.

**Allgemein geblieben:** 0,30 m und 1,0 m kommen aus dem Ablauf des Einparkens (näher
als 1,0 m müsste er für den Parkpunkt zurück), 0,4 s aus dem Antrieb. Keine Zahl
stammt aus dieser Wohnung.

**Für den ersten Realtest** (nur mit neuem Auftrag und neuem Build): K-7.1 zeigt sich im
Log als neue Zeile „Einparken: …“ während der Fahrt und im Zähler `nachgesehen` des
Türweg-Planers, K-7.2 daran, dass eine Rückfahrt nicht mehr mit „anlauf“ endet.

**Ergebnis (2.53):** Alle vier Punkte sind gebaut und in der Simulation geprüft. K-7.4 ist
der größte Gewinn: Der simulierte Antrieb folgt fast wie der echte. K-7.2 behebt den Abbruch
„anlauf“. K-7.1 verhindert Halte vor mittelbreiten Türen, der Fall ist aber selten, und das
Einparken kostet rund 25 s, wo er sonst durchgekommen wäre.

**Rückfall:** der bis dahin eingefrorene Stand `45d8e82`, am Jetson das Release
`k6x-20261224_1111`. Ohne `--annaeherung` wirken K-7.1 und K-7.2 nicht.

### 10.49 Auftrag: K-7 auf den Roboter (25.12.2026)

**Entscheidung des Projektinhabers** (wörtlich): „Schreibe mir den Prompt für K-7 für den
lokalen Agenten“. Der Stand aus 10.48 kommt damit auf den Jetson: [AUFTRAG.md](AUFTRAG.md).
Das Einfrieren (10.47) ist nur für diesen einen Auftrag aufgehoben; am Code ändert er
nichts.

- **Name:** In der Überschrift steht K-6y. Das Startskript lässt nur Aufträge der Stufe K-6
  mit Antrieb fahren, und diese Sperre bleibt, wie sie ist. Ordner und Bericht heißen `k7`.
- **Inhalt:** neuer Build (geändert ist nur `robot_navigation`), Tests unter Humble, Start
  ohne Antrieb, dann nach Freigabe vor Ort zwölf Fahrten zwischen Labor, Wohnzimmer und
  Flur. Jede Runde aus sechs Fahrten führt achtmal durch die beiden Türen, an denen K-7.1
  wirken kann (0,75 und 0,73 m).
- **Nicht durch die Küchentür** (10.46), nicht Bad, nicht Schlafzimmer. *Am selben Tag
  geändert, bevor etwas gestartet war: Jede Fahrt führt jetzt durch die Küchentür (10.50).
  Fahrtenfolge, Fragen nach Hilfe und Probe unten gehören zur ersten Fassung.*
- **Was die Sitzung zeigen kann:** ob der Stand unter Humble läuft und ob nichts schlechter
  geworden ist. Der Fall von K-7.1 ist selten, und K-7.2 wirkt nur bei einer Klemme: Kommt
  beides nicht vor, ist es am Roboter weiter unbelegt.
- **Hilfe wird abgefragt** (Lehre aus K-6x): nach Fahrt 6 und nach der letzten Fahrt.
- **Abweichung von MASTERPLAN §9.1:** zwei seltene Änderungen zusammen, weil Christopher K-7
  als ein Paket entschieden hat. Im Protokoll sind sie getrennt zu erkennen.
- **Probe in der Simulation** (Laborkarte, dieselbe Folge in einem Start): sechs von sechs
  Fahrten angekommen, 16 Minuten, keine Berührung (kleinster Abstand 5,9 cm). Vor der
  Wohnzimmertür wartete er zweimal bis zu 21 s, weil er dort ein neues Hindernis sah
  (2.53); er fuhr von selbst weiter.
- **Gegengelesen** (unabhängig, mit den Berichten K-6v bis K-6x daneben): zwölf Punkte
  eingearbeitet, darunter: nach der letzten Fahrt nicht bei laufendem Antrieb auf eine
  Antwort warten, „Berührung“ und „Hilfe“ trennen, die Sperre vor der Auswertung schließen.
- **Dabei gefundene Lücke von K-7.1:** Liegen zwei solche Türen auf dem Weg (Labor nach
  Wohnzimmer) und geht das Einparken nur an der ersten nicht, nimmt die Regel gleich den
  Parkpunkt der zweiten und sieht an der ersten nicht neu nach. Dort bleibt es beim
  Verhalten vor K-7. Selten; am Code wird dafür jetzt nichts geändert.
- **Danach:** Ist nichts schlechter, gilt K-7 als Stand am Roboter. Sonst zurück auf
  `k6x.env`.

### 10.51 K-7 ist der Stand am Roboter, die Software bleibt eingefroren (31.12.2026)

- **K-7 gilt als Stand am Roboter.** Die Regel aus 10.49 („Ist nichts schlechter, gilt K-7 als
  Stand am Roboter“) ist erfüllt (2.54). Maßgeblich ist `k7.env`, der Weg zurück `k6x.env`.
- **Die Reihe ist beendet.** Christopher: „Wir können die Fahrt beenden ich bin voll und ganz
  zufrieden“. Die restlichen Durchfahrten bis dreißig fährt er nur mit einem neuen Auftrag.
- **Das Einfrieren (10.47) gilt wieder,** ohne Auftrag und ohne Weiterentwicklung.
- **Auf `main`** (31.12.2026, Christopher: „ja auf main“): Pull Request 108 als Merge-Commit, nicht
  als Squash. Sechs Tests der Startdateien und viele Verweise in den Unterlagen brauchen die
  einzelnen Commits. Danach folgen die beiden KI-Zweige, jeder mit eigenem Ja.
- **Der nächste Auftrag am Roboter** kommt von der OAK-Linie (01.01.2027): K-6z, erste Suche nach
  einer Tasse. Er fährt mit genau diesem Stand und ändert nichts an der Fahrsoftware; das
  Einfrieren bleibt. Die Messfehler des Lasers zählt er am Ende mit, nur lesend.
- **Vorgemerkt, nicht beauftragt:** Gummi mit Rampe auch an der Labortür; gerades Verschieben
  bemerken (10.50); ein Halt, der ohne Rechner wirkt (10.50).

## 11. Was auf Eis liegt und erhalten bleibt

- **Hauptlinie** (`self_healing`, AP-06): geparkt seit 19.11.2026.
- **KI-Erkundung** (`ki_erkundung/`): geparkt seit 02.12.2026. Erreicht und
  erhalten: Die KI entscheidet an den gespeicherten Aufnahmen in 28 von 32
  Runden richtig (23-mal die richtige Tür, 5-mal zu Recht keine; nie eine
  falsche, nie Glas oder Fenster; Bericht KI-R0Z vom 30.11.2026). Die
  einzelnen Nummern ordnet sie nur in etwa der Hälfte der Fälle richtig ein
  (25 bis 27 von 50). Die gerade Türdurchfahrt ohne Nav2 gelang in KI-F12
  dreimal. Nicht erreicht: Türen vom Standpunkt aus verlässlich finden; im
  Flur ist nichts gefahren.
- **Für später denkbar:** die KI für Raumnamen als Vorschlag aus Fotos; die
  fertige Karte als Maßstab, an dem sich jede spätere Automatik ohne Fahrt
  messen lässt. Die Türdurchfahrt der KI-Linie für enge Türen in K-6 wäre
  eine Planänderung: MASTERPLAN §11 sieht dort die vorhandene Raumfahrt vor.
- **Wunsch des Projektinhabers für nach diesem Projekt (12.12.2026):** ein
  Steuerkreuz in der App, um Amadeus ohne Controller selbst zu bewegen
  („was für mich viel komfortabler wäre … vielleicht eine Aufgabe nach
  diesem Projekt hier“). Heute ist das ein Nicht-Ziel (Abschnitt 12, kein
  Fahrbefehl über WLAN). Es braucht einen eigenen Entwurf, eine eigene
  Entscheidung und Freigabe. Mindestens nötig: Bewegung nur, solange der
  Finger auf der Taste liegt; selbsttätiger Halt, wenn die Verbindung
  abreißt; langsam; durch dieselbe Schutzkette (Fahrtor,
  Kollisionsmonitor mit Laser), nie daran vorbei.

## 12. Nicht-Ziele

- Keine automatische Erkundung und keine Türerkennung in diesem Werkzeug.
- Keine Fahrsteuerung in der App (kein Fahrbefehl über WLAN).
- Keine Änderung an bestehenden Startdateien, Profilen oder an der
  Schutzkette der geparkten Linien.
- Keine Karten, Bilder oder Aufzeichnungen der Wohnung im Repository
  (`AGENTS.md` §2.5).

## 13. Nicht geprüft

- Am Roboter gelaufen ist nur der Teil ohne Fahrt (K-2a, K-2b); keine Fahrt
  mit dem heutigen Softwarestand.
- Warum der erste K-3-Lauf abgebrochen wurde. Die Wohnungskarte vom 07.12.
  hat nur Christopher am Bild beurteilt („sieht gut aus“); ob Amadeus sich
  darauf wiederfindet, zeigt erst K-6.
- Woran die Wohnungskarte vom 24.08. scheitert und mit welchen Befehlen sie
  entstand.
- Handfahrt mit Kreisel; ob sich die Fernbedienung nach dem Einschalten von
  Bluetooth von selbst wieder verbindet (in K-2b schaltete Christopher
  Bluetooth von Hand ein).
- Räume an einer echten Karte über einen Neustart (nur in der Probe);
  Position unter `slam_toolbox`; Last einer Wohnungskarte in App und Jetson.
- Die Kartiersitzung mit Antrieb; ob der Antrieb über RS485 antwortet, wenn
  sein Strom an ist; ein echter Funkabriss durch Entfernung; wie lange der
  Kreisel genau braucht (K-2b: höchstens 46 s).
- Ob die Werte aus dem Selbstheilungsbetrieb (Knotenabstand, Ringschluss)
  bei einer Handfahrt durch die Wohnung taugen; gemessen sind sie nur in der
  Simulation und bei autonomer Fahrt (SH-3).

## 14. Gegenprüfung vom 02.12.2026

Drei unabhängige Durchgänge gegen das Repository (Fakten; Regeln und
Sicherheit; Machbarkeit) mit 40 Befunden an Fassung 0.1; die wichtigsten und
was sich dadurch geändert hat:

- Der Kreisel ist die gemessene Antwort auf das Fliesenproblem (0.1 schlug
  „zuerst Radsensoren wie im August“ vor).
- Die Belege vom 14. bis 16.08. stammen von vor der Berichtigung der
  Laser-Drehrichtung.
- Funkabriss: Die Wiederholrate hält den Wächter des Antriebs satt; dazu
  eine kurze Probe in K-2 (nach der Entscheidung vom 02.12. ohne neue
  Software und ohne Totmann-Taste).
- Die Freigabe ist schon im Laborraum nötig, nicht erst „außerhalb“.
- Die App-Verbindung muss zum Dauerteil gehören, sonst erreicht die App
  keinen Dienst und verliert die Karte beim „Fertig“.
- „5 Türen“ und „Küche unscharf“ kann nichts im Bestand melden; ein Raum nur
  aus einer Marke geht mit dem Raumspeicher nicht.
- „Nie zusammen gelaufen“ war zu stark: Handkarte, Raum und Raumfahrt liefen
  am 15./16.08. in einem Zimmer zusammen.
- Die Zahl „28 von 32“ stand ohne Quelle; jetzt mit Herleitung.

### 10.50 Entscheidung: Rampe an der Küchenschwelle, K-7 fährt durch die Küchentür (25.12.2026)

**Christopher** (wörtlich): „Amadeus kann jetzt doch in die Küche fahren, da ich mit dem
Gummi eine kleine Rampe über die Schwelle gebaut habe. Dazu müsstest du den Auftrag etwas
umändern, bevor ich ihn starte.“ Der Auftrag aus 10.49 war noch nicht gestartet.

- **Fahrten:** weiter zwölf, aber jede einmal durch die Küchentür: zweimal Küche, Wohnzimmer,
  Küche, Flur, Küche, Labor. Die Türen von Labor und Wohnzimmer (K-7.1) kommen je viermal vor.
  K-7.2 kann sich jetzt zeigen, denn geklemmt hat er bisher fast nur an der Küchentür.
- **Zuerst die Rampe von Hand:** dreimal hinein, dreimal hinaus, ohne Anheben, während der
  Agent baut. In 10.46 standen zehnmal; dreimal genügt, weil danach jede Fahrt die Rampe
  wieder prüft. Klappt es nicht, fährt nichts.
- **Nicht gemessen:** Höhe und Länge der Rampe, und ob die Antriebsräder auf ihr genug Last
  behalten. Von Hand geschoben merkt man das nicht; das zeigt erst die erste Fahrt.
- **Gezählt wird wie in 10.45, neu bei null:** Eine Durchfahrt zählt nur, wenn er sie allein
  schafft. Die zwölf sind der Anfang der neuen Reihe von 30. Mag Christopher weiterfahren,
  geht es am selben Tag weiter, höchstens bis 30. Schluss ist nach der dritten Fahrt „nicht“:
  An der Küchentür wären 28 von 30 dann nicht mehr zu erreichen, und liegt es an etwas
  anderem, muss das zuerst geklärt werden.
- **Lehren aus K-6x:** Dort zählten acht angehobene Durchfahrten zuerst als „geschafft“, weil
  Christopher das Anheben nicht von sich aus erwähnte. Jetzt sagt der Agent nach jeder Fahrt:
  nur weitertippen, wenn Amadeus es ohne Hilfe geschafft hat. Nach der ersten Fahrt hinein und
  der ersten hinaus fragt er und wartet, am Ende fragt er nach den Nummern. Und der nächste
  Raum richtet sich nach Amadeus' Platz: von draußen immer Küche, aus der Küche der Reihe nach
  Wohnzimmer, Flur, Labor.
- **Hilfe an der Rampe hat Folgen:** Wer ihn dort anhebt, während er fährt, hat drehende Räder in
  der Hand, und er fährt von selbst weiter. Darum endet der Start dann, und die Rampe wird
  gerichtet, auch wenn die Fahrt ankam.
- **Die Sperre ist kürzer offen:** Das Datum der Freigabe steht nur noch während eines Starts
  mit Antrieb in der Überschrift, nicht mehr bis zum Ende der Sitzung.
- **Gegenüber K-6x sind an dieser Tür zwei Dinge neu,** die Rampe und K-7.2. K-7.2 wirkt nur
  bei einer Klemme und steht dann im Protokoll; ohne Klemme zeigt die Reihe allein die Rampe.
- **Probe in der Simulation** (25.12.2026, Laborkarte, dieselben zwölf Fahrten in einem Start,
  Stand K-7, mit künstlichem Rutschen: in jeder Durchfahrt 2 cm hin und 2 cm zurück, dazu viermal
  6 cm gut einen halben Meter vor der Tür): **zwölf von zwölf angekommen**, 38 Minuten, keine
  Berührung, kleinster Abstand 2,7 cm, je Fahrt 85 bis 295 s. Zweimal klemmte er in der
  Küchentür. Einmal setzte er 22 cm zurück und fuhr versetzt neu an. Beim anderen Mal durfte er
  nicht zurück, weil der eben überstrichene Rückweg zu kurz war (10.44); beim sechsten Anlauf,
  rund 50 s nach der ersten Klemme, kam er durch. Vor der Wohnzimmertür wartete er einmal 21 s.
  Die Auswertung des Auftrags lief an der Aufzeichnung dieser Probe. **Die Rampe selbst kommt in
  der Simulation nicht vor.**
- **Zweimal gegengelesen** (unabhängig, mit dem Bericht K-6x daneben): 15 und 10 Punkte, fast
  alle eingearbeitet, darunter die Fragen nach Hilfe, ihre Folgen an der Rampe, die kürzer offene
  Sperre und kürzere Nachrichten an Christopher.
- **Rückfall:** wie 10.49. Löst sich die Rampe oder endet eine Fahrt, weil er an ihr hängt,
  hält der Auftrag an und lässt sie richten; beim zweiten Mal ist die Sitzung zu Ende.

**Vorgemerkt, nicht beauftragt: gerades Verschieben bemerken.** Christopher (wörtlich): „Die
Idee mit dem geraden Verschieben und 2 Laserbildern ist sehr gut, die können wir später
einbauen.“ Heute merkt Amadeus nicht, wenn ihn jemand verschiebt, ohne ihn zu drehen (10.42),
weil dann weder Kreisel noch Räder etwas melden. HomeMY rechnet die Strecke aus zwei
Laserbildern aus, dem letzten davor und dem ersten danach, ohne Karte: Repository
`chris01-byte/HomeMy`, `src/homemy_navigation/homemy_navigation/scan_pair.py` (laut der
HomeMY-Session auf etwa 2 cm genau, nur in deren Simulation geprüft) und
`src/homemy_l2/homemy_l2/scan.py`, Funktion `been_moved` (nur ja oder nein). Für Amadeus
hieße das: Passt das Laserbild im Stand nur noch verschoben zum vorigen, gilt er als bewegt,
wie heute schon nach einer Drehung, und prüft seinen Standort neu. **Vor dem Bau** an den
Aufzeichnungen am Jetson nachrechnen: In den Pausen, in denen ihn niemand schob, darf es nie
anschlagen, auch nicht, wenn jemand vorbeigeht. Gebaut wird erst, wenn Christopher dafür das
Einfrieren (10.47) aufhebt.

**Beantwortet am 27.12.2026: Ohne Signal dreht der Motor weiter.** Christopher hat am 26. und
27.12. für HomeMY einen ESS23-RS am Tisch gemessen, ohne Rad, Getriebe und Last (HomeMY-Repository,
`tools/radmotortest`; dieselbe Baureihe, nicht die Motoren von Amadeus). Mit Drehzahlbefehlen, wie
Amadeus sie sendet, drehte er ohne Signal die ganzen 10 s weiter, bei 60 und bei 150 U/min; gesehen
auch bei abgezogenem USB-Stecker und getrennter Datenleitung. Ein normaler Stopp wirkt nach
0,09 bis 0,10 s. Die Annahme von Treiber und Tests (2.47) stimmt also.
- **Folge für Amadeus:** Fällt in der Fahrt der Rechner, der USB-Adapter oder die Datenleitung aus,
  rollt er mit dem letzten Tempo weiter, bei 0,10 m/s also 10 cm je Sekunde. Nur der Funk-Not-Halt
  oder der Not-Halt am Gerät halten ihn dann an; beide trennen den Motorstrom. Darum steht bei
  jeder Fahrt jemand mit dem Funk-Not-Halt in der Hand daneben (so auch in K-7, Nachricht N).
- **Ein Stopp kommt auch nach einem winzigen Tempowechsel nicht verspätet** (gerechnet, nicht
  gemessen, ohne Last). Die Tischwerte passen nur zu einer Regel: Der Stoppbefehl bremst vom
  augenblicklichen Tempo in einer Rampenzeit auf null, gleich wie klein der Wechsel davor war. Sie
  trifft alle elf Messwerte (Fehler im Mittel 0,003 Umdrehungen); „Steilheit des letzten Wechsels“
  und „ab dem letzten Sollwert“ liegen weit daneben. Mit 100 ms Bremszeit steht das Rad nach rund
  0,11 s. Das gilt nur für den Stopp (`0x0100`): Wird nur der Sollwert kleiner, bremst das Rad nach
  winzigen Schritten weiter langsam (K-6i, 2.21). Das Modell der Simulation bremst beim Stopp nach
  kleinen Schritten langsamer als der Motor, liegt also auf der vorsichtigen Seite.
- **HomeMY fährt weiter wie Amadeus** (27.12.2026, abgestimmt mit der HomeMY-Fahrsimulation auf
  Wunsch von Christopher: „das müssen die beiden entscheiden“): Drehzahlen statt kurzer
  Positionsschritte. Die Schritte hülfen nur, wenn der ganze Rechner ausfällt, und machten den
  normalen Halt schwieriger.
- **Vorgemerkt, nicht beauftragt:** Bevor Amadeus ohne Aufsicht fährt, braucht er einen Halt, der
  ohne Rechner wirkt, etwa ein Zeitrelais im Motorstrom oder den Not-Halt-Eingang des Motors.

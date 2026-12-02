# Handkartierung in der App – Konzept

**Entwurf 0.1 · 02.12.2026 · nichts davon ist gebaut, es gibt keinen Auftrag.**
Maßgeblich bleiben `AGENTS.md`, [LAB-1](../LABORMODUS.md) und der
[MASTERPLAN](../wohnungserkundung/MASTERPLAN.md) (§11 verweist hierher).
Dieses Dokument beschreibt, was vorhanden ist, was fehlt und in welchen
Stufen daraus das Werkzeug „Wohnung kartografieren“ wird. Jede Stufe braucht
einen eigenen Auftrag des Projektinhabers.

## 0. In Kürze

- **Die Idee:** In der App „Wohnung kartografieren“ antippen, Amadeus mit der
  Fernbedienung einmal durch die Wohnung fahren, am Ende „Fertig“ antippen,
  dann die Räume in der App benennen. Das gilt für jede Wohnung, weil der
  Mensch den Weg zeigt und Amadeus nur misst.
- **Was schon da ist:** die Karte aus dem Laser bei Handfahrt (am Roboter
  belegt am 14.08.2026, ein Zimmer), das Speichern der Karte, der
  Raumeditor in der App (Flächen antippen, Namen vergeben, Fahrziel setzen),
  das Wiederfinden auf der gespeicherten Karte und die Fahrt zu einem
  benannten Raum (belegt am 15./16.08.2026, ein Zimmer).
- **Was fehlt:** Diese Teile sind nie zusammen gelaufen. Die Handfahrt von
  damals kennt die App nicht, und der Start, den die App kennt, ist die
  automatische Erkundung. Es gibt keinen Knopf, der eine Kartierung startet
  oder beendet, keine Position des Roboters auf der Karte in der App und
  keinen Weg, eine gespeicherte Karte ohne laufende Fahrt wieder zu zeigen.
- **Räume benennen:** mit dem Bestand geht nur **danach**, auf der fertigen
  Karte. Der Vorschlag: so beginnen; als spätere Ergänzung ein Knopf
  „Hier ist: Küche“ während der Fahrt (Abschnitt 5).
- **Der größte offene Punkt ist die Kartenqualität auf Fliesen:** Der einzige
  im Repository belegte Fehlschlag einer Handkartierung der Wohnung war das
  Kippeln auf Fliesenfugen in Küche und Bad (24.08.2026). Die Gegenmaßnahme
  von damals ist nie scharf gefahren (Abschnitt 8).
- **Vor dem Bauen:** ein Auftrag nur zum Nachsehen am Jetson (K-0), weil die
  Karten und Protokolle der Wohnungsfahrten vom August nur dort liegen.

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
   Kartieren. Die Hauptlinie ist seit 19.11.2026 geparkt; die KI-Erkundung
   (`ki_erkundung/`) wird jetzt ebenfalls geparkt. Alles bleibt erhalten,
   nichts wird gelöscht (Abschnitt 11).
2. **Neu:** die Handkartierung in der App, in Stufen nach diesem Konzept.

## 2. Bestand (gelesen am 02.12.2026)

Sieben getrennte Durchgänge durch das Repository, danach eine Gegenprüfung,
die zehn falsche oder unbelegte Angaben berichtigt hat. „Belegt“ heißt: Ein
Eintrag nennt Datum und Ergebnis eines echten Laufs. „Nur Code“ heißt:
vorhanden, aber kein Lauf am Roboter belegt.

### 2.1 Was am Roboter belegt ist

| Baustein | Wo | Beleg |
|---|---|---|
| Karte aus dem Laser bei Handfahrt (`slam_toolbox`, LiDAR STL-27L, Radsensoren) | `src/amadeus_lidar_bringup/launch/slam_lidar.launch.py`, `tools/kartierung/start_lidar_slam.sh` | 14.08.2026: zwei vollständige Handrunden in einem Zimmer, die zweite mit offener Zimmertür; 18,49 m² frei bei 3 cm Raster; kein Antriebsfehler |
| Fernbedienung (DualShock, Steuerkreuz) | `src/robot_bringup/launch/teleop_joy.launch.py`, `config/teleop_joy.yaml` | 28.07. und 14.08.2026; 0,12 m/s und 0,40 rad/s, Schnellgang mit R1 |
| Karte speichern und auflisten | `src/robot_map_manager/` | ab 27.07.2026; Ablage `~/.local/share/amadeus/maps/NAME/VERSION/` mit `map.pgm`, `map.yaml`, `occupancy.bin`, `metadata.json` |
| Räume anlegen, benennen, löschen; Fahrziel je Raum | `src/semantic_map_manager/`, App `Views/RobotMapView.swift` | 14.08.2026 mit iPhone und Jetson, aber nur an der festen Testkarte |
| Karte in der App anzeigen | App, Reiter „Karte“ | wie oben |
| Wiederfinden auf der gespeicherten Karte | `tools/kartierung/start_lidar_lokalisierung.sh` | 15./16.08.2026, ein Zimmer, drei Kaltstarts, höchstens 3 cm und 1° Streuung |
| Fahrt zu einem benannten Raum (`go_to_room`) | `src/mission_manager/` | 15./16.08.2026, rund 1 m im selben Zimmer, nie durch eine Tür |

### 2.2 Was die Erinnerung des Projektinhabers stützt, aber nicht als Ablauf nachlesbar ist

- Spätestens am 24.08.2026 gab es auf dem Jetson eine **Karte der Wohnung**
  mit fortsetzbarem Graphen. Wann und mit welchen Befehlen sie entstand und
  durch welche Türen gefahren wurde, steht in keinem Eintrag; Karten und
  Protokolle „bleiben ausschließlich lokal“.
- Dass die Nahbereichssensoren bei der Handfahrt **bewusst aus** waren, ist
  für den 28.08.2026 wörtlich belegt („die vom Nutzer bewusst unerwünschte
  VL53-Kette“). Der Laser-Start von damals enthält sie ohnehin nicht; die
  Fernbedienung fährt dort direkt auf den Antrieb.
- Die genauen Befehle der Läufe vom August stehen nicht im Repository. Was
  in den Dateiköpfen steht, ist eine Anleitung, kein Protokoll.

### 2.3 Was nur Code ist oder fehlschlug

- **Küche und Bad:** Der Nachscan von Hand am 24.08.2026 wurde verworfen.
  Amadeus kippelte auf den Fliesenfugen, die Wände fächerten in der Karte
  auf. Die Beschreibung liegt nur auf dem Branch
  `origin/docs/slam-kippeln-fliesen`.
- **Stop-and-go** (der Laser misst nur im bestätigten Stillstand; mit
  eingebauter Fernbedienung, ausdrücklich ohne Nahbereichssensoren; Karte und
  Graph speichern und fortsetzen): gebaut am 28. und 30.08.2026, liegt nur
  auf `origin/codex/fix/stationary-mapping-local-dds`, nur ohne Motorstrom
  geprüft. Er läuft absichtlich ohne Netzwerk; die App sähe ihn nicht.
- **Position des Roboters auf der App-Karte:** nur auf
  `origin/feature/semantic-object-map-app`, ohne Abnahme am iPhone, und an
  das Wiederfinden gebunden, das beim Kartieren nicht läuft.
- **Kartieren mit der Kamera** (RTAB-Map, Juli 2026): Die Handfahrt vom
  28.07. ergab eine unbrauchbare Karte; die Kamera sitzt heute außerdem
  waagerecht. Dieser Weg ist keine Vorlage.
- **Die Kette** Karte → Speichern → Räume → Neustart → Fahrt zum Raum ist mit
  einer neu kartierten Wohnung nie durchgängig gelaufen (festgehalten am
  05.11.2026).

### 2.4 Was sich seit August geändert hat

Raster der Karte 1 cm statt 3 cm (06.10.), Kreisel HWT601 für die Drehung in
den Laborfahrten, Fahrtor und Glätter im App-Start, Anfahrzeit 100 ms in den
Läufen der KI-Linie (im August 2000 ms für die Handfahrt). Die Startdatei des
Laser-Wegs und die Fernbedienung sind fast unverändert. Ein Handlauf mit dem
heutigen Stand ist nicht belegt. Welcher Softwarestand unter
`~/roboter_ws/install` auf dem Jetson liegt, ist widersprüchlich
dokumentiert; `start_lidar_slam.sh` lädt genau diesen Ordner.

## 3. Was fehlt

1. **Ein Start, der Handfahrt und App verbindet.** Der belegte Handweg hat
   weder Kartenspeicher noch Räume noch die Verbindung zur App. Der Start
   mit App (`app_mapping.launch.py`) bringt die ganze automatische Kette mit
   (Nav2, Erkunder, Fahrtor) und hat keinen Eingang für die Fernbedienung;
   dort stört außerdem der Glätter, der 20-mal je Sekunde „Halt“ sendet
   (gemessen 15.11.2026 mit einem Messwerkzeug, für die Fernbedienung nur
   abgeleitet).
2. **Starten und Beenden aus der App.** Es gibt keinen Dienst, der eine
   Kartierung startet oder beendet. Die Verbindung zur App läuft nur
   innerhalb eines schon gestarteten Starts; ohne ihn erreicht die App den
   Roboter gar nicht. Alle Starts sind Befehle am Terminal.
3. **Beenden und einfrieren.** Räume hängen am Fingerabdruck der
   gespeicherten Karte. Solange die Karte wächst, ändert er sich. Es fehlt
   der Schritt „Fahrt zu Ende, Karte steht fest“.
4. **Karte ohne Fahrt zeigen.** Endet der Start, verschwinden Karte und
   Raumspeicher. Für „später Räume bearbeiten“ fehlt ein Start, der die
   gespeicherte Karte zeigt, ohne Motoren.
5. **Position auf der Karte** während der Fahrt (die Quelle
   `/robot_map_manager/robot_pose` gibt es, die Anzeige in der App nicht).
6. **Zustand in der App:** ob kartiert wird, ob die Motoren Strom haben, ob
   die Fernbedienung verbunden ist, dass die Nahbereichssensoren aus sind.
7. **Kleinere Lücken der App:** Kartenname fest „wohnung“, keine Liste der
   Karten, Räume lassen sich nicht umbenennen (nur löschen und neu anlegen).
8. **Prüfung der fertigen Karte:** heute nur am Terminal
   (`karte_fuer_nav2_pruefen.py`, `karte_engstelle.py`, `karte_ansehen.py`).

## 4. Der Ablauf in der App (Zielbild)

Im Reiter „Karte“, über dem Bereich „Räume“:

1. **„Wohnung kartografieren“.** Eine kurze Liste zum Abhaken, bevor etwas
   Strom bekommt: Fernbedienung verbunden (zeigt die App selbst an), Halt in
   der Hand, Türen offen, Boden frei. Dann „Start“.
2. **Fahren.** Die App zeigt die wachsende Karte, die Position von Amadeus
   und eine Zeile zum Zustand: „Kartierung läuft · Nahbereichssensoren aus ·
   Fernbedienung verbunden“. Gefahren wird nur mit der Fernbedienung; die App
   sendet keine Fahrbefehle.
3. **„Fertig“.** Amadeus muss stehen. Der Roboter friert die Karte ein,
   speichert sie, prüft sie und meldet das Ergebnis in klaren Worten, zum
   Beispiel „Karte gespeichert, 62 m², 5 Türen“ oder „Küche unscharf, bitte
   dort noch einmal langsam fahren“. Danach haben die Motoren keinen Strom
   mehr; die Karte bleibt in der App sichtbar.
4. **Räume benennen** mit dem vorhandenen Editor: Ecken antippen, Name,
   Fahrziel. Das geht sofort oder später („Karte ansehen“, ohne Motoren).
5. **Später:** „Fahr in die Küche“ auf dieser Karte (Stufe K-6).

## 5. Räume benennen: während der Fahrt oder danach?

| | danach, auf der fertigen Karte | während der Fahrt |
|---|---|---|
| Geht mit dem Bestand | ja, Editor und Speicher sind da | nein, braucht etwas Neues |
| Bedienung | Karte ansehen, Ecken antippen, Namen eingeben | in der Küche stehen, „Hier ist: Küche“ antippen |
| Fahrziel | wird von Hand auf die Karte gesetzt; niemand prüft, ob es frei ist | die Stelle, an der Amadeus wirklich stand, also erreichbar |
| Schwäche | man muss die Räume auf der Karte wiedererkennen | die Karte verschiebt sich während der Fahrt noch leicht; die Marke muss am Ende gegen die fertige Karte geprüft werden; die Raumfläche fehlt dann noch |

**Vorschlag:** mit „danach“ beginnen, weil dafür nichts Neues gebaut werden
muss und die Reihenfolge schon am 05.11.2026 so festgelegt wurde. „Hier ist:
Küche“ kommt als eigene, spätere Ergänzung: Die Marke wird beim Einfrieren
zum Fahrziel des Raums, die Fläche zeichnet man nur, wenn man sie braucht.
Für „fahr in die Küche“ reicht das Fahrziel.

## 6. Technischer Aufbau (Vorschlag)

Drei neue Teile; die vorhandenen Bausteine bleiben, wie sie sind.

1. **Kartiersitzung** – eine schlanke Startdatei aus dem belegten Handweg
   plus den App-Bausteinen: Antrieb, LiDAR, `slam_toolbox`, Fernbedienung,
   Kartenspeicher, Raumspeicher, Verbindung zur App. Ohne Nav2, ohne
   Erkunder, ohne Fahrtor, ohne Kamera. Sie ändert keine vorhandene
   Startdatei.
2. **Karte ansehen** – eine Startdatei ohne Motoren: gespeicherte Karte
   laden, Kartenspeicher, Raumspeicher, Verbindung zur App. Vorlage:
   `src/robot_map_manager/launch/map_manager_smoke.launch.py`.
3. **Kartierdienst** – ein kleiner Dienst auf dem Jetson, der immer läuft
   und selbst nichts bewegt. Er nimmt „Start“, „Fertig“ und „Abbrechen“ aus
   der App an, prüft vorher, dass nichts anderes läuft (zwei Starts zugleich
   hießen zwei Antriebsknoten auf einem Bus, so geschehen am 12.08.2026),
   startet die Kartiersitzung, meldet den Zustand und beendet sauber: erst
   speichern, dann genau ein Signal an den Startprozess, nie an die
   Prozessgruppe (`tools/kartierung/README.md`).

In der App: ein Bereich im Reiter „Karte“ (Anschluss in
`Views/RobotMapView.swift` über dem Bereich „Räume“), die Zustandszeile und
die Position. Speichern und Raumeditor werden unverändert weiterverwendet.

Technische Festlegungen, die gemessen statt angenommen werden (Stufe K-2/K-3):

- **Raster 3 cm oder 1 cm.** Wiederfinden und Raumfahrt sind nur bei 3 cm
  belegt; 1 cm ist der heutige Wert der Erkundung. Für die Handkartierung
  zuerst 3 cm über den vorhandenen Schalter `slam_params_overlay`, ohne die
  gemeinsame Einstellung zu ändern. Die Last einer wachsenden Karte in der
  App ist nie gemessen.
- **Drehung aus Radsensoren (wie im August) oder aus dem Kreisel.** Zuerst
  wie belegt, Kreisel als Vergleich.
- **Anfahrzeit 2000 ms** für die Handfahrt (am 14.08. vom Projektinhaber als
  „gut sanft“ bewertet).
- **Bleibt der Fingerabdruck gleich,** wenn die gespeicherte Karte später
  neu geladen wird? Davon hängt ab, ob die Räume nach einem Neustart wieder
  da sind. Am 15.08. musste das von Hand nachgebunden werden.

## 7. Sicherheit bei der Handfahrt

Der Mensch fährt und sieht alles; das ist der Kern dieses Werkzeugs. Daraus
folgt, was ausdrücklich festgelegt werden muss:

- **Ohne Nahbereichssensoren bremst nichts von selbst.** Der Laser sieht nur
  auf 75 cm Höhe und nach hinten gar nichts (Mast). Die Person mit der
  Fernbedienung und dem Halt ist die einzige Sicherung.
- **LAB-1 deckt das nicht:** Es gilt für den Laborraum, verlangt aktive
  Nahbereichssensoren und untersagt direkte Fahrbefehle am Kollisionsmonitor
  vorbei. Der Schalter `nahsensoren:=false` gilt ausdrücklich nur für
  Laborproben. Die Handkartierung der ganzen Wohnung braucht deshalb eine
  eigene, schriftlich festgehaltene Freigabe (Abschnitt 10, Punkt 1) mit
  Nachtrag zu LAB-1.
- **Totmann-Taste:** Sie ist seit 28.07.2026 auf Wunsch abgeschaltet; ein
  Druck aufs Steuerkreuz fährt sofort. Der Kommentar am Anfang von
  `teleop_joy.launch.py` behauptet das Gegenteil und wird berichtigt.
  Vorschlag für die Wohnung: Totmann-Taste L1 wieder ein, Schnellgang aus.
- **Funkabriss:** Verliert die Fernbedienung die Verbindung, merkt der
  Empfangsknoten das nicht. Ob dann der letzte Befehl weiterläuft, ist nicht
  dokumentiert. Das wird ohne Motorstrom geprüft, bevor gefahren wird (K-2).
- **Der Not-Aus-Knopf der App wirkt bei Handfahrt nicht.** Keiner der
  beteiligten Knoten liest ihn. Entweder wird er in der Kartiersitzung
  verdrahtet oder in der App dort nicht gezeigt.
- **Die Verbindung zur App ist offen:** ohne Anmeldung, ohne Verschlüsselung,
  ohne Themenliste. Jedes Gerät im WLAN könnte heute Fahrbefehle senden,
  sobald ein Start mit dieser Verbindung läuft. Für die Kartiersitzung soll
  sie nur die Themen durchlassen, die die App braucht. Das ist der Bereich
  Netzwerk: eigene Änderung, eigener Test (`AGENTS.md` §2.7).
- **Start aus der App heißt Motorstrom aus der Ferne.** Der Halt am Roboter
  (Motorsperre) bleibt davon unberührt und hat Vorrang. Entscheidung in
  Abschnitt 10, Punkt 2.

## 8. Kartenqualität

- **Fliesen in Küche und Bad** sind der einzige belegte Grund, an dem eine
  Handkartierung der Wohnung scheiterte, und er ist ungelöst. Reihenfolge:
  zuerst langsam mit dem normalen Handweg fahren und die Karte ansehen;
  bleibt sie unscharf, den Stop-and-go-Baustein vom Nebenbranch übernehmen
  (das heißt portieren und scharf prüfen, nicht einschalten).
- **Hinsehen statt zählen:** Eine Kennzahl allein beweist nichts
  (`AGENTS.md` §3). Am Ende jeder Fahrt wird die Karte gerendert und
  angesehen; die App zeigt dieselbe Karte.
- **Prüfung beim „Fertig“:** Schwellwerte der Kartendatei (unbekannte Zellen
  dürfen nicht als frei geladen werden; dieser Fehler ist am 15.08. real
  aufgetreten), freie Fläche, Breite jeder Tür.
- **Enge Türen:** Durch die 68,5 cm breite Küchentür kommt der Mensch mit der
  Fernbedienung; für die spätere Fahrt nach Karte ist sie die engste Stelle
  (Nav2 scheiterte am 15.11.2026 schon an einer 78-cm-Tür, sobald Amadeus
  neben dem Streifen stand). Das gehört zu K-6, nicht zur Kartierung.
- **Eine Sitzung, eine Karte.** Fortsetzen über einen Neustart kann der
  heutige Stand nicht; der Baustein dafür liegt auf dem Nebenbranch und ist
  eine spätere Ergänzung.

## 9. Stufen

Jede Stufe ist ein eigener Auftrag mit Kriterien und Rückfall; am Roboter
läuft immer nur ein Auftrag. Gebaut wird als neue Teile neben dem Bestand.

| Stufe | Inhalt | Bewegung | Zeigt |
|---|---|---|---|
| **K-0** | Nachsehen am Jetson, nur lesen: welche Karten, Protokolle und Befehle der Wohnungsfahrten vom August liegen dort; Fernbedienung gekoppelt; welche Pakete und welcher Softwarestand installiert sind; welche Dienste laufen | keine | wie die Wohnungskarte damals wirklich entstand, und worauf gebaut werden kann |
| **K-1** | Kartiersitzung und „Karte ansehen“ bauen, hier ohne Roboter testen | keine | die Teile laufen zusammen |
| **K-2** | Am Jetson ohne Motorstrom: Sitzung starten, die App zeigt die Karte, speichern, einfrieren, Räume anlegen, neu starten mit „Karte ansehen“; Funkabriss der Fernbedienung; Last bei 3 cm und 1 cm | keine | die Kette App–Karte–Räume an einer echten Karte; Räume überleben den Neustart |
| **K-3** | Handfahrt im Laborraum mit der Sitzung, speichern, Raum benennen | Handfahrt, ein Raum | derselbe Stand wie am 14.08., jetzt mit App |
| **K-4** | Die ganze Wohnung, mit Küche und Bad als eigenem Prüfpunkt | Handfahrt, alle Räume | eine brauchbare Karte der Wohnung; ob Fliesen ein Problem bleiben |
| **K-5** | Knopf in der App: Kartierdienst, Zustandszeile, Position | wie K-4 | „antippen, fahren, fertig“ ohne Terminal |
| **K-6** | Auf der gespeicherten Karte wiederfinden und zu einem benannten Raum fahren, zuerst im selben Raum, dann durch eine Tür | autonom, mit eigener Freigabe | wofür die Karte da ist |

Spätere Ergänzungen, einzeln: „Hier ist: Küche“ während der Fahrt; Karte
in mehreren Sitzungen fortsetzen; Kartenliste in der App; eine zweite
Wohnung als Prüfung, dass nichts auf diese eine zugeschnitten ist.

## 10. Entscheidungen des Projektinhabers

1. **Handfahrt durch die ganze Wohnung ohne Nahbereichssensoren:** Bereich,
   Bedingungen (wer ist in der Wohnung, was kommt aus dem Weg), Halt in der
   Hand. Mit Nachtrag zu LAB-1. Die Aussage vom 02.12.2026 („die
   Nahbereichssensoren sind dabei aus […] und ich ja alles im Blick habe“)
   ist dafür die Grundlage; sie wird mit dem Auftrag K-3 als Freigabe
   festgehalten, nicht stillschweigend aus diesem Konzept abgeleitet.
2. **Darf die App die Motoren freigeben,** oder startet man am Roboter und
   die App begleitet nur? Der Vorschlag der Stufen: bis K-4 Start am Jetson,
   ab K-5 aus der App.
3. **Totmann-Taste wieder ein und Schnellgang aus** für die Wohnung?
4. **Räume danach benennen** (Vorschlag) oder gleich „Hier ist: Küche“
   mitbauen?
5. **Einordnung:** eigene Linie neben der geparkten Hauptlinie und der
   geparkten KI-Erkundung; sie darf neue Startdateien und einen Dienst
   anlegen und die App ändern. Eingriffe in Motorsteuerung,
   Kollisionsmonitor und Netzwerk bleiben eigene Änderungen mit eigenem Test.

## 11. Was auf Eis liegt und erhalten bleibt

- **Hauptlinie** (`self_healing`, AP-06): geparkt seit 19.11.2026.
- **KI-Erkundung** (`ki_erkundung/`): geparkt seit 02.12.2026. Erreicht und
  erhalten: die KI ordnet Türen im Foto ein (28 von 32 richtig gewählt, nie
  falsch, nie Glas oder Fenster), die gerade Türdurchfahrt ohne Nav2 (KI-F12:
  drei von drei), alle Werkzeuge und Aufnahmen. Nicht erreicht: Türen vom
  Standpunkt aus verlässlich finden; im Flur ist nichts gefahren.
- **Wiederverwendbar für später:** die Türdurchfahrt der KI-Linie für enge
  Türen in K-6; die KI für Raumnamen als Vorschlag aus Fotos; die fertige
  Karte als Maßstab, an dem sich jede spätere Automatik ohne Fahrt messen
  lässt.

## 12. Nicht-Ziele

- Keine automatische Erkundung und keine Türerkennung in diesem Werkzeug.
- Keine Fahrsteuerung in der App (kein Fahrbefehl über WLAN).
- Keine Änderung an bestehenden Startdateien, Profilen oder an der
  Schutzkette der geparkten Linien.
- Keine Karten, Bilder oder Aufzeichnungen der Wohnung im Repository; alles
  bleibt unter `~/.local/share/amadeus/` auf dem Jetson (`AGENTS.md` §2.5).

## 13. Nicht geprüft

- Dieses Konzept stützt sich auf Lesen, nicht auf Läufe. Kein Teil davon ist
  mit dem heutigen Softwarestand am Roboter gelaufen.
- Wie die Wohnungskarte vom August entstand, ob die Fernbedienung heute
  gekoppelt ist und welcher Softwarestand installiert ist: nur am Jetson zu
  klären (K-0).
- Ob die Handfahrt mit dem heutigen Antrieb (Kreisel, Anfahrzeit) dieselbe
  Kartenqualität liefert wie am 14.08.
- Die App-Stände vom 20.08. und 03.10.2026 sind nicht am iPhone abgenommen.

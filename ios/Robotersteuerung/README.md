# Amadeus – Robotersteuerung für iPhone

Native SwiftUI-App für `roboter_ws`. Sie ersetzt auf dem iPhone die Bedienung
über Safari/PWA, spricht aber dasselbe rosbridge-Protokoll. Die bisherige
Browser-GUI bleibt als Fallback erhalten.

## Voraussetzungen

- iPhone mit iOS 16 oder neuer
- iPhone und Jetson im selben vertrauenswürdigen WLAN
- Auf dem Jetson läuft `robot_bringup/robot.launch.py` und damit rosbridge auf
  TCP-Port `9090`
- Xcode 26 oder neuer für den aktuellen Projektstand
- Für die Installation auf einem echten iPhone ein in Xcode ausgewähltes
  Apple-Entwicklerteam

Port `8080` wird von der nativen App nicht benötigt. Er gehört nur zur alten
PWA.

## Auf dem eigenen iPhone installieren

1. `Robotersteuerung.xcodeproj` in Xcode öffnen.
2. Target **Robotersteuerung** → **Signing & Capabilities** öffnen.
3. Bei **Team** das eigene Apple-Konto auswählen. Falls Xcode es verlangt, die
   Bundle-ID `de.roboterws.Robotersteuerung` auf eine eigene eindeutige ID
   ändern.
4. iPhone per Kabel oder über Xcode-WLAN-Debugging verbinden, auf dem iPhone
   den Entwicklermodus erlauben und das Gerät als Run Destination wählen.
5. **Run** drücken.
6. Beim ersten Verbindungsversuch den iOS-Dialog für das lokale Netzwerk mit
   **Erlauben** bestätigen.
7. In der App `ws://<JETSON-IP>:9090/` eintragen und den Power-Knopf drücken.

Die zuletzt erfolgreich verwendete Adresse wird ausschließlich lokal in den
App-Einstellungen gespeichert.

## Kostenlose Signierung erneuern

Auf diesem Entwicklungs-Mac liegt
`~/Desktop/Amadeus-App-erneuern.command`. Nach Ablauf des kostenlosen
Sieben-Tage-Profils das iPhone per USB verbinden, entsperren und die Datei
doppelklicken. Sie prüft das bekannte Gerät, baut und signiert die App mit
dem in Xcode ausgewählten Team, installiert sie über die vorhandene App und
startet anschließend Amadeus. Die App nicht vorher vom iPhone löschen, damit
ihre lokalen Einstellungen erhalten bleiben.

## Bedien- und Sicherheitslogik

- Missionen werden erst freigeschaltet, wenn rosbridge verbunden ist und
  sowohl ein frischer Missionsstatus als auch ein frischer
  NOT-AUS-Istzustand empfangen wurden.
- Während eine Mission läuft oder ihr Abbruch noch bestätigt wird, bleiben
  neue Missionsbuttons gesperrt. „Abgebrochen“ erscheint erst nach dem
  terminalen ROS-Action-Ergebnis.
- NOT-AUS wird sofort angefordert. Die App zeigt ihn erst dann als aktiv an,
  wenn `/safety/estop` dies bestätigt.
- Das Freigeben eines aktiven NOT-AUS verlangt eine zweite Bestätigung.
  Unmittelbar vor dem Senden prüft der Controller erneut, ob der bestätigte
  aktive Sicherheitsstatus noch frisch ist.
- Nach WLAN-Abbrüchen verbindet die App mit begrenztem exponentiellem Backoff
  erneut. Nach Rückkehr aus dem Hintergrund wird eine neue Verbindung
  aufgebaut.
- Der Tab **Karte** liest `/map` über eine eigene WebSocket-Verbindung. Große
  OccupancyGrid-Nachrichten können dadurch die Steuer- und
  Sicherheitsverbindung nicht blockieren.
- Im Karten-Tab lassen sich Räume manuell als Polygon deklarieren: Eckpunkte
  antippen, Fläche abschließen, einen Navigationspunkt innerhalb der Fläche
  wählen, Blickrichtung festlegen und speichern. Gespeicherte Räume werden
  farbig überlagert, können ausgewählt und bewusst gelöscht werden.
- Vor der ersten Raumdeklaration bietet die App nur bei eindeutig passender
  Live-Karte **Karte für Räume speichern** an. Danach müssen Live-Karte,
  Kartenmanager und semantischer Snapshot denselben Fingerabdruck und dieselbe
  Geometrie melden. Eine vorhandene persistierte Semantik bleibt nach einem
  Backend-Neustart auch ohne aktuelles `storage.last_saved` bearbeitbar.
- Raumänderungen verwenden `request_id` und `base_revision`. Nach Konflikt,
  unklarer Bestätigung oder zwölf Sekunden ohne Antwort sperrt die App den
  Editor, wiederholt nichts automatisch und verlangt ein Neuladen.
- Die Karte kann per Geste oder über die drei eingeblendeten Tasten vergrößert,
  verschoben und zurückgesetzt werden. Bei einem Verbindungsabbruch bleibt die
  letzte gültige Karte sichtbar und trägt deutlich den Hinweis **NICHT LIVE**.
- iOS führt die WebSocket-Verbindung im gesperrten oder suspendierten Zustand
  nicht zuverlässig weiter. Die App ist deshalb niemals Teil der
  eigentlichen Sicherheitskette.
- Der Software-NOT-AUS ersetzt nicht den verdrahteten Hardware-NOT-AUS.

Eine einfache Fassung der Roboterposition im Karten-Tab ist seit K-6b
umgesetzt (Abschnitt „Karte: Amadeus, Fahrziele, Raumfahrt“ unten). Die
ältere, ausführlichere Anweisung in
[`docs/APP_LIVE_ROBOTERPOSE_INTEGRATION.md`](../../docs/APP_LIVE_ROBOTERPOSE_INTEGRATION.md)
(Lokalisierungsstatus als JSON, Animation) ist nicht umgesetzt.

## Wohnung kartografieren (Handkartierung)

Im Reiter **Karte** steht über dem Bereich „Räume“ der Bereich **Wohnung
kartografieren**. Gegenstelle ist der Kartierdienst am Jetson
(`tools/kartierung/kartierdienst.py`, gestartet mit
`src/robot_bringup/launch/app_betrieb.launch.py`). Er startet und beendet nur
die Kartiersitzung bzw. „Karte ansehen“. Gefahren wird ausschließlich mit dem
DualShock; weder App noch Kartierdienst senden Fahrbefehle (kein `/cmd_vel`,
kein `/joy`).

- Themen auf der Kartenverbindung: Status `/kartierdienst/status_json`
  (Abo-id `amadeus-kartierdienst-status`) und Befehle
  `/kartierdienst/command_json`, beide `std_msgs/String` mit JSON.
  Statusfassung `version: 1`; unbekannte Zustände oder unbekannte Werte in
  `erlaubt` gelten als ungültig und sperren alle Knöpfe.
- Die App zeigt den Satz `text` des Dienstes, das Kennzeichen „mit Antrieb“
  oder „ohne Antrieb“ (nur Anzeige; das legt der Start am Jetson fest) und bei
  NICHT BEREIT die letzte Prüfzeile.
- Ein Knopf erscheint nur, wenn der letzte Status höchstens 6 s alt ist, der
  Dienst den Befehl in `erlaubt` anbietet und keine eigene Anfrage offen ist
  (`MappingServiceClientPolicy`). Ohne Status: „Kartierdienst nicht
  erreichbar – läuft der App-Betrieb am Roboter?“; hatte sich der Dienst schon
  gemeldet und ist nur die Verbindung weg: „Keine Verbindung zum Kartierdienst –
  die Kartierung kann weiterlaufen …“. Ist der Status älter, zeigt die App die
  Uhrzeit der letzten Meldung und sperrt die Knöpfe. Der Kartierdienst meldet
  sich auch während langer Schritte etwa alle 2–3 s.
- **Wohnung kartografieren** verlangt drei ausdrückliche Bestätigungen:
  Amadeus steht still und wird nicht bewegt, bis „Bereit zum Fahren“ bzw.
  „Bereit (ohne Antrieb)“ erscheint; der
  Not-Halt am Roboter ist gelöst und in Reichweite; der DualShock ist
  eingeschaltet. Erst „Bestätigen“ sendet `starten` mit `steht_still: true`;
  kein anderer Befehl trägt dieses Feld. **Fertig – Karte speichern** und
  **Abbrechen** (ohne Speichern) fragen ebenfalls nach; **Karte schließen**
  beendet „Karte ansehen“.
- Jede Anfrage trägt `request_id` `ios-kartierung-<uuid>`. Die Antwort kommt
  im Status unter `antwort`, erst nach dem ganzen Schritt. Die App wartet je
  Befehl so lange, wie der Dienst höchstens braucht (Starten 100 s, Fertig
  180 s, Abbrechen und Karte schließen 45 s). Danach oder nach einem
  Verbindungsende (auch über „Erneut“) zeigt sie „unbekannt“ und wiederholt
  nichts; eine spätere Antwort mit derselben `request_id` wird noch angezeigt.
- Während der Dienst kartiert (startet bis stellt bereit), ist „Karte für
  Räume speichern“ gesperrt; dann speichert nur „Fertig“.
- **NOT-AUS:** In der Handkartierung läuft kein Sicherheitsknoten, und die
  begrenzte Verbindung nimmt die NOT-AUS-Anforderung nicht an. Der Reiter
  **Steuerung** zeigt den NOT-AUS-Knopf deshalb nur, wenn sich auf der
  Steuerverbindung der Sicherheitsknoten gemeldet hat (`/safety/estop`,
  `RobotController.estopReceiverSeen`, bis zum Verbindungsende). Im Reiter
  **Karte** zählt, wer **jetzt** senden kann
  (`MapEmergencyStopPolicy.presentation`):
  1. Die Kartenverbindung ist verbunden und hat `/safety/estop` empfangen:
     NOT-AUS über die Kartenverbindung.
  2. Sonst die Steuerverbindung, wenn sie verbunden ist und sich dort der
     Sicherheitsknoten gemeldet hat: deren NOT-AUS (wie im Reiter
     „Steuerung“, Zeile „Sendet über die Steuerverbindung.“).
  3. Kann keine senden, wurde aber auf einer von beiden ein
     Sicherheitsknoten gesehen: gesperrter NOT-AUS „NOT-AUS: keine
     Verbindung“ (grau, gestrichelt, kein Knopf) mit „Im Notfall: Not-Halt
     am Roboter.“ – nie ausgeblendet, nie bedienbar.
  4. Nie ein Sicherheitsknoten gesehen (Handkartierung): wie bisher der
     Hinweis „Der NOT-AUS-Knopf der App wirkt hier nicht: Kein
     Sicherheitsknoten empfängt ihn (so in der Handkartierung). Anhalten:
     Steuerkreuz loslassen. Im Notfall: Not-Halt am Roboter.“

  Fälle 1 bis 3 stehen fest am unteren Rand, damit der Knopf beim Wechsel
  der Verbindung an derselben Stelle bleibt; der Hinweis (Fall 4) steht wie
  bisher unten in der Liste.
- Nach „Fertig“ stellt der Dienst die gespeicherte Karte bereit; danach
  gelten Karte und Raumeditor wie oben beschrieben.
- Der Python-Mock bildet den Kartierdienst nicht nach; die App zeigt dort
  „Kartierdienst nicht erreichbar“.

## Karte: Amadeus, Fahrziele, Raumfahrt (K-6b)

Alles läuft über die Kartenverbindung. Sie abonniert zusätzlich
`/robot_map_manager/robot_pose` (`geometry_msgs/PoseStamped`, gedrosselt auf
200 ms), `/localization/ready` und `/safety/estop` (`std_msgs/Bool`) sowie
`/mission_manager/status_json` und kündigt `/safety/estop_request` und
`/mission_manager/command_json` an. Was die begrenzte Verbindung nicht
erlaubt, übergeht rosbridge still; Karte und Räume arbeiten weiter.

- **Handkartierung (Vorgabe):** Nur die Position kommt an. Amadeus erscheint
  als blauer Punkt mit Blickrichtung und dem Hinweis „Position“, nur wenn die
  Position höchstens 1,5 s alt ist (Uhr der App, ein Zeitgeber blendet ihn
  aus), zum Frame der live empfangenen Karte gehört und gültig ist (endlich,
  Einheitsquaternion). Kein Bereich „Raumfahrt“; NOT-AUS wie bisher.
- **Raumfahrt-Betrieb** (`app_modus` „raumfahrt“), erkannt am Missionsstatus
  auf der Kartenverbindung: Der Punkt ist grün („Standort bestätigt“) oder
  gelb („Standort noch nicht bestätigt“) nach `/localization/ready`, solange
  der Wert höchstens 1,5 s alt ist. Der Bereich „Wohnung kartografieren“
  erscheint dort nur, wenn sich der Kartierdienst meldet. Der Bereich
  **Raumfahrt** zeigt eine
  Statuszeile (Zustand, Phase, Meldung), je Raum mit Fahrziel **Hinfahren**
  und während einer Fahrt **Fahrt abbrechen**; dieselben Knöpfe stehen in der
  Kartenleiste unter der Karte (unten). „Hinfahren“ geht nur mit
  Verbindung, frischem `/safety/estop` = frei, frischem
  `/localization/ready` = true, ohne laufende Mission, ohne offene eigene
  Raumänderung („Ein Raum wird gerade gespeichert – erst danach
  hinfahren.“: deren neue Revision bräche die Fahrt sofort ab), mit einer
  frischen, bestätigten Position von Amadeus auf der Live-Karte (sonst
  „Keine aktuelle Position von Amadeus.“, „Die Position von Amadeus liegt
  außerhalb der Karte.“ bzw. „Standort nicht bestätigt.“) und mit einem
  gespeicherten Fahrziel, das die Prüfung beim Setzen (unten) gegen die
  Live-Karte und den Raum noch besteht. Sonst bleibt der Knopf gesperrt, und
  in der Raumliste wie im Bereich „Raumfahrt“ steht der Grund, für zu wenig
  Freiraum „Fahrziel zu eng (mindestens 50 cm frei) – bitte neu setzen“
  (sonst „Fahrziel ungültig – bitte neu setzen“); gesendet wird nichts.
  Gesperrt ist „Hinfahren“ auch, solange Amadeus schon am Fahrziel steht:
  frische, bestätigte Position höchstens 15 cm und 0,40 rad (kürzester
  Winkel, auch über ±180°) vom Ziel entfernt. Das ist die Zieltoleranz von
  Nav2 auf Amadeus (`general_goal_checker` in
  `src/robot_navigation/config/nav2_params_real.yaml`); dort meldet Nav2
  sofort „erreicht“, und nichts fährt (K-6b: „Noch 0.00 m bis zum
  Raumziel“). Der Grund lautet „Amadeus steht schon am Fahrziel von
  „<Raum>“.“ Ohne frische, bestätigte Position ist das nicht prüfbar; dann
  ist „Hinfahren“ schon aus dem Grund oben gesperrt (fail-closed, seit der
  Gegenprüfung vom 08.12.2026; vorher galt die Sperre dann nicht). Nach
  einer Bestätigung sendet die App genau einmal
  `{"type":"go_to_room","room":<Name>,"room_id":<ID>}`, „Fahrt abbrechen“
  `{"type":"cancel"}`. Annahme oder Ablehnung zeigt nur der Missionsstatus;
  ohne Bestätigung nach 2,5 s „unbekannt“, nichts wird wiederholt.
- **NOT-AUS im Raumfahrt-Betrieb:** Der Knopf steht fest am unteren Rand und
  sendet `/safety/estop_request` über die Verbindung, die jetzt senden kann
  (Reihenfolge oben unter „NOT-AUS“: zuerst die Kartenverbindung, sonst die
  Steuerverbindung). Ein Tippen löst sofort aus, ohne Rückfrage. Freigeben
  verlangt immer die Rückfrage „NOT-AUS freigeben?“ und geht nur über die
  Verbindung, für die gefragt wurde, solange sie noch angezeigt wird und
  dort frisch ein aktiver NOT-AUS gemeldet ist; der Controller prüft beim
  Senden noch einmal. Wechselt die Verbindung, schließt die Rückfrage. Die
  App gibt nie selbst frei. Bricht die Kartenverbindung ab, bleibt ihr
  Empfänger gemerkt: Kann die Steuerverbindung senden, steht deren
  NOT-AUS dort, sonst „NOT-AUS: keine Verbindung“. Liefert eine neue
  Kartenverbindung 5 s lang (ab dem Öffnen) keinen NOT-AUS-Zustand, gilt
  ihr Empfänger als weg.
- **Fahrziel für einen gespeicherten Raum:** Raum auf der Karte antippen
  (oder in der Liste), „Fahrziel setzen“ und dann „Hier, wo Amadeus steht“
  (Stelle und Blickrichtung der frischen Position; im Raumfahrt-Betrieb nur
  mit bestätigtem Standort, ohne Standortbestätigung erst nach einer
  Warnung) oder „Auf der Karte wählen“. Dann scrollt die Ansicht zur Karte;
  Anleitung, Prüfgrund, Blickrichtung und „Fahrziel speichern“ stehen in
  der Kartenleiste direkt unter der Karte (unten). Kein Punkt ist
  vorgewählt; das gespeicherte Ziel bleibt als Pfeil des Raums sichtbar,
  seine Blickrichtung ist der Ausgangswert.
  Vor dem Senden prüft die App: strikt im Raum, in der Karte, Blickrichtung
  auf [-π, π] und mindestens 50 cm frei (keine Zelle ≥ 65 und keine
  unbekannte Zelle näher als 50 cm, sonst „Zu nah an Wand oder Möbel
  (mindestens 50 cm frei)“ bzw. „Zu nah an unbekannter Fläche (mindestens
  50 cm frei)“; dann wird nichts gesendet). 50 cm seit der Entscheidung des
  Projektinhabers vom 10.12.2026 („Setze die Grenze nur auf 50cm und gut
  ist!“; 08.–10.12.2026: 60 cm, davor 45 cm). Das Laser-Haltefeld vorn
  (x 0,31…0,43 m, y ±0,25 m) sperrt auch das Drehen auf der Stelle; beim
  Drehen überstreicht es einen Ring bis 0,50 m um die Robotermitte, und Nav2
  darf bis zu 0,15 m neben dem Ziel drehen. Steht dort etwas, kann das
  Drehen am Ziel gesperrt werden; die Fahrt scheitert dann nach 30 s. Gesendet wird `upsert_room` mit derselben ID,
  demselben Namen und derselben Fläche wie beim Anlegen (request_id,
  Fingerabdruck, Revision). **Fahrziel entfernen** sendet denselben Raum ohne
  `navigation_goal`. Dieselbe Prüfung gilt beim Anlegen mit Fahrziel und vor
  jedem „Hinfahren“ für das gespeicherte Fahrziel (oben); ein früher mit
  45 cm gesetztes Ziel kann deshalb gesperrt sein und muss neu gesetzt
  werden. Gespeicherte Fahrziele zeigen ihre Blickrichtung als Pfeil.
- **Räume während einer Raumfahrt:** Jede Raumänderung hebt die Revision
  der Raumbeschriftung, und der mission_manager bricht dann eine laufende
  Raumfahrt ab („Kartenfingerprint oder Revision hat sich geaendert“).
  Deshalb sind „Raum hinzufügen“, „Fahrziel setzen“ („Hier, wo Amadeus
  steht“, „Auf der Karte wählen“), „Fahrziel entfernen“ und „Löschen“
  gesperrt, solange der letzte Missionsstatus (auch ein veralteter) eine
  Raumfahrt meldet oder eine eigene „Hinfahren“-Anfrage offen ist. Unter
  „Räume“ steht dann „Während einer Raumfahrt sind Räume und Fahrziele
  gesperrt: Eine Änderung würde die Fahrt abbrechen.“ Der Controller prüft
  beim Senden noch einmal und sendet dann nichts. Andere Aufträge
  (Erkunden, Greifen) sperren nichts. Ein offener Editor ist während der
  Fahrt pausiert: Tippen auf die Karte ändert nichts (Warn-Vibration), die
  Kartenleiste zeigt unter der Fahrt „<Bearbeitung>: pausiert, bis die
  Fahrt endet.“ mit **Verwerfen**, und unter „Räume“ steht neben „Fahrziel
  wird auf der Karte gewählt – unten.“ ein **Abbrechen** (in Schritt 3 eines
  neuen Raums **Zurück** zum Namen).
- **Verbindung bricht während einer Raumfahrt ab** (oder bevor der Roboter
  ein gesendetes „Hinfahren“ bestätigt hat, das er angenommen haben kann):
  Die App merkt sich die Fahrt. Die Kartenleiste zeigt „Verbindung
  unterbrochen – ob Amadeus zu „<Raum>“ fährt, ist unbekannt.“ und „Im
  Notfall: Not-Halt am Roboter.“; Räume bleiben gesperrt („Ob Amadeus
  fährt, ist unbekannt. Räume und Fahrziele bleiben gesperrt, bis wieder
  ein Status kommt.“). Das gilt bis zum ersten gültigen Missionsstatus
  einer neuen Verbindung – ein Ende in der Lücke wird dann noch gemeldet,
  z. B. „Angekommen in „<Raum>““; verglichen wird mit dem letzten Status vor
  der Lücke, ein schon vorher gemeldetes Ende zählt nicht noch einmal –
  oder bis eine neue Verbindung 5 s lang (ab dem Öffnen) gar keinen
  Missionsstatus liefert (dann läuft dort kein Raumfahrt-Betrieb).
- Die Logik steckt in reinen, getesteten Typen (`RobotLiveSignalPolicy`,
  `NavigationGoalPolicy`, `RoomDrivePolicy`, `MapEmergencyStopPolicy`,
  `MapActionBarPolicy`, `RoomDriveOutcomeTracker`, `MapWriteFeedback` in
  `RobotMapModels.swift`); Tests in `RobotMapProtocolTests.swift`, darunter
  ein Test, der die Nav2-Zieltoleranz aus `nav2_params_real.yaml` liest und
  mit der App vergleicht (und prüft, dass `nav2_raumfahrt.yaml` sie nicht
  ändert). Dieser Test liest die Arbeitskopie über den Pfad der Testdatei:
  Er läuft unter `swift test`, auf dem Mac und im iOS-Simulator; auf einem
  echten iPhone fehlt die Arbeitskopie, dort ist er nicht mitgebaut. Den
  Ablauf im echten `RobotMapController` prüft
  `RobotMapControllerFlowTests.swift` über eine kleine Prüfnaht
  (`RobotMapControllerSeam`: Socket starten, senden, empfangen, Uhr,
  Ablage der Offline-Karte; die Vorgaben sind das Verhalten der App): ein
  `go_to_room` je Tippen und keins, solange eine Anfrage offen ist, ein
  `cancel`, Zurücksetzen der Live-Werte beim Schließen und Öffnen,
  NOT-AUS auslösen, Zeitgrenze, Freigabe nur bei bestätigt aktivem
  NOT-AUS, Vergessen des Empfängers nach 5 s auf einer neuen Verbindung,
  „Hinfahren“ gesperrt, solange Amadeus am Fahrziel steht oder seine
  Position veraltet ist (nichts gesendet), ein Fahrtende genau einmal je
  Verbindung, ein Fahrziel „Hier, wo Amadeus steht“: genau ein
  `upsert_room`, Bestätigung, danach „Hinfahren“ mit Grund gesperrt;
  während einer Raumfahrt kein `upsert_room` und kein `delete_room`,
  solange eine Raumänderung offen ist kein `go_to_room`; und eine beim
  Verbindungsende laufende oder unbestätigt angefragte Fahrt bleibt
  „unbekannt“ bis zum ersten Status einer neuen Verbindung (ein Ende in der
  Lücke wird gemeldet) oder 5 s ohne Missionsstatus.
- Der Python-Mock liefert Missionsstatus und NOT-AUS auch an die
  Kartenverbindung, aber weder Position noch Standortfreigabe: Mit ihm
  erscheinen der Bereich „Raumfahrt“ und der NOT-AUS unten, kein Punkt, und
  „Hinfahren“ bleibt gesperrt.

### Kartenleiste unter der Karte (seit 08.12.2026)

Am Roboter (K-6b) schienen „Fahrziel setzen“ und „Hinfahren“ ohne Wirkung:
Gewählt wurde auf der Karte, aber Anleitung, Prüfgrund (z. B. weniger als
60 cm frei), Speichern und Ergebnis standen über der Karte, außer Sicht.
Deshalb steht direkt unter der Karte, in derselben Karte, die
**Kartenleiste**. Sie ist der eine Ort für die Rückmeldung zur Karte und
zeigt genau eine Sache, in dieser Rangfolge (`MapActionBarPolicy`):

1. **Fahrt läuft** (Missionsstatus `running` mit `go_to_room`): „Fährt zu
   „<Raum>“ – <Meldung>“, ein Balken mit Fortschritt (ohne Fortschritt ein
   Drehrad) und **Fahrt abbrechen** (sendet `cancel` wie im Bereich
   „Raumfahrt“). Ist der Status veraltet, bleibt die Zeile mit dem Hinweis
   „Kein aktueller Status – ob Amadeus noch fährt, ist unbekannt.“, denn
   „Fahrt abbrechen“ bleibt dann möglich. Ein abgelehnter Abbruch steht
   rot darunter. Ist ein Raumeditor offen, steht darunter „<Bearbeitung>:
   pausiert, bis die Fahrt endet.“ mit **Verwerfen** (oben unter
   „Räume während einer Raumfahrt“). Brach die Verbindung während einer
   Raumfahrt ab (oder vor der Bestätigung von „Hinfahren“), steht hier
   stattdessen „Verbindung unterbrochen – ob Amadeus zu „<Raum>“ fährt, ist
   unbekannt.“ mit „Im Notfall: Not-Halt am Roboter.“, bis eine neue
   Verbindung einen Status liefert.
2. **Eigene Fahrt-Anfrage**: gesendet („„Hinfahren: <Raum>“ gesendet – warte
   auf Bestätigung …“) oder ihr Problem (nicht gesendet, abgelehnt,
   unbestätigt) für 10 s.
3. **Fahrt eben beendet** (10 s): „Angekommen in „<Raum>““ (grün), „Fahrt
   beendet: <Meldung>“ (z. B. NOT-AUS) oder „Fahrt fehlgeschlagen:
   <Meldung>“. Gemeldet wird jedes Ende genau einmal je Verbindung
   (`RoomDriveOutcomeTracker`): wenn der Status `success`, `canceled` oder
   `failed` eines `go_to_room` meldet und der Status davor anders war. Ein
   kurzes `running`, das die App nicht empfangen hat, wird deshalb nur
   bemerkt, wenn der Status davor anders aussah (z. B. `idle` oder eine
   Fahrt in einen anderen Raum). Grenze: Endet eine zweite Fahrt in
   denselben Raum genauso wie die vorige und kam ihr `running` nicht an,
   gibt es keine Meldung (der Status trägt keine Kennung der Fahrt; die
   eigene Anfrage bleibt dann auch ohne Bestätigung). Den häufigsten Fall,
   Amadeus steht schon am Ziel, sperrt „Hinfahren“ vorher. Der erste Status
   einer Verbindung zählt nur nach einer unterbrochenen Raumfahrt.
4. **Speichern läuft**: „Fahrziel für „<Raum>“ wird gespeichert …“ (bzw.
   „… wird entfernt …“, „Raum „<Raum>“ wird gespeichert …“).
5. **Ergebnis des Speicherns** (5 s): „Fahrziel für „<Raum>“ gespeichert“
   mit Erfolgs-Vibration, sonst „Fahrziel nicht gespeichert: <Grund>“ mit
   Fehler-Vibration; ist das Ergebnis unbekannt (Zeitgrenze,
   Verbindungsende), steht das so da. Auch Gründe, aus denen gar nichts
   gesendet wird (z. B. „Amadeus steht nicht in „<Raum>“.“), stehen hier.
6. **Raumentwurf verworfen** (10 s): Verwirft die App einen offenen Entwurf
   selbst, weil sich die Kartenbasis geändert hat, steht hier „Die
   Kartenbasis hat sich geändert. Der Raumentwurf wurde verworfen.“ (mit
   Warn-Vibration), dort, wo eben noch der Editor stand.
7. **Raumeditor**: Beim Fahrziel „Fahrziel für „<Raum>““ und vor dem ersten
   gültigen Tippen „Tippe auf die Karte: eine freie Stelle im Raum,
   mindestens 50 cm Platz ringsum.“ Ein ungültiges Tippen zeigt den Grund
   rot hier (mit Warn-Vibration), der bisherige Punkt bleibt. Nach einem
   gültigen Tippen „Punkt gewählt. Blickrichtung einstellen, dann
   speichern.“, der Regler für die Blickrichtung, **Fahrziel speichern** und
   **Abbrechen** (in Schritt 3 eines neuen Raums **Mit Fahrziel
   speichern**, **Ohne Fahrziel speichern** und **Zurück**). Beim Markieren
   einer Fläche die Anleitung, die Zahl der Eckpunkte, Fehler und die
   Knöpfe **Abbrechen**, **Rückgängig** und **Weiter** (dieselben wie oben
   unter „Räume“); „Weiter“ scrollt zum Namen oben unter „Räume“, und in
   Schritt 2 führt **Nach oben zum Namen** dorthin.
8. **Angetippter Raum**: „„<Raum>“ · Fahrziel hinterlegt“ (bzw. „Kein
   Fahrziel“ oder der Grund, warum das gespeicherte Ziel nicht mehr gilt),
   **Fahrziel setzen** (öffnet hier „Hier, wo Amadeus steht“ und „Auf der
   Karte wählen“) und im Raumfahrt-Betrieb mit brauchbarem Fahrziel
   **Hinfahren** – mit derselben Rückfrage „Zu „<Raum>“ fahren?“ („Amadeus
   fährt allein zum Fahrziel. NOT-AUS bereithalten.“) und denselben
   Sperrgründen wie im Bereich „Raumfahrt“, der Grund steht darunter.
9. **Nichts gewählt**: „Raum auf der Karte antippen: Fahrziel setzen oder
   hinfahren.“ (ohne Raumfahrt-Betrieb: „Raum auf der Karte antippen, um sein
   Fahrziel zu setzen.“). Passen Live-Karte und Raumbeschriftung nicht
   zusammen (Verbindungsende, Wiederverbinden, Start mit dem Offline-Stand),
   ist unbekannt, ob es Räume gibt: Dann steht hier „Räume erscheinen,
   sobald Live-Karte und Raumbeschriftung da sind.“ mit dem Grund, nie
   „Noch kein Raum auf dieser Karte.“

Meldungen mit Frist (2, 3, 5, 6) verschwinden auch, sobald man danach wieder
etwas an Karte, Kartenleiste oder Raumliste tut. Beginnt das Wählen eines
Fahrziels („Auf der Karte wählen“ in Liste oder Leiste, Schritt 3 eines neuen
Raums) oder das Markieren einer Fläche, scrollt die Ansicht so, dass die
Kartenleiste ganz und die Karte so weit wie möglich zu sehen sind; beim
Fahrziel steht unter „Räume“ dann nur „Fahrziel wird auf der Karte gewählt –
unten.“ mit **Abbrechen** (in Schritt 3 eines neuen Raums **Zurück**). Die
Kartenleiste sendet nichts Eigenes: Fahrziele gehen über denselben
`upsert_room` mit der 60-cm-Prüfung, Fahrten über `go_to_room` und `cancel`
an den mission_manager, und der NOT-AUS steht unverändert fest am unteren
Rand. Der Bereich „Raumfahrt“ über der Karte bleibt und zeigt je Raum
zusätzlich „Amadeus steht schon am Fahrziel von „<Raum>“.“

## Auftrag in Worten (KI-Rechner, seit 24.12.2026)

Ein Auftrag wie „Fahr erst ins Bad, dann in die Küche“. Der Auftragsdienst
auf dem KI-Rechner ([`ki_auftraege/`](../../ki_auftraege/README.md)) schlägt
je einen Schritt vor, du bestätigst, und erst dann fährt Amadeus. Die KI hat
keine Verbindung zum Roboter.

**Einrichten:** im Reiter **Karte** ganz unten die Zeile **Auftrag in
Worten**. Adresse und Kopplungscode zeigt der Auftragsdienst beim Start an;
**Speichern und prüfen** meldet „KI bereit“ oder sagt, was fehlt. Die Adresse
liegt in den Einstellungen der App, der Code im Schlüsselbund des iPhones.
**KI-Rechner entfernen** löscht beides; danach verhält sich die App wie vor
diesem Ausbau.

**Ablauf:** Die Karte „Auftrag in Worten“ steht in der Raumfahrt direkt unter
der Kartenleiste, sobald ein KI-Rechner eingerichtet ist.

1. Auftrag tippen oder mit der iOS-Tastatur diktieren, **KI fragen**. Das
   geht genau dann, wenn auch „Hinfahren“ grundsätzlich ginge; sonst steht
   der Grund da.
2. Die KI antwortet mit genau einem von vieren: „KI schlägt vor: „Bad““ mit
   Grund, eine Rückfrage mit Antwortfeld, „Fertig“ oder „Geht nicht“.
3. **Fahren** ruft `RobotMapController.driveToRoom(id:)` auf, also denselben
   Raumauftrag mit denselben Sperren wie „Hinfahren“. Eine zweite Rückfrage
   gibt es nicht; dafür ist der Knopf in der ersten Sekunde gesperrt, damit
   kein Tippen darauf fällt, das dem Knopf davor galt. Die Fahrt zeigt wie
   immer die Kartenleiste.
4. Nach der Ankunft (oder dem ersten Scheitern) fragt die App von selbst nach
   dem nächsten Schritt. Gefahren wird wieder erst nach **Fahren**.

**Der Auftrag endet ohne die KI** bei NOT-AUS, Verbindungsende, Verlassen des
Reiters (auch App im Hintergrund), **Nein**, **Auftrag beenden**, „Fahrt
abbrechen“, einer anderen Fahrt, wenn der Dienst nicht rechtzeitig oder
unbrauchbar antwortet, wenn fünf Minuten lang niemand auf einen Vorschlag
oder eine Rückfrage antwortet, nach sechs Schritten und wenn dieselbe Fahrt
zweimal scheitert. Der Grund steht mit Uhrzeit in der Karte. Nichts wird
fortgesetzt oder wiederholt. **Anhalten und Auftrag beenden** während einer
Fahrt sendet zusätzlich `cancel`, auch dann, wenn ein früheres „Fahrt
abbrechen“ nicht angekommen ist; ist schon ein Abbruch unterwegs, sendet es
nichts doppelt. Beim Verlassen des Reiters geht eine laufende Fahrt wie
bisher zu Ende. Solange ein Auftrag läuft, bleibt der Bildschirm an; sperrte
sich das iPhone, wäre der Auftrag zu Ende.

**Was hinausgeht:** Auftragstext, deine Antworten auf Rückfragen, Name und ID
der Räume mit Fahrziel, der Raum, in dem Amadeus steht (nur wenn es genau
einer ist, und ob das bestätigt ist), Ergebnis und Meldung der Fahrten. Keine
Koordinaten, keine Karte, keine Bilder. HTTP ohne Verschlüsselung, deshalb
nur zu Adressen im Haus (private IPv4-Adresse, Name mit „.local“ oder ohne
Punkt), nicht über das Mobilfunknetz und ohne Umleitungen. An Amadeus geht
kein neuer Befehl und kein neues Thema.

**Aufbau:** Alle Regeln stehen in `TextOrderFlow`
(`Models/TextOrderModels.swift`), Texte und Knöpfe in
`TextOrderCardContent.swift`, JSON in `TextOrderProtocol.swift`, HTTP in
`TextOrderClient.swift`; `TextOrderController.swift` führt je Ereignis
höchstens eine Handlung aus und spricht mit dem Karten-Controller nur über
`RobotMapController+TextOrder.swift`. Den Vertrag prüfen App und Dienst an
derselben Datei (`ki_auftraege/tests/app_beispiele.json`).

**Grenzen:** Eine unbekannte `art` in der Antwort (zum Beispiel später
„suche“) behandelt die App als unbrauchbar, nie als Fahrvorschlag. Versagt
das Modell (`quelle` „rueckfall“), steht das als Problem des KI-Rechners da
und nicht als „Geht nicht“ der KI. Meldet der Roboter das Ende einer Fahrt
nicht, endet der Auftrag mit „Ende der Fahrt unbekannt“. Tippt man „Fahrt
abbrechen“ genau im Augenblick der Ankunft, kann noch ein Vorschlag
erscheinen; gefahren wird auch dann erst nach „Fahren“.

## Lokal bauen und prüfen

Die Swift-Tests für Protokoll und Sicherheitslogik laufen auch ohne
iOS-Simulator:

```bash
cd /Volumes/64GB/roboter_ws/ios/Robotersteuerung
swift test --scratch-path /tmp/robotersteuerung-swift-tests
python3 -m unittest discover -s Tools -p 'test_mock_rosbridge.py' -v
```

`swift test` baut `RobotController` und `RobotMapController` nicht mit und
lässt deshalb `RobotMapControllerFlowTests.swift`,
`TextOrderMapFlowTests.swift` und `TextOrderSimulationTests.swift` aus
(`exclude` in `Package.swift`); diese Tests laufen im iOS-Test-Target
(unten). Die Tests der App gegen den echten Auftragsdienst
(`TextOrderServiceTests.swift`) brauchen ihn als Gegenstelle und werden sonst
übersprungen:

```bash
python3 Tools/mit_auftragsdienst.py -- swift test --scratch-path /tmp/robotersteuerung-swift-tests
```

Ein unsigned App-Build funktioniert, sobald in Xcode die iOS-Plattform
installiert ist:

```bash
cd /Volumes/64GB/roboter_ws/ios/Robotersteuerung
xcodebuild \
  -project Robotersteuerung.xcodeproj \
  -scheme Robotersteuerung \
  -configuration Debug \
  -destination 'generic/platform=iOS Simulator' \
  CODE_SIGNING_ALLOWED=NO \
  build
```

Für die Tests innerhalb des iOS-Test-Targets muss zusätzlich eine
iOS-Simulator-Runtime installiert sein. Danach:

```bash
xcodebuild \
  -project Robotersteuerung.xcodeproj \
  -scheme Robotersteuerung \
  -destination 'platform=iOS Simulator,name=iPhone 17 Pro,OS=26.5' \
  test
```

## Simulator-Integrationstest ohne Jetson

Der mitgelieferte, abhängigkeitfreie Mock bildet die Steuerungs- und
Sicherheitstopics, `/map`, Kartenmanager und semantische Karte ab. In einem
Terminal starten:

```bash
cd /Volumes/64GB/roboter_ws/ios/Robotersteuerung
python3 Tools/mock_rosbridge.py
```

Danach die App im Simulator öffnen und `ws://127.0.0.1:9090/` eintragen. Der
Mock simuliert Missionsfortschritt, Abbruch, NOT-AUS-Rückmeldung und eine
erkennbare Testwohnung mit 48 × 36 Zellen. Empfangene Frames sind unter
`http://127.0.0.1:9091/events` einsehbar.

Für Fehler- und Wiederanlauftests stehen unter anderem diese lokalen
Steuerendpunkte zur Verfügung:

```text
/pause?stream=status|estop|all&seconds=8
/malformed
/partial
/unknown
/close
/reset
/map-update
/map-reset
/map-disable
/map-enable
/semantic-reset
/semantic-bump
/semantic-bump-silent
```

Der gewünschte erste Flow ist: App öffnen, Karten-Tab wählen, **Karte für
Räume speichern** antippen und anschließend den Raumeditor verwenden.
`/semantic-reset` entfernt den Mock-Snapshot. `/semantic-bump` erzeugt eine
sichtbare konkurrierende Revision; `/semantic-bump-silent` ist für den
Revisionskonflikt ohne vorherigen Status-Push gedacht. Den 12-Sekunden-Timeout
prüfen die Swift-Policytests; der Mock verwirft derzeit keine ACKs. Alle empfangenen rosbridge-
Frames bleiben unter `/events` nachvollziehbar.

Am 26.07.2026 wurden auf einem simulierten iPhone 17 Pro mit iOS 26.5 alle vier
Missionstypen, Picker, Doppel-Taps, Missionsabbruch, NOT-AUS samt
Freigabedialog, veraltete und ungültige Telemetrie, manueller und
automatischer Reconnect sowie Hintergrund/Vordergrund synthetisch bedient.
Zusätzlich wurden die Kartenanzeige, Live-Updates, Zoom, Zurücksetzen,
Subscribe/Unsubscribe, der nicht-live-Zustand und der Wiederanlauf geprüft.
Auch ein erst nach dem Öffnen der App gestarteter `/map`-Publisher wird durch
die automatische Neuregistrierung erkannt.
Am 14.08.2026 bestanden 39 Swift-Tests sowohl per `swift test` als auch im
iOS-Test-Target. Fünf Python-Tests prüfen zusätzlich den zustandsbehafteten
Mock-Flow Save→Bindung, Idempotenz, Upsert/Delete und Revisionskonflikt. Der
Test ersetzt nicht die manuelle Raumeditor-Abnahme und den abschließenden Lauf
mit echtem iPhone und Jetson.

Die Missionsansicht behandelt `rooms` und `pick_and_place_rooms` getrennt:
Selbst gezeichnete Räume erscheinen in der vorbereitenden Raumfahrt, erweitern
aber niemals die bestehende reale Pick-and-Place-Auswahl. Fehlt das additive
Feld bei einem älteren Backend, bleibt die bekannte statische Fallbackliste
aktiv.

Im Karten-Tab genügt eine passende alte Summary nicht: Save, Overlay,
Bearbeitung und Mutationsbestätigung verlangen zusätzlich den aktuellsten
`robot_map_manager`-Status mit `ok:true`. Ein Fehlerstatus sperrt die Bedienung
fail-closed, bis wieder ein gültiger Status eintrifft.

### Raumfahrt und „Auftrag in Worten“ ohne Roboter

`python3 Tools/mock_rosbridge.py --raumfahrt` spielt den Raumfahrt-Betrieb:
eine erfundene Wohnung mit fünf Räumen mit Fahrziel und einem Flur ohne,
Amadeus als Punkt mit bestätigtem Standort, Fahrten durch die Türen,
Abbruch und NOT-AUS mit den Meldungen des mission_manager.
`/weg-versperren?raum=kueche&mal=1` lässt die nächste Fahrt dorthin
scheitern, `--tempo 3` fährt schneller. Es ist eine Attrappe und sagt nichts
über den echten Roboter. Ohne `--raumfahrt` ist der Simulator unverändert.

Zusammen mit dem Auftragsdienst (feste Regel statt KI) startet ihn
`mit_auftragsdienst.py`. Im Terminal steht dann, was in der App einzutragen
ist. Für den iPhone-Simulator auf diesem Mac:

```bash
python3 Tools/mit_auftragsdienst.py --raumfahrt
```

Für das echte iPhone im selben WLAN:

```bash
python3 Tools/mit_auftragsdienst.py --raumfahrt --im-wlan
```

Mit der echten KI läuft dasselbe auf dem KI-Rechner, dort mit
`--modell lokal:qwen3.5:9b`; der ganze Ablauf steht in
[`ki_auftraege/AUSPROBIEREN.md`](../../ki_auftraege/AUSPROBIEREN.md).

Dabei fährt nur ein Punkt auf der Karte. Fragt macOS, ob Python eingehende
Verbindungen annehmen darf: **Erlauben**. Danach im Reiter „Steuerung“ wieder
die Adresse des Jetson eintragen. Die App merkt sich für die Ansicht ohne
Verbindung die zuletzt gesehene Karte; dort steht dann die erfundene Wohnung,
bis Amadeus wieder verbunden ist. Seine eigenen Karten berührt das nicht.

Dasselbe bedient der Oberflächentest im Schema **Probe ohne Roboter** von
Hand: einrichten, Auftrag mit zwei Räumen, Rückfrage, „Nein“, NOT-AUS, Reiter
verlassen, App im Hintergrund. Das gewohnte Schema **Robotersteuerung** ist
davon unberührt.

```bash
python3 Tools/mit_auftragsdienst.py --raumfahrt --tempo 0.25 --fahrten 3 -- \
  xcodebuild -project Robotersteuerung.xcodeproj -scheme "Probe ohne Roboter" \
  -destination 'platform=iOS Simulator,name=iPhone 17 Pro,OS=26.5' test
```

`--fahrten 3` prüft, dass genau drei Raumaufträge bei Amadeus ankamen. In der
CI läuft beides als „App im iPhone-Simulator“; die Bilder liegen beim Lauf.

## Netzwerkgrenze

Der aktuelle rosbridge-Server verwendet unverschlüsseltes `ws://` und besitzt
im Repository keine Authentifizierung oder Topic-ACL. Die App erlaubt deshalb
gezielt lokale Verbindungen, aber keine pauschalen Internet-Ausnahmen. Den
Roboter nur in einem vertrauenswürdigen, isolierten WLAN betreiben. Für eine
Verteilung außerhalb des eigenen Netzes ist ein authentifizierter
`wss://`-Gateway mit einer Allowlist der benötigten Topics (siehe
`RosbridgeProtocol.swift` und `MapRosbridgeProtocol.swift`) erforderlich.

Die dauerhaft wichtigen Details stehen in
[`GEDAECHTNISPROTOKOLL.md`](GEDAECHTNISPROTOKOLL.md).

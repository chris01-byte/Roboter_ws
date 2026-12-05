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

Die ausführliche, noch umzusetzende Integrationsanweisung für eine live
aktualisierte Roboterposition und Blickrichtung im Karten-Tab steht in
[`docs/APP_LIVE_ROBOTERPOSE_INTEGRATION.md`](../../docs/APP_LIVE_ROBOTERPOSE_INTEGRATION.md).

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
  begrenzte Verbindung nimmt die NOT-AUS-Anforderung nicht an. Die App zeigt
  den NOT-AUS-Knopf deshalb in beiden Reitern nur, wenn sich auf der
  Steuerverbindung der Sicherheitsknoten gemeldet hat (`/safety/estop`,
  `RobotController.estopReceiverSeen`, bis zum Verbindungsende). Sonst, und im
  Reiter **Karte** auch, sobald sich der Kartierdienst gemeldet hat, steht dort
  der Hinweis: „Der NOT-AUS-Knopf der App wirkt hier nicht: Kein
  Sicherheitsknoten empfängt ihn (so in der Handkartierung). Anhalten:
  Steuerkreuz loslassen. Im Notfall: Not-Halt am Roboter.“ Ohne Verbindung
  bleibt der Knopf wie bisher gesperrt sichtbar.
- Nach „Fertig“ stellt der Dienst die gespeicherte Karte bereit; danach
  gelten Karte und Raumeditor wie oben beschrieben.
- Der Python-Mock bildet den Kartierdienst nicht nach; die App zeigt dort
  „Kartierdienst nicht erreichbar“.

## Lokal bauen und prüfen

Die Swift-Tests für Protokoll und Sicherheitslogik laufen auch ohne
iOS-Simulator:

```bash
cd /Volumes/64GB/roboter_ws/ios/Robotersteuerung
swift test --scratch-path /tmp/robotersteuerung-swift-tests
python3 -m unittest discover -s Tools -p 'test_mock_rosbridge.py' -v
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

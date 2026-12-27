# AGENTS.md — verbindliche Arbeitsanweisung

Dieses Dokument gilt für jeden KI-Agenten und jede Person, die an **Amadeus**
arbeitet. Vor der ersten Änderung lesen: diese Datei, `docs/PROJECT_MEMORY.md`,
`docs/INVENTORY.md`.

**Für Wohnungserkundung zusätzlich zuerst:**
[MASTERPLAN v1.3](docs/wohnungserkundung/MASTERPLAN.md),
[aktueller WE-Status](docs/wohnungserkundung/STATUS.md) und
[aktueller Agentenauftrag](docs/wohnungserkundung/AGENTENAUFTRAG.md).
Der Masterplan legt den Arbeitsrahmen fest; alte Chat-Prompts und archivierte
Aufträge sind keine zweite aktuelle Roadmap. Details in Abschnitt 7.

**Für die getrennte Linie „KI-Erkundung“ (seit 19.11.2026) zuerst:**
[ki_erkundung/README.md](ki_erkundung/README.md) mit Konzept und eigenem
Status. Sie ändert nichts an der Hauptlinie; Details in Abschnitt 7.

**Seit 02.12.2026:** Automatisches Erkennen von Türen und automatisches
Kartieren liegen auf Eis; Hauptlinie und KI-Erkundung sind geparkt. Für das
neue Werkzeug „Wohnung kartografieren“ (Handfahrt mit der Fernbedienung,
Räume in der App benennen) zuerst
[docs/handkartierung/KONZEPT.md](docs/handkartierung/KONZEPT.md) lesen;
Stand und Auftrag dieser Linie stehen nur in `docs/handkartierung/STATUS.md`
und `docs/handkartierung/AUFTRAG.md`. Gebaut ist der Teil ohne Fahrt
(Karte ansehen, Räume benennen) und am Jetson geprüft (K-2a); die
Augustkarte taugt laut Projektinhaber nicht, die Wohnung wird neu kartiert.
Gebaut ist auch die Kartiersitzung (Handfahrt, K-1 Teil B), am Jetson ohne
Antrieb geprüft (K-2b), und der Knopf „Wohnung kartografieren“
(Kartierdienst im App-Betrieb, begrenzte App-Verbindung, Bereich in der
App), am Jetson und mit dem iPhone ohne Antrieb geprüft (K-2c). Am
07.12.2026 ist die ganze Wohnung mit dem Knopf von Hand kartiert und mit
sechs Räumen benannt (K-3); das Wiederfinden darauf ist ohne Antrieb
gemessen (K-6a: 8 von 12 Stellen eindeutig, nie im falschen Raum, Flur
schwach). Raumfahrten (K-6) laufen nach Entscheidung vom
07.12.2026 ohne Nahbereichssensoren (MASTERPLAN §11, Nachtrag 07.12.2026).
Die Raumfahrt ist gebaut und in der Simulation geprüft (K-6b: eigener Start,
Laser als Quelle des Kollisionsmonitors, Schalter im Fahrtor, NOT-AUS,
Punkt und Fahrziele in der App) und am 08.12.2026 am Jetson ohne Antrieb
geprüft: Die Kette steht, aber Fahrziele kamen in der App nicht an; die App
ist nachgebessert (Kartenleiste) und mit K-6b2 am 09.12.2026 ohne Antrieb
bestanden (Fahrziele, NOT-AUS während einer Raumfahrt, Kollisionsmonitor).
Am 10.12.2026 fuhr Amadeus im Labor erstmals selbst mit Antrieb (K-6c: drei
Fahrten, ohne Berührung, NOT-AUS hielt), aber im Kriechtempo, weil die
Raumfahrt den Antrieb mit 2000 statt 100 ms Anfahrzeit startete. Mit
100 ms fuhr er am selben Abend bis 0,10 m/s und ohne Berührung durch die
Labortür in den Flur, blieb aber vor der Garderobe stehen (K-6d). Seither
ist „Umfahren mit dem Laser“ (Schritt a, KONZEPT 10.11) gebaut und in der
Simulation geprüft; am Roboter (K-6e, 10./11.12.2026) drehte sich Amadeus
damit fast nur auf der Stelle und kam im Flur nicht an. Die Ursache wird
zuerst gemessen: Werkzeug `tools/kartierung/raumfahrt_messung.py` gebaut;
die Messfahrt K-6f (11.12.2026, angekommen) zeigte Drehen ohne jede
Neuplanung; die Neuauswertung K-6g zeigt, dass Amadeus auf der Stelle nie
rechts herum drehte, auch wenn Nav2 es wollte. Der Verdacht, der Servo
wechsle die Richtung nicht, solange er läuft, ist mit der Antriebsprobe am
aufgebockten Amadeus widerlegt (K-6h, 11.12.2026). Ein Wechsel mit der Rampe
des Glätters braucht am Rad aber 1,25–3 s. Die Messfahrt K-6i (11.12.2026,
Aufzeichner und Auswertung 3 in `raumfahrt_messung.py`) fand die Stelle:
Der Regler von Nav2 begrenzt seinen Drehbefehl gegen die gemessene Drehrate
(`max_angular_accel` 2,0), der Antrieb folgt feinen Schritten langsam, und
beim Richtungswechsel dreht der Befehl in die falsche Richtung. Die Abhilfe
(20,0 nur im Profil der Raumfahrt, `nav2_raumfahrt.yaml`) ist gebaut und in
der Simulation geprüft; die Fahrt damit (Auftrag K-6j, neuer Build) hat
Christopher am 11.12.2026 beauftragt, zusammen mit einer kürzeren Bremszeit
des Antriebs (100 statt 400 ms, nur Raumfahrt; KONZEPT 10.12). K-6j ist am
11.12.2026 gefahren: Das Kreiseln ist behoben, Amadeus fuhr erstmals selbst
durch die ganze Wohnung und durch die 66 cm schmale Küchentür. Offen sind
drei Befunde (KONZEPT 2.22): An der Küchentür blieb er auf dem Rückweg
stehen und kam nicht frei; wird er bei laufendem Start von Hand versetzt,
bemerkt die Software das nicht (der Wächter prüft den Laser nach dem Start
nie mehr gegen die Karte) und gibt weiter frei; der Planer fand mehrfach
keinen Weg. **Amadeus bei laufendem Start nicht von Hand versetzen.**
Ausnahme (Entscheidung 12.12.2026, KONZEPT 10.17): In einem Stand mit
Wiederfinden auf Stufe `suchen` meldet die App „braucht Hilfe“; dann an eine
freie Stelle schieben und dabei etwas drehen, er sucht selbst neu. Die
allgemeine Erlaubnis des Projektinhabers gilt erst, wenn die Software jedes
Schieben bemerkt; gerades Schieben ohne Drehung bemerkt sie bis heute nicht.
Entschieden am 11.12.2026 (KONZEPT 10.13, 10.14, MASTERPLAN §11): In
Fahraufträgen entscheidet der Projektinhaber im Ablauf, wohin und wie oft
Amadeus fährt (**freies Erproben**; der Agent bittet nicht um jede Fahrt,
liest und zeichnet durchgehend mit), und die Software bleibt **allgemein**:
keine Werte dieser Wohnung in Code oder Profilen, Grenzen aus Gründen, die
in jeder Wohnung gelten, Prüfung an mehr als einem Grundriss.
Die Neuauswertung K-6k (ohne Antrieb) hat Küchentür und Versetzen vermessen
(KONZEPT 2.23); seither sind in der Cloud die angepasste Simulation und
die Pakete Wiederfinden und Freikommen gebaut (KONZEPT 10.15 bis 10.19), je
mit eigenem Schalter (Vorgabe aus); die Stufe `suchen` lief mit K-6l
erstmals am Roboter, ohne Antrieb.
Mit K-6v (21.12.2026, `--einparken --annaeherung`) fuhr Amadeus erstmals
durch die Küchentür hin und zurück, kam aber nur in 4 von 31 Fahrten an,
weil er nach einem Halt nicht wieder losfuhr (KONZEPT 2.47). Dagegen gibt es
drei Schalter (Vorgabe aus, KONZEPT 10.42, 2.48): `--sensorheilung`,
`--weiterfahren` und `--wiederfinden selbst`. **Mit ihnen fährt Amadeus nach
einem Halt von selbst wieder an und bewegt sich mit `selbst` auch gleich nach
dem Start ohne Auftrag;** wer sie startet, sagt das vorher jedem im Raum.
Nach NOT-AUS, „Fahrt abbrechen“ oder Not-Halt bewegt er sich erst wieder mit
einem neuen Raumauftrag. Mit K-6w (22./23.12.2026) liefen sie erstmals am
Roboter: 9 von 15 Fahrten angekommen, keine Sperre der Radsensoren. Offen ist
die Küchentür (KONZEPT 2.49): Dreimal hing er vor oder in ihr und kam nicht
frei, weil die Messung der Mittellinie ausfiel und das Zurücksetzen mit dem
Paket Annäherung nicht gebaut war. Dagegen ist das **Türpaket** gebaut (KONZEPT
10.44, 2.50). Mit K-6x lief es am 24.12.2026 erstmals am Roboter: acht
Durchfahrten, bis zur Schwelle allein und auf der gemessenen Linie; über die
Schwelle hob Christopher ihn jedes Mal an, weil die Stützräder mit dem Gummi nicht
darüber kommen (2.52).
**Seit 24.12.2026 ist auch diese Software eingefroren (Nutzerentscheidung, KONZEPT
10.47): kein Auftrag, keine Weiterentwicklung, alles bleibt erhalten.** Nichts bauen,
starten, fahren oder am Code ändern, solange `docs/handkartierung/AUFTRAG.md` keinen
Auftrag nennt; archivierte Aufträge nicht fortsetzen. Einmalige Ausnahme vom selben Tag:
K-7, vier kleine Verbesserungen, nur in der Cloud gebaut und in der Simulation geprüft
(KONZEPT 10.48, 2.53). Am Roboter liegt weiter der Stand von K-6x. **Seit 25.12.2026
gibt es einen Auftrag, K-7 dort zu bauen, zu prüfen und zu fahren** (in `AUFTRAG.md` als
K-6y, KONZEPT 10.49, 10.50); Antrieb erst nach Freigabe vor Ort. Seit an der
Küchenschwelle eine Rampe liegt, führt jede Fahrt durch die Küchentür, nicht in Bad oder
Schlafzimmer.
**Neu seit 24.12.2026: Linie „OAK – Gegenstände finden und anfahren“** in eigener
Session auf dem Zweig `claude/oak-gegenstaende`. Sie baut auf `ki_sehen/` auf (Zweig
`claude/ki-sehen-s2`) und führt ihren Stand dort. Sie ändert die eingefrorene
Fahrsoftware nur nach ausdrücklichem Ja des Projektinhabers. S-2 „Sehen im Stand“ ist
seit dem 27.12.2026 bestanden, S-3a (Fahrsoftware im Stand K-6x **ohne Antrieb**
zusammen mit der Kamera) am selben Tag gemessen. Offen ist Teil 3
([ki_sehen/AUFTRAG_S3A3.md](ki_sehen/AUFTRAG_S3A3.md)), ebenfalls ohne Antrieb und **vor
K-7** („ich will erst s-3a und später k-7“); er gilt erst mit Christophers Freigabesatz
an den Agenten vor Ort. Der Teil, der
Gegenstände findet, soll auch für HomeMY gelten (`ki_sehen/KONZEPT.md` 14); wer in
`ki_sehen/` und `ki_auftraege/` was macht, steht dort in 15.
**Mit `--annaeherung --freikommen` zusammen setzt Amadeus an engen Türen von
selbst bis zu 24 cm zurück; nach hinten sieht er nichts.** Wer das startet,
sagt es vorher jedem im Raum und lässt niemanden hinter ihm stehen.
Den aktuellen Auftrag der Handkartierung nennt nur
`docs/handkartierung/AUFTRAG.md`.
Jede weitere Sitzung mit Antrieb braucht eine eigene festgehaltene Freigabe
mit Bereich und Bedingungen. Details in Abschnitt 7.

**Laborbetrieb: [LAB-1 v1.0](docs/LABORMODUS.md) ist Pflichtlektüre.**
Die am 28.09.2026 ausdrücklich hinterlegte Laborfreigabe gilt auch für neue
Agenten innerhalb des beauftragten Umfangs. Keine wiederholten Standardfragen
zu unveränderten Laborbedingungen; technische Schutzprüfungen bleiben aktiv.

---

## 1. Was Amadeus ist

Ein realer, fahrender Roboter mit ROS 2 Humble auf einem Jetson. Er hat Motoren,
die anlaufen können, während jemand daneben steht. **Jede Änderung an diesem
Repository kann physische Wirkung haben.**

| | |
|---|---|
| Rechner | Jetson, Ubuntu 22.04.5, ROS 2 Humble |
| Arbeitskopie | `~/roboter_ws` (maßgeblich, getestet) |
| Antrieb | 2× OMC ESS23-RS Closed-Loop-Schrittservo über RS485/Modbus |
| Kamera | OAK-D-S2 auf 1,34 m Höhe; seit Beginn der KI-Linie **waagerecht** eingestellt (vorher 18,94° nach unten; am 28.11.2026 gemessen 3–5° nach unten, Halterung prüfen; `oak.launch.py` veröffentlicht ohne Angabe noch 18,94°; siehe `docs/PROJECT_MEMORY.md`, 28.11.2026). **Tiefe und Farbe kommen aus verschiedener Sicht**, solange in den Kameraprofilen `i_board_socket_id: 2` steht (PROJECT_MEMORY, 27.12.2026) |
| Nahbereich | 2× VL53L7CX über CH341A-USB-I2C-Adapter |
| SLAM | RTAB-Map (RGB-D), Karten unter `~/.local/share/amadeus/` |

---

## 2. Sicherheitsregeln — nicht verhandelbar

1. **Keine Aktoren ohne ausdrückliche Freigabe.** Im beschriebenen Laborumfang
   erfüllt die hinterlegte [Laborfreigabe LAB-1](docs/LABORMODUS.md) diese
   Anforderung für den ganzen Auftrag, nicht erst eine erneute Zustimmung je
   Teilschritt. Außerhalb dieses Umfangs bleibt eine eigene Freigabe erforderlich.
2. **Erst Stillstand, dann Bewegung.** Vor geänderter Bewegungswirkung zuerst
   ohne mögliche Aktorbewegung prüfen (Topics, TF, Logs), danach begrenzt fahren.
   Im Labor genügt der nachweislich rein lesende Vorlauf ohne Motorsteuerungs-
   oder Aktor-Schreibprozess gemäß LAB-1 §3; keine pauschale manuelle
   Motorsperre verlangen. Elektrische Sperrstellung dabei nicht behaupten.
   Der Agent führt diese technische Prüfung im Laborauftrag selbstständig aus.
3. **Not-Aus in Reichweite**, bevor irgendetwas fährt. Die erklärte Erreichbarkeit
   im kontrollierten Labor nicht routinemäßig erneut abfragen. Der tatsächliche
   Zustand der Haltkette bleibt maßgeblich; die Wirkung einer Motorsperre auf die
   Controllerkommunikation anhand des konkreten Aufbaus prüfen, nicht unterstellen.
4. **Keine Geheimnisse ins Repository.** Keine Tokens, Schlüssel, `.env`,
   WLAN-Zugangsdaten. Das gilt auch für Chatverläufe und Commit-Nachrichten.
5. **Keine realen Wohnungsdaten ins Repository.** Karten echter Räume,
   Kamerabilder und ROS-Bags bleiben lokal (siehe `.gitignore`).
6. **Ein Branch je Änderung**, `main` bleibt ein getesteter Stand. Kein
   `git reset --hard`, keine Massenänderungen, kein Überschreiben unbekannter
   Jetson-Dateien.
7. **Sicherheitsrelevante Bereiche** — Kalibrierung, Sensor-Frames,
   Motorsteuerung, `collision_monitor`, Netzwerk — werden separat geändert und
   separat getestet.

### 2a. Durchgängiger Labormodus statt Freigabeschleifen

Maßgeblich ist [LAB-1](docs/LABORMODUS.md), nicht eine neue Erlaubnisfrage nach
jedem Build, Preflight, Recorderstart, Scope-Abgleich oder Stack-Neustart.
Der Agent arbeitet den begrenzten Auftrag samt beauftragten Korrekturen,
Regressionen und zulässigen Wiederholungen selbstständig ab. Bereits erklärte
unveränderte Laborbedingungen nicht erneut durch Christopher bestätigen lassen.

Softwarefreigabe und Hardwarestellung trennen: Motorsperre, Stillstand und
Quellenzustand aus vorhandenen verlässlichen Informationen ermitteln. Ist eine
nicht fernbedienbare physische Umschaltung nötig, nur diese konkrete Handlung
anfordern. Keine Stellung und keine Beobachtung erfinden. Ein technischer
Fehler kann Bewegung sperren, ohne eine neue allgemeine Freigaberunde auszulösen.
Bei konkreter Gefahr, Widerruf, Not-Aus oder Umfangsänderung sicher stoppen und
nur den konkreten Befund klären. Schutzlogik und Prüfpflichten nicht entfernen.

---

## 3. Arbeitsweise, die sich hier bewährt hat

### Erst messen, dann erklären

Das ist die teuerste Lektion dieses Projekts. In der Sitzung vom 27./28.07.2026
wurden **sieben** Hypothesen nacheinander durch Messung widerlegt — jede klang
plausibel. Bevor ein Parameter geändert wird: die zugrunde liegende Größe
messen.

### Das Log führt in die Irre

Bei RTAB-Map stehen **Misserfolge im Klartext, Erfolge nicht**. Ein
`grep "Loop closure"` findet fast nur `… rejected!`, obwohl gleichzeitig 167
Wiedererkennungen gelungen sind. Die Wahrheit steht in der Datenbank:

```bash
source /opt/ros/humble/setup.bash && rtabmap-info ~/.local/share/amadeus/rtabmap.db
```

### Eine Kennzahl allein beweist nichts

Während einer Kartierfahrt stieg die Zahl „freier Zellen" munter auf 26,5 m² —
in einem Raum von 18,6 m². 74,6 % davon waren Artefakte. **Zwischendurch
rendern und hinsehen** (`tools/kartierung/karte_ansehen.py`).

### Prozesse sauber beenden

`ros2 launch`-Kinder sind Enkelprozesse. Beim Aufräumen niemals die
**Prozessgruppe** signalisieren — RTAB-Map bekommt SIGINT dann doppelt und
verliert sein Wörterbuch (Details in `tools/kartierung/README.md`). Und:
`pgrep -f "muster"` trifft die eigene Shell, wenn deren Kommandozeile das Muster
enthält. Immer `MY=$$` setzen und die eigene PID ausnehmen.

---

## 4. Branch- und Commit-Konvention

Branch-Namen: `feature/…`, `fix/…`, `docs/…`, `chore/…`

Commit-Muster: `typ: kurze Beschreibung`

Eine Commit-Nachricht beschreibt **warum**, nicht nur was. Bei
sicherheitsrelevanten Änderungen gehört der Rückfallweg hinein. Gute Beispiele
finden sich in der Historie, etwa `f3a9094` (Fahrverhalten) — dort steht die
gemessene Evidenz mit Zahlen.

### Pull-Request-Checkliste

- [ ] Geheimnisse geprüft
- [ ] Build und Test ausgeführt
- [ ] `docs/PROJECT_MEMORY.md` bei Entscheidungen ergänzt
- [ ] `docs/ROBOT_TRANSFER.md` bei Jetson-Wirkung ergänzt
- [ ] Hardwarewirkung beschrieben
- [ ] Rückfallweg beschrieben
- [ ] Keine Aktoren außerhalb einer gültigen Freigabe, im Labor gemäß LAB-1, aktiviert

---

## 5. Verzeichnisübersicht

| Pfad | Inhalt |
|---|---|
| `src/` | 17 ROS-2-Pakete (siehe `docs/INVENTORY.md`) |
| `tools/kartierung/` | Kartierung, Lokalisierungstests, Kartenauswertung — **mit Fallenbeschreibung im README** |
| `src/robot_bringup/launch/` | Startdateien: `robot`, `slam`, `oak`, `teleop_joy`, `server` |
| `docs/` | Dokumentation, udev-Regeln |
| `docs/LABORMODUS.md` | Dauerhafte Laborarbeitsregel LAB-1; keine wiederholten Standardfreigaben |
| `ki_erkundung/` | Getrennte Entwicklungslinie KI-Erkundung (seit 19.11.2026): Konzept, eigener Status, eigene Software; ändert keine bestehenden Pakete |
| `ki_auftraege/` | Getrennte Linie KI-Aufträge (seit 11.12.2026): Auftragsdienst auf dem KI-Rechner, der der App den nächsten Schritt eines Auftrags in Worten vorschlägt; Konzept und eigener Status im Ordner; ändert nichts am Roboter |
| `ki_sehen/` | Getrennte Linie Sehen, anfahren, greifen (seit 17.12.2026): Werkzeuge, um am KI-Rechner Erkennungsmodelle auf Fotos der Mastkamera zu vergleichen (Stufe S-1); Konzept und eigener Status im Ordner; ändert nichts am Roboter; Fotos bleiben außerhalb des Repositorys |
| `docs/handkartierung/` | Konzept „Wohnung kartografieren“ in der App (seit 02.12.2026, Entwurf): Handfahrt mit der Fernbedienung, Karte speichern, Räume benennen |
| `ios/` | Xcode-Projekt der App |
| `integration/` | Übergabeprotokolle und Release-Werkzeuge |

---

## 6. Was zuerst zu tun ist

1. `docs/INVENTORY.md` lesen — Komponenten, Startbefehle, Reifegrad.
2. `docs/PROJECT_MEMORY.md` lesen — getroffene Entscheidungen und ihre Gründe.
   Die dort verlinkte bytegleiche Historie für betroffene ältere Entscheidungen
   hinzunehmen; ihre früheren Folgeaufträge nicht als aktuellen Auftrag ausführen.
3. `tools/kartierung/README.md` lesen, falls es um Karten oder Lokalisierung
   geht. Dort stehen drei Fallen, die real Zeit gekostet haben.
4. Bestand technisch prüfen, bevor etwas verändert wird: laufende Prozesse,
   Gerätebesitzer, bekannte Motorstellung und aktuelle Daten. Im Labor LAB-1
   verwenden; daraus keine routinemäßige Benutzer-Fragerunde machen.

---

## 7. Wohnungserkundung: verbindlicher Arbeitsrahmen (WE-1, 30.09.2026)

Bei Arbeiten an Wohnungserkundung, Sensor-/Fahrintegration, Recovery,
Portal-/Raumgedächtnis oder Erkundungsabschluss vor jeder Änderung lesen:

1. [Masterplan v1.3: robuste metrische Wohnungserkundung](docs/wohnungserkundung/MASTERPLAN.md)
2. [Einziger aktueller WE-Iststand](docs/wohnungserkundung/STATUS.md)
3. [Aktueller Agentenauftrag](docs/wohnungserkundung/AGENTENAUFTRAG.md)
4. [Gesamtstrategie](docs/WOHNUNGSERKUNDUNG_STRATEGIE.md) und betroffene
   [Meilensteine/Abnahmen](docs/wohnungserkundung/MEILENSTEINE.md)

Verbindliche Grundentscheidung: **wiederverwenden und gezielt entkoppeln statt
komplett neu schreiben**. MASTERPLAN v1.3 ordnet AP-01 → AP-06 innerhalb der bestehenden WE-Meilensteine.
AP-04 erlaubt den begrenzten Vergleich und die geprüfte Integration eines externen
Frontier-Kerns als Kandidatenlieferant; ein kompletter Fremdstack bleibt ausgeschlossen.
AP-06 ist nach ausdrücklichem Nutzerauftrag aktiv: zuerst geschlossene Gesamtsoftwareprüfung,
anschließend technisch bedingte Zielsystem-/Realabnahme im bestehenden LAB-1-Umfang.
**Seit 15.10.2026 (Nutzerentscheidung, MASTERPLAN-Nachtrag):** `self_healing` ist die
Hauptlinie; AP-06 ist eingefroren, erhalten und mit `self_healing:=false` umschaltbar.
Maßgeblich ist der aktuelle [Agentenauftrag](docs/wohnungserkundung/AGENTENAUFTRAG.md).
**Seit 09.11.2026 (Nutzerentscheidung):** Für die Hauptlinie gilt der Fahrplan in
MASTERPLAN §9 als roter Faden: je Realtest genau eine Verhaltensänderung, die nächste
Verbesserung parallel in der Simulation, eine Arbeitsliste oben im STATUS.
**Seit 19.11.2026 (Nutzerentscheidung):** Neben der Hauptlinie gibt es die
getrennte Entwicklungslinie „KI-Erkundung“ im Ordner `ki_erkundung/`
(MASTERPLAN §10): Eine KI auf dem vorhandenen KI-Rechner soll die Ziel- und
Suchwahl übernehmen. Die Hauptlinie, ihr STATUS und ihr Auftrag bleiben
unverändert und für den Roboter maßgeblich. Die KI-Linie ändert keine
bestehenden Pakete, Profile, Startdateien oder Werkzeuge, führt ihren Stand
nur in `ki_erkundung/STATUS.md` und erhält einen Roboterauftrag erst durch
ausdrückliche Übergabe des Projektinhabers; am Roboter läuft immer nur ein
Auftrag. Die Grenzen dieses Abschnitts (ein Navigationsbesitzer, kein
zusätzlicher Navigator/Supervisor, Schutzkette unverändert) gelten auch für
sie. Kamerabilder der Wohnung bleiben auf Jetson und KI-Rechner.
**Seit 19.11.2026 (spät, Nutzerentscheidung):** Die Hauptlinie ist geparkt
(kein Auftrag, keine Weiterentwicklung, alles bleibt erhalten); gearbeitet
wird an der KI-Erkundung. Für die Hauptlinie nichts starten, bauen oder
fahren, solange `docs/wohnungserkundung/AGENTENAUFTRAG.md` keinen Auftrag
nennt.
**Seit 02.12.2026 (Nutzerentscheidung nach Standortbestimmung):** Das
automatische Erkennen von Türen und das automatische Kartieren liegen auf
Eis. Die KI-Erkundung ist geparkt wie die Hauptlinie: kein Auftrag, keine
Weiterentwicklung, alles bleibt erhalten; für sie nichts starten, bauen
oder fahren, solange `ki_erkundung/AUFTRAG.md` keinen Auftrag nennt. Neu ist
die Handkartierung in der App (MASTERPLAN §11,
[docs/handkartierung/KONZEPT.md](docs/handkartierung/KONZEPT.md)): Entwurf
in Stufen K-0 bis K-6, jede Stufe mit eigenem Auftrag in
`docs/handkartierung/AUFTRAG.md`; der Mensch fährt, ein Kartierdienst
sendet nie Fahrbefehle. Handfahrt ohne Nahbereichssensoren mit direktem
Fahrbefehl an den Antrieb ist von LAB-1 nicht gedeckt, auch nicht im
Laborraum; sie braucht ab der ersten Fahrt eine eigene, festgehaltene
Freigabe mit Bereich und Bedingungen. Die Handkartierung ersetzt das
Produktziel aus MASTERPLAN §1 nicht und begründet keine WE-Abnahme.
**Seit 24.12.2026 (Nutzerentscheidung):** Handkartierung und Raumfahrt sind
eingefroren wie die beiden anderen Linien (KONZEPT 10.47, MASTERPLAN §11). Damit hat
derzeit keine Linie einen Auftrag zum Weiterentwickeln. K-7 (KONZEPT 10.48) war eine
einmalige Ausnahme in der Cloud; der Auftrag vom 25.12.2026 (10.49) bringt diesen Stand auf
den Roboter. S-2 und S-3a der OAK-Linie sind gemessen (27.12.2026); S-3a, Teil 3 (ohne
Antrieb) kommt vor K-7 und läuft nie gleichzeitig damit.
Aktueller Zugang, Grenzen und tatsächliche Nachweise stehen ausschließlich im STATUS;
fehlender Zugang sperrt nur die davon abhängige Arbeit.
Der Plan erhält einen schlanken metrischen
Erkundungskern im vorhandenen Explorer ohne verpflichtende Portal-/Regionsdaten.
Tür-/Raumsemantik ergänzt; gültige metrische Karte/Pose, Scope, tatsächliche
Durchfahrtsgeometrie und Schutzkette bleiben notwendig. Keine Dummy-Portale oder
künstlich gesunden Shadowzustände. Die Planübernahme allein belegt keine Software- oder Realabnahme; der aktuelle
Nachweisumfang steht im STATUS.

Bestehende Fähigkeiten und belegte Sensor-/Cancel-/HOLD-Korrekturen erhalten.
Ein Integrationsverantwortlicher, ein aktiver Kandidat, ein Navigationsbesitzer
und genau ein aktueller Auftrag. Keine dritte Gesamtsoftware, kein zusätzlicher
Navigator/Supervisor und kein pauschaler Rücksprung auf alte Branches. Die
metrischen und semantischen Anteile der vorhandenen WE-Meilensteine getrennt
führen; keine parallele P1–P5-Roadmap und kein rückwirkendes Gesamt-Grün.

Planversion, WE-Bezug, tatsächliche Istbasis, erwartetes Ergebnis, Nicht-Ziele,
Tests und Rückfall vor jedem Auftrag benennen. Abweichungen nicht stillschweigend
umsetzen. Nach jedem Auftrag Nachweise und genau einen nächsten Schritt im
STATUS fortschreiben. Historische Erfolge bleiben erhalten; sie autorisieren
keinen ungeprüften neuen Install. Neue Grundentscheidungen im Masterplan
versionieren, nicht durch weitere konkurrierende Chat-Prompts ersetzen.

Fachliche WE-Entscheidungen liegen in `docs/wohnungserkundung/STATUS.md`;
übergreifende Projektentscheidungen zusätzlich im PROJECT_MEMORY, tatsächliche
Jetson-Wirkung im ROBOT_TRANSFER. Keine parallelen aktuellen Statuskopien.
Main, HWT-Referenz, lokale Arbeit und ausgeführte Paketpräfixe unterscheiden.
Allgemeine/historische Übersichten oben und im Inventar bestimmen nicht den
aktuell gestarteten SLAM-/Antriebspfad.

Sicher stoppen und einen recoverbaren Auftrag erhalten sind verschiedene
Aufgaben. Recovery nicht durch Weglassen von Schutzprüfungen ersetzen.
Bestehende Sicherheitsregeln bleiben gültig. Dokumentation, Commit, Push und
Merge allein sind keine Geräte- oder Fahrfreigabe; die ausdrücklich hinterlegte
Nutzerfreigabe LAB-1 gilt dagegen im dort beschriebenen Laborumfang.
Auch der Masterplan ist keine Behauptung eines fertigen Kundenprodukts.

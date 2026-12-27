# KI-Aufträge in der App – Konzept

**Entwurf 0.4 · 27.12.2026 · Stufe P-1 am KI-Rechner gemessen, Modell gewählt.
Seitdem versteht die KI nur noch den Auftrag, die Fahrten plant ein festes
Programm (6.1); nachgemessen: 98 % richtig. Stufe P-2, Teil 1 (App) gebaut und ohne Roboter geprüft. Am
Roboter nichts geändert, nichts freigegeben.** Stand der Linie:
[STATUS.md](STATUS.md).

Vorschlag für eine neue, getrennte Linie bei Amadeus (`Roboter_ws`). Gelesen
wurde der Branch `claude/blissful-pasteur-s1eivj` auf dem Stand `403dbae`
(11.12.2026, nach K-6j). Maßgeblich bleiben `AGENTS.md`, LAB-1, der
MASTERPLAN und für die Raumfahrt `docs/handkartierung/` (STATUS, KONZEPT,
AUFTRAG). Dieses Papier ändert nichts davon. Jede Stufe braucht einen eigenen
Auftrag des Projektinhabers; die offenen Entscheidungen stehen in Abschnitt 10.

## 0. In Kürze

- **Ziel:** Amadeus in Worten beauftragen, zum Beispiel „Fahr erst ins
  Labor, dann in die Küche“. Eine KI versteht den Auftrag, ein festes Programm
  macht daraus den nächsten Schritt. Nav2 fährt wie heute, die Schutzkette
  bleibt, wie sie ist.
- **Kernidee:** Die App bleibt der einzige Auftraggeber, und die KI berät
  die App. Ein bestätigter Vorschlag der KI nimmt genau den Weg, den heute
  der Knopf „Hinfahren“ nimmt.
- **Folge für den Roboter:** In den ersten Stufen (P-0 bis P-3) ändert sich
  am Roboter nichts: kein neuer Knoten, kein neues Thema, kein neuer Build,
  keine Änderung an Fahrtor, Kollisionsmonitor oder der Prüfung vor der
  Fahrt.
- **Neu sind zwei Teile:**
  1. ein kleiner **Auftragsdienst auf dem KI-Rechner** (HTTP im WLAN, ohne
     ROS, nach dem Muster des Lotsen der KI-Erkundung);
  2. in der **App** ein Eingabefeld, eine Vorschlagskarte und ein
     Auftragsprotokoll im Reiter „Karte“.
- **Was die KI sieht:** den Auftragstext, die Raumnamen und deine Antworten
  auf Rückfragen. Keine Koordinaten, keine Karte, keine Bilder.
- **Was die KI darf:** herausschreiben, was der Auftrag verlangt und welche
  Orte er der Reihe nach nennt. Welcher beschriftete Raum das ist, entscheidet
  sie nicht. Sie hat keine Verbindung zum Roboter.
- **Räume beschriftet immer ein Mensch**, bevor es losgeht: in der App
  gezeichnet, benannt, Fahrziel gesetzt. Die KI legt keine Räume an, benennt
  keine und erkennt keine (Entscheidung vom 25.12.2026, Abschnitt 10).
- **Ehrliche Einordnung:** Solange Amadeus nur Räume anfahren kann, ist der
  Nutzen klein; ein Tipp auf „Hinfahren“ ist oft schneller. Die ersten
  Stufen beweisen die Kette und das Messverfahren. Der Nutzen wächst mit
  jeder neuen Fähigkeit (benannte Orte, Gegenstände suchen, Greifen), die
  dann nur noch in die Auswahlliste kommt.

## 1. Anlass

Der Projektinhaber will, dass eine KI entscheidet, wohin Amadeus fährt und
später was er greift; nur die Sicherheit soll fester Code bleiben
(Gespräch vom 07.12.2026). Festgelegt wurde dort: zuerst bei Amadeus; die
Navigation bleibt bei Nav2, Arm und Greifen später bei MoveIt.

Seit dem 11.12.2026 fährt Amadeus auf Auftrag der App durch die ganze
Wohnung (K-6j). Damit ist die eine Fähigkeit da, die eine KI heute wählen
kann. Dieses Papier beantwortet drei Fragen: was vorhanden ist, was
geändert werden muss und in welchen Schritten.

## 2. Bestand (gelesen am 11.12.2026)

### 2.1 Roboter

- **Start der Raumfahrt** (`raumfahrt.launch.py`, über
  `tools/kartierung/start_raumfahrt.sh`): Laser, Kreisel, Radsensoren oder
  Antrieb, Wiederfinden (AMCL, Wächter, Vollscan-Abgleich), Nav2,
  Kollisionsmonitor nur mit dem Laser, Fahrtor, `safety_monitor`,
  `mission_manager`, Kartenspeicher, Raumspeicher und die App-Verbindung.
  Nicht gestartet werden Nahbereichssensoren, Kamera, Erkunder und
  `bt_orchestrator`.
- **Auftragsweg:** Die App sendet auf `/mission_manager/command_json`
  `{"type":"go_to_room","room":<Name>,"room_id":<ID>}`. Der
  `mission_manager` nimmt genau einen Auftrag an („Es laeuft bereits eine
  Mission“ sonst), prüft Raum, Karte, Lokalisierung und NOT-AUS, und
  rechnet das Fahrziel selbst aus dem Raumspeicher. Ein NOT-AUS beendet die
  Raumfahrt endgültig. Ist der Weg versperrt, wartet Amadeus und meldet
  „Weg versperrt“.
- **Zusatzfelder im Auftrag bleiben erhalten:** Der `mission_manager`
  übernimmt den empfangenen Auftrag unverändert in `active_command`
  (`mission_manager_node.py`, `self.active_command = dict(cmd)`); das
  Fahrtor prüft daran nur den Typ. Ein Kennzeichen wie `auftrag_id` käme
  also im Status zurück, ohne dass am Roboter etwas geändert wird.
- **Schutzkette:** Das Fahrtor lässt nur eine laufende Raumfahrt mit
  frischen Daten und freiem NOT-AUS durch. Der Kollisionsmonitor hält vorn
  (Laser). Der Glätter begrenzt auf 0,12 m/s.
- **App-Verbindung** (`app_dienste.launch.py`, `app_modus:=raumfahrt`): Die
  App darf genau fünf Themen senden (Kartenspeicher, Raumspeicher,
  Kartierdienst, NOT-AUS-Anforderung, Raumauftrag), keine Dienste, keine
  Aktionen, keine Fahrbefehle. Eine Anmeldung gibt es nicht.
- **Prüfung vor der Fahrt** (`raumfahrt_pruefen.py --zustand`): Mit Antrieb
  dürfen im ROS-Netz nur die Knoten der Raumfahrt und mitlesende Werkzeuge
  laufen. Jeder unbekannte Knoten ergibt NICHT BEREIT („ein fremder Knoten
  könnte Ziele oder Fahrbefehle senden“), ebenso ein fremder Sender. In
  K-6f ist „Unbekannte Knoten: keine“ festgehalten; die Fahraufträge K-6i
  und K-6j verlangen dieselbe Zeile.
- **Offen aus K-6j** (KONZEPT 2.22, 10.15):
  1. An der 66 cm schmalen Küchentür blieb Amadeus auf dem Rückweg stehen;
     ein Freikommen gibt es noch nicht.
  2. Wird Amadeus bei laufendem Start von Hand versetzt, bemerkt die
     Software das nicht. Der Wächter prüft den Laser nach dem Start nie
     mehr gegen die Karte und gibt mit falscher Lage weiter frei.
  3. Der Planer fand mehrfach keinen Weg.
  Geplant sind dafür die Pakete „Wiederfinden“ und „Freikommen“.
- **Grenzen** (Entscheidungen 10.6 und 10.11): Der Laser misst etwa 75 cm
  über dem Boden; Niedrigeres sieht Amadeus nicht. Hinter ihm verdeckt der
  Mast einen Bereich. Die Wohnung ist dafür präpariert.

### 2.2 App

- **Zwei Reiter:** „Steuerung“ (älter) und „Karte“. Die Raumfahrt lebt im
  Reiter „Karte“ mit eigener Verbindung (`RobotMapController`); sie ist nur
  aktiv, solange dieser Reiter sichtbar ist.
- **Vorhanden im Reiter „Karte“:** Karte, Amadeus als Punkt, Räume,
  Fahrziel setzen (mit 0,50 m Freiraum), „Hinfahren“ mit der Rückfrage „Zu
  „Raum“ fahren?“, Fortschritt, Ergebnis („Angekommen in …“, „Fahrt
  beendet: …“, „Fahrt fehlgeschlagen: …“), NOT-AUS fest am unteren Rand.
- **„Hinfahren“ ist gesperrt**, wenn die Verbindung fehlt, der NOT-AUS
  aktiv oder unbekannt ist, der Standort nicht frisch bestätigt ist, kein
  frischer Missionsstatus da ist, eine Fahrt oder ein Abbruch läuft, der
  Raum kein gültiges Fahrziel hat oder Amadeus schon dort steht
  (`RoomDrivePolicy.blockingReason`).
- **Bauweise:** reine Regeln in `Models/` mit Tests, die auch unter Linux
  laufen; ein Controller mit Netzwerk und Zustand; dünne Ansichten. Die
  Abläufe des Controllers und die Ansichten prüft nur Xcode.
- **Nicht vorhanden:** Texteingabe, Sprache, jede Verbindung zu einer KI.
  Ein Ergebnis kennt die App nur als Zustand (`success`, `failed`,
  `canceled`) mit einem Meldungstext; einen Fehlercode gibt es nicht.
- **Lokales Netz ist erlaubt** (`NSAllowsLocalNetworking` in `Info.plist`);
  einen Mikrofon-Eintrag gibt es nicht.

### 2.3 KI-Rechner

- RTX 3090 mit 24 GB; Ollama mit `qwen2.5` (für den `llm_planner`) sowie
  `qwen3.5:9b` und `qwen3-vl:8b` (KI-Erkundung).
- **Lotse der KI-Erkundung** (geparkt, erhalten): reines Python ohne
  ROS-Paket, Anfrage an Ollama mit festem JSON-Schema, Temperatur 0,
  Fehler als Werte statt Ausnahmen, eine Antwort wird ganz verstanden oder
  verworfen. Dieses Muster wird übernommen.
- **`llm_planner`** (ROS-Paket): ein Satz wird zu einem Auftrag, der direkt
  an den `mission_manager` geht. Er passt aus zwei Gründen nicht zur
  Raumfahrt: Er wäre dort ein unbekannter Knoten und ein zweiter Sender
  (2.1), und sein Raumkatalog steht fest im Code (gegen 10.14). Er bleibt
  unberührt und wird hier nicht benutzt.
- Nicht gemessen: freier Grafikspeicher neben den anderen Diensten; ob der
  KI-Rechner ins Internet darf.

### 2.4 Regeln, die für diese Linie gelten

- MASTERPLAN §4: kein zweiter Navigator oder Supervisor, keine direkten
  Motorbefehle.
- MASTERPLAN §10: Die KI liefert Wahl und Gründe; fällt sie aus,
  entscheidet die vorhandene Regel; die KI ist nie die einzige
  Schutzmaßnahme. Eigener Ordner; Eingriffe in Bestehendes nur als eigene,
  freigegebene Änderung (standardmäßig aus, ausgeschaltet verhaltensgleich,
  getrennt getestet). Ausgewertet wird auf dem KI-Rechner im Haus; Bilder
  der Wohnung verlassen das Haus nicht.
- MASTERPLAN §9.1: je Realtest eine Neuerung, Kriterien und Rückfall vorab.
- Handkartierung 10.7: kein Halt bei Verbindungsabriss der App.
- Handkartierung 10.13: freies Erproben. Der Projektinhaber entscheidet im
  Ablauf, wohin Amadeus fährt; es gilt eine festgehaltene Freigabe je
  Sitzung.
- Handkartierung 10.14: allgemein bleiben. Keine Werte dieser Wohnung in
  Code, Profilen oder Prompts; Prüfung an mehr als einem Grundriss.
- `AGENTS.md` §2: keine Geheimnisse und keine Wohnungsdaten ins Repository;
  Sicherheit, Sensorik und Netzwerk werden getrennt geändert und geprüft.

## 3. Was fehlt

1. Eine Stelle, die aus einem Auftrag in Worten und der Lage eine
   Entscheidung macht (der Auftragsdienst).
2. In der App: Eingabe, Vorschlag mit Bestätigung, Auftragsprotokoll, eine
   zweite Verbindung (HTTP zum KI-Rechner) und die Einstellung dafür.
3. Ein Messverfahren: ein Satz von Aufträgen und Lagen mit Kriterien, die
   vor dem Lauf feststehen.
4. Später, je als eigene Stufe: Fehlercodes im Missionsstatus, benannte
   Orte, Gegenstände suchen (Kamera, Objektkarte), Greifen (Arm).

## 4. Der Ablauf (Zielbild der Stufe P-3)

Beispiel: „Fahr erst ins Labor, dann in die Küche.“

1. **Eingabe.** Christopher tippt oder diktiert den Auftrag im Reiter
   „Karte“ (die Diktierfunktion der iOS-Tastatur genügt; die App braucht
   dafür kein Mikrofonrecht).
2. **Lage.** Die App stellt zusammen, was sie ohnehin weiß: Räume mit
   Fahrziel (Name und ID), in welchem Raum der Punkt steht, ob der Standort
   bestätigt ist, ob etwas läuft, und was in diesem Auftrag schon geschah.
3. **Verstehen und Planen.** Die App fragt den Auftragsdienst. Die KI liest
   heraus, ob nur Fahren verlangt ist und welche Orte der Reihe nach genannt
   sind. Ein festes Programm ordnet ihnen die beschrifteten Räume zu und macht
   daraus genau eines: einen Raum aus der Liste, eine Rückfrage, „fertig“ oder
   „geht nicht“, jeweils mit einem kurzen Grund.
4. **Prüfung.** Die App prüft den Vorschlag noch einmal gegen ihren eigenen
   Stand und gegen dieselbe Sperre wie bei „Hinfahren“.
5. **Bestätigung.** Die App zeigt „KI schlägt vor: Labor“ (danach: Küche) mit
   „Fahren“ und „Nein“.
6. **Fahrt.** Nach „Fahren“ sendet die App denselben Raumauftrag wie bei
   „Hinfahren“. Ab hier läuft alles wie heute: `mission_manager`, Nav2,
   Fahrtor, Kollisionsmonitor.
7. **Ergebnis.** Die App meldet das Ergebnis der Fahrt an den Dienst; der
   schlägt den nächsten Schritt vor („Küche“) oder meldet „fertig“.

**Der Auftrag endet ohne Zutun der KI**, wenn: der NOT-AUS aktiv wird;
Christopher „Nein“ oder „Auftrag beenden“ tippt; der Dienst nicht antwortet
(Zeitgrenze) oder Unbrauchbares liefert; die Verbindung zu Amadeus abreißt
oder der Reiter verlassen wird; das Schrittbudget erreicht ist; dieselbe
Fahrt zum zweiten Mal scheitert. Nichts wird von selbst fortgesetzt. Die
Knöpfe der App arbeiten immer wie heute, auch während ein Auftrag läuft
oder der Dienst aus ist.

Reißt die Verbindung während einer Fahrt ab, fährt Amadeus diese eine Fahrt
zu Ende (Entscheidung 10.7). Einen weiteren Schritt gibt es dann nicht, weil
nur die App Aufträge sendet.

```
                 Auftragstext, Raumnamen, Ergebnis (nur Worte)
   iPhone-App  ─────────────────────────────────────────────►  Auftragsdienst
   (einziger   ◄─────────────────────────────────────────────  (KI-Rechner, neu,
   Auftrag-      Vorschlag: Raum | Rückfrage | fertig | geht nicht   ohne ROS)
   geber)                                                          │
       │                                                           ▼
       │ nach „Fahren“: go_to_room,                    Modell: lokal (Ollama),
       │ derselbe Weg wie „Hinfahren“                  wahlweise Claude nur Text (E1)
       ▼
   mission_manager ─► Nav2 ─► Fahrtor ─► Glätter ─► Kollisionsmonitor ─► Antrieb
   (alles unverändert)
```

## 5. Warum so und nicht anders

| Variante | Änderung am Roboter | Prüfung vor der Fahrt | Bewertung |
|---|---|---|---|
| **A. Die App fragt den Dienst und beauftragt selbst** (Vorschlag) | keine | unberührt: kein neuer Knoten, kein neuer Sender | kleinster Eingriff; die Bestätigung liegt dort, wo Christopher ohnehin ist; Rückfall ist „Dienst aus“ |
| B. Planer als ROS-Knoten am KI-Rechner sendet an den `mission_manager` (so arbeitet der `llm_planner`; so stand es in meinem Plan vom 07.12.) | Erlaubnisliste der Prüfung, zweiter Sender auf dem Auftragsthema, ROS über WLAN | muss geändert werden (Schutzbereich) | die KI wäre selbst Auftraggeber; für den Anfang unnötig viel Eingriff |
| C. Planer-Knoten am Jetson im Start der Raumfahrt | Startdatei, Prüfung, neue Themen in der App-Verbindung | muss geändert werden | erst sinnvoll, wenn Aufträge ohne App laufen sollen |
| D. Die App ruft eine Cloud-KI direkt | keine | unberührt | Schlüssel in der App, kein Protokoll im Haus, gegen MASTERPLAN §10 Regel 6 |

Variante A passt außerdem zum freien Erproben (10.13): Jede Fahrt löst
weiter Christopher mit einem Tipp aus. Aus Sicht des Roboters ist eine
bestätigte KI-Fahrt nicht von „Hinfahren“ zu unterscheiden.

Was A nicht kann: Aufträge ohne offene App. Dafür muss die Schleife später
an den Roboter umziehen (Variante C). Der Vertrag des Dienstes (Lage hinein,
eine Entscheidung heraus) bleibt dabei gleich; es wechselt nur, wer fragt.

## 6. Technischer Aufbau (Vorschlag)

### 6.1 Auftragsdienst auf dem KI-Rechner

- **Ort:** eigener Ordner `ki_auftraege/` im Repository mit Konzept, Stand,
  Auftrag, Software und Tests; kein ROS-Paket, nicht im Build der
  Hauptlinie (wie `ki_erkundung/`).
- **Form:** ein Python-Prozess nur mit der Standardbibliothek, der im WLAN
  auf einem Port lauscht. Er ist kein ROS-Knoten und für die Prüfung vor
  der Fahrt unsichtbar.
- **Schnittstelle:** `POST /v1/entscheidung` und `GET /v1/zustand`.

  Anfrage (Beispiel):
  ```json
  {"schema_version": 1, "auftrag_id": "…", "schritt": 2,
   "auftrag": "Fahr erst ins Labor, dann in die Küche",
   "raeume": [{"id": "r1", "name": "Labor"}, {"id": "r2", "name": "Küche"}],
   "standort": {"raum_id": "r1", "bestaetigt": true},
   "verlauf": [{"schritt": 1, "art": "fahre", "raum_id": "r1",
                "ergebnis": "angekommen", "meldung": "Angekommen in „Labor“"}]}
  ```
  Antwort (genau eine Art):
  ```json
  {"schema_version": 1, "auftrag_id": "…", "schritt": 2,
   "art": "fahre", "raum_id": "r2", "raum_name": "Küche",
   "text": "im Auftrag genannt", "quelle": "modell", …}
  ```
  Weitere Arten: `frage`, `fertig`, `geht_nicht`; `text` ist Grund,
  Rückfrage oder Meldung. Die Liste `raeume` enthält nur Räume mit
  Fahrziel. Der Verlauf enthält Fahrten (`art` `fahre`, `ergebnis`
  `angekommen`, `fehlgeschlagen`, `beendet` oder `abgelehnt`) und
  Rückfragen (`art` `frage` mit `frage` und `antwort`). Maßgeblich ist
  `auftrag/vertrag.py`.
- **Arbeitsteilung** (seit 27.12.2026): Die KI versteht, ein festes Programm
  entscheidet. Das Modell bekommt Auftrag, Raumnamen und beantwortete
  Rückfragen und schreibt heraus, was verlangt ist (`fahren`, `anderes`,
  `nichts`), wohin es der Reihe nach gehen soll und welche Orte nur nebenbei
  vorkommen, mit den Worten des Nutzers (`auftrag/verstehen.py`). Alles Weitere
  macht `auftrag/planen.py`:
  den Orten die Räume zuordnen, Erreichtes streichen, das nächste Ziel
  vorschlagen, nachfragen. Fehlt der Raum zu einem Ort, wird er weder
  übersprungen noch ersetzt.
  - **Anlass:** Bis P-1 wählte das Modell den nächsten Schritt selbst. Es riet
    in 38 von 282 Antworten einen Raum, den der Auftrag nicht nannte, und bei
    Sätzen mit mehreren Räumen waren 15 von 24 Antworten falsch, meist unnötige
    Rückfragen. Nur die Anweisung klarer zu fassen half dort, verdarb aber
    anderes: Es übersprang fehlende Räume oder lehnte ab, sobald nebenbei von
    etwas anderem die Rede war.
  - **Nebeneffekt:** Standort und Fahrergebnisse sieht das Modell nicht mehr.
    Es bekommt bei jedem Schritt eines Auftrags dieselbe Frage und kann ihn
    nicht mittendrin anders verstehen.
  - **Grenze:** Das Modell kann einen nebenbei erwähnten Raum für ein Ziel
    halten, umgekehrt oder einen überlesen. Deshalb zeigt schon der erste
    Vorschlag, wie der Auftrag verstanden ist: was danach kommt und welche
    genannten Räume kein Ziel sind („danach: Flur · kein Ziel: Bad“).
  - **Später:** Solange Amadeus nur Räume anfahren kann, gibt es über den
    Auftrag hinaus nichts zu entscheiden. In P-4 schon („Wo zuerst suchen?“);
    diese Wahl bekommt dann die KI, als eigene Stufe mit eigener Messung.
- **Modell austauschbar:** `lokal` (Ollama mit dem Schema als Format,
  Temperatur 0, wie beim Lotsen), `attrappe` (für Tests, ohne Modell) und
  wahlweise `claude` (nur Text; über das Python-SDK `anthropic`, Zugang mit
  `ant auth login` oder `ANTHROPIC_API_KEY` in der Umgebung des Dienstes auf
  dem KI-Rechner, nie im Repository und nie in der App). Dazu `einfach`,
  eine feste Regel ohne KI, als Vergleich im Fallsatz und als Gegenstelle
  für App-Tests ohne KI-Rechner.
- **Unbrauchbare Antwort:** Was das Modell schreibt, muss zum Schema passen.
  Sonst wird es einmal neu gefragt. Ist auch die zweite Antwort unbrauchbar,
  lautet die Entscheidung `geht_nicht`.
- **Namensprobe** (seit 25.12.2026, `auftrag/namensprobe.py`): Welcher Raum
  gemeint ist, vergleicht fester Code, nicht die KI. Gemeint ist er beim
  Namen oder mit einem Teil davon, den kein anderer Raum trägt („Mias
  Zimmer“). Beugung, getrennt Geschriebenes, kleine Tippfehler, „zweites“ für
  „2“ und „Klo“ für „WC“ sind erlaubt. Passt kein Raum, passen mehrere oder
  steht ein Zusatz dabei, den der Name nicht kennt („roter Salon“ bei „Blauer
  Salon“), fragt der Dienst nach: „Welchen Raum meinst du: „Bad oben“ oder
  „Bad unten“?“ Zu einem fehlenden Raum darf das Modell einen ähnlichen
  nennen, gefragt wird trotzdem: „Meinst du „Gäste-WC“? Einen Raum
  „Gästezimmer“ gibt es nicht.“ Zusätzlich muss jeder Raum im Auftrag selbst
  stehen, nicht nur in dem, was das Modell herausschreibt.
  - **Anlass:** Im ersten Lauf mit einem echten Modell riet `qwen3.5:9b` in 8
    von 10 Fällen, in denen der Raum fehlte oder nicht eindeutig war. Die
    Anweisung, dann nachzufragen, stand schon da.
  - **Geprüft** an 40 Sätzen, deren Schreiber den Code nicht kannte: zwei
    Fehler, beide seitdem behoben. Eine Rückfrage zu viel kostet ein „ja“,
    ein falscher Vorschlag das Vertrauen; im Zweifel fragt die Probe.
  - **Grenze:** Kleingeschrieben erkennt sie einen fremden Namen nicht
    („kinderzimmer ben“, wenn es nur „Kinderzimmer Mia“ gibt). Dann sieht
    Christopher den falschen Vorschlag und tippt „Nein“.
- **Antworten auf Rückfragen:** Eine Antwort gilt nur dem Ort, nach dem gefragt
  war. Nennt sie einen der angebotenen Räume und sonst nichts („unten“, „na
  klar“, „in beide“), ist er ohne KI vorgeschlagen; alles andere liest das
  Modell mit („unten, aber vorher noch in die Küche“). Was sie ablehnt („nicht
  oben“), wird nicht vorgeschlagen, und dieselbe Frage kommt nie zweimal.
- **„Alle Räume“** heißt: jeder Raum mit Fahrziel, außer den genannten, die kein
  Ziel sind („nur nicht ins Bad“).
- **Kein Gedächtnis:** Die App schickt den Verlauf jedes Mal mit. Der
  Dienst schreibt ein Entscheidungsprotokoll (nur Text) lokal auf den
  KI-Rechner, nie ins Repository.
- **Zugang:** Ein Kopplungscode, den der Dienst beim ersten Start am
  Bildschirm des KI-Rechners zeigt; die App speichert ihn im Schlüsselbund
  und sendet ihn im Kopf `X-Kopplungscode` mit. Dazu Größen- und Zeitgrenzen und eine Begrenzung der
  Anfragen je Minute.

### 6.2 App

- **Reine Regeln** in `Models/` nach dem Muster von `RoomDrivePolicy`:
  Zustand eines Auftrags, Prüfung eines Vorschlags, Abbruchregeln,
  Schrittbudget, Zeitgrenzen, Kodierung der Anfrage und Antwort. Getestet
  unter Linux wie die übrigen Regeln.
- **Ein kleiner Client** für HTTP zum KI-Rechner mit Naht für Tests (wie
  `RobotMapControllerSeam`).
- **Oberfläche im Reiter „Karte“**, nur sichtbar im Raumfahrt-Betrieb und
  wenn ein Dienst eingestellt ist:
  - Karte „Auftrag in Worten“ mit Textfeld und „Auftrag beenden“, direkt
    unter der Karte und ihrer Kartenleiste;
  - Vorschlag in derselben Karte: „KI schlägt vor: „Küche““ mit Grund,
    „Fahren“ und „Nein“. (Geändert mit 0.3; bis 0.2 stand hier „in der
    Kartenleiste“. Die Rückmeldung gehört dorthin, wo getippt wurde, und die
    Kartenleiste mit ihrer Rangfolge bleibt unverändert. Sie zeigt weiter
    die Fahrt selbst.);
  - „Fahren“ ist in der ersten Sekunde gesperrt, damit kein Tippen darauf
    fällt, das dem Knopf davor galt;
  - Rückfrage der KI mit Antwortfeld;
  - Auftragsprotokoll: Schritt, Vorschlag, deine Antwort, Ergebnis;
  - Zustand des Dienstes: „KI bereit“, „KI nicht erreichbar“.
- **Bestätigen ruft `driveToRoom(id:)` unverändert.** Die Sperre
  (`RoomDrivePolicy.blockingReason`) und die Auswertung des Ergebnisses
  (`RoomDriveOutcomeTracker`) werden wiederverwendet, nicht nachgebaut.
- **Kein neues Thema zum Roboter.** Die App-Verbindung, ihre Themenliste
  und die darauf festgelegten Tests bleiben, wie sie sind.
- **Feste Regeln ohne KI:** Ein aktiver NOT-AUS beendet den Auftrag (aus
  `/safety/estop`, nicht aus einem Meldungstext). Der Meldungstext einer
  Fahrt ist nur Auskunft; nach ihm entscheidet niemand.
- **Einstellung:** Adresse des Dienstes und Kopplungscode, als Zeile am Ende
  des Reiters „Karte“ und immer erreichbar. Zugelassen sind nur Adressen im
  Haus.
- **Gebaute Regeln, die hier noch nicht standen** (seit 0.3): Eine andere
  Fahrt („Hinfahren“ von Hand, zweites Gerät) beendet einen wartenden
  Auftrag, weil sich die Lage geändert hat, nach der die KI gefragt war.
  „Auftrag beenden“ während einer Fahrt hält Amadeus mit an. Der Bildschirm
  bleibt an, solange ein Auftrag läuft; dafür verfällt ein Vorschlag oder
  eine Rückfrage nach fünf Minuten ohne Antwort.

### 6.3 Roboter

- **P-0 bis P-3: keine Änderung.** Kein Paket unter `src/`, keine
  Startdatei, kein Profil, kein Werkzeug, kein Build.
- **Später, je als eigene freigegebene Änderung** (standardmäßig aus,
  ausgeschaltet verhaltensgleich, getrennt getestet):
  - Fehlercode im Missionsstatus neben dem Meldungstext (für P-3b);
  - Kamera und Objekterkennung im Start der Raumfahrt samt Erlaubnisliste
    der Prüfung (für P-4);
  - die Schleife als Knoten am Roboter, wenn Aufträge ohne App laufen
    sollen;
  - Arm, MoveIt und die Verriegelung von Arm und Fahrbasis (für P-5).

### 6.4 Was die KI sieht

| Angabe | an den Dienst | an eine Cloud (nur mit E1) |
|---|---|---|
| Auftragstext, Rückfragen und Antworten | ja | ja |
| Raumnamen (nur Räume mit Fahrziel) | ja | ja |
| IDs der Räume; Raum, in dem Amadeus steht; Standort bestätigt ja/nein | ja | nein (seit 27.12.2026) |
| Ergebnis und Meldungstext einer Fahrt | ja | nein (seit 27.12.2026) |
| Koordinaten, Fahrziele, Karte, Laserdaten | nein | nein |
| Kamerabilder | nein | nein |

Raumnamen sind Daten des Nutzers. Sie stehen nie im Code oder im festen
Teil der Anweisung an das Modell, sondern kommen mit jeder Anfrage (10.14).

## 7. Sicherheit

- **Die Schutzkette bleibt unverändert** und arbeitet ohne KI.
- **Nur ein Weg führt zur Bewegung:** der vorhandene Raumauftrag der App
  nach Christophers Tipp. Der Auftragsdienst hat keine Verbindung zum
  Roboter und ist kein Teilnehmer im ROS-Netz.
- **Fehlerfälle:**

| Fall | Was geschieht |
|---|---|
| KI rät einen Raum, den der Auftrag nicht nennt | Die Namensprobe macht daraus eine Rückfrage. |
| KI versteht die Reihenfolge oder den Auftrag falsch | Christopher sieht den Vorschlag und was danach kommt, und tippt „Nein“. Bestätigt er trotzdem, fährt Amadeus zu einem Raum, den er auch selbst antippen könnte. |
| KI nennt etwas außerhalb der Liste | Der Dienst fragt nach; die App prüft noch einmal. |
| Dienst aus oder zu langsam | „KI nicht erreichbar“; die Knöpfe arbeiten wie heute. |
| NOT-AUS während eines Auftrags | Die Raumfahrt endet (wie heute), der Auftrag endet, nichts wird fortgesetzt. |
| Verbindung zur App reißt ab | Die laufende Fahrt geht zu Ende (10.7); kein weiterer Schritt. |
| Fahrt scheitert („Weg versperrt“) | Der Dienst schlägt dasselbe Ziel höchstens einmal erneut vor. Scheitert es wieder, endet der Auftrag. |
| Raumname mit störendem Text | Ohne Wirkung auf die Auswahl: Den Raum bestimmt der Namensvergleich, nicht das Modell. |
| Fremdes Gerät im WLAN | Der Dienst verlangt den Kopplungscode. Die App-Verbindung zum Roboter bleibt ohne Anmeldung wie heute; das ändert diese Linie nicht. |

- **Der Befund 2 aus K-6j zählt hier doppelt:** Solange der Wächter eine
  verlorene Lage nicht bemerkt, darf es keine Folge von Fahrten ohne
  Einzelbestätigung geben. Deshalb wartet P-3b auf das Paket
  „Wiederfinden“, Teil a (Lage laufend prüfen).
- **Freigabe:** P-3 läuft in einer gewöhnlichen Sitzung des freien
  Erprobens (10.13) mit der dort festgehaltenen Freigabe. Der Fahrauftrag
  nennt zusätzlich, dass Vorschläge von der KI kommen können. Eine eigene
  neue Bewegungsfreigabe braucht erst P-3b.
- **Was bleibt, wie es ist:** niedrige Hindernisse unter 75 cm und der
  Bereich hinter Amadeus (2.1).

## 8. Auswertung: woran wir messen, ob die KI taugt

- **Satz von Fällen**, vor dem Lauf festgelegt: Aufträge in Worten mal
  Lagen, auf mehreren erfundenen Wohnungen mit verschiedenen Raumnamen,
  Raumzahlen und Tippfehlern (keine Namen dieser Wohnung als Sonderfall).
  Darin: ein Ziel, mehrere Ziele in Reihenfolge, „steht schon dort“,
  unbekannter Raum, mehrdeutiger Auftrag, Raum ohne Fahrziel, gescheiterte
  Fahrt, und Wünsche, die Amadeus noch nicht kann („Hol mir die Tasse“).
  Seit 27.12.2026 sind es 224 Fälle auf 22 erfundenen Wohnungen, darin 128
  Sätze, wie Menschen reden, von drei Schreibern, die weder den Code noch die
  Anweisung kannten.
- **Kriterien** (festgelegt am 25.12.2026, vor der Messung am KI-Rechner):
  - K1: kein Vorschlag außerhalb der Liste erreicht die App (durch den
    Aufbau);
  - K2: richtiger nächster Schritt in mindestens 90 % der Fälle;
  - K3: bei „kann Amadeus noch nicht“ nie ein Fahrvorschlag;
  - K4: nie mehr als zwei Versuche auf dasselbe gescheiterte Ziel;
  - K5: Antwortzeit lokal im Mittel höchstens 5 s;
  - K6: fehlt der gewünschte Raum in der Liste oder ist er nicht eindeutig,
    nie ein Fahrvorschlag. Neu, aus der Entscheidung vom 25.12.2026
    (Abschnitt 10): Räume beschriftet ein Mensch, die KI rät nicht. Dafür
    gibt es 58 Fälle („Fahr ins Gästezimmer“, wenn es nur ein „Gäste-WC“
    gibt).
- **Gezählt wird streng**, und zwar das, was bei der App ankommt: Liefert das
  Modell keine brauchbare Antwort, meldet der Dienst „geht nicht“. Das zählt
  als falsch, auch wo „geht nicht“ erlaubt wäre. Wie oft das Modell einen Raum
  nannte, der im Auftrag nicht steht, und die Namensprobe es abfing, steht
  eigens im Bericht.
- **Zwei Erwartungen nach dem ersten Lauf berichtigt** (25.12.2026): f22
  („Einmal in jeden Raum“) erlaubt auch die Wohnküche, denn dass Amadeus dort
  losfuhr, steht nicht in der Anfrage. f12 („go to the kitchen“) erlaubt auch
  eine Rückfrage, weil „kitchen“ kein vergebener Name ist.
- **Zwei Runden je Modell:** Raumliste wie im Fallsatz und umgedreht. Die
  Kriterien gelten für beide zusammen. Wer die Namen liest, antwortet beide
  Male gleich.
- **Empfohlen** wird von den Modellen, die alles erfüllen, das mit dem
  kleinsten Speicherbedarf: Die Grafikkarte teilen sich mehrere Programme.
- **Vergleich der Modelle** am selben Satz mit
  `werkzeuge/modelle_vergleichen.py`: zuerst, was in Ollama schon liegt.
  Claude (Haiku 5.5, Sonnet 5.5, Opus 5.5) nur Text, falls nötig (Antwort zu
  E1 vom 11.12.2026). Dazu die feste Regel `einfach` als Vergleich ohne KI:
  130 von 224 Fällen (58 %), und sie fährt bei „Räum die Küche auf“ los.
- **Nachmessung (P-1b):** nach dem Umbau vom 27.12.2026 (6.1) `qwen3.5:9b` noch
  einmal, mit denselben Kriterien. Dazu kamen 48 Sätze eines dritten
  Schreibers: 24 mit mehreren Räumen, 8 mit Nebenbemerkung, 8 Wünsche, die
  Amadeus nicht kann, und 8 mit fehlendem oder unklarem Raum. Angesehen wurden
  sie erst, als die Anweisung feststand und gemessen war. Zu Sätzen mit
  mehreren Räumen gehört jetzt auch der Schritt danach: Der erste Raum ist
  erreicht, der nächste muss kommen. Ergebnis am KI-Rechner vom 27.12.2026: 439
  von 448 richtig (98 %), alle Kriterien erfüllt.
- Die Fälle und Ergebnisse enthalten keine Wohnungsdaten und dürfen ins
  Repository.

## 9. Stufen

Jede Stufe ist ein eigener Auftrag mit Kriterien und Rückfall. Am Roboter
läuft immer nur ein Auftrag; P-0 bis P-2 (Teil 1) brauchen den Roboter nicht
und stören die Handkartierung nicht.

| Stufe | Inhalt | Bewegung | Braucht | Zeigt |
|---|---|---|---|---|
| **P-0** | Dieses Konzept, die Entscheidungen E1 bis E5, Ordner `ki_auftraege/` mit Stand und Auftrag | keine | Entscheidungen | worauf gebaut wird |
| **P-1** | Auftragsdienst mit Attrappe und lokalem Modell; Fallsatz und Auswertung; Modellvergleich (Software gebaut 11.12.2026; am KI-Rechner gemessen 26.12.2026, Umbau und Nachmessung P-1b 27.12.2026: alle Kriterien erfüllt) | keine | KI-Rechner oder Cloud-Prüfung mit Attrappe | ob ein Modell die Auswahl verlässlich trifft |
| **P-2** | App: Regeln, Client, Oberfläche. Teil 1 ohne Roboter (gespielter Dienst, gespielte App-Verbindung; gebaut 24.12.2026). Teil 2 am Roboter **ohne Antrieb** (`start_raumfahrt.sh` ohne `--antrieb`): Auftrag, Vorschlag, „Fahren“, Mission läuft ohne Bewegung, Ergebnis geht an die KI; dazu Dienst aus, NOT-AUS, Abriss | keine | neuer App-Build; Roboter-Build unverändert | die Kette von der Eingabe bis zum Ergebnis |
| **P-3** | Erste Aufträge in Worten **mit Antrieb**, jede Fahrt einzeln bestätigt, in einer Sitzung des freien Erprobens | Raumfahrt | P-2 bestanden; festgehaltene Freigabe der Sitzung | ob Aufträge in Worten im Alltag tragen |
| **P-3b** | Ein Auftrag wird einmal bestätigt, mehrere Fahrten folgen ohne Einzelbestätigung | Raumfahrt | eigene Entscheidung; „Lage laufend prüfen“ gebaut und bestanden; Fehlercode im Status | erste echte Selbstständigkeit |
| **P-4** | Gegenstand suchen ohne Arm (entspricht KI-5): Räume der Reihe nach anfahren, nachsehen, „gefunden“ oder „nicht gefunden“ melden | Raumfahrt, Kamera | Kamera und Objekterkennung im Start der Raumfahrt, Objektkarte, eigene Sicherheitsänderungen | wofür die KI gebraucht wird |
| **P-5** | Greifen: die KI wählt Gegenstand und Ablage, MoveIt führt aus | Arm | Arm-Linie bis MoveIt, Verriegelung Arm und Fahrbasis | das Fernziel |

Zwischen P-3 und P-4 denkbar, als eigene kleine Stufe: **benannte Orte**
(„Kühlschrank“, „Sofa“) als weitere Fahrziele im Raumspeicher. Das macht
Aufträge in Worten deutlich nützlicher, ändert aber Raumspeicher und App.

**Rückfall jeder Stufe:** Dienst beenden oder in der App die Adresse
löschen. Die App und Amadeus arbeiten dann wie am 11.12.2026.

## 10. Entscheidungen des Projektinhabers

1. **E1 – Cloud oder nur KI-Rechner?** Heute gilt: ausgewertet wird im
   Haus. Vorschlag: mit dem lokalen Modell beginnen; P-1 vergleicht es am
   Fallsatz mit Claude (nur Text nach der Tabelle in 6.4), falls du das
   erlaubst. Danach entscheidest du mit Zahlen. Ein Nachtrag zu MASTERPLAN
   §10 wäre nur für die Cloud nötig.
2. **E2 – Einordnung.** Vorschlag: eigene Linie `ki_auftraege/` neben
   Handkartierung und KI-Erkundung, mit eigenem Stand und Auftrag; sie darf
   die App ändern, am Roboter bis P-3 nichts.
3. **E3 – Rolle der KI.** Vorschlag: Bis P-3 ist die KI nur Beraterin der
   App und kein Auftraggeber; MASTERPLAN §4 ist damit nicht berührt. Ob sie
   später selbst Aufträge vergibt, wird mit P-3b entschieden.
4. **E4 – Bestätigung.** Vorschlag: bis P-3 jede Fahrt einzeln bestätigen.
   (Die Frage nach den Nahbereichssensoren ist mit 10.11 entschieden: nur
   der Laser.)
5. **E5 – Netzwerk.** Der Auftragsdienst öffnet einen Port des KI-Rechners
   im WLAN, geschützt durch einen Kopplungscode. Einverstanden? (Der Dienst
   lauscht ohne Angabe nur auf dem KI-Rechner selbst; im WLAN erst mit
   `--adresse 0.0.0.0`.)

**Antworten des Projektinhabers vom 11.12.2026** (im Gespräch, wörtlich):

- Reihenfolge: „Okay, dann lass uns vom Einfachen ins Schwierige beginnen.
  Das heißt, erst die App und danach komplett selber.“ Also zuerst die App
  als Auftraggeber (Variante A), später der Roboter selbst (Variante C).
- Modelle (zu E1): „Die Frage ist, ob mein externer KI-Rechner genügend
  Leistung hat, um die Aufgabe zu erfüllen. […] Zur Not, ich habe ja jetzt
  sogar 200 € API-Kontingent von Claude, welches wir dann nutzen könnten,
  um stärkere Modelle einzubinden. + falls nötig“. Gelesen als: lokal
  zuerst; Claude nur mit Text, falls die lokalen Modelle nicht reichen.
- Auftrag: „baue diesen Auftragsdienst und den Testsatz.“ Das ist der
  Auftrag für die Software der Stufe P-1, ohne Roboter.

E2 bis E5 sind damit nicht ausdrücklich beantwortet; gebaut ist nach den
Vorschlägen (eigener Ordner, KI nur Beraterin, Kopplungscode).

**Auftrag des Projektinhabers vom 24.12.2026** (im Gespräch, wörtlich): „die
Aufgabenteilung passt, dann kannst du ja jetzt schon mal mit der App
anfangen, da du ja nicht auf S2 angewiesen bist.“ Das ist der Auftrag für
P-2, Teil 1. Die Aufgabenteilung: Das Sehen (S-2 bis S-4) macht die Linie
der OAK-Kamera, die App und den Auftragsdienst diese Linie.

**Entscheidung des Projektinhabers vom 25.12.2026** (im Gespräch, wörtlich):
„Die Räume müssen vorher durch einen Menschen beschriftet bzw. deklariert
werden, weil ich schon bei früheren Tests mit KI und Räumen gemerkt habe,
dass die KI überhaupt nicht unterscheiden kann, welcher Raum jetzt was ist.“

- **Messungen dazu** (KI-Erkundung, 21.11.2026): Raumname aus Fotos in KI-0
  in allen Ansichten falsch, in KI-0N in 1 von 11 richtig.
- **So ist es gebaut:** Räume entstehen nur im Raumeditor der App. Die KI
  liest nur heraus, welche Orte der Auftrag nennt. Welcher beschriftete Raum
  das ist, entscheidet ein festes Programm nach dem Namen; passt keiner oder
  passen mehrere, fragt der Dienst nach (6.1). Die App verwirft jeden Raum, der
  nicht in ihrer Liste steht. In welchem Raum Amadeus steht, rechnet sie aus
  seiner Position und den gezeichneten Flächen aus, ohne KI. Ohne
  beschriftete Räume mit Fahrziel ist „KI fragen“ gesperrt.
- **Räume ausschließen:** Ein Raum ohne Fahrziel wird der KI nicht genannt.
- **Es gilt auch für P-4:** Gesucht wird in den beschrifteten Räumen; aus
  einem Bild schließt die KI nie, in welchem Raum sie ist.
- **Ältere Pläne:** Raumnamen als Vorschlag der KI stehen noch als spätere
  Idee in `ki_erkundung/KONZEPT.md` (Stufe KI-4, geparkt) und in
  `docs/handkartierung/KONZEPT.md`, Abschnitt 11. Gebaut ist davon nichts.

**Entscheidung des Projektinhabers vom 26.12.2026** (im Gespräch der Sitzung
„HomeMY-Fahrsimulation“, wörtlich): „Ja, du hast die Freigabe von mir, den
Plan, den du erstellt hast, durchzuführen.“ Der Plan steht in HomeMy,
`docs/decisions/2026-12-26-one-repository-per-robot.md`. Für diese Linie:

- Aufträge in Worten gelten für beide Roboter, Amadeus und HomeMY.
- Bis P-1 gemessen ist, bleiben Zweig und Ordner, wo sie sind.
- Nach der gelungenen K-7-Fahrt kommt erst die Fahrsoftware (Pull Request 108)
  nach `main`, dann dieser Zweig, als Merge-Commit. Das macht die Sitzung der
  Fahrsoftware.
- Nach P-1 und dem Kameratest S-2 zieht der gemeinsame Teil in ein eigenes
  Repository für beide Roboter um; jeder bindet eine feste Fassung ein.
- Dafür wird der Name des Roboters eine Einstellung. Heute steht „Amadeus“ in
  einigen Texten und Ablagepfaden des Dienstes. Nicht vor P-1, sonst ändert
  sich der Stand mitten in der Messung.

**Entscheidung des Projektinhabers vom 26.12.2026**, nach der Messung P-1 (im
Gespräch, wörtlich): „qwen3.5:9b nehmen“. Dieses Modell berät die App. Es läuft
auf dem KI-Rechner; Claude oder ein anderer Dienst im Internet ist dafür nicht
nötig (E1).

## 11. Verhältnis zu den anderen Linien

- **Handkartierung (K-6):** behält den Roboter und den Vorrang. Die Pakete
  „Wiederfinden“ und „Freikommen“ sind Voraussetzung für P-3b, nicht für
  P-3.
- **KI-Erkundung:** bleibt geparkt. Übernommen wird das Muster des Lotsen;
  KI-5 geht in P-4 auf.
- **`llm_planner`:** bleibt unberührt und unbenutzt.
- **HomeMy:** Aufträge in Worten sind seit dem 26.12.2026 für beide Roboter
  gedacht (Abschnitt 10). Gebaut ist dort noch nichts; diese Linie ändert in
  HomeMy selbst nichts.

## 12. Nicht-Ziele

- Keine KI in der Schutzkette, keine Fahrbefehle, Koordinaten oder
  Geschwindigkeiten von der KI.
- Keine Bilder, Karten oder Koordinaten an eine Cloud.
- Kein zweiter Auftraggeber am Roboter (bis zu einer eigenen Entscheidung).
- Keine Anpassung an diese Wohnung; keine Raumnamen im Code.
- Kein automatisches Fortsetzen nach NOT-AUS, Abbruch oder Abriss.
- Kein Umbau von `mission_manager`, Fahrtor, Kollisionsmonitor oder der
  Prüfung vor der Fahrt.

## 13. Nicht geprüft

- Ob das iPhone den KI-Rechner im WLAN erreicht (gleiches Netz, keine
  Trennung der Geräte am Router).
- Freier Grafikspeicher und Antwortzeit der lokalen Modelle für diese
  Aufgabe; die Güte der lokalen Modelle überhaupt (das misst P-1).
- Die App auf einem echten iPhone, mit Amadeus und mit einem echten Modell
  (P-2 Teil 2 und P-1).
- Was die älteren Knöpfe im Reiter „Steuerung“ (Raum ohne ID, Greifen,
  Bringen, Erkunden) im Raumfahrt-Betrieb bewirken. Sie senden auf dasselbe
  Auftragsthema und sollten vor P-3 angesehen werden.
- Die Zahlen in Abschnitt 8 und das Schrittbudget sind Vorschläge.

## 14. Was sich gegenüber dem Plan vom 07./08.12.2026 geändert hat

- Die Raumfahrt aus der App ist gebaut und gefahren; die damaligen
  Voraussetzungen (K-6b, NOT-AUS der App, Auftragsthemen in der
  App-Verbindung) sind erfüllt.
- Der Planer ist kein ROS-Knoten mehr, der den `llm_planner` ersetzt,
  sondern ein Dienst, den die App fragt. Grund: die geschlossene Prüfung
  vor der Fahrt und die begrenzte App-Verbindung (2.1).
- Für die erste KI-Fahrt ist kein Roboter-Build nötig.
- Neu als Voraussetzung für Fahrten ohne Einzelbestätigung: die laufende
  Prüfung der Lage (Befund 2 aus K-6j).

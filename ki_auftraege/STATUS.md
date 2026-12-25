# KI-Aufträge – Stand

Einziger Stand dieser Linie. Konzept: [KONZEPT.md](KONZEPT.md) (Entwurf 0.3).

## Nächster Schritt

Zwei Dinge, unabhängig voneinander, beide ohne Roboter:

1. **Neue App aufs iPhone** (Branch `claude/ki-auftraege`) und
   ausprobieren. Ohne Roboter geht das mit dem Mac als Gegenstelle:
   [README der App](../ios/Robotersteuerung/README.md), Abschnitt
   „Raumfahrt und „Auftrag in Worten“ ohne Roboter“.
2. **P-1 am KI-Rechner:** `ollama list` und `nvidia-smi` ansehen, dann den
   Fallsatz mit den vorhandenen lokalen Modellen auswerten (Befehle in der
   [README](README.md), Abschnitt „Auf dem KI-Rechner“). Danach entscheidet
   Christopher mit Zahlen, ob ein lokales Modell reicht oder Claude (nur
   Text) dazukommt.

Danach **P-2, Teil 2**: dieselbe Kette am Roboter ohne Antrieb (KONZEPT 9).
Das braucht einen eigenen Auftrag; am Roboter läuft immer nur einer.

## 25.12.2026: Entscheidung – Räume beschriftet immer ein Mensch

Die KI legt keine Räume an, benennt keine und erkennt keine (Wortlaut und
Messungen in KONZEPT 10). So war es schon gebaut; am Code ist nichts geändert.

## 24.12.2026: App-Teil „Auftrag in Worten“ gebaut (P-2, Teil 1)

Auftrag des Projektinhabers im Gespräch: „die Aufgabenteilung passt, dann
kannst du ja jetzt schon mal mit der App anfangen, da du ja nicht auf S2
angewiesen bist.“ Grundlage ist die Hauptlinie vom selben Tag (`6f782f06`).

**Gebaut** (Beschreibung in der
[README der App](../ios/Robotersteuerung/README.md), Abschnitt „Auftrag in
Worten“):

- Karte „Auftrag in Worten“ im Reiter „Karte“: Auftrag, Vorschlag mit
  „Fahren“ und „Nein“, Rückfrage, Protokoll, Zustand der KI, Einrichten.
- „Fahren“ ruft das vorhandene `driveToRoom(id:)` mit allen Sperren von
  „Hinfahren“ auf. An Amadeus geht kein neuer Befehl und kein neues Thema.
- Die Abbruchregeln aus KONZEPT 4 als reiner Ablauf ohne Oberfläche, dazu:
  Eine andere Fahrt beendet einen wartenden Auftrag, und ein Vorschlag
  verfällt nach fünf Minuten ohne Antwort.
- Der Auftragsdienst zeigt beim Start Adresse und Kopplungscode so, wie sie
  in die App gehören.
- Gegenstellen zum Ausprobieren ohne Roboter: der rosbridge-Simulator mit
  `--raumfahrt` und `mit_auftragsdienst.py`.

**Abweichung vom Konzept 0.2:** Der Vorschlag steht in der Karte „Auftrag in
Worten“ und nicht in der Kartenleiste (Grund in KONZEPT 6.2).

**Geprüft** (24./25.12.2026, alles ohne Roboter, ohne iPhone und ohne
KI-Modell):

- **Regeln:** 67 neue Tests. Darunter der ganze Ablauf mit dem echten
  Karten-Controller der App, die App gegen den echten Auftragsdienst (feste
  Regel) und gemeinsame Beispiele, an denen App und Dienst denselben Vertrag
  prüfen.
- **34 absichtlich eingebaute Fehler** (NOT-AUS beendet nicht, „Fahren“ ohne
  Sperre, falscher Raum, Abbruch geht verloren, …): Jeden hat mindestens ein
  Test bemerkt.
- **Zufällige Bedienung** gegen einen gespielten Roboter mit Funklöchern,
  NOT-AUS und scheiternden Fahrten: In 40 Läufen kamen auf 400 Mal Tippen auf
  „Fahren“ oder „Hinfahren“ genau 400 Raumaufträge an, auf 187 Mal Abbrechen
  genau 187 Abbrüche, und kein Auftrag blieb hängen.
- **Im iPhone-Simulator** (GitHub-Lauf 51713443795, Stand `0ebb8d27`): alle
  214 App-Tests bestanden, mit iOS 26.5 (Xcode 26.6) und mit iOS 18.5. Mit
  iOS 26.5 bedient ein Test dazu die echte Oberfläche, Tipp für Tipp, in vier
  Abläufen: Auftrag mit zwei Räumen, Rückfrage und „Nein“, NOT-AUS während
  der Fahrt, Reiter und App verlassen. Beim gespielten Amadeus kamen genau
  die drei Raumaufträge an, die getippt wurden. Dabei gefunden und behoben:
  Beim Tippen lag „KI fragen“ verdeckt hinter dem NOT-AUS.
- **Unabhängige Gegenprüfung** (zweiter Agent, nur mit dem Code): kein Weg,
  auf dem Amadeus ohne Tippen, doppelt oder nach dem Ende fährt. Acht andere
  Befunde, sieben behoben. Der wichtigste: War „Fahrt abbrechen“ nicht
  angekommen, hielt „Auftrag beenden“ Amadeus nicht an, behauptete es aber.

**Bekannte Grenze** (nicht behoben, fährt nichts): Tippt man „Fahrt
abbrechen“ genau im Augenblick der Ankunft, kann die KI noch einmal gefragt
werden, und es erscheint noch ein Vorschlag.

**Nicht geprüft:**

- Kein echtes iPhone, kein KI-Rechner, kein Roboter, kein KI-Modell. Im
  Simulator antwortete die feste Regel `einfach`.
- Die Oberfläche bedient der Test nur mit iOS 26. Für iOS 18 gab es nur
  einen Intel-Mac, und der ist dafür zu träge: Die App verarbeitet die
  Bestätigung einer Fahrt dort nicht in den 2,5 s, die sie wartet. Sie sagt
  es dann auch so.
- Ob das iPhone den KI-Rechner im WLAN erreicht (Firewall, Port 8765).
- Ein Mensch hatte die App noch nicht in der Hand; auch Diktieren, große
  Schrift und VoiceOver sind offen.

**Am Roboter:** nichts geändert, nichts gestartet; nichts unter `src/` oder
`tools/` berührt.

**Rückfall:** in der App „KI-Rechner entfernen“, dann verhält sie sich wie
vorher (neu bleibt nur die Zeile zum Einrichten). Oder die App wieder von der
Hauptlinie bauen.

## 11.12.2026: Auftragsdienst und Fallsatz gebaut (P-1, Software)

Auftrag des Projektinhabers im Gespräch: „baue diesen Auftragsdienst und den
Testsatz.“ Davor: „erst die App und danach komplett selber“; lokal zuerst,
Claude „falls nötig“ (KONZEPT 10).

**Gebaut** (Branch `claude/ki-auftraege`, abgezweigt von
`claude/blissful-pasteur-s1eivj` auf `3149d3d`):

- `auftragsdienst.py`: HTTP-Dienst ohne ROS. Kopplungscode bei jeder
  Anfrage, eine Entscheidung zur Zeit, höchstens 30 Anfragen je Minute,
  Anfrage höchstens 32 KiB, Protokoll nur auf dem KI-Rechner. Lauscht ohne
  Angabe nur auf 127.0.0.1.
- `auftrag/`: Vertrag (Anfrage, Entscheidung, Grenzen), Anweisung an das
  Modell (fester Teil ohne Raumnamen; Räume als R1, R2, …), Modelle
  `lokal` (Ollama, Schema als `format`, Temperatur 0), `claude` (SDK
  `anthropic`, strukturierte Ausgabe, Aufwand `low`, Rückfall bei Ablehnung
  für Opus 5.5 und Sonnet 5.5), `einfach` (feste Regel ohne KI), Entscheider.
- Feste Regeln ohne KI: Nach Abbruch oder NOT-AUS (`beendet`) endet der
  Auftrag, nach „Nein“ (`abgelehnt`) ebenso; Schrittbudget 6; höchstens 2
  Rückfragen; kein Vorschlag in den Raum, in dem Amadeus bestätigt steht;
  kein dritter Versuch auf ein zweimal gescheitertes Ziel. Eine ungültige
  Antwort wird genau einmal neu erfragt, sonst `geht_nicht`.
- `faelle/fallsatz.json`: 51 Fälle auf fünf erfundenen Wohnungen (W1 bis W5,
  dazu eine ohne Räume) in 13 Arten: ein Ziel, Tippfehler, Sprache,
  Reihenfolge, schon dort, unbekannt, mehrdeutig, Rückfrage beantwortet,
  kein Fahrauftrag, kann Amadeus noch nicht, gescheitert, Störtext, Regel.
- `werkzeuge/fallsatz_auswerten.py`: Kriterien K1 bis K5 (KONZEPT 8),
  Antwortzeit, Token und geschätzte Kosten, Ergebnis als JSON.
- `.github/workflows/ki-auftraege.yml`: eigene Prüfung, nur bei Änderungen
  in `ki_auftraege/`.

**Geprüft** (in der Cloud-Umgebung, ohne KI-Rechner):

- 55 Tests mit Python 3.13 und dem SDK `anthropic` 2.20.0 bestanden; ohne
  SDK (Python 3.11 und 3.13) 53 bestanden, 2 übersprungen. Darunter: Ollama
  gegen eine Attrappe (Schema, Temperatur 0, Denkschalter, Fehler als Wert),
  das echte SDK gegen eine Attrappe (Kopf `server-side-fallback-2026-07-01`,
  `fallbacks: "default"`, Schema), Fehler des SDK, Dienst Ende zu Ende über
  HTTP (401, 400, 413, 429, 503, Protokoll mit Rechten 0600).
- Dienst einmal von Hand gestartet, mit `curl` abgefragt und mit SIGTERM
  beendet (Ausgang 0).
- Fallsatz mit der festen Regel `einfach`: 38 von 51 richtig (74 %). Sie
  scheitert an Tippfehlern, an Englisch und an „Einmal in jeden Raum“, und
  sie fährt bei „Mach das Licht im Bad aus“, „Räum die Küche auf“ und
  „Schau nach, ob im Gäste-WC Licht brennt“ los (K3 nicht erfüllt). Das ist
  der Maßstab, den eine KI schlagen muss.

**Nicht geprüft:**

- Kein lokales Modell und kein Claude-Modell gelaufen. Güte, Antwortzeit und
  freier Grafikspeicher sind offen (P-1 am KI-Rechner).
- Grafikkarte: im Gespräch „RTX 3080 mit 24 GB“, im Repository RTX 3090
  (24 GB hat nur die 3090); `nvidia-smi` klärt es.
- Python 3.10 (wie in der CI) nicht lokal gelaufen; der Code nutzt nichts
  Neueres.
- Ob das iPhone den KI-Rechner im WLAN erreicht (Router, Gerätetrennung,
  Firewall des KI-Rechners für Port 8765).

**Am Roboter:** nichts geändert, nichts gestartet. Kein Paket unter `src/`,
keine Startdatei, kein Profil, kein Werkzeug der Handkartierung berührt.

**Rückfall:** Dienst nicht starten. Der Ordner `ki_auftraege/` und der
Workflow können ohne Folgen für andere Teile entfernt werden.

## Offen (Entscheidungen, KONZEPT 10)

- E2 bis E5 sind nicht ausdrücklich beantwortet; gebaut ist nach den
  Vorschlägen (eigener Ordner, KI nur Beraterin der App, jede Fahrt
  bestätigen, Kopplungscode im WLAN).
- Ob Claude genutzt wird, entscheidet Christopher nach dem lokalen Lauf.

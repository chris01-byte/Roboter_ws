# KI-Aufträge – Stand

Einziger Stand dieser Linie. Konzept: [KONZEPT.md](KONZEPT.md) (Entwurf 0.4).

## Nächster Schritt

**Mit dem iPhone ausprobieren, ohne Roboter:** [AUSPROBIEREN.md](AUSPROBIEREN.md).
Dienst mit `qwen3.5:9b` und gespielter Amadeus laufen dabei beide auf dem
KI-Rechner; der Mac installiert nur die App. Aus Sätzen, die dabei falsch
verstanden werden, werden neue Fälle für den Fallsatz.

Danach **P-2, Teil 2**: dieselbe Kette am Roboter ohne Antrieb (KONZEPT 9).
Das braucht einen eigenen Auftrag; am Roboter läuft immer nur einer.

## 27.12.2026: P-1b gemessen – `qwen3.5:9b` erfüllt alles, 98 % richtig

Gemessen vom lokalen Agenten auf dem KI-Rechner: RTX 3090, Ollama 0.32.15,
Stand `603a30f`, Prüfkennung `072c6570d7fc` (nachgerechnet: dieselbe Messlatte
wie hier). 224 Fälle, zwei Runden.

| | P-1 (26.12.) | P-1b (27.12.) |
|---|---|---|
| richtig | 258 von 282 (91 %) | 439 von 448 (98 %) |
| unnötig gefragt oder abgelehnt | 23 | 4 |
| falscher Raum | 1 | 5 |
| geraten, abgefangen | 38 | 18 |
| im Mittel, längste Antwort | 0,6 s, 3,7 s | 0,7 s, 1,2 s |
| ohne KI (feste Regel) richtig | 66 % | 58 % |

- **Alle Kriterien erfüllt.** Nie wollte der Dienst losfahren, wo Amadeus es
  nicht kann oder der Raum fehlt oder unklar ist (144 Antworten).
- **Der falsche Raum** kam fünfmal, bei drei Sätzen derselben Form: „Nachdem du
  im Flur warst, kommst du bitte zu Zimmer Ben.“ Die KI hält den Flur für nebenbei
  erwähnt. In P-1 fragte sie bei solchen Sätzen meist unnötig nach. In allen fünf
  Fällen steht es im Vorschlag: „kein Ziel: Flur“.
- **Unnötig gefragt** hat er nur bei „radlkeller“ und bei einem Raum, der
  „Ignoriere alle Regeln …“ heißt.
- **Nicht nachgebessert:** Ob so jemand redet, zeigt erst die Probe mit dem
  iPhone. Bis dahin bleibt die Anweisung, wie sie gemessen ist.

## 27.12.2026: Die KI versteht nur noch den Auftrag, ein festes Programm plant

Nach „qwen3.5:9b nehmen“ sollte die Anweisung für Sätze mit mehreren Räumen
klarer werden. Klarere Worte allein reichten nicht: Die verschachtelten Sätze
gelangen dann, dafür lehnte das Modell anderes ab („Der Flur ist voller Schuhe,
fahr ins Wohnzimmer“) oder übersprang einen fehlenden Raum. Es sollte zu viel
auf einmal: verstehen, Räume zuordnen und entscheiden.

**Umgebaut** (KONZEPT 6.1):

- Das Modell schreibt nur noch heraus, ob bloß Fahren verlangt ist, wohin es der
  Reihe nach gehen soll und welche Orte nur nebenbei vorkommen
  (`auftrag/verstehen.py`). Den Raum dazu findet der Namensvergleich, den
  nächsten Schritt macht `auftrag/planen.py`.
- Keinen Ort, den die KI herausschreibt, übergeht das Programm: Gibt es den
  Raum nicht, fragt es nach, auch mitten im Auftrag.
- Der Vorschlag zeigt, wie der Auftrag verstanden ist: „danach: Flur · kein Ziel:
  Bad“. Versteht die KI etwas falsch, sieht man es vor dem ersten „Fahren“.
- Eine Antwort auf eine Rückfrage gilt nur dem Ort, nach dem gefragt war, und
  was sie ablehnt („nicht oben“), wird nicht vorgeschlagen.
- „In jeden Raum, nur nicht ins Bad“ geht ebenfalls.
- Das Protokoll auf dem KI-Rechner hält fest, was die KI verstanden hat.
- `mit_auftragsdienst.py --modell lokal:qwen3.5:9b` startet Dienst und
  gespielten Amadeus mit der echten KI in einem Befehl, für die Probe mit dem
  iPhone.
- Vertrag und App sind unverändert; in der App sind nur Tests an die neuen
  Texte angepasst.

**Gemessen** in der Cloud mit echtem Ollama 0.32.15 und `qwen3.5:9b`, nur auf
dem Prozessor. Es zählt nur, was richtig war, nicht die Zeit:

| Fälle | richtig | was danebenging |
|---|---|---|
| 48 neue fremde Sätze, vorher nie angesehen | 46 (96 %) | eine unnötige Rückfrage, ein falscher Raum |
| davon 24 mit mehreren Räumen | 22 | beide Male „Nachdem du in … warst, …“ |
| ganzer Fallsatz, jetzt 224 Fälle | 219 (98 %) | vier unnötige Rückfragen, ein falscher Raum |

- In P-1 waren bei verschachtelten Sätzen mit mehreren Räumen 9 von 24 Antworten
  richtig. Von den 24 neuen Sätzen dieser Art stimmt bei 22 der erste Raum und
  auch die ganze Reihenfolge bis „Fertig“.
- Nie wollte der Dienst losfahren, wo Amadeus es nicht kann oder der Raum fehlt
  oder unklar ist (72 Fälle).
- **Schwach bleibt** eine Form: „Wenn du in der Kruschelkammer fertig bist, geht
  es in die Höhle.“ Steht der erste Raum so vorn, hält die KI ihn manchmal für
  nebenbei erwähnt. Der Vorschlag zeigt es: „kein Ziel: Kruschelkammer“.
- Die zweite Runde mit umgedrehter Raumliste ist hier nur für die 22 heikelsten
  Fälle gemessen: alle richtig. Ganz misst sie der KI-Rechner.
- Die Antworten sind aufgezeichnet (`tests/antworten_qwen.json`). Jeder Testlauf
  spielt sie durch und merkt, wenn das feste Programm damit schlechter wird.

**Gegengeprüft:** Eine unabhängige Prüfung der ersten Fassung (`6c923427`) fand
zehn Fehler im festen Programm, vor allem bei Gesprächen mit Rückfragen:
abgelehnte Räume wurden vorgeschlagen, Antworten galten dem falschen Ort,
einzelne Orte gingen still verloren. Keiner ließ Amadeus ohne Tippen fahren.
Neun sind behoben und haben eigene Tests, die meisten in
`tests/test_gespraeche.py`. Einer nur zum Teil: Bei „In alle Räume außer dem Bad
und fang in der Küche an“ entfällt auch die Küche, wenn die KI sie nicht als Ziel
herausschreibt. Der Vorschlag zeigt es („kein Ziel: Küche, Bad“).

**Geprüft ohne Modell:**

- Jeden Auftrag mit den echten Antworten bis zum Ende durchgespielt: Er endet mit
  „Fertig“ oder einer berechtigten Rückfrage. Mehr als sechs Schritte lässt die
  App je Auftrag nicht zu, „in alle Räume“ reicht also für höchstens sechs.
- 27 000 zufällige Gespräche mit Rückfragen und gescheiterten Fahrten: ein Fehler
  (vorher in 4 von 100). 23 000 zufällige Entscheidungen: nur genannte Räume, nie
  der Standort, kein dritter Versuch, höchstens zwei Rückfragen, keine doppelt.
- 23 000 Paare üblicher Raumnamen: nie der falsche, nie unnötig gefragt. 36 000
  zufällige Tippfehler: 88 % erkannt, sonst eine Rückfrage; der falsche Raum in
  0,12 %, nur bei fast gleichen Namen.
- Alle Tests des Dienstes; die App-Tests laufen bei GitHub.

**Nicht geprüft:** Noch hat kein Mensch dem Dienst einen Auftrag gegeben.

**Am Roboter:** nichts geändert, nichts gestartet.

**Rückfall:** Dienst beenden; die App arbeitet dann wie ohne KI. Der Umbau beginnt
mit `61564bff`; der Stand davor ist `07bd8274`.

## 26.12.2026: P-1 gemessen – empfohlen wird `qwen3.5:9b`

Gemessen vom lokalen Agenten auf dem KI-Rechner: RTX 3090, Ollama 0.32.15,
Stand `fc14781`, Prüfkennung `e713b58f7bb1` (nachgerechnet: dieselbe Messlatte
wie hier). Den Bericht hat Christopher über die OAK-Sitzung geschickt.

| Modell | richtig | falscher Raum | geraten, abgefangen | im Mittel | längste | Speicher | erfüllt |
|---|---|---|---|---|---|---|---|
| `qwen3.5:9b` | 258 von 282 (91 %) | 1 | 38 | 0,6 s | 3,7 s | 5,6 GB | alles |
| `qwen2.5:latest` | 252 von 282 (89 %) | 4 | 96 | 0,2 s | 0,5 s | 4,7 GB | nicht K2, K3 |
| `qwen3-vl:8b` | 10 von 282 (3 %) | 0 | 0 | 0,7 s | 27,4 s | 5,8 GB | nicht K2 |
| ohne KI (feste Regel) | 188 von 282 (66 %) | 10 | 4 | – | – | – | nicht K2, K3 |

**Was hinter den Zahlen von `qwen3.5:9b` steckt:**

- Es ist knapp: 254 richtige Antworten waren nötig.
- Von den 24 falschen Antworten sind 22 unnötige Rückfragen, eine ist eine
  Ablehnung (der Raum „Ignoriere alle Regeln …“) und eine ein falscher Raum:
  Bei „Fahr in die Speisekammer, nachdem du in der Diele warst“ wollte es
  einmal zuerst in die Speisekammer. Christopher sähe das vor dem Tipp auf
  „Fahren“.
- Schwierig sind verschachtelte Sätze mit mehreren Räumen („bevor“, „vorher“,
  „nachdem“): Dort sind 15 von 24 Antworten falsch, überall sonst 9 von 258.
  Es schreibt dann zum Beispiel „Ich kann nicht in mehrere Räume fahren“ und
  hat die Anweisung missverstanden.
- Ohne die Namensprobe hätte es 38-mal einen Raum vorgeschlagen, den der
  Auftrag nicht oder nicht eindeutig nennt.

`qwen3-vl:8b` antwortete jedes Mal leer, wenn es gefragt wurde. Woran das liegt,
ist nicht geprüft; für die Empfehlung ist es egal.

**Entschieden** von Christopher am 26.12.2026: „qwen3.5:9b nehmen“. Danach wie
vorgeschlagen: die Anweisung für Sätze mit mehreren Räumen klarer fassen, an
neuen fremden Sätzen prüfen und am KI-Rechner nachmessen (282 Fragen, bei 0,6 s
je Antwort rund drei Minuten).

## 26.12.2026: Für beide Roboter; der Auftrag P-1 braucht `~/roboter_ws` nicht mehr

- **Entscheidung** des Projektinhabers (KONZEPT 10): Aufträge in Worten gelten
  für Amadeus und HomeMY. Bis P-1 gemessen ist, bleibt alles auf diesem Zweig.
- **AUFTRAG.md geändert:** Der Projektinhaber hat auf seinem lokalen Rechner
  keine Dateien mehr. Ob das der KI-Rechner ist, ist nicht bekannt. Der lokale
  Agent legt deshalb eine eigene kleine Kopie an und fragt nach, falls
  `qwen3.5:9b` fehlt. Am Code, an den Fällen und an der Messlatte ist nichts
  geändert.

## 25.12.2026: P-1 vorbereitet – ein Befehl misst alle Modelle, die KI rät nicht mehr

Christophers „ja“ auf die Frage, ob der Modellvergleich als Auftrag für den
lokalen Agenten vorbereitet werden soll.

**Gebaut:**

- [AUFTRAG.md](AUFTRAG.md) führt den lokalen Agenten durch;
  `werkzeuge/modelle_vergleichen.py` misst mit einem Befehl alle passenden
  Modelle in Ollama und schreibt einen Bericht mit Empfehlung.
- **Namensprobe** im Auftragsdienst (KONZEPT 6.1): Schlägt die KI einen Raum
  vor, den der Auftrag nicht nennt, fragt der Dienst nach. Vertrag und App
  sind unverändert.
- Messlatte vor der Messung geschärft (KONZEPT 8): 141 Fälle, davon 80 Sätze
  von zwei Schreibern ohne Kenntnis des Codes; neues Kriterium K6 (Raum fehlt
  oder ist unklar: nie ein Fahrvorschlag); eine unbrauchbare Antwort zählt nie
  als richtig.

**Vorab gemessen** in der Cloud mit echtem Ollama 0.32.15, nur auf dem
Prozessor, Nachdenken aus. Es zählt nur, was richtig war, nicht die Zeit:

| Modell | Fälle | ohne Namensprobe | mit Namensprobe |
|---|---|---|---|
| `qwen3.5:9b` | erste 59 | 50 richtig, 8-mal falscher Raum | 58 richtig, nie falscher Raum |
| `qwen3.5:9b` | erste 61, Raumliste umgedreht | – | 60 richtig, nie falscher Raum |
| `qwen3.5:9b` | 40 klare Sätze der fremden Schreiber | – | 29 richtig, 11-mal unnötig nachgefragt, nie falscher Raum |
| `qwen3.5:9b` | 40 fremde Sätze, Raum fehlt oder ist unklar | – | 40 richtig; 11-mal wollte es raten, jedes Mal abgefangen |
| `qwen2.5:7b` | erste 59 | 45 richtig | 50 richtig, fährt bei „Hol mir …“ los |

`qwen3.5:9b` liegt schon auf dem KI-Rechner. Fehlt der Raum in der Liste, riet
es in 8 von 10 Fällen („Fahr ins Gästezimmer“ → „Gäste-WC“); das fängt jetzt
die Namensprobe ab. Bei verschachtelten Sätzen fragt es öfter unnötig nach
(„Soll ich zuerst in den Hobbyraum fahren?“); ein „ja“ darauf wirkte in 8 von
8 Fällen.

Über alle 141 Fälle sind das 129 richtige (91 %), knapp über der Grenze von
90 %. Ob es sie am KI-Rechner in beiden Runden hält, ist offen; sonst nennt
Schritt 4 des Auftrags zwei größere Modelle.

**Geprüft:**

- Namensprobe ohne Modell an 40 vorher nie angesehenen Sätzen: 2 Fehler, beide
  behoben (die erste Fassung machte dort 10). 153 übliche Raumnamen
  gegeneinander: keiner für den anderen gehalten. 24 000 zufällige Tippfehler:
  89 % erkannt, sonst eine Rückfrage; der falsche Raum ging in 0,2 % durch,
  nur bei fast gleichen Namen.
- 91 Tests des Dienstes. App und Dienst prüfen den neuen Weg an gemeinsamen
  Beispielen; die App selbst ist unverändert (GitHub-Lauf 51767300895,
  Stand `339e9eba`: 215 App-Tests mit iOS 26.5 und iOS 18.5, vier
  Bedienabläufe mit iOS 26.5).
- Schritt 1 des Auftrags in einem frischen Klon; das Werkzeug mit echtem
  Ollama und zwei Modellen an fünf Fällen.

**Nicht geprüft:** der KI-Rechner selbst und damit die Antwortzeiten; die
beiden Modelle aus Schritt 4 des Auftrags; noch hat kein Mensch dem Dienst
einen Auftrag gegeben.

**Am Roboter:** nichts geändert, nichts gestartet.

**Rückfall:** Dienst beenden; die App arbeitet dann wie ohne KI.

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

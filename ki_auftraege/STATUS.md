# KI-Aufträge – Stand

Einziger Stand dieser Linie. Konzept: [KONZEPT.md](KONZEPT.md) (Entwurf 0.2).

## Nächster Schritt

**P-1 am KI-Rechner:** `ollama list` und `nvidia-smi` ansehen, dann den
Fallsatz mit den vorhandenen lokalen Modellen auswerten (Befehle in der
[README](README.md), Abschnitt „Auf dem KI-Rechner“). Danach entscheidet
Christopher mit Zahlen, ob ein lokales Modell reicht oder Claude (nur Text)
dazukommt. Kein Roboter, keine App nötig.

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

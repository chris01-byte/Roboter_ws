# KI-Aufträge

Getrennte Linie seit 11.12.2026. Amadeus soll Aufträge in Worten verstehen
(„Fahr erst ins Bad, dann in die Küche“). Eine KI auf dem KI-Rechner im
Haus liest heraus, was verlangt ist; ein festes Programm macht daraus den
nächsten Schritt. Christopher bestätigt in der App, und die App sendet
denselben Raumauftrag wie bei „Hinfahren“.

- **Konzept:** [KONZEPT.md](KONZEPT.md) (Ablauf, Sicherheit, Stufen P-0 bis
  P-5, Entscheidungen)
- **Stand und nächster Schritt:** nur in [STATUS.md](STATUS.md)
- **Mit dem iPhone ausprobieren, ohne Roboter:** [AUSPROBIEREN.md](AUSPROBIEREN.md)

Diese Linie ändert nichts am Roboter: kein ROS-Paket, keine Startdatei,
kein Profil, kein Build. Der Dienst hat keine Verbindung zu Amadeus. Er
antwortet nur der App. Am Roboter läuft weiter genau ein Auftrag der
Handkartierung (`docs/handkartierung/AUFTRAG.md`).

## Inhalt

| Pfad | Zweck |
|---|---|
| `auftragsdienst.py` | HTTP-Dienst für den KI-Rechner (`GET /v1/zustand`, `POST /v1/entscheidung`) |
| `auftrag/vertrag.py` | Anfrage und Entscheidung: Felder und Grenzen |
| `auftrag/verstehen.py` | Was das Modell liest und was es herausschreibt: was verlangt ist, welche Orte der Reihe nach |
| `auftrag/modelle.py` | `lokal` (Ollama), `claude` (nur Text), `einfach` (feste Regel ohne KI) |
| `auftrag/namensprobe.py` | Welcher beschriftete Raum ist gemeint? Sonst Rückfrage (fester Code, keine KI) |
| `auftrag/planen.py` | Aus den Orten der nächste Schritt: Vorschlag, Rückfrage, fertig oder geht nicht (keine KI) |
| `auftrag/entscheider.py` | Der Ablauf: feste Regeln, Modell (ein zweiter Versuch), Plan, Rückfall |
| `AUFTRAG.md` | Auftrag für den lokalen KI-Agenten auf dem KI-Rechner (zuletzt: nachmessen, P-1b, erledigt am 27.12.2026) |
| `faelle/fallsatz.json` | 224 Fälle auf 22 erfundenen Wohnungen mit den erlaubten Antworten |
| `werkzeuge/modelle_vergleichen.py` | Alle passenden Modelle in Ollama messen, ein Bericht mit Empfehlung |
| `werkzeuge/fallsatz_auswerten.py` | Ein Modell am Fallsatz messen, jede Antwort einzeln (Kriterien K1 bis K6, Antwortzeit, Kosten; auch Claude) |
| `tests/` | Tests ohne Netz, ohne ROS (`python3 -m unittest discover -s ki_auftraege/tests`) |
| `tests/app_beispiele.json` | Beispiele, an denen App und Dienst denselben Vertrag prüfen |
| `tests/antworten_qwen.json` | Echte Antworten von `qwen3.5:9b` auf jeden Fall, zum Nachspielen ohne KI |

Der App-Teil steht in `ios/Robotersteuerung/`
([README](../ios/Robotersteuerung/README.md), Abschnitt „Auftrag in Worten“).

Nur Python-Standardbibliothek; für `claude` zusätzlich `pip install anthropic`.

## Auf dem KI-Rechner

Alle Befehle im Ordner des Repositorys.

**1. Was ist da?**

```bash
ollama list
nvidia-smi
```

**2. Modelle am Fallsatz vergleichen** (ohne Roboter, ohne App). Am 26.12.2026
gemessen, gewählt ist `qwen3.5:9b` ([STATUS.md](STATUS.md)):

```bash
python3 ki_auftraege/werkzeuge/modelle_vergleichen.py
```

Das misst alle passenden Modelle in Ollama und schreibt
`~/ki_auftraege_p1/bericht.md`. Mit `--modell NAME` (mehrfach möglich) nur
bestimmte. Es lädt nichts herunter. Nachdenken vor der Antwort schaltet es ab,
wo ein Modell das kennt; das spart Sekunden. Jede Antwort eines einzelnen
Modells zeigt `fallsatz_auswerten.py --modell lokal:NAME --denken aus`.

**3. Claude zum Vergleich** (nur falls die lokalen Modelle nicht reichen):

```bash
pip install anthropic
ant auth login      # oder ANTHROPIC_API_KEY in der Umgebung setzen
python3 ki_auftraege/werkzeuge/fallsatz_auswerten.py --modell claude:claude-haiku-5-5 --modell claude:claude-sonnet-5-5
```

Hinaus geht nur Text: Auftrag, Raumnamen und Rückfragen mit Antworten. Ein
Lauf über den Fallsatz kostet wenige Cent; die Auswertung schätzt die Kosten
aus den Token. Für Opus 5.5 und Sonnet 5.5 ist der Rückfall der API bei
Ablehnung eingeschaltet (`fallbacks: "default"`); Haiku 5.5 hat keinen.

**4. Dienst starten:**

```bash
python3 ki_auftraege/auftragsdienst.py --modell lokal:qwen3.5:9b --denken aus --adresse 0.0.0.0
```

Ohne `--adresse` ist der Dienst nur auf dem KI-Rechner selbst erreichbar.
Beim Start zeigt er Adresse und Kopplungscode für die App. `--modell einfach`
startet ihn ohne KI: eine feste Regel, die Raumnamen im Auftrag sucht. Damit
lässt sich die App ausprobieren, bevor ein Modell gewählt ist. Der Dienst
beantwortet eine Frage zur Zeit; eine zweite wartet bis zu 20 s.

**5. App einrichten.** Vorher müssen die Räume von Hand beschriftet sein: in
der App gezeichnet, benannt und mit Fahrziel. Die KI erkennt keine Räume, sie
bekommt nur diese Namen. Dann im Reiter **Karte** ganz unten **Auftrag in
Worten** antippen, Adresse und Kopplungscode eintragen, **Speichern und
prüfen**. Erreicht das iPhone den Dienst nicht: gleiches WLAN? Läuft der
Dienst mit `--adresse 0.0.0.0`? Lässt die Firewall des KI-Rechners Port 8765
zu?

## Sicherheit und Daten

- Ein Vorschlag der KI führt erst nach einem Tipp auf „Fahren“ in der App
  zu einer Fahrt. Vorher prüft die App dieselbe Sperre wie bei
  „Hinfahren“, danach prüft der Roboter wie immer (`mission_manager`,
  Fahrtor, Kollisionsmonitor, NOT-AUS).
- Der Dienst schlägt nur Räume aus der mitgeschickten Liste vor, und nur
  solche, die der Auftrag nennt; sonst fragt er nach. Er schlägt
  nicht den Raum vor, in dem Amadeus bestätigt steht, und nach zwei
  gescheiterten Fahrten nicht ein drittes Mal dasselbe Ziel. Nach Abbruch,
  NOT-AUS oder „Nein“ endet der Auftrag ohne KI.
- **Kopplungscode:** jede Anfrage braucht ihn (Kopf `X-Kopplungscode`). Er
  liegt in `~/.config/amadeus_ki_auftraege/kopplungscode` (nur für den
  Nutzer lesbar); `--neuer-code` erzeugt einen neuen. Die Verbindung ist
  HTTP ohne Verschlüsselung: Wer das WLAN mitliest, kann den Code sehen.
  Er hält versehentliche und fremde Anfragen fern, nicht einen Lauscher im
  eigenen WLAN. Mehr als einen Vorschlag kann auch ein Lauscher nicht
  erreichen; fahren kann Amadeus nur über die App.
- **Protokoll:** jede Entscheidung als Textzeile in
  `~/.local/share/amadeus_ki_auftraege/protokoll.jsonl` (`--ohne-protokoll`
  schaltet es ab), auch was die KI verstanden hat (`meta.verstanden`). Es
  enthält Raumnamen und bleibt auf dem KI-Rechner;
  Code-Datei und Protokoll im Repository lehnt der Dienst ab.
- Nie ins Repository: Kopplungscode, API-Schlüssel, Protokolle, Raumnamen
  der echten Wohnung.

## Rückfall

Dienst beenden (Strg+C) oder in der App die Adresse löschen. App und
Amadeus arbeiten dann wie am 11.12.2026. Am Roboter ist nichts
zurückzunehmen.

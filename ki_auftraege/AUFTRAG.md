# Auftrag P-1: Welches Modell wählt die Räume verlässlich?

Für den lokalen KI-Agenten auf dem KI-Rechner. Festgehalten am 25.12.2026,
nach Christophers „ja“ zum Modellvergleich. Hintergrund:
[KONZEPT.md](KONZEPT.md), Abschnitt 8.

## Was erreicht werden soll

Ein Bericht mit Zahlen: Welches Modell in Ollama findet zu einem Auftrag in
Worten den richtigen Raum, fragt nach, wenn der Raum fehlt, und antwortet
schnell genug? Damit entscheidet Christopher, welches Modell die App berät.

Gemessen wird mit 141 erfundenen Fällen, je Modell zweimal. Kein Roboter, kein
iPhone, keine Kamera, keine Daten aus der Wohnung. Im Normalfall ist das ein
Befehl. Antwortet ein Modell so schnell, wie es soll (höchstens 5 Sekunden),
ist es in weniger als 25 Minuten durch.

## Regeln, die immer gelten

1. **Nur der KI-Rechner.** Nichts auf dem Jetson, kein ROS, keine App.
2. **Nichts Fremdes anfassen.** Den Dienst `amadeus-ki`, den Sucher
   `ki_sehen_sucher` und andere laufende Programme nicht beenden, nicht neu
   starten, nicht umstellen. Beende nur, was du selbst gestartet hast.
3. **Keine Modelle herunterladen und nichts löschen** ohne Christophers Ja
   (Schritte 2 und 4). Nichts installieren, Ollama nicht aktualisieren.
4. **Nichts ins Repository.** Nicht committen, nicht pushen. Bericht und
   Ergebnis liegen unter `~/ki_auftraege_p1/`.
5. **Messlatte nicht verändern.** Fälle, Anweisung an das Modell und
   Kriterien bleiben, wie sie sind, auch wenn ein Modell knapp scheitert.
   Fällt dir ein Fehler auf, melde ihn.
6. **Nur lokale Modelle.** Kein Claude und kein anderer Dienst im Internet,
   auch nicht zum Vergleich.
7. **Fragen nur, wenn nötig,** als Ja-Nein-Frage oder mit einer kurzen Wahl.

## Schritt 1: Arbeitskopie und Tests

Du arbeitest in einer eigenen kleinen Kopie (150 MB). Den Ordner
`~/roboter_ws` brauchst du nicht; gibt es ihn, bleibt er unberührt.

Fehlt `~/roboter_ws_auftraege`:

```bash
git clone --depth 1 --branch claude/ki-auftraege https://github.com/chris01-byte/Roboter_ws.git ~/roboter_ws_auftraege
```

Gibt es den Ordner schon, hol den neuesten Stand; zeigt `git status --short`
etwas an, vorher anhalten und berichten:

```bash
cd ~/roboter_ws_auftraege && git status --short
git fetch origin claude/ki-auftraege && git checkout --detach FETCH_HEAD
```

Dann die Tests:

```bash
cd ~/roboter_ws_auftraege && python3 -m unittest discover -s ki_auftraege/tests
```

Erwartet: `OK` (zwei Tests werden übersprungen, sie betreffen Claude). Nötig
ist nur Python ab 3.10, keine ROS- oder Pixi-Umgebung. Sonst anhalten und die
Ausgabe berichten.

## Schritt 2: Ist die Grafikkarte frei?

```bash
ollama --version; ollama list; ollama ps
nvidia-smi
```

- **Rechnet dort gerade etwas** (S-2, der Sucher, der Lotse, ein Training)?
  Dann frage Christopher: „Auf der Grafikkarte läuft gerade …. Soll ich
  warten, bis das fertig ist?“ Beides zugleich verfälscht beide Messungen.
- **Liegt nur etwas im Speicher, ohne zu rechnen**, ist das in Ordnung,
  solange etwa 12 GB frei sind. Sind es weniger, nenne Christopher das
  Programm und frage, ob er es selbst beenden möchte.
- Reicht der Platz nicht, legt Ollama ein ungenutztes Modell selbst aus dem
  Speicher ab und lädt es beim nächsten Gebrauch wieder. Das ist kein Fehler.
- **Fehlt `qwen3.5:9b` in der Liste** oder ist sie leer? Es hat in der
  Vorabmessung am besten abgeschnitten. Frage Christopher: „`qwen3.5:9b` liegt
  nicht auf dem KI-Rechner. Darf ich es herunterladen (6,6 GB)?“ Bei Ja:
  `ollama pull qwen3.5:9b`.
- Antwortet Ollama nicht oder fehlt es ganz, anhalten und berichten.

## Schritt 3: Messen, was schon da ist

Das kann länger dauern, als du einen einzelnen Befehl laufen lassen darfst.
Deshalb im Hintergrund und mit Protokoll:

```bash
mkdir -p ~/ki_auftraege_p1 && cd ~/roboter_ws_auftraege
nohup python3 -u ki_auftraege/werkzeuge/modelle_vergleichen.py > ~/ki_auftraege_p1/lauf.log 2>&1 &
```

Sieh alle paar Minuten nach, ohne etwas anderes zu starten:

```bash
tail -n 3 ~/ki_auftraege_p1/lauf.log; pgrep -f '[m]odelle_vergleichen.py' || echo fertig
```

Das Werkzeug misst nacheinander alle Sprachmodelle, die in Ollama liegen und
auf die Grafikkarte passen. Was es selbst geladen hat, entlädt es danach
wieder. Bricht es ab, starte denselben Befehl noch einmal; fertige Runden
bleiben. Scheitert ein einzelnes Modell oder ist es viel zu langsam, geht es
mit dem nächsten weiter; das steht dann im Bericht.

Am Ende von `lauf.log` steht `Empfehlung: …` oder `Kein Modell erfüllt alle
Kriterien.` Auch das Zweite ist ein Ergebnis und kein Fehler.

## Schritt 4: Nur wenn keines alles erfüllt

Frage Christopher: „Keines der vorhandenen Modelle erfüllt alles. Darf ich
`gemma4:12b` (8 GB) und `qwen3.8:27b` (18 GB, braucht fast die ganze
Grafikkarte) herunterladen und ebenfalls messen?“ Nenne dabei den freien
Platz auf der Platte (`df -h`). Bei Ja:

```bash
ollama pull gemma4:12b
ollama pull qwen3.8:27b
```

Danach noch einmal der Befehl aus Schritt 3. Schon Gemessenes überspringt er.
Bei Nein weiter mit Schritt 5.

## Schritt 5: Bericht

1. Prüfe, dass nichts von dir übrig ist: `ollama ps`.
2. Gib Christopher den Inhalt von `~/ki_auftraege_p1/bericht.md` vollständig
   im Chat und sag dazu:
   - welches Modell das Werkzeug empfiehlt, in einem Satz;
   - was in Schritt 2 auf der Grafikkarte lag;
   - ob etwas anders lief als hier beschrieben.
3. Bitte ihn, die Datei `bericht.md` in die Cloud-Sitzung zu geben. Fragt
   die nach Einzelheiten, liegt jede Antwort im Wortlaut in `ergebnis.json`.

Bericht und Ergebnis enthalten nur Erfundenes. Die Arbeitskopie und die
Modelle bleiben liegen.

## Fertig ist der Auftrag, wenn

- der Bericht im Chat steht und mindestens ein Modell vollständig gemessen
  ist (beide Runden, ohne „Achtung“ im Bericht), oder klar gesagt ist, woran
  es hing;
- kein Programm von dir mehr läuft.

**Rückfall:** Christopher kann die Ordner `~/roboter_ws_auftraege` und
`~/ki_auftraege_p1` löschen. Am Roboter und an den Diensten wurde nichts
geändert.

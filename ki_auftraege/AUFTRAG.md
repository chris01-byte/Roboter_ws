# Auftrag P-1b: Versteht `qwen3.5:9b` die Aufträge jetzt besser?

**Erledigt am 27.12.2026:** 439 von 448 Antworten richtig, alle Kriterien erfüllt
([STATUS.md](STATUS.md)). Als Nächstes: [AUSPROBIEREN.md](AUSPROBIEREN.md).

Für den lokalen KI-Agenten auf dem KI-Rechner. Festgehalten am 27.12.2026,
nachdem Christopher `qwen3.5:9b` gewählt hat. Hintergrund:
[KONZEPT.md](KONZEPT.md), Abschnitte 6.1 und 8. Der Modellvergleich P-1 ist
erledigt ([STATUS.md](STATUS.md)).

## Was erreicht werden soll

Ein Bericht mit Zahlen. In P-1 fragte `qwen3.5:9b` bei Sätzen mit mehreren
Räumen oft unnötig nach („Fahr in den Wintergarten, aber vorher noch kurz in
den Fuchsbau“). Seitdem schreibt das Modell nur noch heraus, was verlangt ist
und welche Orte der Reihe nach genannt sind; den nächsten Schritt macht ein
festes Programm. In der Cloud waren damit 219 von 224 Antworten richtig (98 %).
Ob das auf dem KI-Rechner hält, misst dieser Auftrag.

Gemessen wird nur dieses eine Modell, mit 224 erfundenen Fällen, zweimal.
Bei 0,6 Sekunden je Antwort wie in P-1 sind das etwa fünf Minuten. Kein
Roboter, kein iPhone, keine Kamera, keine Daten aus der Wohnung.

## Regeln, die immer gelten

1. **Nur der KI-Rechner.** Nichts auf dem Jetson, kein ROS, keine App.
2. **Nichts Fremdes anfassen.** Den Dienst `amadeus-ki`, den Sucher
   `ki_sehen_sucher` und andere laufende Programme nicht beenden, nicht neu
   starten, nicht umstellen. Beende nur, was du selbst gestartet hast.
3. **Keine Modelle herunterladen und nichts löschen** ohne Christophers Ja.
   Nichts installieren, Ollama nicht aktualisieren.
4. **Nichts ins Repository.** Nicht committen, nicht pushen. Bericht und
   Ergebnis liegen unter `~/ki_auftraege_p1b/`.
5. **Messlatte nicht verändern.** Fälle, Anweisung an das Modell und Kriterien
   bleiben, wie sie sind, auch wenn etwas knapp scheitert. Fällt dir ein Fehler
   auf, melde ihn.
6. **Fragen nur, wenn nötig,** als Ja-Nein-Frage oder mit einer kurzen Wahl.

## Schritt 1: Arbeitskopie und Tests

Du arbeitest in einer eigenen kleinen Kopie. Den Ordner `~/roboter_ws`
brauchst du nicht; gibt es ihn, bleibt er unberührt.

Gibt es `~/roboter_ws_auftraege` schon (aus P-1), hol den neuesten Stand; zeigt
`git status --short` etwas an, vorher anhalten und berichten:

```bash
cd ~/roboter_ws_auftraege && git status --short
git fetch origin claude/ki-auftraege && git checkout --detach FETCH_HEAD
```

Fehlt der Ordner:

```bash
git clone --depth 1 --branch claude/ki-auftraege https://github.com/chris01-byte/Roboter_ws.git ~/roboter_ws_auftraege
```

Dann die Tests:

```bash
cd ~/roboter_ws_auftraege && python3 -m unittest discover -s ki_auftraege/tests
```

Erwartet: `OK` (zwei Tests werden übersprungen, sie betreffen Claude). Sonst
anhalten und die Ausgabe berichten.

## Schritt 2: Ist die Grafikkarte frei?

```bash
ollama list; ollama ps
nvidia-smi
```

- **Rechnet dort gerade etwas** (S-2, der Sucher, der Lotse, ein Training)?
  Dann frage Christopher: „Auf der Grafikkarte läuft gerade …. Soll ich
  warten, bis das fertig ist?“ Beides zugleich verfälscht beide Messungen.
- **Liegt nur etwas im Speicher, ohne zu rechnen**, ist das in Ordnung,
  solange etwa 8 GB frei sind.
- **Fehlt `qwen3.5:9b`**, frage Christopher: „Darf ich `qwen3.5:9b`
  herunterladen (6,6 GB)?“ Bei Ja: `ollama pull qwen3.5:9b`.
- Antwortet Ollama nicht, anhalten und berichten.

## Schritt 3: Messen

Im Hintergrund und mit Protokoll, falls es doch länger dauert:

```bash
mkdir -p ~/ki_auftraege_p1b && cd ~/roboter_ws_auftraege
nohup python3 -u ki_auftraege/werkzeuge/modelle_vergleichen.py --modell qwen3.5:9b --ablage ~/ki_auftraege_p1b > ~/ki_auftraege_p1b/lauf.log 2>&1 &
```

Sieh jede Minute nach, ohne etwas anderes zu starten:

```bash
tail -n 3 ~/ki_auftraege_p1b/lauf.log; pgrep -f '[m]odelle_vergleichen.py' || echo fertig
```

Bricht es ab, starte denselben Befehl noch einmal; fertige Runden bleiben. Am
Ende von `lauf.log` steht `Empfehlung: qwen3.5:9b` oder `Kein Modell erfüllt
alle Kriterien.` Auch das Zweite ist ein Ergebnis und kein Fehler.

## Schritt 4: Bericht

1. Prüfe, dass nichts von dir übrig ist: `ollama ps`.
2. Gib Christopher den Inhalt von `~/ki_auftraege_p1b/bericht.md` vollständig
   im Chat. Sag dazu in einem Satz, ob das Modell alle Kriterien erfüllt, und
   ob etwas anders lief als hier beschrieben.
3. Bitte ihn, den Bericht in die Cloud-Sitzung „Amadeus KI-Planer“ zu geben.

Der Bericht enthält nur Erfundenes.

## Fertig ist der Auftrag, wenn

- der Bericht im Chat steht, oder klar gesagt ist, woran es hing;
- kein Programm von dir mehr läuft.

**Rückfall:** Christopher kann den Ordner `~/ki_auftraege_p1b` löschen. Am
Roboter und an den Diensten wurde nichts geändert.

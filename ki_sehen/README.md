# ki_sehen – Gegenstände finden (Stufe S-1)

Werkzeuge, um am Schreibtisch zu messen, welches Erkennungsmodell Tassen
auf Fotos der Mastkamera findet. Kein Roboter fährt, nichts am Roboter
ändert sich. Warum und wie es weitergeht: [KONZEPT.md](KONZEPT.md). Stand:
[STATUS.md](STATUS.md).

## Was hier liegt

| Datei | Zweck |
|---|---|
| `werkzeuge/aufnehmen.py` | Fotos speichern, wie der Sucher sie heute bekommt (braucht ROS 2 auf dem KI-Rechner) |
| `werkzeuge/beschriften.py` | Seite im Browser: Rahmen um jede Tasse ziehen, Entfernung wählen |
| `werkzeuge/vergleichen.py` | Modelle über die Fotos laufen lassen, Kriterien B1, B2, B4, B5 messen |
| `sehen/` | Bildsatz-Format, Zuordnung, Kennzahlen, Anbindung der Modelle |
| `beispiel/` | zwölf erfundene Bilder (farbige Rechtecke), um den Ablauf zu zeigen |
| `tests/` | Tests ohne Grafikkarte, ohne Netz, ohne ROS |

## Auf dem KI-Rechner

Alle Befehle im Ordner des Repositorys. Am einfachsten in einer eigenen
Kopie neben der Arbeitskopie, damit dort nichts umgeschaltet wird:

```bash
git fetch origin claude/ki-sehen-s1
git worktree add ~/roboter_ws_sehen origin/claude/ki-sehen-s1
cd ~/roboter_ws_sehen
```

### 1. Probe ohne Fotos

```bash
python3 ki_sehen/werkzeuge/vergleichen.py ki_sehen/beispiel --sucher attrappe --ablage /tmp/ki_sehen_probe
```

Das zeigt nur, wie der Bericht aussieht. `attrappe` ist kein Modell, sie
liest die Lösung aus dem Bildsatz.

### 2. Kamera stellen

Die Mastkamera fest auf etwa 19° nach unten stellen (Entscheidung E-S6).
Für S-1 reicht das Augenmaß mit Winkelmesser. Genau eingemessen wird in S-2.

### 3. Fotos aufnehmen

Auf dem Jetson nur die Kamera starten, ohne Antrieb, so wie am 26.08.2026
erprobt (`docs/ROBOT_TRANSFER.md`, „OAK-RGB-D-Transport“). Prüfen, dass die
Weitergabe läuft:

```bash
ros2 topic echo /oak/semantic/stream_status_json --once
```

`ready` muss wahr sein. Dann auf dem KI-Rechner, in der ROS-Umgebung:

```bash
python3 ki_sehen/werkzeuge/aufnehmen.py ~/amadeus_bilder/s1
```

Der Dienst `amadeus-ki` darf dabei weiterlaufen; `aufnehmen.py` hört nur
zusätzlich zu (so noch nicht erprobt).

Im Terminal: `2,5` und Eingabe setzt die Entfernung auf 2,5 m und speichert
ein Foto. Eingabe allein speichert das nächste Foto mit derselben
Entfernung. `0` und Eingabe speichert ein Foto ohne Tasse. `q` beendet.

Fotoplan (Vorschlag, etwa 200 Fotos):

| Was | Wie viele |
|---|---|
| Tasse oder Becher auf dem Tisch, Gehäusefront 1 / 1,5 / 2 / 2,5 / 3 / 3,5 m entfernt | je etwa 20 |
| dabei wechseln: drei bis fünf verschiedene Tassen, Platz auf dem Tisch, Tageslicht und Lampe | |
| derselbe Blick ohne Tasse, auch mit Ähnlichem: Schüssel, Glas, Dose, Vase | mindestens 60 |

Die Entfernung misst von der Gehäusefront bis zur Tasse. Ohne 50 Fotos ohne
Tasse gilt B2 nicht als belegt.

### 4. Fotos beschriften

```bash
python3 ki_sehen/werkzeuge/beschriften.py ~/amadeus_bilder/s1
```

Die angezeigte Adresse im Browser öffnen. Je Foto: mit gedrückter
Maustaste einen Rahmen eng um jede Tasse ziehen, Entfernung prüfen,
Eingabe. Fotos ohne Tasse mit „Foto ohne Gegenstand“ bestätigen.

Hat der KI-Rechner keinen Bildschirm, die Seite mit `--adresse 0.0.0.0`
starten und vom Laptop im WLAN öffnen. Die Fotos gehen dann
unverschlüsselt durch das eigene WLAN.

### 5. Modelle vergleichen

Für die Prüfer einmalig, in der Umgebung, in der `ultralytics` liegt:

```bash
pip install transformers
```

Zuerst der Sucher von heute:

```bash
python3 ki_sehen/werkzeuge/vergleichen.py ~/amadeus_bilder/s1 --sucher yoloworld:yolov8s-worldv2.pt
```

Dann die Anwärter. Jedes Paar aus Sucher und Prüfer wird mit ausgewertet:

```bash
python3 ki_sehen/werkzeuge/vergleichen.py ~/amadeus_bilder/s1 \
  --sucher yoloworld:yolov8s-worldv2.pt --sucher yoloworld:yolov8l-worldv2.pt \
  --sucher yoloe:yoloe-26s-seg.pt --sucher yoloe:yoloe-26l-seg.pt \
  --pruefer gdino:tiny --pruefer gdino:base --pruefer llmdet:base \
  --ergebnis ~/amadeus_bilder/s1_ergebnis.json
```

Beim ersten Lauf lädt jedes Modell seine Gewichte aus dem Netz (GitHub und
Hugging Face). Dabei gehen keine Fotos hinaus. Die Läufe werden im
Bildsatz unter `laeufe/` gespeichert; ein zweiter Aufruf rechnet nur neue
Fotos nach. `--neu` rechnet alles neu.

Weitere Angaben: `yoloe:yoloe-26l-seg.pt@1280` rechnet mit größerem Bild.
`--nur-auswerten` startet kein Modell und liest die gespeicherten Läufe.

### 6. Bericht lesen

Je Modell steht da, bei welcher Schwelle es B2 einhält und wie viele Tassen
es dann findet, getrennt für nah und fern und je Entfernung. Am Ende steht
das Ergebnis. Der Bericht enthält nur Zahlen und Modellnamen, keine Fotos.

## Sicherheit und Daten

- Fotos, Beschriftung und Ergebnisse liegen außerhalb des Repositorys. Die
  Werkzeuge lehnen einen Ordner im Repository ab (AGENTS.md, Regel 5).
- Gewichte der Modelle liegen in `~/.cache/amadeus_ki_sehen/gewichte` und
  im Zwischenspeicher von Hugging Face, nicht im Repository.
- Die Beschriftungsseite ist ohne Angabe nur auf dem eigenen Rechner
  erreichbar und verlangt den Schlüssel aus dem Terminal.
- Kein Werkzeug sendet an den Roboter. `aufnehmen.py` hört nur zu.

## Tests

```bash
python3 -m unittest discover -s ki_sehen/tests
```

## Rückfall

Den Ordner nicht benutzen oder den Commit zurücknehmen. Fotos und
Ergebnisse unter `~/amadeus_bilder` von Hand löschen. Am Roboter ist
nichts zurückzunehmen.

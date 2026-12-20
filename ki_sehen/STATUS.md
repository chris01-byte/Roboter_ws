# ki_sehen – Stand

Einziger Stand dieser Linie. Konzept: [KONZEPT.md](KONZEPT.md) (Entwurf 0.1).

## Nächster Schritt

**S-1 am KI-Rechner:** Kamera fest auf etwa 19° stellen, etwa 200 Fotos
aufnehmen und beschriften, dann die Modelle vergleichen (Schritte in der
[README](README.md); oder den lokalen Agenten mit [AUFTRAG.md](AUFTRAG.md)). Danach entscheidet Christopher mit Zahlen über Sucher
und Prüfer. Kein Antrieb nötig.

## 20.12.2026: Aufnahmeseite mit Live-Bild und Auftrag für den lokalen Agenten

Christopher bat am 20.12.2026 um einen Ablauf, bei dem er „immer nur klicken
und bestätigen“ muss, mit einem Sichtfenster der Kamera während der ganzen
Zeit.

**Gebaut:**

- `aufnehmen.py` startet jetzt ohne weitere Angabe eine Seite (Port 8771):
  Live-Bild aus der Bildweitergabe mit Raster und Rahmen, Fotoplan
  (1 bis 3,5 m je 20 Fotos, 60 ohne Tasse), Hinweis fürs nächste Foto,
  großer Knopf mit Selbstauslöser, „Letztes Foto löschen“. Gespeichert wird
  das erste Bild nach dem Countdown. Fotos in falscher Größe (Vorgabe
  640 × 360) und doppelte Bilder werden abgelehnt. `--stand` zeigt den
  Fortschritt als Text, `--terminal` ist der alte Ablauf.
- `sehen/seite.py`: gemeinsame Teile beider Seiten (Schlüssel, Antworten).
- `AUFTRAG.md`: Auftrag für den lokalen KI-Agenten. Er richtet Arbeitskopie,
  Kamera und Seiten ein, gibt Christopher die Links und berichtet am Ende.
  Er sieht keine Fotos an.

**Geprüft:** 110 Tests grün. Seite im Browser mit nachgestellter Kamera auf
Handygröße durchgespielt: Live-Bild, Countdown, Speichern, Platzwechsel,
Löschen, Sperre bei 320 × 180, ohne Schlüssel 403.

**Nicht geprüft:** mit ROS und echter Kamera; der Auftrag ist noch nie
gelaufen.

## 17.12.2026: Werkzeuge für S-1 gebaut

Auftrag des Projektinhabers im Gespräch: „Bereite S-1 vor und ich
bestätige, dass wir die OAK auf einen festen Winkel fixieren.“ Davor am
selben Tag die Entscheidungen E-S1 bis E-S5 (KONZEPT 10).

**Gebaut** (Branch `claude/ki-sehen-s1`, abgezweigt von
`claude/ki-auftraege` auf `c6d5758`):

- `sehen/bildsatz.py`: Bildsatz als Ordner mit Fotos und `bildsatz.json`
  (Wortliste deutsch → englisch, je Foto Rahmen, Entfernung, geprüft).
  Erste Wortliste: Tasse („cup“, „mug“) als Ziel; Flasche, Glas, Schüssel,
  Fernbedienung als Beiwörter. Schreiben ins Repository wird abgelehnt.
- `sehen/treffer.py`: Zuordnung über die Überdeckung der Rahmen, Kriterien
  B1 und B2, Suche der kleinsten Schwelle, die B2 einhält, Paar aus Sucher
  und Prüfer, Zeit.
- `sehen/modelle.py`: YOLO-World und YOLOE (ultralytics), Grounding DINO
  und LLMDet (transformers), dazu eine Attrappe für Tests. Zeit und
  Grafikspeicher je Modell.
- `werkzeuge/vergleichen.py`: Lauf, Ablage, Bericht, Ergebnis als JSON.
  Rückgabewert 0 nur, wenn ein Sucher oder ein Paar die Kriterien belegt
  erfüllt (B1 für nah und fern, B2 mit mindestens 50 Fotos ohne Tasse).
- `werkzeuge/beschriften.py` mit `beschriften.html`: Rahmen im Browser
  ziehen; nur mit Schlüssel, nur Bilder aus dem Bildsatz.
- `werkzeuge/aufnehmen.py`: speichert das JPEG der Bildweitergabe
  (`/oak/semantic/rgb/compressed`).
- `beispiel/`: zwölf erfundene Bilder.

**Geprüft:**

- 90 Tests grün mit Python 3.11, 3.12 und 3.13, ohne Grafikkarte, Netz und
  ROS. Die Aufrufe von ultralytics und transformers sind darin nachgebaut.
- Echte Modelle ohne Grafikkarte auf drei Probebildern aus dem Netz (keine
  Wohnung): `yolov8s-worldv2.pt`, `yoloe-11s-seg.pt`, `yoloe-26s-seg.pt`,
  Grounding DINO tiny und LLMDet tiny fanden die zwei Fernbedienungen im
  Bild. Die ganze Kette mit Ablage, Paaren und Bericht lief damit durch.
  Fassungen dabei: ultralytics 8.4.244, transformers 5.27.1, torch 2.16.0.
- Die Beschriftungsseite im Browser: Rahmen ziehen, entfernen, speichern,
  Foto ohne Gegenstand; ohne Schlüssel 403.
- Dabei gefunden und behoben: ultralytics legt Hilfsdateien (Textmodell,
  bis 600 MB) im Arbeitsordner ab. Während des Ladens ist das jetzt der
  Gewichte-Ordner, damit nichts im Repository landet.

**Nicht geprüft:**

- Kein Lauf auf der RTX 3090: Zeiten (B4) und Grafikspeicher (B5) sind
  ungemessen.
- Kein Foto der Mastkamera. Ob ein Modell B1 und B2 erfüllt, ist offen.
- `aufnehmen.py` lief nicht mit ROS; geprüft sind nur die Teile ohne ROS.
  Es ist ein zweiter Zuhörer neben `semantic_perception` auf demselben
  Thema; auch das ist nicht erprobt.
- SAM 3 und ein Sprachmodell mit Bild als Prüfer sind nicht angebunden.

**Nachtrag 17.12.2026:** Der Projektinhaber hat die Grenzen B1 bis B5
bestätigt („Grenzen gelten“; KONZEPT 10, E-S8).

**Am Roboter und an der App geändert:** nichts.

**Rückfall:** Ordner nicht benutzen oder Commit zurücknehmen.

## Offen

- Bildgröße beim Suchen: Der Kamerastart ohne Angabe liefert 320 × 180,
  S-1 misst mit 640 × 360 (`oak_params_slam.yaml`). Welches Profil die
  Kamera in S-3 nutzt, hängt an der Last auf dem Jetson und ist offen.
  Befund vom 18.12.2026 beim Schreiben der Fotoanleitung.
- E-S7: Nahsensor für selbst gewählte Standplätze (KONZEPT 7).
- Ob das Tiefenbild der OAK für S-4b die freie Fläche vor dem Tisch prüfen
  darf (berührt die Entscheidung vom 04.11.2026).
- Widerspruch bei der Kameraneigung: `AGENTS.md` nennt waagerecht,
  `oak.launch.py` veröffentlicht 18,94°. Wird in S-2 mit dem festen Winkel
  bereinigt, als eigener Sensor-Schritt.

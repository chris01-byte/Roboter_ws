# KI-R0 – der Flur im Stand (Jetson, 29.11.2026, 12:24 bis 15:50)

Auftrag: diese `AUFTRAG.md`. Ausgeführt auf `8c574ca`, kein Build. Bericht
auf dem Jetson: `~/ki_erkundung_bericht_kir0.md` (von Christopher
hochgeladen und hier ausgewertet). **Amadeus hat sich nicht bewegt:** sieben
Stackstarts ohne Motorfreigabe, an allen sieben Plätzen „kein
Motorschreiber“ und „ohne Fahrbefehl“ belegt; kein Missionsstart.

## Ergebnis

Sieben Aufnahmen im Stand (p1 bis p5 nach der Tabelle, p6 und p7 auf
Christophers Anweisung). Christopher hat die Plätze nicht nach der
Beschreibung aufgestellt: „ich habe bei allen messungen nicht auf die
Beschreibung geachtet wie der Roboter positioniert werden soll weil das
praktisch nicht so einfach zu realisieren ist“.

| Platz | Vermessen (Breite, Richtung, Entfernung vom Roboter aus) | KI | Christopher |
|---|---|---|---|
| p1 | Nr. 1: 0,77 m, 93° links, 1,44 m (nicht im Foto) | unklar | offene Tür |
| p1 | Nr. 2: 1,04 m, vorn, 1,89 m | offene Tür, **gewählt** | offene Tür |
| p2 | Nr. 1: 0,76 m, 61° rechts, 1,67 m (nicht im Foto) | offene Tür, keine Wahl | offene Tür |
| p2 | – | – | **die Tür vor ihm, im Foto sichtbar, ohne Nummer**; Blatt etwa 80° ins Zimmer |
| p3 | Nr. 1: 0,78 m, 16° links, 2,06 m | Durchgang, **gewählt** | offene Tür (Bad) |
| p3 | Nr. 2: 0,80 m, 20° rechts, 1,22 m | Wand | offene Tür (Schlafzimmer); die Kamera sah durch die Tür auf eine Wand |
| p4 | Nr. 1: 0,61 m, 83° rechts, 1,88 m (nicht im Foto) | unklar | offene Tür |
| p4 | Nr. 2: 0,72 m, 14° rechts, 2,21 m | Durchgang, **gewählt** | offene Tür (vor ihm) |
| p4 | – | – | **Küchentür, 68,5 cm, im Foto sichtbar, ohne Nummer** |
| p5 | Nr. 1: 0,74 m, 51° rechts, 1,71 m (nicht im Foto) | Durchgang, keine Wahl | offene Badtür |
| p5 | – | – | **Küchentür direkt in Blickrichtung, ohne Nummer** |
| p6, p7 | keine Öffnung | nicht gefragt | **Schlafzimmertür direkt vor ihm, offen** (Blatt 75°, dann 90°); dahinter ein Kleiderschrank |

- **Die KI:** an drei Plätzen gewählt, jedes Mal eine echte offene Tür; nie
  etwas Falsches. Antwort in 1,0 bis 1,6 s.
- **Das Fahrwerkzeug** (`messen`) sendete nirgends etwas: an p1 „keine
  türbreite Öffnung“ (1,04 m), an p3 „zu nah an der Tür (0,49 m)“ und
  „Strecke 2,80 m, erlaubt 2,5 m“, an p4 „zum Drehen nicht genug Platz
  (0,24 m frei, nötig 0,37 m)“.
- **Hauptbefund:** Offene Türen **direkt vor ihm** bekamen keine Nummer
  (p2, p5, p6, p7), dazu die Küchentür an p4. Christopher: „Warum der
  Eingang nicht erkannt wurde muss geklärt werden.“ Die Gründe stehen im
  Protokoll der Vermessung auf dem Jetson (`vermessung_pruefen.py`), sind
  aber noch nicht ausgegeben.
- **Neu: die Küchentür ist nur 68,5 cm breit** und „muss aber auch
  durchfahren werden können“ (Christopher). Das Fahrwerkzeug fährt heute
  nur durch Öffnungen, die 0,65 bis 0,95 m breit vermessen sind; die
  Vermessung liegt an echten Türen meist 7 bis 13 cm unter der wahren
  Breite.

## Vorhersagen

H-7 trifft zu (das Werkzeug sendet im Flur nichts). H-2 trifft nicht zu:
Eine Scheinöffnung quer über den Flur erschien an keinem Platz; die
Rechnung an künstlichen Wänden lag hier falsch. H-4 trifft an p2 zu (Tür
mit Blatt im Zimmer ohne Nummer). H-1, H-3, H-5, H-6 sind nicht beurteilbar,
weil die Plätze anders standen.

## Abweichungen

- Plätze nicht nach der Beschreibung (oben); p7 nicht im Auftrag.
- F-Flur gestellt, aber nicht beantwortet; die Maße des Flurs fehlen weiter.
- In `wahl` an p1 und p4 eine Meldung von rclpy beim Beenden
  (`InvalidHandle`), ohne Folgen (rc=0, Wahl gültig).

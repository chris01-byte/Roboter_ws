# K-7 – Fahrten durch die Küchentür über die Rampe (31.12.2026, mit Antrieb)

Auftrag: diese `AUFTRAG.md` (Überschrift beim Archivieren ergänzt, sonst wie übergeben,
Stand `abcb649e`; dort heißt er K-6y). Ausgeführt auf dem Jetson, **mit neuem Build**
(Release `k7-20261231_1319`, `k7.env`; Build rc=0 in 191 s, 25 Pakete im Install). Freigabe
wörtlich „freigegeben, bereit“ (13:42:16). Bericht `~/handkartierung_bericht_k7.md`, von
Christopher hochgeladen. Hier nur Zahlen der Werkzeuge; Deutung und Folgen stehen in KONZEPT
2.54 und 10.51.

## Unter Humble und ohne Antrieb

Tests: 821 bestanden (1 übersprungen), 512 bestanden, 1054 bestanden (18 übersprungen), keiner
fehlgeschlagen. Start ohne Antrieb mit allen Schaltern BEREIT, keine Fehlerzeile.

## Fahrten (ein Start, 13:58 bis 14:07)

| Nr. | von | nach | Weg | Dauer | enge Türen | Küchentür |
|---|---|---|---|---|---|---|
| 1 | Labor | Küche | 9,4 m | 203 s | 0,75 und 0,62 m | durch, allein |
| 2 | Küche | Wohnzimmer | 12,9 m | 280 s | 0,62 und 0,73 m | durch, allein |
| ohne Wertung | Wohnzimmer | Labor | 10,9 m | 199 s | 0,73 und 0,75 m | – |

Alle angekommen, keine Berührung gemeldet, keine Hilfe („Nein, keine Hilfe“). Rückfahrten 0,
Klemmen 0, „collision ahead“ 0, Freigabe des Standorts entzogen 0.

- **Schwelle der Küchentür mit Rampe:** seitlich Median 0,5 cm, höchstens 1,0 cm; Räder
  höchstens 5 cm zu viel (K-6v/K-6w ohne Gummi: 2,2 cm und 49 cm; K-6x mit Gummi und Anheben:
  4,9 cm und 67 cm).
- **Türen ab 0,72 m:** 4 von 4; an der Labortür (0,75 m) in Fahrt 1 seitlich 16 cm.
- **Gerade Etappen:** 35, davon 32 auf der Linie des Lasers und 3 das letzte Stück geradeaus.
- **Von selbst weitergefahren:** 2-mal, beide in Fahrt 2. Einmal stand an der Wohnzimmertür
  „etwas im Weg, das nicht zur Karte gehört“ (22 von 208 Scans), einmal war der Standort kurz
  nicht bestätigt.
- **Radsensoren:** 5 Halte (`wheel_missing_stale_or_invalid`), davon 3 in Fahrten; jedes Mal
  ging es von selbst weiter.
- **Einparken ging zuerst nicht:** 1-mal, „Ankunft am Parkpunkt nicht frei“ (0,73 m).
- **Räder:** Richtungswechsel bis zum halben Sollwert im Median 0,45 bis 0,55 s je Fahrt und Rad
  (in der kurzen Fortsetzung von Fahrt 2 mehr, bei 2 und 3 Wechseln).
- **Last:** `rustdesk` 57 % und `claude-desktop` 29 % eines Kerns vor dem Start; Last (1 min) am
  Ende der Fahrten 13 bis 15 bei sechs Kernen.

## Christopher (wörtlich)

- 13:36:52 „Rampe gut“ (nach der Probe von Hand)
- 14:07:06 „Wir können die Fahrt beenden ich bin voll und ganz zufrieden“
- 14:13:30 „Nein, keine Hilfe“

Ob die Rampe danach noch fest lag, ist nicht beantwortet.

## Nachlese (nur lesend, noch nicht ausgeführt)

`laser_nachlese.py` zählt aus der Aufzeichnung dieses Laufs die Messfehler des Lasers. Es startet
nichts und gibt nur Zahlen aus. In der Wohnzimmertür stand in Fahrt 2 ein Mensch (Christopher,
01.01.2027); Teil 2 der Ausgabe zeigt damit zugleich, wie ein Mensch in den Zahlen aussieht.

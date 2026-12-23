# K-6w – Selbst heilen, selbst weiterfahren, Standort selbst suchen (22./23.12.2026, mit Antrieb)

Auftrag: diese `AUFTRAG.md` (Überschrift beim Archivieren um „– ausgeführt
am 22./23.12.2026, archiviert“ ergänzt, sonst unverändert). Ausgeführt auf dem
Jetson mit `23f4cd8`, **mit neuem Build** (Release `k6w-20261222_2139`,
`k6w.env`; Build rc=0 in 174 s, 14 Pakete). Freigabe wörtlich „Freigegeben,
bereit“ (22:30:00). Bericht `~/handkartierung_bericht_k6w.md`, von Christopher
hochgeladen. Hier nur Zahlen der Werkzeuge; Deutung und Folgerungen stehen in
KONZEPT 2.49.

## Unter Humble (Frage 1)

Tests der Auswertung 221 bestanden, 1 übersprungen; Pakete 873 (1
übersprungen), 872 (17 übersprungen), 1046 und 288 bestanden, keiner
fehlgeschlagen. Start ohne Antrieb mit allen Schaltern BEREIT, eigene
Laserpunkte in der gepolsterten Kontur 0; bei der Probe wartete Amadeus 4-mal
und versuchte es 3-mal von selbst neu.

## Fahrten (Fragen 3 und 6)

| Start | Schalter | Fahrten | angekommen | Ende |
|---|---|---|---|---|
| Lauf 1, Start 1 | heilen, weiterfahren | 7 | 3 | hing an der Küchentür, 3 min ohne Fortschritt |
| Lauf 1, Start 2 | wie vorher | 0 | 0 | nicht bereit: Standort nicht eindeutig (1,12 statt 1,15) |
| Lauf 1, Start 3 | wie vorher | 2 | 1 | hing in der Küchentür, 3 min ohne Fortschritt |
| Lauf 2, Start 1 | dazu selbst suchen | 1 | 0 | nicht bereit: 7 bis 9 Laserpunkte in der Kontur |
| Lauf 2, Start 2 | wie vorher | 6 | 5 | „fertig für heute“ |

Zusammen 16 Aufträge, 9 angekommen (Bericht: 15 ohne den vorzeitig
angetippten in Lauf 2, Start 1). Keine Berührung gemeldet.

| Raum | Aufträge | angekommen |
|---|---|---|
| Labor | 3 | 3 |
| Wohnzimmer | 1 | 1 |
| Flur | 5 (dazu 1 vorzeitig angetippt) | 3 |
| Küche | 6 | 2 |

## Küchentür (Frage 4)

Nach der Zeitleiste der geraden Etappen; „Linie“ ist die Mittellinie, nach der
er zuletzt fuhr.

| Fahrt | Linie | Ergebnis |
|---|---|---|
| Lauf 1.1: Flur → Küche | Laser (−5 bis −6 cm) | durch |
| Lauf 1.1: Küche → Flur | Laser und Karte | durch, danach von Christopher abgebrochen |
| Lauf 1.1: Wohnzimmer → Küche | Karte (−2 cm) | steht 33 cm nach dem Parkpunkt: vorn links 0 cm, rechts 21 cm frei; 36 Laserpunkte im Haltebereich |
| Lauf 1.1: von dort zum Flur | – | dreht nicht frei („collision ahead“ 496-mal), Ende nach 3 min |
| Lauf 1.3: Flur → Küche | nicht eingeparkt („Weg des Planers“) | steht in der Tür: links 2 cm, rechts 5 cm, geradeaus 2,3 m frei; „collision ahead“ 521-mal, Ende nach 3 min |
| Lauf 2.2: Labor → Küche | Karte (−2 cm) | steht 33 cm nach dem Parkpunkt: vorn links 0 cm, rechts 22 cm frei, 5 Punkte in der Kontur; Kollisionsmonitor hält |
| Lauf 2.2: vor der Tür → Küche | Laser (−2 bis −6 cm) | durch |
| Lauf 2.2: Küche → Labor | Laser und Karte | durch; dabei Standort einmal verloren und selbst wiedergefunden, Berichtigung 29 cm |

## Radsensoren, Standort, Last (Fragen 2, 5, 7)

- **Radsensoren:** 4 Halte in allen Starts (K-6v: mehrere je Lauf mit
  Verriegelung), alle `wheel_missing_stale_or_invalid`, je 1,1 s; danach
  dieselbe Fahrt weiter oder im Stand frei. **Keine Verriegelung.** Im Stand
  mit Antrieb 0 Halte in 6 min.
- **Weiterfahren:** 47-mal gewartet, 43-mal von selbst neu versucht.
- **Standort in Lauf 2:** nach dem Verschieben von Hand mit einer eigenen
  Drehung (87°) nach 34 s wiedergefunden; in der Küchentür nach 9 s im Stand.
- **Befehlskette:** Lücken über 0,2 s im Regler 9, 2 und 8 (K-6v Lauf 3: 233).
- **Last:** Fahrtor 51 bis 56 % eines Kerns, `rustdesk` 37 bis 40 %,
  `claude-desktop` 23 bis 25 %; Last (1 min) meist 9 bis 15, einmal 20.

## Christopher (wörtlich)

- 23:08:20 „warum kommt er nicht weiter?“; 23:09:54 „warum fährt er nicht
  rückwärts“; 23:11:21 „hängt“
- 23:22:56 „ich dachte er kann durch kleine fahrtn selber seinen standort
  ermitteln“ (Lauf 1, dort war die eigene Standortsuche noch aus)
- 23:32:39 „er hängt wieder in der tür fest und kommt nicht weiter“
- 23:53:48 „ich erlaube dir einen erneuten lauf 2 ich brauche die daten“
- 00:08:00 „er steht vor der tür und kommt nicht weiter“
- 00:18:00 „ich konnte sehen wie er an der Türschwelle zur Küche
  weggedriftet ist und selber nach korregiert hat, sehr gut“; „fertig für
  heute“

## Abweichungen vom Auftrag

- Leseblock als Hilfsskript im Hintergrund; in zwei Schritten gekürzte
  Bildschirmausgabe (Dateien vollständig).
- Lauf 2, Start 1: 6 statt 4 Minuten auf Bereitschaft gewartet. Danach ein
  zweiter Start von Lauf 2 auf Christophers ausdrückliche Erlaubnis.
- Amadeus wurde in Lauf 2 während der wartenden Fahrt von Hand bewegt, ohne
  das vereinbarte „versetze“.
- Die beiden freiwilligen Proben (in den Weg stellen, versetzen) hat
  Christopher nicht ausdrücklich gemacht.
- Den Grund, warum er in Lauf 1.3 nicht einparkte, nennt nur das Protokoll am
  Jetson (`$SH_PR/k6w/…/raumfahrt.log`, Zeilen „Einparken: Weg des Planers“).

Die Aufzeichnungen liegen am Jetson unter `$SH_PR/k6w/` (Lauf 1.1 1,1 GB,
Lauf 1.3 304 MB, Lauf 2.2 681 MB).

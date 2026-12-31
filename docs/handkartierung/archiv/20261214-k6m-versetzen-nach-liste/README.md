# K-6m – Versetzen nach fester Liste mit `suchen` und `bewegung_scharf` (14.12.2026, ohne Antrieb)

Auftrag: diese `AUFTRAG.md` (Überschrift beim Archivieren um „– ausgeführt
am 14.12.2026, archiviert“ ergänzt, sonst unverändert). Ausgeführt am
14.12.2026 von 06:56 bis 07:55 auf dem Jetson mit `c016134`, **ohne Antrieb
und ohne Build** (Release `k6l-20261213_1930`, Code seit `da15e53`
unverändert, geprüft). Zwei Starts: Der erste meldete „HWT-Prüfung nicht
bereit (wheel_missing_stale_or_invalid)“, weil der Not-Halt noch gedrückt
war; nach Christophers „jetzt bereit“ ein Neustart. Ende mit genau einem
SIGINT, danach „Nichts läuft.“. Bericht `~/handkartierung_bericht_k6m.md`,
von Christopher hochgeladen. Nur Zahlen der Werkzeuge.

## Ergebnis

**Alle fünf Handgriffe hat der Wächter bemerkt, und Amadeus fand sich jedes
Mal selbst wieder; der Punkt in der App stimmte jedes Mal.**

| Handgriff | Freigabe entzogen (vor „steht“) | Suchaufträge | wiedergefunden nach „steht“ | braucht Hilfe | Punkt in der App |
|---|---|---|---|---|---|
| H1 auf der Stelle drehen | ja (19 s vorher) | 1 | 4 s | 0 | ja |
| H2 etwa 1 m gerade schieben | ja (24 s vorher) | 1 | 6 s | 0 | ja |
| H3 in den Flur tragen | ja (39 s vorher) | 1 | 4 s | 0 | ja |
| H4 halbe Drehung im Flur | ja (23 s vorher) | 1 | 7 s | 0 | ja |
| H5 zurück ins Labor tragen | ja (42 s vorher) | 2 | 11 s | 0 | ja |

- Jede Freigabe entzog `bewegung_scharf` („Bewegung ohne Befehl erkannt“ und
  „Wiederfinden: Freigabe entzogen“ in derselben Sekunde, Grund „Amadeus
  wurde ohne Fahrbefehl bewegt“). Auch beim **geraden Schieben** (H2):
  Laut Odometrie drehte Amadeus dabei 14° (von Hand schiebt niemand ganz
  gerade), Weg 0,00 m. Ein wirklich drehfreies Schieben ist damit weiter
  nicht gemessen.
- **Die Lageprüfung bemerkte das Tragen zusätzlich:** in H3 25 von 40
  Proben widerlegt, Verlust nach 7 s; in H5 28 von 39 widerlegt.
- In H5 löste der Zusatz während der Suche ein zweites Mal aus (Amadeus
  wurde noch bewegt), daher zwei Suchaufträge.
- Rechenzeit der Lageprüfung am Roboter: Median 16,5 ms, höchstens 454 ms
  (beim Versetzen in Abschnitten Median 250 bis 370 ms).
- Zwischen der Nachricht H1 und dem ersten Bemerken lagen 217 s
  (Christopher begann später); bei H2 bis H5 33 bis 58 s.

## Befund nebenbei: Die Räume haben keine Fahrziele mehr

- Alle sechs Räume melden „kein Fahrziel“. Zu Beginn von K-6l (13.12.2026)
  hatten vier Räume ein Fahrziel; ab der 28. Lesung in K-6l stand „kein
  Raum mit Fahrziel“. Der Code des Raumspeichers ersetzt beim Ändern eines
  Raums den ganzen Raum; schickt die App einen Raum ohne Fahrziel, ist es
  weg. **Geklärt am 14.12.2026:** Christopher hat die Fahrziele selbst in der
  App entfernt, „um es etwas aufzuräumen“; kein Fehler der Software.
- Ohne Fahrziele sind Raumfahrten nicht möglich. Vor dem nächsten
  Fahrauftrag die Fahrziele in der App neu setzen.

## Abweichungen

- Der zweite Start meldete „NICHT BEREIT: … kein Raum mit Fahrziel …“; der
  Auftrag sah dafür kein Weitermachen vor. Der Agent fragte, Christopher
  antwortete „Ja, weitermachen“ (ohne Antrieb ohne Folgen; der Befund steht
  oben).

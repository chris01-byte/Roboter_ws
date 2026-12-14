# K-6o – neuer Build mit Selbstheilung nach Sensor-Halt und Startplatz 20 cm, Raumfahrten (14.12.2026, mit Antrieb)

Auftrag: diese `AUFTRAG.md` (Überschrift beim Archivieren um „– ausgeführt
am 14.12.2026, archiviert“ ergänzt, sonst unverändert). Ausgeführt am
14.12.2026 von 19:39 bis 20:35 auf dem Jetson mit `23b2492`, **mit neuem
Build** (Release `k6o-20261214_1943`, `k6o.env`; Build rc=0 in 176 s, 14
Pakete). Tests der Auswertung 287 bestanden, Tests der Pakete 1685
bestanden, 18 übersprungen. Freigabe wörtlich „bereit, fahrt freigegeben“
(19:55:44). Kurzprüfung ohne Antrieb BEREIT, Start mit Antrieb gleich
BEREIT. Bericht `~/handkartierung_bericht_k6o.md`, von Christopher
hochgeladen. Nur Zahlen der Werkzeuge.

Christopher dazu (wörtlich, im Chat nach der Fahrt): „Die neuen Testfahrten
waren leider nicht überzeugend! Vom Gefühl sind diese Fahrten schlechter
gelaufen als die aller ersten! Mir ist aufgefallen das der Roboter egal von
welcher Position nicht in das Schlafzimmer und das Bad fahren wollte.
Außerdem kam er dieses mal überhaupt nicht in die Küche.“

## Die Fahrten

| Nr. | Ziel | Ausgang | Weg | Grund laut Auswertung |
|---|---|---|---|---|
| 1 | Flur | angekommen | 5,23 m | |
| 2 | Bad | fehlgeschlagen | 4,57 m | in der Badtür (lichte Breite etwa 66 cm) 4 cm Luft links, 12 cm rechts; Regler „collision ahead“, gab auf |
| 3 | Bad | fehlgeschlagen | 0,00 m | aus derselben Stelle, Regler gab nach 1,9 s auf |
| 4 | Schlafzimmer | „Weg versperrt“ | 0,00 m | fünfmal kein Weg; auf der gespeicherten Karte allein getrennt |
| 5 | Flur | fehlgeschlagen | 0,00 m | aus der Badtür, Weg mit Umkehr, Regler gab nach 1,6 s auf |
| 6 | Schlafzimmer | „Weg versperrt“ | 0,00 m | wie 4 |
| 7 | Flur | angekommen | 4,42 m | |
| 8 | Schlafzimmer | „Weg versperrt“ | 0,00 m | wie 4 |
| 9 | Küche | fehlgeschlagen | 4,48 m | Weg 12,31 m; am Ende 1 bis 2 cm Luft seitlich, „collision ahead“ |
| 10, 11 | Schlafzimmer | „Weg versperrt“ | 0,00 m | wie 4 |
| 12 | Labor | angekommen | 4,60 m | |
| 13 | Schlafzimmer | „Weg versperrt“ | 0,00 m | wie 4 |
| 14 | Küche | fehlgeschlagen | 3,84 m | Weg 12,80 m mit Umkehr; das Fahrtor hielt vor dem Ende 8,8 s lang Befehle zurück (Teil C: `tor_gesperrt_vorher`), kurz danach „HWT-Sperre ohne Erkunder geloest“ – passt zum einen Sensor-Halt des Kreisels |

- Lage in allen Fahrten gut: Wandtrefferquote 96 bis 100 %, Laser zur
  Karte 2,4 bis 3,9 cm, Lageprüfung nie zweimal widerlegt.
- Selbstheilung: 1 HOLD des Kreisels (`raw_driver_not_ready`, Kreisel
  „degradiert“, 1 Fehler in Folge), danach „HWT-Sperre ohne Erkunder
  geloest“, **ohne Neustart**.
- Wächter: zwei Drehungen von Hand zwischen Fahrten (99°, 296°), beide
  bemerkt und wiedergefunden (22 und 32 s).
- Haltebereich des Kollisionsmonitors in allen Halten leer (0 Punkte);
  neuer Auslöser 0-mal. Gehalten hat in K-6o die Konturprüfung des Reglers
  („collision ahead“ 132-mal), nicht der Kollisionsmonitor.
- Nebenbei: 102-mal „rosbridge_websocket: Write queue full, dropping
  outgoing message“ in Fahrten (die App-Verbindung kam nicht mit), ein
  Modbus-Fehler am Motor 1 (Reg 0x0027).

## Auswertung: warum es schlechter wirkte als K-6j

**1. An der Fahrsoftware hat sich seit K-6j nichts geändert.** Zwischen dem
Build von K-6j (`09c93b5`) und dem von K-6o (`23b2492`) sind
`nav2_params_real.yaml`, `nav2_raumfahrt.yaml`, der Baum
`navigate_to_pose_raumfahrt.xml` und `kollisionsmonitor_raumfahrt.yaml`
unverändert; die neuen Nav2-Parameter (`nav2_freikommen.yaml`) lädt der
Start nur mit `freikommen` (aus). Geändert wurden Wiederfinden,
Selbstheilung, Startprüfung und Freikommen (aus): Sie verbessern das
Bemerken von Versetzen und Sensor-Halten, nicht das Durchfahren von Türen.
Das Fahrtor gab in den Fahrten 99 % der Reglerbefehle weiter.

**2. Gefahren wurde zu anderen Zielen.** In K-6j hatten nur Labor, Flur,
Küche und (später) Wohnzimmer ein Fahrziel; Schlafzimmer und Bad nicht. In
K-6o gingen 8 von 14 Fahrten zu Schlafzimmer und Bad, die Amadeus noch nie
erreicht hat. Je Ziel:

| Ziel | K-6j (vor dem Versetzen) | K-6n | K-6o |
|---|---|---|---|
| Labor | 2 von 2 | – | 1 von 1 |
| Flur | 2 von 2 | 1 von 1 | 2 von 3 (der Fehlversuch aus der Badtür) |
| Wohnzimmer | 1 von 1 | 0 von 1 (Türzarge) | – |
| Küche | 1 von 2 (einmal kein Weg) | 0 von 1 | 0 von 2 |
| Bad | kein Fahrziel | 0 von 1 | 0 von 2 |
| Schlafzimmer | kein Fahrziel | – | 0 von 6 |

**3. Schlafzimmer: für den Planer auf der Karte nicht erreichbar.** Alle
sechs Versuche: kein Weg, und laut Auswertung ist das Fahrziel auf der
gespeicherten Karte allein (gepolstert wie die Kostenkarte) vom Standort
getrennt – egal, wo Amadeus stand. Der Planer rechnet Amadeus als Kreis von
0,28 m (`robot_radius`, globale Kostenkarte); er braucht etwa 56 cm frei
plus eine Rasterzelle (5 cm). Irgendwo auf dem Weg ins Schlafzimmer ist die
Karte schmaler; wo und warum (Türöffnung auf der Karte schmaler als in
Wirklichkeit, etwa durch das Türblatt bei der Kartierung, oder das Fahrziel
in einem abgeschlossenen Teil des Raums), ist nicht gemessen. Die App prüft
beim Setzen eines Fahrziels nur 50 cm Freiraum, nicht, ob der Planer
hinkommt.

**4. Bad und Küche: Türen um 66 cm.** Amadeus ist 46 cm breit, die
Kontur des Reglers hat 2 cm Polster, die Kostenkarte 5 cm Raster. In der
Badtür stand er mit 4 cm Luft links; die Konturprüfung des Reglers meldete
„collision ahead“, und der Regler gab auf. Aus dieser Stelle kam er nicht
mehr weg (auch nicht in den Flur), bis Christopher ihn drehte. In der Küche
dasselbe Bild wie in K-6j: einmal 1 bis 2 cm seitlich, einmal nach vielen
Drehphasen aufgegeben. Diese Türen gehen nur, wenn Amadeus auf wenige
Zentimeter mittig fährt; in K-6j gelang das einmal.

**Folge für die Entscheidung Weg A/B (KONZEPT 10.23):** In K-6o hielt nie
der Kollisionsmonitor, sondern die Konturprüfung des Reglers. Eine Änderung
nur am Kollisionsmonitor hätte in K-6o keine Fahrt gerettet; an der
Türzarge (K-6n) hätte sie geholfen.

## Nachgemessen und entschieden (14.12.2026)

- Christopher hat die Türen nachgemessen (wörtlich): „Badtür und
  Küchentür sind 68 Zentimeter breit. Das Schlafzimmer lassen wir jetzt mal
  außen vor. Die Tür ist breit genug, aber zwischen Bett und Ankleideschrank
  sind nur 60 Zentimeter.“ Amadeus (46 cm) hat in Bad- und Küchentür je
  etwa 11 cm Luft; zwischen Bett und Schrank braucht der Planer mehr als
  60 cm (KONZEPT 10.24).
- Auslöser des geraden Freikommens nachgemessen (Teil C, wie der Knoten zum
  Zeitpunkt der Frage des Baums): An der Küchentür in K-6j (Fahrt 8)
  sendete der Regler 1,50 s lang null, Anlass „regler“, die gerade
  Spurregel erlaubte 0,40 m – der gebaute Auslöser hätte gegriffen. In K-6o
  ergab jeder der vier Halte des Reglers („Controller patience exceeded“)
  den Anlass „regler“. An Badtür (Fahrt 2) und Küche (Fahrt 9) kam Amadeus
  aber im Bogen an: gerade Spurregel 0,00 m.

## Abweichungen

- Zwei Drehungen von Hand ohne vorheriges „versetze“ (je Weg 0,00 m, also
  kein Grund für X1 nach der Regel); der Wächter bemerkte beide.
- Den Traceback von `localization_guard` gab es in K-6o nicht; sein Text
  bleibt offen.

Die Aufzeichnung `$SH_PR/k6o/aufz/` bleibt am Jetson liegen; nicht löschen,
nicht kopieren.

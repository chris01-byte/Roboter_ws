# Entwurf: Gebogenes Zurücksetzen (Folgepaket „Spur rückwärts“)

Stand 15.12.2026. Wiederhergestellt und ergänzt nach der Entscheidung des
Projektinhabers vom 15.12.2026 (KONZEPT 10.26): „gehe nach der Auswertung das
gebogene zurücksetzen an und wenn das fertig ist überlegen wir uns was für
enge türen“.

## 0. Herkunft dieses Entwurfs

Der Sicherheitsentwurf vom 13.12.2026 (KONZEPT 10.19, „Arbeitsunterlage in
der Cloud“, 1237 Zeilen) ist mit dem Arbeitsordner der damaligen Sitzung
verloren gegangen. Erhalten sind:

- der Regelbaustein `src/robot_navigation/robot_navigation/freikommen_weg.py`
  (Commit G1) mit seinen Tests; er enthält die Regel selbst (Abschnitte 2.2
  bis 2.7 des alten Entwurfs) mit jeder Zahl und ihrem Grund;
- im Sitzungsverlauf die Zusammenfassung nach der Gegenprüfung, die Tabelle
  der Commits (alter Abschnitt 6.1) und die Prüfungen am Jetson (alter
  Abschnitt 7.2);
- KONZEPT 10.19 und 10.20.

Dieser Entwurf übernimmt daraus Regel, Commitfolge und Prüfungen. Neu
festgelegt (mit **neu** markiert) ist, was nur im verlorenen Text stand,
vor allem der Ablauf zwischen Knoten und Fahrtor (alter Abschnitt 3.2).
Damit er nicht noch einmal verloren geht, liegt er im Repository.

## 1. Was das Paket tut

Bleibt Amadeus an einer Engstelle hängen, nachdem er auf der Stelle gedreht
hat oder im Bogen kam, macht er seine eben gefahrene Bewegung rückwärts
rückgängig, auch Bögen und Drehen auf der Stelle, und lenkt dabei. Danach
plant Nav2 neu. Das gerade Freikommen bleibt erhalten; das gebogene ist ein
eigener Unterschalter.

Bedingungen des Projektinhabers (11.12. und 13.12.2026): nur auf der eigenen,
eben gefahrenen Spur; höchstens 0,4 m; kein Punkt des Gehäuses schneller als
0,05 m/s; der Rand von 2 cm neben der eigenen Spur bleibt; nur in laufender
Raumfahrt mit bestätigter Lage; der Kollisionsmonitor bleibt die letzte
Instanz. Nach hinten sieht Amadeus nichts (Mastschatten): Dass dort frei
ist, nimmt nur die Spurregel an.

## 2. Die Regel (Commit G1, unverändert bis auf 2.4 und die Gegenprüfung vom 15.12.2026)

- **Aufnahme:** Das Fahrtor zeichnet im Modus `mission` Lagen (x, y, Gier im
  Odometrierahmen) aus Vorwärtsfahrt und Drehen auf der Stelle auf, ein
  Punkt je 1 cm Eckenweg, nur bei frischer, gleicher Kennung der Stetigkeit.
  Drehlagen nur, wenn das Tor in den letzten 3,2 s eine Drehung gleichen
  Vorzeichens ausgegeben hat. Immer: Drehung laut Rädern gegen Drehung laut
  Kreisel, gleitend über 25 s; Unterschied über 0,3 × Drehung + 0,02 rad
  leert die Spur (`hand_oder_schlupf`).
- **Abschnitt:** Bei einer Anfrage friert das Tor den jüngsten Abschnitt ein:
  höchstens 0,40 m Gehäuseweg (Weg der schnellsten Ecke, auch beim Drehen,
  Lesart A), endet bei Alter (25 s), Lücke (5 cm) und vor dem dritten
  Stückwechsel. Die Achse muss mindestens 0,20 m zurück können: 0,15 m
  wie beim geraden Paket plus die 5 cm, die der Rückfolger vor dem Anfang
  des Wegs endet (bis 15.12.2026 0,19 m; die Achse kam dann nur 0,147 m
  zurück, Befund der Gegenprüfung). Nach gerader Anfahrt endet es damit bei
  29,7° Drehen (vorher 31°), mit der Kürzung für die Frist bei 26,4°.
- **Abstand:** Jede Lage der Rückfahrt liegt mit allen vier Ecken höchstens
  14,8 mm (`D_ABBRUCH_M`) neben denselben Ecken einer Lage des Wegs (bis
  15.12.2026 15 mm: Die Reserve trägt jetzt 1,85 statt 1,5 mm Gierdrift,
  weil die Frist seit G1b bis 16,5 s läuft und bis 1 s bis zum ersten
  Befehl und 1 s Auslauf dazukommen; Befund der Gegenprüfung). Daraus
  folgt (Satz 1 und 2): Das Gehäuse liegt höchstens 2 cm außerhalb der
  Fläche, die es auf diesem Weg vorwärts überstrichen hat.
- **Station:** Die Zuordnung zum Weg wandert nur rückwärts (Fenster −5 cm /
  +1,5 cm); mehr als 5 mm vor: `umkehr`.
- **Je Befehl:** Wert (v ≤ 0, Gehäusetempo höchstens 0,049 m/s), Rampe im
  Takt gegen den zuletzt ausgegebenen Wert (0,12 m/s², 0,30 rad/s²),
  Richtung rückwärts entlang des Wegs (höchstens 90°, Bremsen ausgenommen),
  Vorschau des Bogens bis zum Stillstand (höchstens 14,8 mm vom Weg).
- **Je Rad (Anlauf-Sicherung, `freikommen_gleichlauf`):** im Anlauf höchstens
  0,010 m/s Gehäusetempo, bis beide Räder 0,2 s folgen; Gleichlauf, gemessenes
  Tempo; jeder Richtungswechsel eines Rads beginnt einen neuen Anlauf.
- **Ende:** Weg bis auf zwei Anhaltewege zurückgelegt (`weg`), Abweichung,
  Umkehr, 3,5 s ohne 1 cm Fortschritt, Frist.

### 2.4 Änderungen an G1 vor dem Bau (Commit G1b, **neu**)

1. **Grenze je Rad 0,036 m/s** (zusätzlich zum Gehäusetempo 0,049 m/s). Grund:
   derselbe Befund wie beim geraden Paket (Gegenprüfung F0, Befund 2,
   `da4ef46`): Bleibt ein Rad stehen, läuft die schnellste Ecke 1,362-mal so
   schnell wie das laufende Rad. Mit 0,036 m/s je Rad bleibt sie auch dann bei
   0,049 m/s. Der alte Entwurf hatte das als „Variante B“ angeboten
   (Frage 9.1 Nr. 9); das gerade Paket fährt seit dem 13.12. so. Kosten:
   gerade Stücke 27 % langsamer, Drehen unverändert (Räder dort höchstens
   0,024 m/s).
2. **Frist aus dem Baum von heute:** `time_allowance` ist seit `6cf4949`
   18 s (vorher 15 s). `FRIST_MAX_S` = 18 − 1,5 = 16,5 s. Die Frist rechnet
   mit dem langsamsten Gehäusetempo, das die Grenze je Rad zulässt
   (gerade: 0,036 m/s), statt mit 0,049 m/s. Bei 0,40 m und zwei
   Stückwechseln kürzt das Tor den Abschnitt auf 0,34 m.

## 3. Ablauf zwischen Knoten und Fahrtor (**neu**, alter Abschnitt 3.2)

Aufgaben wie im alten Entwurf (Frage 9.1 Nr. 1 und 2): Der Knoten
`freikommen` regelt mit einem Folgeregler (`Rueckfolger`); das Fahrtor prüft
nur und erzeugt nie einen Befehl. Es veröffentlicht den eingefrorenen Weg
einmal je Anfrage.

1. **Anfrage:** Der Knoten (Zustand `prueft` bestanden) sendet auf
   `/fahrtor/freikommen_anfrage` (std_msgs/String) einmal
   `{"schema": "freikommen_anfrage.v1", "anfrage": n}` mit einer neuen
   ganzen Zahl n ≥ 1.
2. **Weg oder Ablehnung:** Das Tor prüft dieselben Sperrgründe wie bei der
   geraden Aktivierung (NOT-AUS … Raddrehung, Stillstand 0,3 s, kein
   Reglerbefehl, Zähler) und rechnet `freikommen_weg.rueckweg`. Geht es,
   friert es den Weg ein und veröffentlicht ihn auf
   `/fahrtor/freikommen_weg` (dauerhaft, Tiefe 1; Schema
   `fahrtor_freikommen_weg.v1`, `aktivierung` = n). Sonst steht im Stand
   `anfrage` = n und der Sperrgrund. Je n rechnet das Tor höchstens einmal.
3. **Erster Befehl:** Der Knoten liest den Weg mit `aktivierung` = n und
   sendet ab dem nächsten Takt Befehle (v ≤ 0, w beliebig) auf
   `/cmd_vel_freikommen_raw`, mit der Rampe aus dem Stand. Der erste
   gültige Befehl binnen 1,0 s nach dem Einfrieren aktiviert die Rückfahrt
   (Zähler wie beim geraden Paket: zwei je Stelle, vier je Fahrt); danach ist
   die Spur verbraucht. Schon der erste Befehl ungleich null verbraucht den
   Weg, auch wenn eine Prüfung ihn ablehnt (je Weg ein Versuch). Kommt
   keiner: `weg_verfallen`. Ein Befehl ohne eingefrorenen Weg:
   `keine_anfrage`, nach einem verworfenen Weg dessen Grund (etwa
   `weg_verfallen`, `hand_oder_schlupf`; seit der Gegenprüfung vom
   15.12.2026). Eine Anfrage während einer Rückfahrt oder ihres Auslaufs
   verwirft das Tor.
4. **Folgen:** Jeder Befehl wird geprüft (2, Befehl und Rad), jede
   Odometrie gegen den Weg (Station). Das Tor beendet die Rückfahrt mit dem
   ersten Grund; der Knoten sieht ihn im Stand.
5. **Ende:** Der Knoten hält an, wenn er den Weg bis auf 5 cm zurückgelegt
   hat, wenn das Tor `weg` meldet oder wenn nach mindestens 0,15 m
   Gehäuseweg der Drehring in drei Scans frei ist. Dann wie heute fünf
   Nullen und Stillstand.

Stand des Tors mit Unterschalter: Schema `fahrtor_freikommen.v2` = alle
Felder von v1 und `gebogen` (true), `anfrage`, `weg_bereit`, `weg_m`,
`station_m`, `abstand_m`, `stueckwechsel`, `weg_punkte` (G3). Ohne
Unterschalter bleibt v1 unverändert. Der Knoten rechnet seine Frist mit
`stueckwechsel` des Tors und endet spätestens 18,4 s nach Beginn der
Anfrage (Wächter des mission_manager 20 s).

Warum eine eigene Anfrage statt des ersten Befehls (wie beim geraden
Paket): Nach Drehen auf der Stelle ist die erste Bewegung der Rückfahrt ein
Zurückdrehen; welches, weiß der Knoten erst aus dem Weg. Ein gerader
Anfragebefehl stünde dann genau quer zum Weg (Richtungsprüfung an der Grenze
von 90°).

## 4. Fahrtor (Commit G2, Schutzbereich)

- Parameter `allow_freikommen_gebogen` (echter Wahrheitswert, Vorgabe
  false, nur beim Start setzbar); true nur mit `allow_freikommen` true, sonst
  startet das Tor nicht. Mit false legt das Tor nichts Neues an: Themen,
  Stand v1 und Verhalten wie heute (Differenztest).
- Mit true: Abo der Anfrage, Weg-Thema, `freikommen_weg.Aufnahme` statt der
  geraden Spur; die Drehung laut Rädern kommt aus
  `/fusion/hwt601/wheel_odom_raw` (wie die Anlauf-Sicherung), die Drehung
  laut Kreisel aus der Gier von `/odom`; jeder Ausgang im Modus `mission`
  geht an die Drehprüfung.
- Eingang: `linear.x` zwischen −0,049 und 0, `angular.z` höchstens
  0,127 rad/s (Gehäusetempo 0,049 beim Drehen), alles andere null.
- Prüfungen je Takt: Sperrgründe wie heute, `konflikt`, Frist
  (`freikommen_weg.frist_s`), `befehl_grund` (Wert, Rampe, Richtung,
  Vorschau), Grenze je Rad, `Gleichlauf.befehl` mit beiden Radsollwerten.
- Je Odometrie: `Station` (`abweichung`, `umkehr`, `weg`,
  `ohne_fortschritt`), Drehprüfung (`hand_oder_schlupf`), Lücken und Sprünge
  wie heute.
- Neue Gründe: `keine_anfrage`, `weg_verfallen`, `lage_neben_spur`,
  `hand_oder_schlupf`, `raeder_fehlen`, `umkehr`, `rampe`, `richtung`,
  `vorschau`, `rad_zu_schnell`.

## 5. Laser im Weg (Commit G3, Schutzbereich)

`weg_belegt`: Laserpunkte, die im Gehäuse an einer noch zu fahrenden Lage
des Wegs lägen (Rechteck der Kontur ohne Polster, Lagen im Abstand 1 cm vom
jetzigen Stand bis zum Anfang), außer Punkten im jetzigen Gehäuse (eigene
Punkte; K-6l: keine im Umriss). Mehr als 3 (wie der Haltebereich): bei der
Anfrage keine Rückfahrt, während der Rückfahrt Ende. Das deckt die Seite
beim Zurückdrehen, die der Kollisionsmonitor nicht prüft. Hinten sieht der
Laser nichts; dort gilt weiter nur die Spurregel und „ohne Fortschritt“.

## 6. Knoten (Commit G4)

- Parameter `gebogen` (Vorgabe false: Knoten wie heute).
- `Rueckfolger` (ROS-frei, `freikommen_rueckfolger.py`): aus Weg, Lage und
  Station ein Befehl (v ≤ 0, w), der rückwärts entlang des Wegs zeigt, mit
  Vorsteuerung aus der Wegrichtung und Rückführung von Quer- und
  Winkelfehler; Gehäusetempo im Anlauf 0,008 m/s, nach dem Gleichlauf mit
  Rampe bis 0,045 m/s, je Rad höchstens 0,034 m/s; Rampe je Achse mit
  Abstand unter der Grenze des Tors. Eigenschaftstest über Zufallswege mit
  verzögertem Rad, Latenz und Rundung: Kein Befehl darf an einer Prüfung des
  Tors scheitern, die Ecken bleiben deutlich unter 15 mm.
- Vorschau des Haltebereichs entlang des Wegs
  (`freikommen_befund.haltebereich_vorschau_weg`): Wie weit bleibt StopVorne
  frei, wenn Amadeus dem Weg folgt? Unter dem Mindestweg: keine Rückfahrt.
- Neue Kennwörter, die der mission_manager in Klartext übersetzt (G5).

**Gebaut (G4 und Nachbesserungen nach der Reihe FG, KONZEPT 2.31):**

- Richtung je Takt: die Rückwärtsrichtung des Wegs und Abweichungen bis
  30° in Stufen; gewählt wird die, die nach 3 cm am nächsten am Weg liegt,
  nie vorwärts und nie eine, bei der das langsamere Rad beim Tempo dieses
  Befehls unter 1,5 mm/s liefe (ein Rad unter 1 mm/s wird null gesendet,
  und ein stehendes Rad bestätigt das Fahrtor nach einem Wechsel nicht).
  Bis zur Gegenprüfung galt ein festes Verhältnis 0,3: Im Anlauftempo nach
  einem Wechsel lief das langsame Rad damit 0,99 mm/s (Ende `anlauf`), und
  enge Bögen fuhr der Rückfolger im Zickzack mit Radwechseln.
- Radwechsel (ein Rad kehrt um, Drehen ↔ Fahren): vorher auf 0,004 m/s
  bremsen, warten, bis Amadeus laut Odometrie 0,2 s langsam ist, dann
  wechseln und langsam bleiben, bis das Fahrtor danach neu Gleichlauf
  meldet; das gilt ab dem Wechsel der Richtung, auch wenn das Fahrtor ihn
  einen Takt später sieht. Ein Wechsel, den die Richtung nicht vorsah,
  wird null statt Gegenrichtung.
- **Uhr ohne Fortschritt im Anlauf:** Solange der Gleichlauf nicht beide
  Räder bestätigt hat (Beginn, nach jedem Radwechsel), steht die Uhr ohne
  Fortschritt im Fahrtor (Station) und im Knoten; den Anlauf begrenzt das
  Fahrtor mit 3 s (`anlauf`). Vorher summierten sich am Wechsel Bremsen,
  Ruhe, Wechselverzug des Servos und Bestätigung über die 3,5 s.
- **Folgegrenze** (nach FG): Kein Rad bekommt einen Sollwert, zu dem sein
  gemessenes Tempo (Radsensoren, wie das Fahrtor sie liest) nicht im Band
  des Gleichlaufs läge: nicht unter (ist − 3 mm/s + 1 mm/s) / 1,5; nach
  bestätigtem Gleichlauf nicht über (ist − 1 mm/s) / 0,5, bis zum
  Anlauftempo immer, später nie unter ist + 1,5 mm/s (sonst blieb der
  Rückfolger im Kriechen stehen). **Bremsen in Stufen:** ein Rad wird höchstens alle
  0,1 s langsamer (Bremszeit des Servos in der Raumfahrt), so erreicht der
  Servo jede Stufe. Geplant wird mit 0,015 m/s² und 12 cm Vorausschau auf
  einen Wechsel; im Modell mit Servo überfuhr Amadeus mit 0,025 m/s² und
  8 cm Wechselstellen (Ende `vorschau`), mit 0,015 und 12 cm nicht.
- **Nach der Gegenprüfung (15.12.2026):** höchstens ein Radwechsel je
  Rückfahrt; vor einem zweiten endet sie zwei Anhaltewege vorher regulär
  (zwei Wechsel mit je etwa 3 s Servo-Standzeit passen nicht in die Frist).
  Das Anlauftempo gilt schon 5 mm vor der Wechselstelle. Der Befehl ändert
  sich höchstens alle 45 ms (Taktverzug von Knoten und Tor: zwei Schritte
  in einem Takt des Tors endeten mit `rampe`). Ein Gleichlauf zählt nach
  einem Wechsel erst, wenn der Knoten dazwischen einen Stand ohne
  Gleichlauf gesehen hat (der Stand kommt einen Takt später). Im Modell mit
  Servo: 40 Zufallswege mit drei Bremsanteilen alle regulär, Abstand
  höchstens 10 mm, Dauer höchstens 0,98 der Frist.
- Vorschau des Haltebereichs mit **Saum** (nach FG): Auch ein Punkt, der
  unterwegs bis auf 2 cm an StopVorne herankommt und dabei näher ist als
  beim Start, zählt (Rauschen des Lasers).

## 7. Übrige Commits

| Nr. | Inhalt | Schutzbereich |
|---|---|---|
| G1b | `freikommen_weg.py`: Grenze je Rad, Frist aus 18 s (2.4) | ja |
| G2 | Fahrtor gebogen (4) | ja |
| G3 | Fahrtor `weg_belegt` (5) | ja |
| G4 | Knoten, `Rueckfolger`, Vorschau entlang des Wegs (6) | wie Schutzbereich |
| G5 | mission_manager: Kennwörter und Texte | Pflichtvergleich |
| G6–G8 | Start: Argument `freikommen_gebogen` (nur mit `freikommen`), mit Antrieb erst mit `RUECKWAERTS_PROBE_GEBOGEN`; Tor bekommt `allow_freikommen_gebogen`, Knoten `gebogen`; `raumfahrt.launch.py`, `start_raumfahrt.sh` | G7 ja |
| G12 | Simulation: Schalter, Reihe auf den Familien G1, G2 und G4 | nein |
| G9 | `raumfahrt_pruefen.py --freikommen-gebogen` | nein |
| G11 | `freikommen_probe.py`: Antriebsprobe mit Drehen (FK-PG, FK-LG) | ja |
| G13 | Unterlagen | nein |

Rückfall je Commit: `freikommen_gebogen:=false` (Vorgabe). G1b, G2, G3, G7,
G11 ganz: Commit zurücknehmen. Nach jedem Commit laufen alle Tests mit
„aus“ grün; jede Schutzprüfung hat eine Gegenprobe (Fehler einbauen, Test
schlägt fehl).

## 8. Simulation (G12)

Wie 10.25: zuerst erfundene Grundrisse, nie die echte Wohnung zum
Einstellen. Gemessen wird in der Welt: wahre Lage gegen wahren Weg, Überstand
über die überstrichene Fläche, Gehäuseweg, Eckentempo, Berührungen; und ob
der nächste Versuch gelingt (`danach_durch`), nicht nur, ob er zurücksetzt.
Vergleich mit Grundlinie und geradem Freikommen auf G4 (KONZEPT 2.28,
2.29), mehrere Läufe, weil dieselbe Fahrt von Lauf zu Lauf kippt.

## 9. Am Roboter

Nichts, bis die Simulation trägt. Dann ohne Antrieb (P-G4 bis P-G7 des
alten Entwurfs: Rechenzeit, Knoten unter Humble, Start mit
`--freikommen-gebogen`, eigene Laserpunkte), danach die Antriebsprobe mit
Drehen (FK-PG aufgebockt, FK-LG im Labor), je mit eigener festgehaltener
Freigabe. Ohne Beleg (`RUECKWAERTS_PROBE_GEBOGEN` = None) startet
`freikommen_gebogen` mit Antrieb nicht.

## 10. Offene Frage an den Projektinhaber

„Wenn Amadeus sich eben auf der Stelle gedreht hat und dann hängen bleibt:
Soll das Zurückdrehen zu den 40 cm zählen (so ist es gebaut: dann kann er
nach höchstens etwa 30° Drehen noch knapp 20 cm zurückfahren), oder darf er
eine Drehung bis 90° zusätzlich zurücknehmen?“ Empfehlung: zählen lassen
(Lesart A). Gebaut wird Lesart A; eine andere Antwort ändert nur G1.

## 11. Was der Entwurf nicht löst

- Im Modell einer Tür (alter Entwurf 5.1) erlaubt die Regel an 64–97 % der
  Halte beim Drehen eine Rückfahrt, danach ist die gewollte Drehung nur in
  25–58 % frei. Durch eine enge Tür bringt sie Amadeus nicht sicher; das
  Durchfahren enger Türen ist eine eigene, spätere Aufgabe (10.26).
- Seitlichen Schlupf sieht die Regel nicht; die Gierdrift zwischen Aufnahme
  und Rückfahrt begrenzt `SPUR_ALTER_S` (K-6l: 2°/h im Stand, Pausen bis
  10°/h).
- Hinten bleibt blind; ein Hindernis dort zeigt nur fehlender Fortschritt.
- **Langer Wechselverzug:** Steht ein Rad nach dem Umkehren 2 s und länger
  (am Servo nicht gemessen; K-6h maß 1,25 bis 3 s für große Wechsel mit
  der Rampe des Glätters), dreht das andere Amadeus im Anlauftempo so weit
  um das stehende, dass die Bugecke den Korridor verlässt (Ende
  `abweichung`, sicher). Bis 1,8 s endet die Rückfahrt im Modell regulär.
  Die Antriebsprobe FK-PG misst die Standzeit bei kleinem Tempo.
- **Zeit je Radwechsel:** Die Frist rechnet 1 s je Stückwechsel; ein
  Radwechsel braucht mit dem Servo etwa 3 s. Darum fährt der Rückfolger
  höchstens einen Radwechsel je Rückfahrt (Weg dahinter wird nicht
  genutzt). Steht ein Rad beim Umkehren 1,5–1,8 s, endet die Rückfahrt im
  Modell bis 1 cm vor ihrem Ende mit `zeit` (sicher).
- **Odometrie-Lücken:** Während einer gebogenen Rückfahrt nimmt das Tor
  Odometrie bis 0,5 s alt hin (Lücke bis 0,35 s, wie das gerade Paket;
  `sensor_timeout` des EKF). Die Reserve rechnet mit 30 Hz (1,6 mm zwischen
  zwei Nachrichten). Im Modell der Gegenprüfung mit einem Sender, der an der
  Grenze der Richtungsprüfung dreht, lag das Gehäuse bei 30 Hz 11,2 mm, bei
  Lücken von 0,34 s 15,1 mm und bei einer Lücke von 0,48 s 16,4 mm neben
  der überstrichenen Fläche, also immer unter 2 cm; der Rückfolger dreht
  viel sanfter. Eine engere Grenze erst, wenn P-G4 die Abstände der
  Odometrie am Jetson gemessen hat (erst messen).
- **Kürzung nachzählen:** Die Kürzung für die Frist zählt Stückwechsel im
  ganzen Abschnitt, nicht nur im gekürzten; das kostet bis etwa 2 cm Weg
  (sicher, bewusst nicht gebaut).

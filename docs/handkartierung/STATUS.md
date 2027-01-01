# Handkartierung in der App – aktueller Status

**01.01.2027: Der nächste Auftrag am Roboter ist eingetragen: die erste Suche nach einer Tasse
(K-6z, „S-3“). Der Antrieb ist gesperrt, bis Christopher die Fahrt vor Ort freigibt.**
- **Christopher:** „du kannst der anderen Session sagen, dass sie den ersten Auftrag für die Suche
  nach Gegenständen vorbereiten kann.“ Geschrieben hat ihn die OAK-Session (Zweig
  `claude/oak-gegenstaende`, Commit `790574d3`); in [AUFTRAG.md](AUFTRAG.md) steht er unverändert.
- **An der Fahrsoftware ändert sich nichts:** Stand K-7 (`k7.env`), kein Build. Neu ist, dass die
  Mastkamera mitläuft und der KI-Rechner an jedem Halt nach einer Tasse sucht. Erst eine Prüfung
  ohne Antrieb, dann sechs Fahrten (Küche, Wohnzimmer, Labor, zweimal); Räume tippt nur
  Christopher.
- **Vor dem Eintragen geprüft:** Die Sperre ist zu, geht nur mit dem Datum der Freigabe auf und
  danach wieder zu (an einer Kopie geprobt). Der Code gleicht K-7, der Start mit Antrieb ist
  derselbe wie am 31.12. Neben der Fahrsoftware gelten nur acht Namen von Kamera und Sucher als
  erlaubt; ein fremder Knoten, eine gestörte Fahrbefehlskette oder ein ausgefallener
  Kollisionsmonitor bleiben ein ernster Grund. Am Roboter lief davon noch nichts.
- **Nach der Sitzung:** Auftrag archivieren und hier wieder „keiner“ eintragen.

**31.12.2026: K-7 gefahren: Mit der Rampe fährt Amadeus allein durch die Küchentür. Drei Fahrten,
drei angekommen, ohne Hilfe. Kein Auftrag, die Software bleibt eingefroren (KONZEPT 2.54, 10.51).**
- **Christopher:** „Wir können die Fahrt beenden ich bin voll und ganz zufrieden“, zur Hilfe:
  „Nein, keine Hilfe“. Gefahren sind Labor → Küche → Wohnzimmer → Labor, geplant waren zwölf.
- **Die Rampe wirkt:** seitlich gerutscht im Median 0,5 cm (ohne Gummi 2,2 cm), die Räder zählten
  höchstens 5 cm zu viel (vorher 49 cm). Hinein und hinaus je einmal, ohne Anheben.
- **Sonst:** sechs von sechs engen Türen, keine Klemme, kein Zurücksetzen, keine Berührung
  gemeldet; nach kurzen Halten fuhr er jedes Mal von selbst weiter. Alle Tests unter Humble
  bestanden.
- **Grenze:** Zwei Durchfahrten durch die Küchentür belegen noch keine Zuverlässigkeit.
- **Stand am Roboter ist jetzt K-7** (`k7.env`), der Weg zurück `k6x.env`.
- **Die Fahrsoftware ist auf `main`** (31.12.2026, Christopher: „ja auf main“; Pull Request 108 als
  Merge-Commit `3f7b51e1`, vorher alle Prüfungen grün). Am Roboter ändert das nichts. Der Zweig
  `claude/blissful-pasteur-s1eivj` bleibt bestehen; der Jetson holt weiter von dort.
- **Nach `main`** kommen `claude/ki-auftraege` und `claude/oak-gegenstaende` erst nach ihren Tests
  und je einem eigenen Ja von Christopher (Plan vom 26.12.2026).
- **Geklärt:** An der Wohnzimmertür hielt er in Fahrt 2 zu Recht. Christopher stand dort kurz in
  der Tür; danach fuhr er von selbst weiter.
- **Offen, nur lesend am Jetson:** Messfehler des Lasers zählen (Bitte der HomeMY-Fahrsimulation,
  unten). Das Programm dafür liegt fertig im
  [Archiv](archiv/20261231-k7-kuechentuer-rampe/laser_nachlese.py);
  es braucht nur die Aufzeichnung von K-7, keinen Start. **Für HomeMY wichtig:** Seine Zählregel
  hält auch Türlaibungen und Stufen für Messfehler. Im erfundenen Raum ganz ohne Messfehler
  zählte sie 5 %, in unserer Simulation 41 %; das Programm nennt darum beide Zahlen.

**27.12.2026: Gemessen: Ohne Signal drehen die Motoren weiter. K-7 bleibt startbereit.**
- Christopher hat für HomeMY einen Motor derselben Baureihe am Tisch gemessen (KONZEPT 10.50): Mit
  Drehzahlbefehlen, wie Amadeus sie sendet, dreht er ohne Signal weiter; ein normaler Stopp wirkt
  nach 0,1 s. So war es schon angenommen, an Software und Auftrag ändert sich nichts.
- **Für K-7 wichtig:** Fällt der Jetson oder das Kabel mitten in der Fahrt aus, hält Amadeus nur noch
  der Funk-Not-Halt oder der Not-Halt am Gerät an. Der Funk-Not-Halt gehört bei jeder Fahrt in
  die Hand; so steht es im Auftrag (Nachricht N).
- **Nach K-7 mit erledigen, nur lesend** (Bitte der HomeMY-Fahrsimulation, 28.12.2026): am Jetson aus
  den Standphasen einer Fahraufzeichnung zählen, wie oft der Laser einen Strahl verliert und wie
  oft neben einer Kante ein Punkt in der Luft liegt. `/scan_normiert` genügt; die Rechnung ist
  `measuring_faults` in HomeMy, `src/homemy_lidar_bringup/homemy_lidar_bringup/lidar_check_core.py`.
  Weitergegeben werden nur die Zahlen. Für Amadeus wichtig: In der HomeMY-Simulation schloss ein
  einziger solcher Punkt eine enge Tür in der Kostenkarte. Zeigt K-7 ungeklärte Wartezeiten an
  Türen, zuerst hier nachsehen. Ein Filter dagegen ist vorgemerkt, nicht beauftragt.

**26.12.2026: K-7 kann starten. Am Jetson ist alles unverändert.**
- **Klargestellt** (Christopher): „Ich meinte mit leer sein nicht, dass die kompletten Ordner und
  Daten, die wir auf dem JSON haben, weg sind, sondern nur, dass da keine Daten sind, die er
  jetzt irgendwo abspeichern muss, noch im Repo. Sonst ist alles beibehalten wie immer auf dem
  JETSON.“ (Mit „JSON“ ist der Jetson gemeint.) Ein Eintrag vom selben Vormittag, K-7 müsse
  warten, war ein Missverständnis und gilt nicht mehr.
- **Entschieden am 26.12.2026** (Plan der HomeMY-Session, Christopher: „Ja, du hast die Freigabe
  von mir, den Plan, den du erstellt hast, durchzuführen.“): Nach einer gelungenen K-7-Fahrt
  kommt dieser Zweig (Pull Request 108) nach `main`, danach `claude/ki-auftraege` und
  `claude/oak-gegenstaende`. Nur als Merge-Commit, nicht als Squash, und mit grünen Prüfungen.
  Alte Zweige bis dahin nicht löschen.
- **Prüfungen auf GitHub repariert** (Christopher: „Möchtest du in der Zeit die roten
  Prüfungen auf GitHub angehen?“), vorher im selben Abbild nachgespielt und dort alle grün. Keine
  Ursache lag in der Fahrsoftware: Vier Prüfungen fehlten ROS, Pakete oder
  `ROS_LOCALHOST_ONLY=1`; in der fünften stürzte ein Testprogramm zufällig ab
  (15 von 24 Läufen, `tools/simulation/slam_grid_regression.cpp`). Zwei Prüfungen hatten rund 240
  neuere Tests still ausgelassen, die laufen jetzt mit. Die Mac-Prüfung bricht ab und zu ab, wenn
  GitHub keinen Mac frei hat; dann einmal neu starten.
- **Vorab-Beleg für K-7:** Die Tests aus Schritt 4 des Auftrags bestehen auch unter Humble, nicht
  nur unter Jazzy (Abbild `ros:humble-ros-base-jammy`, CycloneDDS wie am Jetson): 4a 821 (1
  ausgelassen), 4b 512, 4c 1053 (19 ausgelassen; einer mehr, weil dort Nav2 fehlt). Dazu 372 Tests
  der Aufträge und 165 des Antriebs. Schritt 4 bleibt am Jetson trotzdem Pflicht.
- **Bis K-7 gefahren ist, unter `src/` nichts ändern:** Schritt 1 des Auftrags lässt nur
  `robot_navigation` zu. Die Reparatur hat dort nichts geändert.
- **Nebenbei entstanden:** eine Sicherung von Karte und Räumen aus dem Export vom 19.12., mit der
  echten Kartensoftware geladen; Christopher hat sie als ZIP. Am Jetson sind die Fahrziele von
  Flur, Labor und Küche neuer. Die Karte kommt nie ins Repository.
- **Nächster Schritt:** Christopher gibt den Prompt für K-7 an den Agenten am Jetson.

**25.12.2026: Auftrag für den Roboter: K-7 bauen, prüfen und zwölf Fahrten, jede durch die
Küchentür über die neue Rampe (KONZEPT 10.49, 10.50). Noch keine Fahrt freigegeben; der
Antrieb bleibt gesperrt, bis Christopher vor Ort freigibt.**
- **Auftrag** (Christopher): „Schreibe mir den Prompt für K-7 für den lokalen Agenten“. In
  [AUFTRAG.md](AUFTRAG.md) heißt er K-6y, weil das Startskript nur die Stufe K-6 mit Antrieb
  fahren lässt.
- **Neu am selben Tag, vor dem Start:** Christopher hat mit dem Gummi eine kleine Rampe über
  die Küchenschwelle gebaut. Ob Amadeus allein hinüberkommt, ist noch nicht geprüft: zuerst
  von Hand darüber schieben, dann zwölf Durchfahrten als Anfang der neuen Reihe von 30 (10.45).
- **Probe in der Simulation:** dieselben zwölf Fahrten in einem Start, zwölf von zwölf
  angekommen, 38 Minuten, keine Berührung. Die Rampe selbst kommt darin nicht vor.
- **Für später vorgemerkt** (10.50): gerades Verschieben mit zwei Laserbildern bemerken. Was
  die Motoren tun, wenn die Datenleitung ausfällt: beantwortet, siehe oben (27.12.2026).
- **Nicht gleichzeitig** mit dem Maßband-Test der OAK (S-2, Linie `ki_sehen`): beide brauchen
  den Jetson.
- **Nächster Schritt:** Christopher gibt den Prompt an den Agenten am Jetson und lädt danach
  `handkartierung_bericht_k7.md` hoch.

**24.12.2026 (spät): K-7, vier kleine Verbesserungen an der Software, gebaut und in der
Simulation geprüft (KONZEPT 10.48, 2.53). Danach gilt das Einfrieren wieder. Am Roboter ist
nichts geändert, es gibt keinen Auftrag.**
- **Entscheidung** (Christopher): „Du Darfst die vier Punkte an der Software noch
  ändern und das wird dann die K-7 okay?“ Einmalige Ausnahme vom Einfrieren.
- **Mittelbreite Türen (K-7.1):** Er sieht unterwegs alle 30 cm nach, ob er einparken kann.
  Kein Halt mehr vor der Tür in allen Vergleichsfahrten; der Fall ist aber selten, und das
  Einparken kostet rund 25 s je Tür.
- **Zurücksetzen (K-7.2):** beginnt erst mit ruhigen Rädern. Der Abbruch „anlauf“ ist in
  einem Test mit dem echten Fahrtor nachgestellt und behoben.
- **Prüfung vor dem Start (K-7.3):** nennt Programme, die schon Rechenzeit brauchen.
- **Simulation (K-7.4):** mit gemessenem Schreibtakt folgt der Antrieb fast wie der echte
  (Richtungswechsel 0,60 statt 1,12 s, Roboter 0,45 s). Frühere Reihen stellten enge Türen
  eher zu schlecht dar.
- **Eingefroren** ist jetzt der Stand mit K-7 (`src/` und `tools/` wie in `7481ec9`, danach
  nur Unterlagen); am Jetson liegt weiter K-6x, dort ist nichts zu tun.
- **Nächster Schritt:** der Auftrag vom 25.12.2026 (oben). Die OAK hat eine eigene Linie
  (`AGENTS.md`).

**24.12.2026 (abends): Software eingefroren, Hardware unverändert (KONZEPT 10.47). Es
gibt keinen Auftrag.**
- **Entscheidung** (Christopher): „An der Hardware baue ich erst mal nichts und die
  Software können wir auf diesem guten Stand erst einmal einfrieren.“
- **Eingefroren:** `src/` und `tools/` wie in `45d8e82`; am Jetson Release
  `k6x-20261224_1111` mit `k6x.env`. Dort ist nichts zu tun.
- **K-6x** ist nach 8 von 30 Durchfahrten beendet und
  [archiviert](archiv/20261224-k6x-tuerpaket-kuechentuer/).
- **Was er kann, was nicht, und wie es weitergeht:** Tabelle und Liste in 10.47.
- **Nächster Schritt:** keiner, bis Christopher neu entscheidet. Dann zuerst die
  Küchenschwelle (10.46).

**24.12.2026: K-6x, Sitzung 1 am Roboter: Bis zur Küchenschwelle fährt er allein und
gerade, darüber kam er nur mit Anheben. Die Reihe ruht (KONZEPT 2.52, 10.46). Der
Antrieb ist gesperrt.**
- **Ergebnis:** acht Durchfahrten, alle auf der gemessenen Linie, keine Klemme, kein
  Zurücksetzen. Aber Christopher musste ihn jedes Mal anheben: Mit dem Gummi ist die
  Schwelle zu hoch für die kleinen Stützräder. Nach der Zählregel zählt keine als
  „geschafft“. (Die erste Fassung meldete hier „8 von 8 ohne Hilfe“; berichtigt nach
  Christophers Rückmeldung.)
- **Software:** Der Teil vor der Tür, an dem K-6w scheiterte, gelang achtmal, aber nur
  einmal aus dem Labor und nie aus dem Wohnzimmer.
- **Messwerte an der Schwelle** (Rutschen, Dauer) sind durch das Anheben verfälscht.
- **Vorschlag „Antrieb nur alle 100 ms“ erledigt** (2.51): Der Richtungswechsel am
  Rad dauert 0,45 s, die vorher festgelegte Grenze war 0,5 s.
- **Nächster Schritt:** Christopher entscheidet, wie Amadeus über die Schwelle kommt
  (10.46). Vorschlag seit dem Nachmessen (Schwelle 3,5 mm, Rollen 5 mm): zuerst ein
  flacher Keil vor und hinter der Schwelle.
  Keine Fahrt durch die Küchentür, bis das gelöst ist.

**23.12.2026 (spät): Vorschlag „Antrieb nur alle 100 ms ansteuern“ in der
Simulation geprüft (KONZEPT 2.51). An der Software, am Roboter und am Auftrag
K-6x ist nichts geändert.**
- **Auftrag** (Christopher, 23.12.2026): „In Simulation prüfen“. Der Vorschlag kam
  aus der Sitzung zur HomeMY-Fahrsimulation.
- **Ergebnis:** In engen Türen pendelt er um ein Drittel weniger (5,5° → 3,7° über
  alle Türen) und kehrt halb so oft um. Dieselben Fahrten kommen an, keine
  Berührung. In den zwei erfundenen Wohnungen allein ist der Unterschied noch
  kein Beweis.
- **Das Antriebsmodell passt** zu den Messungen K-6h und K-6j, wenn man mit dem
  wirklichen Takt rechnet: 60 ms, nicht 50 ms. Wie der Motor auf 100 ms reagiert,
  hat niemand gemessen.
- **Nebenbefund:** Einmal verweigerte das Fahrtor das Zurücksetzen („anlauf“), weil
  die Räder noch zuckten; er fuhr nach 3 s von selbst weiter und kam an. Das kann
  auch in K-6x vorkommen. Abhilfe erst danach.
- **Nächster Schritt:** unverändert K-6x. Sein Bericht zeigt, ob sich ein kurzer
  aufgebockter Versuch mit 100 ms lohnt.

**23.12.2026 (abends): Der Auftrag für den Roboter ist geschrieben: K-6x,
Türpaket mit 30 Durchfahrten durch die Küchentür (KONZEPT 10.45). Noch keine
Fahrt freigegeben; der Antrieb bleibt gesperrt, bis Christopher vor Ort
freigibt.**
- **Auftrag** (Christopher, 23.12.2026): „ja“ auf die Frage, ob der Auftrag für
  diese Sitzung geschrieben werden soll. Die Fahrten gibt Christopher erst vor
  Ort frei.
- **Voraussetzung:** Das Gummiband klebt auf der ganzen Breite der
  Küchenschwelle und über beiden Kanten. Ohne Gummi geht nur der Teil ohne Fahrt.
- **Ablauf:** neuer Build, Tests, alte Aufzeichnungen nachmessen, Start ohne
  Antrieb, dann fünf Runden Küche, Wohnzimmer, Küche, Flur, Küche, Labor. Etwa
  zweieinhalb Stunden mit Christopher, auf zwei Tage teilbar.
- **Grenze:** ab 28 von 30 ohne Hilfe ist die Tür erledigt; 25 bis 27
  auswerten; unter 25 endet dort die Arbeit an der Software.
- **Geprobt in der Simulation:** Aufzeichner, Beobachtung, Prüfzeilen und
  Auswertungen des Auftrags liefen an zwei gespielten Fahrten durch die
  Küchentür, seine Testblöcke wörtlich in der Cloud. Dabei zwei Fehler gefunden
  und behoben, die die Sitzung gestoppt hätten; zwölf weitere Punkte fand ein
  unabhängiger Leser, alle eingearbeitet (10.45).
- **Fehler im Türpaket gefunden und behoben** (10.44, 2.50): Erstmals fuhr die
  Simulation eine ganze Runde in einem Start. Gleich hinter der Küchentür
  übernahm der normale Regler zu früh, mit dem Heck noch in der Tür, und stand
  bis zu zwei Minuten still. Jetzt fährt er gerade weiter, bis auch das Heck
  hindurch ist: 12 von 12 Fahrten in zwei Reihen angekommen, ohne Warten und ohne
  Berührung; in den zwei erfundenen Wohnungen 7 von 8, wie vorher.
- **Nächster Schritt:** Christopher klebt das Gummi und gibt den Auftrag an den
  Agenten am Jetson.

**23.12.2026 (nachmittags): Türpaket gebaut und in der Simulation geprüft
(KONZEPT 10.44, 2.50). Am Roboter ist davon nichts gelaufen.**
- **Auftrag** (Christopher, 23.12.2026): „Türpaket bauen“, also Bau und
  Simulation, keine Fahrt.
- **Gebaut**, wirksam nur mit `--einparken --annaeherung`: Mittellinie der Tür
  auch bei breiterer Tür und ungenauer Ortung messen; durch Türen unter 0,72 m
  nur gerade auf der Türachse, solange Einparken nach der Karte geht; in der
  Tür schon ab 1 cm Rutschen gegenlenken, soweit die Laserpunkte Platz
  lassen; steht jemand in der Tür, warten.
- **Dazu mit `--freikommen`** (Schutzbereich, eigener Commit): Hält ihn der
  Kollisionsmonitor an einer engen Tür 2 s fest, setzt er **von selbst** gerade
  zurück (höchstens 24 cm, 2 cm/s, nur wo sein Gehäuse eben war) und fährt
  versetzt neu an. Vorwärts fährt er nur, solange der Kollisionsmonitor meldet,
  dass er mit der vollen Kontur rechnet. Nach hinten sieht er nichts.
- **Simulation:** 24 von 25 Fahrten angekommen (Software von K-6w: 14 von 25),
  an der Küchentür 17 von 17 (9 von 17), auch wenn er dort bis 4 cm rutscht;
  keine Berührung. In drei Klemmen setzte er von selbst 22 bis 23 cm zurück und
  kam danach durch. Personen in oder vor der Tür: 4-mal gewartet, einmal
  langsam vorbei, nie zurückgesetzt. Der Fehler von K-6w lässt sich dort jetzt
  nachstellen.
- **Grenzen:** 5 cm Rutschen mitten in der Tür löst keine Software, und
  Zurücksetzen hilft dort nicht; dafür ist das Gummi da. Wo das Zimmer vor
  einer engen Tür zum Einparken zu schmal ist (Bad → Flur, eine Tür in der
  erfundenen Wohnung 1), fährt weiter der normale Regler und kann hängen
  bleiben.
- **Unabhängig gegengeprüft:** zwei Durchsichten des Pakets, alle Befunde behoben
  oder als Grenze festgehalten (10.44). Danach kam nur noch der zweite
  Rechenweg des Planers dazu (gegen endloses Warten am Start), geprüft durch
  Tests und Simulation.
- **Ohne Fahrt am Jetson möglich:** `tools/kartierung/tuer_messung.py` misst an
  den Aufzeichnungen von K-6v und K-6w nach, wie oft die neue Regel die
  Mittellinie gemessen hätte, wie weit er an der Schwelle rutschte und ob er
  an der leeren Tür fälschlich gewartet hätte.
- **Nächster Schritt:** Gummi und die Sitzung am Roboter, siehe oben (K-6x).

**23.12.2026: K-6w ausgewertet (KONZEPT 2.49). Kein aktueller Auftrag.**
- **Ergebnis:** 15 Raumfahrten, 9 angekommen (K-6v: 4 von 31), keine
  Berührung gemeldet. Selbstheilung der Radsensoren: 4 Halte, 4-mal geheilt,
  keine Verriegelung. Eigene Standortsuche: nach dem Verschieben von Hand mit
  einer Drehung wiedergefunden.
- **Küchentür:** Eingeparkt und auf der mit dem Laser gemessenen Linie 6 von 6
  durch (K-6v und K-6w); auf der Linie der Karte 0 von 2; nicht eingeparkt 0
  von 1. Zweimal hing er **vor** der Tür am Wandstück links, einmal gerade in
  der Tür, weil der normale Regler verweigerte. Die Räder standen zweimal noch
  vor der Schwelle.
- **Ursache (eigener Code):** Die Messung der Mittellinie wird verworfen, wenn
  die Tür breiter ist als auf der Karte und die Ortung einige Zentimeter
  daneben liegt; dann gilt die Linie der Karte.
- **Zurücksetzen** war in K-6w aus und an das Paket Annäherung nicht
  angepasst; nach der Karte wäre in allen drei Klemmen hinter ihm Platz
  gewesen.
- **Schwelle:** versetzt ihn und lässt die Räder durchdrehen (einmal rund 35 cm
  Radweg ohne Fahrt). Christopher hat ein dünnes klebendes Gummiband bestellt.
- **Rechenmodell:** mit der heutigen Messung kommen 73 % der Anfahrten durch
  (Ortung 4 cm daneben), mit der berichtigten alle, auch an erfundenen, gleich
  engen Türen. Zurücksetzen allein hülfe wenig (82 %).
- **Volle Simulation** (erstmals Labor → Küche und Wohnzimmer → Küche): nie
  hängen geblieben, auch mit der heutigen Messung (8 von 8); sie springt dort
  aber wie am Roboter zwischen Karte und Laser, mit der berichtigten nicht.
- **Nächster Schritt (Vorschlag, nicht entschieden):** ein begrenztes Paket
  „Neu ansetzen“ (Messung berichtigen, erst mit gemessener Linie losfahren,
  in der Klemme zurücksetzen, enge Tür nie mit dem normalen Regler), danach
  Gummi und eine Reihe Referenzfahrten mit vorher festgelegter Grenze.

**22.12.2026 (nachmittags): Probe von Selbstheilung, Weiterfahren und eigener
Standortsuche am Roboter freigegeben (KONZEPT 10.43); aktueller Auftrag ist
K-6w (mit Antrieb).**
- **Freigegeben** für eine Sitzung in der präparierten Wohnung ohne
  Schlafzimmer: Nach einem Halt fährt Amadeus von selbst weiter; in Lauf 2
  darf er sich auch ohne Auftrag drehen oder ein Stück vorfahren, schon
  gleich nach dem Start. Niemand außer Christopher in der Wohnung,
  Funk-Not-Halt in der Hand, kein Ladekabel, nichts Niedriges im Umkreis von
  1 m, nie direkt hinter ihm.
- **[K-6w](archiv/20261222-k6w-selbst-heilen-weiterfahren-suchen/AUFTRAG.md):** neuer Build (Release `k6w-…`), Tests unter Humble,
  Start ohne Antrieb mit allen Schaltern; klappt das nicht, fährt nichts.
  Dann Lauf 1 (Selbstheilung, Weiterfahren) und nur, wenn er sicher verlief,
  Lauf 2 (dazu eigene Standortsuche). Dazu misst er die Rechenlast und wie
  oft die Radsensoren schon im Stand aussetzen.
- **Gefahren wird erst**, wenn Christopher auf Nachricht A mit „Fahrt
  freigegeben“ antwortet.

**22.12.2026: K-6v ausgewertet (KONZEPT 2.47); Selbstheilung, Weiterfahren
und eigene Standortsuche gebaut und in der Simulation geprüft (10.42, 2.48).
Am Roboter ist davon noch nichts gelaufen.**
- **K-6v (21.12.2026):** 31 Raumfahrten, 4 angekommen, keine Berührung. Die
  Küchentür gelang hin und zurück. Die übrigen Fahrten scheiterten daran,
  dass Amadeus nach einem Halt nicht wieder losfuhr: Sensorprüfung des
  Fahrtors (etwa 13), „Hindernis voraus“ obwohl frei (10), angelernte
  Durchfahrt an der Labortür (2 bis 3), dazu zwei Standortverluste.
- **Vorgabe (10.42):** An der Durchfahrt zur Küche ändert sich nichts; die
  anderen Probleme sind dringend.
- **Gebaut, je mit Schalter, Vorgabe aus:** `--sensorheilung` (kurze
  Aussetzer heilen, statt bis zum Neustart zu sperren), `--weiterfahren`
  (dieselbe Raumfahrt geht nach einem Halt von selbst weiter, höchstens
  3 min ohne Fortschritt), `--wiederfinden selbst` (nur mit
  `--heck-bestaetigt`: Amadeus sucht seinen Standort mit Vierteldrehungen
  und kurzen Schritten selbst, auch gleich nach dem Start). Schutzprüfungen
  und Grenzwerte sind unverändert.
- **Immer aktiv:** Der Stopp-Befehl an die Motoren wird wiederholt, bis beide
  ihn bestätigt haben (13fbe97, sicherheitsrelevant). Mit `--annaeherung`
  bleiben angelernte Durchfahrten ungenutzt (bebf7e9).
- **Simulation:** 15 gezielte Fahrten auf einem erfundenen Grundriss, je
  Störung aus K-6v und je Halt durch einen Menschen eine, alle wie erwartet;
  drei Gegenproben mit den Schaltern von K-6v scheitern genau so wie am
  Roboter.
- **Vergleich mit zufälligen Aussetzern der Radsensoren** (28 Fahrten auf der
  Karte der Laborwohnung und auf erfundenen Grundrissen, Endstand): mit den
  Schaltern von K-6v keine angekommen, mit den neuen alle 28; keine
  Berührung, keine Sperre bis zum Neustart. Küche hin und zurück und Bad →
  Flur eingeschlossen.
- **Dabei gefunden:** Nach einem Start ohne Standort hätte sich Amadeus nicht
  bewegen können, weil Nav2 den Glätter erst nach dem Planer einschaltet;
  behoben (4e0f146).
- **Unabhängige Gegenprüfung (22.12.2026), zwei Durchgänge:** erst acht
  Lücken, dann in deren Abhilfen sieben weitere Punkte (Tabellen in 10.42);
  alle wichtigen sind behoben. Wichtigste Folgen: Nach NOT-AUS, „Fahrt
  abbrechen“ oder Not-Halt am Gerät bewegt sich nichts von selbst, bis ein
  neuer Raumauftrag läuft, auch kein Umsehen. Stockt der Rechner kurz, gilt
  das weder als Schieben noch als Halt durch einen Menschen.
  `--weiterfahren` verlangt jetzt `--bewegung-scharf`.
- **Tests (Cloud, Jazzy):** die fünf Testblöcke des Auftrags K-6w 3300
  bestanden, 19 übersprungen, keiner fehlgeschlagen; dazu 641 der Simulation
  und 477 der Startverträge. Im Missionsdienst schlägt weiter genau ein
  älterer Test nur unter Python 3.12 fehl. Berichtigung zu Commit c392da6:
  Die Tests des Fahrtors waren 855 in zehn Dateien, davon 90 neu (dort steht
  „709, davon 91 neu“).
- **Nicht gemessen:** wie stark Amadeus drückt, wenn er beim Drehen hinten an
  etwas Festes stößt (10.18); er bricht nach höchstens etwa 2,5 s ab.

**20.12.2026 (nachts): Probe des Pakets Annäherung am Roboter freigegeben
(KONZEPT 10.41); Auftrag K-6v (mit Antrieb) ersetzt K-6u.**
- **Freigegeben:** Raumfahrten mit `--einparken --annaeherung` in den Räumen
  mit Fahrziel, zuerst Labor und Wohnzimmer, dann Küche, Bad zuletzt; nie
  das Schlafzimmer. Christopher mit Funk-Not-Halt, NOT-AUS der App bereit,
  niemand sonst auf dem Weg; Tempo wie jede Raumfahrt, durch enge Türen
  0,05 m/s. Bewusst angenommen: Der Monitor hält erst etwa 2 cm vor dem
  Gehäuse; auf der geraden Strecke prüft der Regler nicht selbst.
- **K-6v:** neuer Build (Release `k6v-…`), Tests unter Humble, Start ohne
  Antrieb mit beiden Schaltern, Prüfwerkzeug gegen diesen laufenden Start
  (Monitor mit Annäherung, eigene Laserpunkte in der Kontur höchstens 2),
  Probe im Stand (Küche, Bad); erst dann ein Durchgang mit Antrieb, freies
  Erproben. Schlägt etwas am Paket fehl, fährt heute nichts.
- **K-6u** ist nach drei Versuchen archiviert; der Bericht des dritten
  Versuchs liegt in der Cloud nicht vor.

**20.12.2026 (abends): Paket Annäherung gebaut und in der Simulation geprüft
(KONZEPT 2.46); am Roboter noch nicht gefahren.**
- **Gebaut** (Schalter `annaeherung`, nur mit `einparken`, Vorgabe aus):
  Kollisionsmonitor bremst an der gepolsterten Kontur statt 12 cm davor
  anzuhalten (mit festem Rückhalt an der Kontur); Planer-Kreis 0,25 m;
  Einparken aus der Kontur; gerade durch enge Türen auf der Mittellinie des
  Durchgangs, gemessen mit dem Laser; Regler „Gerade“ dreht schon ab 5,7°
  auf der Stelle und prüft nicht selbst (das tun Türweg-Knoten und
  Kollisionsmonitor). Startskript und Prüfwerkzeug kennen `--annaeherung`.
- **Simulation, Karte der Laborwohnung:** 14 von 16 angekommen (heute 6 von
  12), Küche und Bad 6 von 8 (heute 2 von 8), keine Berührung. Offen:
  Bad → Flur (Wende im kleinen Bad, dann kein Parkpunkt).
- **Erfundene Grundrisse (G4):** mit dem Schalter 10 von 12, ohne ihn 9 von
  10 gültigen, beide ohne Berührung; das Paket verschlechtert dort nichts.
- **Zurücksetzen** wurde in keiner Fahrt gebraucht; unter Annäherung nicht
  gebaut.
- **Nächster Schritt:** Christophers Freigabe für eine Probe am Roboter
  (Bereich und Bedingungen), dann Auftrag K-6v: Build, Prüfung im Stand
  (Eigenkörper in der Kontur, Monitor mit Annäherung), Raumfahrten mit
  Einparken und Annäherung.

**20.12.2026 (spät): Vorgabe „selbst drehen und zurücksetzen, Grenzen
zurücknehmen“ (KONZEPT 10.40); erster Versuch in der Simulation (2.45).**
- **K-6u, dritter Versuch:** Anlernen klappte laut Christopher nicht (Drift
  an den Türschwellen, immer Fehler). Bericht steht aus.
- **Versuch:** Annäherung statt Haltebereich, Planer-Kreis 0,25 m und
  Drehkreis aus der Kontur: 11 von 16 Fahrten angekommen (heute 6 von 12),
  Küche und Bad 3 von 8 (heute 2 von 8), keine Berührung. Danach scheitert er
  am Regler und an zwei Regeln des Einparkens; Zurücksetzen fuhr nie.
- **Nächster Schritt (Vorschlag):** die Grenzen als Paket mit Schalter bauen
  und „neu ansetzen“ (zurück, zur Türmitte drehen, gerade hindurch).

**20.12.2026 (abends): Freigabe für das Anlernen mit dem Controller
festgehalten (KONZEPT 10.39); Auftrag K-6u (mit Antrieb) ersetzt K-6t.**
- **Freigegeben:** Handfahrt beim Anlernen in Labor, Flur, Küche und Bad,
  zuerst an der Labortür; nur Christopher fährt, Funk-Not-Halt in
  Reichweite, höchstens 0,12 m/s, niemand sonst auf dem Weg.
- **K-6u:** Build, Tests unter Humble, Raumfahrt mit Einparken ohne
  Antrieb, Anlern-Start ohne Antrieb (Messung im Stand, Aufnahme im Stand),
  dann Anlernen mit Antrieb an Labor-, Küchen- und Badtür (je hin und
  zurück), zum Schluss eine Probe im Stand. K-6t ist unausgeführt
  archiviert.
- **Nicht freigegeben:** Fahren auf den angelernten Wegen.
- **Erster Versuch von K-6u (11:38):** in Schritt 1 beendet, wie verlangt;
  Ursache war eine falsche Erwartung im Auftrag (Zählung von
  `ControllerSelector`: Kommentar und Knoten = 2). Berichtigt; nichts gebaut,
  nichts gestartet.
- **Zweiter Versuch von K-6u (11:54 bis 12:30):** Build und Tests unter
  Humble bestanden; Raumfahrt mit Einparken ohne Antrieb bereit (beide
  Regler, Baum ladbar). Der Anlern-Start ohne Antrieb blieb „NICHT BEREIT:
  die Aufnahme hat keine Karte gebunden“, obwohl Karte und Standort da waren.
  Ursache: Die Aufnahme meldete ihren (gelatchten) Stand nicht neu, als die
  Karte kam. Berichtigt (Test schlägt am alten Stand fehl); der dritte
  Versuch baut in ein neues Release `k6u3-…`. Beim Beenden warf der Wächter
  einen bekannten Fehler von rclpy (Humble), ohne Folgen.

**20.12.2026 (später): Anlern-Start gebaut und in der Simulation geprüft
(KONZEPT 2.44). K-6t (ohne Antrieb) bleibt der nächste Auftrag.**
- **Gebaut:** `tools/kartierung/start_anlernen.sh` (Fernbedienung direkt an
  den Antrieb wie in der Kartiersitzung, dazu Ortung auf der gespeicherten
  Karte und die Aufnahme; kein Nav2, kein Fahrtor, kein Kollisionsmonitor)
  und `tools/kartierung/anlernen.py` zum Bedienen. Mit `--antrieb` nur mit
  datierter Freigabe im Auftrag.
- **Simulation:** Eine Fahrt vom Flur ins Labor aufgenommen (Weg im Median
  1,0 cm neben der wahren Spur, Urteil gut), danach selbst auf diesem Weg
  gefahren (angekommen, ohne Berührung, Spur im Median 1,2 cm daneben).
- **Offen:** der Start unter Humble am Roboter, eine echte Handfahrt, die
  Bedienung in der App. Die Handfahrt beim Anlernen braucht Christophers
  eigene, festgehaltene Freigabe mit Bereich und Bedingungen.

**20.12.2026: Anlernen am Roboter vorbereitet (KONZEPT 2.43, 10.38);
Auftrag K-6t (ohne Antrieb) festgehalten, noch nicht ausgeführt.**
- **Entschieden (19.12.2026, Christopher):** „Anlernen am Roboter“.
- **Gebaut (Cloud):** Aufnahme beim Anlernen (Knoten `durchfahrt_aufnahme`:
  hört zu, während ein Mensch fährt, prüft und speichert die Durchfahrt zur
  Karte; kein Ausgang für Fahrbefehle), Vorschau des Schutzes (wo hielten
  Kollisionsmonitor oder Regler auf dem angelernten Weg; trifft die
  Simulation aus 2.42), Messung im Stand (`laserbild_messen.py`: Zittern
  der Führung und der Ortung, Rauschen des Lasers, Fangbereich).
- **Befund beim Bauen:** Die Führung am Laserbild findet bei einer bis 6 cm
  und 3° falschen Schätzung auf 1,5 mm zurück; bei 13 cm und 6° rastet sie
  in einem erfundenen Flur rund 11 cm längs der Wände falsch ein und meldet
  trotzdem „gilt“. Vor der ersten Fahrt auf einem angelernten Weg zu
  beheben.
- **Nicht gebaut:** der Anlern-Start (Fernbedienung mit Ortung auf der
  gespeicherten Karte) und der Teil in der App. Die Handfahrt beim Anlernen
  braucht eine eigene, festgehaltene Freigabe.
- **Nächster Schritt:** K-6t am Jetson (`AUFTRAG.md`): neuer Build, Tests
  unter Humble, Start mit Einparken, Messung im Stand an drei Stellen,
  Aufnahme im Stand. Am Jetson liegt bis dahin `k6q-20261218_2332`.

**19.12.2026 (nachts): Stufe D-2a der angelernten Durchfahrt gebaut und
gemessen: Führung am Laserbild (KONZEPT 2.42). Kein Auftrag am Roboter.**
- **Gebaut (nur mit `einparken:=true`, Schutz unverändert):** Zu einer
  Durchfahrt gehört das Laserbild vom Anlernen; Amadeus bestimmt seinen
  Standort daran und setzt den Weg danach; ohne passendes Laserbild, mit
  etwas im Streifen oder neben der Spur gibt es keinen Weg.
- **Gemessen (Simulation):** Amadeus liegt im Mittel 0,1 bis 0,5 cm neben dem
  angelernten Weg (vorher bis 3,5 cm). Mit einer Lehrfahrt, die gerade und
  mittig durch die Engstelle geht: Küche 4 von 4, Bad hinein 2 von 2, Bad
  hinaus 0 von 2. Mit einem Bogen dicht an der Wand hält der
  Kollisionsmonitor. Keine Berührung.
- **Nicht gebaut:** Aufnahme beim Anlernen (Fernbedienung, Laserbild, App),
  Vorschau des Schutzes (D-2b), Durchfahrtmodus des Schutzes (D-2c). Am
  Jetson liegt weiter `k6q-20261218_2332`.
- **Nächster Schritt (Vorschlag):** D-2b (Vorschau des Schutzes), dann das
  Anlernen am Roboter ohne Antrieb vorbereiten (D-3); D-2c für Bad hinaus.

**19.12.2026 (nachts): Stufe D-1 der angelernten Durchfahrt gebaut und in
der Simulation gemessen (KONZEPT 2.41, 10.37;
[Entwurf](ENTWURF_DURCHFAHRT.md)). Kein Auftrag am Roboter.**
- **Entschieden:** Richtung „Durchfahrt anlernen“ und der Schutz-Grundsatz
  dafür (Christopher: „ja passt soweit“).
- **Gebaut (nur mit `einparken:=true`, Schutz unverändert):** Regel und
  Ablage der Durchfahrt, Etappen im Knoten (bis zum Anfang, dann der
  angelernte Weg, dann wieder der Planer), zweiter Regler „Durchfahrt“
  (Schritttempo), Wahl des Reglers im Baum.
- **Gemessen (Simulation, Lehrfahrt gerechnet):** Küche 7 von 8 (vorher 1
  von 4), Bad 1 von 8, keine Berührung. Der größte Fehler ist der Standort
  der Lokalisierung (2 bis 5 cm), nicht das Lenken.
- **Nicht gebaut:** das Anlernen selbst (Aufnahme mit der Fernbedienung,
  App), der Durchfahrtmodus des Schutzes (D-2). Unter Humble nicht geprüft.
  Am Jetson liegt weiter `k6q-20261218_2332`.
- **Nächster Schritt:** Stufe D-2 in der Simulation, zuerst die Führung am
  Laserbild vom Anlernen (ohne sie bleibt das Bad Glückssache).

**19.12.2026 (nachts): Richtung „Durchfahrt anlernen“ entschieden (KONZEPT
10.37); [Entwurf](ENTWURF_DURCHFAHRT.md) zur Besprechung. Nichts gebaut,
kein Auftrag am Roboter.**
- **Idee:** Christopher kommt mit der Fernbedienung durch jede Tür. Er fährt
  eine schwierige Stelle einmal vor, Amadeus speichert den Weg zur Karte,
  fährt später zum Anfang und wiederholt ihn im Schritttempo.
- **Offen (eigene Entscheidung):** der Schutz in der Durchfahrt. Entwurf:
  nichts abschalten; den festen Haltebereich und „collision ahead“ dort
  durch Korridorprüfung, „Annäherung“ und Spurtreue ersetzen.
- **Nächster Schritt:** Christopher bespricht den Entwurf; danach Stufe D-1
  (nur Cloud, Schutz unverändert).

**19.12.2026 (spät): Haltepunkt in der Fahrt gebaut; Haltepunkt, Einparken
und Zurücksetzen auf der Karte der Laborwohnung simuliert
([Prüfbericht](PRUEFBERICHT_LABORWOHNUNG.md), KONZEPT 2.40). Kein Auftrag am
Roboter.**
- **Gebaut:** Haltepunkt in der Fahrt (Ablage je Karte, Zuordnung, Etappe,
  Einfahrt, Knoten, Start; nur mit `einparken:=true`), Simulation auf einer
  gespeicherten Karte (RasterWelt). Drei Fehler, die erst die Fahrten
  zeigten, behoben mit Tests (`0a786d6`, `d67e565`, `f562a77`; der letzte
  betrifft jedes Einparken). Navigation, Start, Missionen, Kartierung: 3657
  Tests bestanden.
- **Ergebnis:** Die Simulation trifft den Roboter (K-6q). Labor und
  Wohnzimmer gehen in jeder Variante; Küche und Bad in keiner verlässlich
  (je 1 bis 2 von 8). Der Haltepunkt bringt Amadeus genau auf die Linie
  (Median 2,4 cm, 1,6°), aber die Linie hat dort nur 8,0 bzw. 6,8 cm Luft,
  und in die Küche verhindert der Haltebereich beim Drehen die Anfahrt.
  Haltepunkte überall schaden (erfundene Grundrisse: 5 von 12 gegen 9 von 11
  mit Einparken allein).
- **Nicht gebaut:** App für den Haltepunkt. Am Jetson liegt weiter
  `k6q-20261218_2332` (ohne Haltepunkt und ohne die drei Korrekturen).
- **Nächster Schritt:** Christopher entscheidet: (a) App für den Haltepunkt,
  (b) „Annäherung“ im Kollisionsmonitor zuerst in der Simulation auf dieser
  Karte prüfen, (c) neuer Build mit den Korrekturen an den Jetson.

**19.12.2026 (abends): K-6s ausgeführt (am Boden);
[Archiv](archiv/20261219-k6s-zuruecksetzen-am-boden/). Die Karte der
Laborwohnung liegt der Cloud-Sitzung vor. Kein Auftrag am Roboter.**
- **K-6s:** ein Durchgang ohne Abbruch: 0,389 m gerade zurück, seitlich
  0,002 m, Drehung 0,5 Grad, Räder gleich angelaufen, Nachlauf höchstens
  0,008 m; Christopher: „alles gut“. Mit K-6r ist die Antriebsprobe
  rückwärts gemessen. `RUECKWAERTS_PROBE` ist noch nicht gesetzt (eigener
  Commit im Schutzbereich, zusammen mit dem Umbau des Auslösers).
- **Karte:** exportiert mit `karte_export.py` und von Christopher
  hochgeladen (Karte, sechs Räume mit Fahrzielen). Sie liegt nur im
  Arbeitsordner der Sitzung (KONZEPT 10.36).
- **Gegenprobe an der Karte (KONZEPT 2.39):** Die Rechnung in der Cloud
  gibt die Meldung aus K-6q wortgleich wieder. Die umgebaute Regel des
  Einparkens parkt jetzt vor Labor- und Badtür, vor der Küchentür (Tür am
  Ende einer Nische) nicht. Geometrisch sind Küche und Bad vom Flur aus
  erreichbar, auch mit dem heutigen Haltebereich.
- **Haltepunkt, erster Teil gebaut:** `robot_navigation/haltepunkt.py`
  (Regel ohne ROS): prüft einen Punkt mit Blickrichtung (Stehen mit der
  Kontur statt 0,50 m, Durchfahrt, gerade Strecke, seitliches Spiel,
  Ankunftsrichtungen) und rastet einen grob gesetzten Punkt ein. 15 Tests,
  Gegenprobe mit 15 eingebauten Fehlern. An der Karte: vor Küche und Bad
  nach dem Einrasten „gut“, Spiel 4 bis 5 cm; vor der Küche darf Amadeus
  nur aus bestimmten Richtungen ankommen (nicht geradewegs den Flur
  entlang).
- **Nicht gebaut:** die Fahrt zum Haltepunkt (Knoten, Ankunft aus dem
  freien Winkelbereich oder im Bogen), Ablage und App, Simulation auf einer
  Karte. In keinem Start verdrahtet.
- **Nächster Schritt:** Simulation auf einem Raster (erfundene Grundrisse
  mit Nische und die echte Karte als Gegenprobe), dann die Fahrt zum
  Haltepunkt darin.

**19.12.2026 (abends): Die Karte der Laborwohnung darf in die Simulation**
(Christopher: „… nutze doch die orginale Karte … Du darfst sie nutzen da es
eine extra für Robotertests aufgebaute Umgebung ist …“, KONZEPT 10.36).
- **Gebaut:** `tools/kartierung/karte_export.py` (nur lesend, ohne ROS):
  packt Karte, Räume und Fahrziele einer Fassung in eine Datei zum
  Hochladen; schreibt nie in die Arbeitskopie. Tests grün.
- **Unverändert:** nichts Echtes ins Repository; kein Wert der Wohnung im
  Code; erfundene Grundrisse zuerst, die echte Karte als Gegenprobe.
- **Nicht gebaut:** Welt der Simulation aus einem Raster; der Haltepunkt.
- Erledigt (Eintrag oben).

**19.12.2026 (nachmittags): Auftrag K-6s festgehalten; danach der
Haltepunkt in der App** (Christopher: „Schreibe mir erst den Prompt fürs
Probefahren mit zurücksetzen und danach bauen wir das mit dem Haltepunkt.
…“, KONZEPT 10.35).
- **[Auftrag K-6s](AUFTRAG.md):** Zurücksetzen am Boden (Programm FK-L): im
  freien Labor 0,40 m gerade rückwärts, höchstens drei Durchgänge, ohne
  Build auf dem Release von K-6q; freigegeben erst mit „Probe freigegeben“
  auf Nachricht A. Die Nachricht nennt, dass K-6r mit einem Abbruch endete.
- **Danach in der Cloud:** Haltepunkt mit Blickrichtung, in der App
  setzbar, auch nah an Wänden (Grenze ist die Kontur, nicht die 0,50 m des
  Fahrziels); die Software prüft beim Setzen und sagt, ob und warum nicht.
- **Offen bleibt:** Beleg `RUECKWAERTS_PROBE` (Commit nach K-6s), Umbau des
  Auslösers für das Zurücksetzen an der Tür, Haltebereich des
  Kollisionsmonitors, Sensor-Aussetzer.
- Erledigt (Eintrag oben).

**19.12.2026 (mittags): K-6r ausgeführt (aufgebockt);
[Archiv](archiv/20261219-k6r-antriebsprobe-rueckwaerts/). Kein Auftrag am
Roboter.**
- **Gemessen:** In 15 Wiederholungen (Phasen S, V, K) liefen beide Räder
  rückwärts gleich an (Unterschied höchstens 0,05 s, Grenze 0,20 s),
  Nachlauf höchstens 0,010 m, der Kollisionsmonitor reicht rückwärts durch.
- **Abbruch in Phase A (1 von 5):** „Laser sieht Bewegung (nicht
  beurteilbar)“. Der Laser konnte zweimal hintereinander nichts schätzen;
  eine Bewegung hat er nicht gemessen. Nach dem Auftrag ist der Durchgang
  damit **kein Beleg**; `RUECKWAERTS_PROBE` bleibt ungesetzt.
- **Offen (Christopher):** den Durchgang gelten lassen oder die Probe
  wiederholen; und sein Vorschlag vom 19.12.2026, schwierige Durchfahrten
  über einen Haltepunkt zu lösen, den man in der App setzt.

**19.12.2026 (nach K-6q): zuerst das Zurücksetzen in der Praxis; Auftrag
K-6r festgehalten** (Christopher: „Ich würde jetzt einmal erst zurücksetzen,
gerne in der Praxis probieren. … einparken müsste er in meiner Wohnung
locker können. … Und dann könnten wir mal beides zusammen testen“, KONZEPT
10.34).
- **[Auftrag K-6r](AUFTRAG.md):** Antriebsprobe rückwärts am aufgebockten
  Amadeus (der zurückgestellte K-6p, jetzt ohne Build auf dem Release von
  K-6q); freigegeben erst mit „Probe freigegeben“ auf Nachricht A. Ohne
  ihren Beleg startet keine Raumfahrt mit `--freikommen` und Antrieb.
- **Einparken umgebaut (Regel, noch ohne Simulation):** Es prüft jetzt die
  Fläche, die Amadeus beim Drehen zur Tür überstreicht, statt eines vollen
  Kreises, und sucht den Parkpunkt bis 1,50 m vor der Tür (hinter einem
  offenen Türblatt). An erfundenen Fluren: Parkpunkt ab 0,90 m Breite; mit
  Türblatt neben der Öffnung in Räumen ab etwa 2,0 m (vorher nie). Tests
  mit Gegenprobe grün. Nicht geprüft: Fahrten in der Simulation, Grundrisse
  mit Türblättern, der Roboter (KONZEPT 10.34, Nachtrag).
- **Tür in der Ecke** (Christopher: neben der Küchentür steht direkt eine
  Wand): An erfundenen Fluren findet auch die umgebaute Regel dort keinen
  Parkpunkt, solange die Querwand näher als etwa 20 cm an der Zarge steht.
  Auf der Achse kann Amadeus dort nicht drehen (Haltebereich 43 cm nach
  vorn, 9 cm Luft zur Wand). Dafür bleiben das Zurücksetzen und der
  Haltebereich des Kollisionsmonitors (KONZEPT 10.34, Nachtrag 2).
- **In der Cloud als Nächstes:** das Zurücksetzen so ändern, dass es auch
  aus dem Stand an der Tür und bei belegtem Haltebereich greift (in K-6q
  hätte es 0-mal von 22 gegriffen); die Grundriss-Familie um Tür in der
  Ecke, Türblätter, Möbel neben Türen und schmale Flure erweitern und
  beides dort fahren.
- **Offen:** Ursache der Sensor-Aussetzer.
- K-6r ist ausgeführt (Eintrag oben).

**19.12.2026: K-6q ausgeführt (mit Antrieb, neuer Build) und ausgewertet;
[Archiv](archiv/20261218-k6q-feine-felder-einparken/), KONZEPT 2.38. Kein
Auftrag am Roboter.**
- **Unter Humble läuft alles** (2279 Tests, Start mit und ohne
  `--einparken`); die feinen Felder kosten keinen Takt.
- **Das Einparken griff nie:** 23 Planungen, immer „Weg des Planers“. Vor
  den engen Türen dieser Wohnung ist kein Platz zum Drehen (die Regel
  braucht gut 1,10 m Breite). Die Probe im Stand zeigte es vor der Fahrt.
- **Durchgang 1 (feine Felder):** 4 von 13 Fahrten angekommen, Küche 2 von
  8 Starts (K-6o: 0 von 2). An der Tür weiter „collision ahead“ (383-mal),
  und der Kollisionsmonitor hielt 7-mal vorn.
- **Durchgang 2 (dazu Einparken):** 2 von 9 angekommen; 5 von 9 endeten an
  Sensor-Aussetzern (das Fahrtor hielt etwa 10 s zurück), nicht an Türen.
  4 Selbstheilungen in 13 Minuten, dann verriegelt.
- **Christopher:** Amadeus schneidet die Kurve zur Küchentür und kommt
  schräg an; an der Schwelle driftet er, dann hält der Kollisionsmonitor;
  er solle seine Position korrigieren, statt stehen zu bleiben.
- **Nachgerechnet:** Mit „Annäherung“ statt Haltebereich wäre Nav2 in 9 von
  11 Halten frei gewesen; gerade zurück war in 22 von 22 frei; das
  Freikommen, wie gebaut, hätte 0-mal zurücksetzen dürfen.
- **Entschieden am 19.12.2026 (10.34):** zuerst das Zurücksetzen in der
  Praxis; siehe Eintrag oben.

**16.12.2026 (nachts): Einparken kommt vor K-6p an den Roboter; Auftrag
K-6q festgehalten** (Christopher: „Wir ziehen einparken vor!“, KONZEPT
10.33).
- **Gepusht:** feine Felder (Profil der Raumfahrt) und Schalter `einparken`
  (Vorgabe aus) in Start, Startskript, Prüfwerkzeug und Simulation; dazu
  eine Korrektur am Prüfwerkzeug (`c91f8b5`: mit `--einparken` erwartete es
  den Baum ohne Etappen und hätte am Roboter jede Fahrt gesperrt), live
  gegen die Simulation gelesen, und eine Härtung (`c055a32`: Es liest die
  Server des Einparkens bei jedem Aufruf und endet dabei nicht mehr mit
  einer Fehlermeldung, wenn ein Knoten gerade verschwindet).
- **K-6p zurückgestellt** ([Archiv](archiv/20261216-k6p-zurueckgestellt/)):
  Der Text ist kein Auftrag mehr (er verlangt das Release von K-6o
  unverändert). Die Antriebsprobe rückwärts folgt nach K-6q neu.
- **[Auftrag K-6q](AUFTRAG.md):** neuer Build; Tests unter Humble; zwei
  Kurzstarts ohne Antrieb, beim zweiten plant das Einparken im Stand zu
  Küche und Bad (zeigt, ob vor den echten Türen Platz zum Drehen ist); dann
  mit Christophers Freigabe zwei Durchgänge mit Antrieb: erst ohne, dann
  mit Einparken. Fällt das Einparken aus (Tests, Start oder Probe), bleibt
  der Durchgang mit den feinen Feldern.
- **Nicht geprüft:** Einparken, Baum mit Etappen und `tuerweg_planer` liefen
  nie unter Humble und nie am Roboter; Einparken mit 5-cm-Feldern ist nicht
  gefahren.
- **Nächster Schritt:** Christopher übergibt K-6q einem Jetson-Agenten und
  lädt danach den Bericht `~/handkartierung_bericht_k6q.md` hoch.

**16.12.2026 (spät): Einparken vor engen Türen** (Christopher: „Ja, ich
baue und simuliere das Einparken vor engen Türen …“, KONZEPT 10.32). Anlass
ist die Nachauswertung (Prüfbericht 5.10): Mittig und gerade kommt Amadeus
fast immer durch, kommt aber fast nie so an. Nur Simulation; kein Auftrag
am Roboter, K-6p bleibt wie festgehalten.
- **Gebaut und gepusht** (`robot_navigation`: `einparken.py`, Knoten
  `tuerweg_planer` mit `art einparken`; `mission_manager`: Bäume mit
  Etappen), in keinem Start verdrahtet. Tests mit Gegenprobe.
- **Ergebnis (KONZEPT 2.37, Prüfbericht 5.11):** mit feinen Feldern auf
  allen zwölf Grundrissen 46 statt 33 von 69 (gesichert; unbenutzte 17
  gegen 15), durch 66-cm-Türen 15 statt 6 von 21, an engen Türen im Median
  2 cm neben der Mitte; keine Berührung; Schutzszenarien wie bisher; rund
  +12 s und +29° je Fahrt. Offen: Neuplanen mitten in einer 66-cm-Tür.
- **Schalter für den Roboter:** feine Felder und Schalter `einparken` in
  Start, Startskript, Prüfung und Simulation; über den echten Start in der
  Simulation geprüft. Zuerst lokal gehalten, seit der Entscheidung 10.33
  auf dem Branch (Eintrag oben).

**15.12.2026 (Abend): Türmessung** (Christopher: „Ja, messe, woran der
Regler in den engen Türen genau scheitert.“, KONZEPT 10.27). Nur
Simulation; kein Auftrag am Roboter, K-6p bleibt wie festgehalten.
- **Gebaut:** Mitschrift der Kollisionsprüfung des Reglers und der lokalen
  Kostenkarte in der Simulation (`b64348f`), Auswertung
  `tools/simulation/raumfahrt_tuermessung.py`.
- **Ergebnis (KONZEPT 2.32, Grundlinie auf G4):** 31 Halte an Engstellen,
  bei keinem berührte die gepolsterte Kontur etwas (Median 7 cm Platz). Der
  Regler sieht Wände wegen der 5-cm-Felder und des Laserrauschens bis zu
  etwa 5 bis 10 cm näher; dazu kommt Amadeus vor Türen im Median 8 cm
  versetzt und 20 Grad schräg an. Gelungene Durchfahrten waren alle mittig
  und gerade; durch 0,66 m kam er nie.
- **Versuch feinere Felder (Christopher: „Feinere Felder testen“, KONZEPT
  10.28, 2.33):** lokale Kostenkarte mit 2,5 statt 5 cm, nur auf lokalen
  Versuchszweigen: 11 von 24 angekommen (Grundlinie 5 bis 6), zum ersten Mal
  durch 66-cm-Türen, keine Berührung, Abstand zu Wänden wie heute; ohne
  Polster 13 von 24, aber bis 3,5 cm an Wänden. Was bleibt, ist vor allem
  die schräge, versetzte Anfahrt.
- **Gegenüberstellung mit dem Türanflug (Christopher: „Versuche erst
  nochmal den Türanflug … Gegenüberstellung zu verkleinerten Feldern“,
  KONZEPT 10.29, 2.34):** Türanflug allein 6 von 24 (wie heute), feinere
  Felder 11, beides 13 und dabei am ruhigsten (Kollisionsmonitor 3-mal statt
  73-mal, mindestens 6 cm Abstand). Versuchsänderungen als Patch unter
  `tools/simulation/experimente/`.
- **Prüfreihe (Christopher: „evaluiere die beide Optionen gegeneinander,
  überprüfe noch Alternativen und Kombinationen …“, KONZEPT 10.30, 2.35):**
  [Prüfbericht](PRUEFBERICHT_ENGE_TUEREN.md), von zwei unabhängigen Prüfern
  gegengelesen und berichtigt. 27 Reihen, 632 Fahrten auf acht erfundenen
  Grundrissen, keine Berührung. Gesichert: Feine Felder sind besser als heute
  (19 statt 9 von 46). Darauf kamen vier Kombinationen auf 29 bis 30; das ist
  ein deutlicher Hinweis, aber nicht gesichert, und untereinander sind sie
  nicht zu unterscheiden: die Regler-Einstellung (nur Werte, kostet Fahrzeit
  und Drehen) oder der Türanflug-Weg mit Planer-Grenze (neuer Knoten, ohne
  diese Kosten). Drei Nachprüfungen laufen (Bericht 5.8).
- **Entscheidung 16.12.2026 (Christopher: „Türweg neu bauen“, KONZEPT
  10.31):** zuerst nur die feinen Felder an den Roboter, danach der
  Türanflug-Weg, neu gebaut.
- **Nachprüfungen und Türweg (16.12.2026, KONZEPT 2.36, Bericht 5.8 und
  5.9):** Feine Felder auf zwölf Grundrissen bestätigt (34 statt 18 von
  70). Weder die Regler-Einstellung noch der neu gebaute Türweg bestehen die
  Bestätigung auf vier unbenutzten Grundrissen (15 und 11 gegen 15 mit
  feinen Feldern allein). Der Türweg bleibt im Paket `robot_navigation`,
  verdrahtet in keinem Start. Lokal fertig, nicht gepusht (K-6p):
  `bau/feine-felder` und `bau/tuerweg-start`.
- **Nächster Schritt:** Christopher entscheidet, ob der Türweg ruht
  (Empfehlung) und die feinen Felder als eigene Stufe nach dem Bericht zu
  K-6p an den Roboter gehen (vorher Rechenlast am Jetson ohne Antrieb).

**15.12.2026 (spät): Gebogenes Zurücksetzen gebaut, gegengeprüft und in
der Simulation gefahren** (Christopher: „gehe nach der Auswertung das
gebogene zurücksetzen an und wenn das fertig ist überlegen wir uns was für
enge türen“, KONZEPT 10.26). Kein Auftrag am Roboter; K-6p bleibt wie
festgehalten.
- **Gebaut (Cloud, Schalter `freikommen_gebogen`, Vorgabe aus):** Regel
  G1b, Fahrtor G2/G3, Knoten mit Rückfolger G4, Klartexte G5, je mit Tests
  und Gegenproben. Start G6/G7 und der Schalter der Simulation liegen nur
  lokal, bis K-6p berichtet ist (K-6p prüft, dass sich der Start seit
  `23b2492` nicht geändert hat).
- **Gegenprüfung mit sechs Prüfern (KONZEPT 2.31):** alle Befunde sicher,
  die wichtigen und kleinen behoben (zuletzt `f961dd8`, `92c11c4`,
  `dc1c18b`, `0b66d10`); Grenzen in ENTWURF_GEBOGEN.md 11.
- **Reihen auf G4 (KONZEPT 2.31):** FG 13 und FG3 7 echte Rückfahrten,
  keine Berührung, alle Grenzen gehalten; in FG3 endeten sie bis auf eine
  regulär. Angekommen 4 und 5 von 24 (ohne Schalter 6 und 5): Der Engpass
  bleibt der Regler vor engen Türen. FG2 ist ungültig (lief neben schweren
  Tests).
- **Offen:** Nach 3 von 20 gebogenen Rückfahrten sperrte der Wächter die
  Lage (map->odom); Lücken der Raddrehung in der Simulation (P-G4 misst sie
  am Jetson). Offene Frage an Christopher: Lesart A (ENTWURF_GEBOGEN.md 10).
- **Nächster Schritt:** mit Christopher besprechen, was es für enge Türen
  braucht (2.30 als Vorarbeit).

**14.12.2026 (spät): Auftrag K-6p festgehalten** (Christopher: „Ja,
schreibe K-6p“). Antriebsprobe rückwärts am aufgebockten Amadeus (FK-P),
ohne Build, mit dem Release von K-6o; freigegeben erst mit seiner Antwort
„Probe freigegeben“ auf Nachricht A.
- **Gegenlesung eingearbeitet:** Neustart statt Abbruch, wenn der Not-Halt
  beim Start gedrückt war; Aufstellort (mitten im Raum, vor Amadeus etwa
  1 m frei, sonst hält der Kollisionsmonitor auch rückwärts); Regel für
  fehlende Start- oder Fehlerzeilen (`freikommen_probe.launch.py` startet
  zum ersten Mal am Jetson); Raddrehzahl richtig (5 bis 6 je Minute).
- **Vorgemerkt für den Commit nach der Probe:** Der Kopf von
  `freikommen_probe.py` nennt den Kreisel in der Vorprüfung „frisch und
  ruhig“, geprüft wird dort nur „frisch“ („ruhig“ prüft Phase S vor dem
  ersten Befehl); der Vorschlag „Beleg“ beachtet einen ABBRUCH nicht. Bis
  dahin regelt das der Auftrag (ein Durchgang mit ABBRUCH ist kein Beleg).
- **Dazu entschieden (KONZEPT 10.25):** Die echte Wohnung prüft höchstens
  eine schon entschiedene Änderung zusätzlich und ist nie Quelle eines
  Werts; zuerst bestehen Änderungen auf gespielten Grundrissen. Die Karte
  bleibt zu Hause (Christopher: „Ja so vorgehen“): In der Cloud entsteht
  eine Familie gespielter Grundrisse mit den gemessenen Arten von Stellen
  (G4), die echte Wohnung kommt später nur als Gegenprobe am Jetson dazu.
- **Familie G4 gebaut und gefahren (Simulation, KONZEPT 2.28):** vier
  erfundene Flurwohnungen, Grundlinie mit allen Schaltern auf Vorgabe:
  angekommen 6 von 24, keine Berührung. Enge Türen von 0,66 und 0,69 m sind
  die Hauptstelle („collision ahead“, teils findet der Planer keinen Weg),
  wie in K-6o.
- **Reihe mit Freikommen auf G4 (KONZEPT 2.29):** Gerades Freikommen greift
  im Bogen fast nie (21 Anfragen, 2 Rückfahrten, 12-mal „Spur zu kurz“).
  **Fehler gefunden und behoben:** Der Knoten `freikommen` stürzte nach der
  ersten Rückfahrt ab (Protokollstufe, auch unter Humble); behoben in
  `1285388`. Jeder Build für Raumfahrten mit `--freikommen` muss ihn
  enthalten (K-6p und FK-L nicht betroffen). **Abbruch `ecke` des Fahrtors
  geklärt und behoben** (`f62ed4b`, KONZEPT 2.29): Spurregel und
  Eckenprüfung passten nicht zusammen; jetzt erlaubt das Fahrtor nur, was
  die Eckenprüfung zulässt (nur strenger). Auswertung Stand 10.
- **Zweiter Lauf beider Reihen auf G4 (KONZEPT 2.29):** 96 Fahrten, keine
  Berührung; ohne Schalter 11 von 48 angekommen, mit Freikommen 9 von 48,
  Unterschied in der Größe der Streuung (3 von 24 Fahrten kippen von Lauf
  zu Lauf). Gerades Freikommen schadet nicht, hilft an Türen im Bogen aber
  praktisch nie (39 Anfragen, 2 Rückfahrten).
- **K-6p berichtigt (`73c5ece`):** Schritt 1 prüft nur noch die Teile der
  Probe (seit dem Build von K-6o änderten sich Fahrtor und
  Freikommen-Knoten, die die Probe nicht startet). Hielt ein Jetson-Agent
  bei Schritt 1 an („… Zeilen“ ungleich 0), den Auftrag neu starten.
- **Gegenproben an der echten Wohnung bisher:** keine.

**14.12.2026 (abends): K-6o ausgeführt (mit Antrieb, neuer Build) und
ausgewertet; [Archiv](archiv/20261214-k6o-selbstheilung-raumfahrten/).
Kein Auftrag am Roboter.**
- **Angekommen 3 von 14:** Flur 2 von 3, Labor 1 von 1, Küche 0 von 2, Bad
  0 von 2, Schlafzimmer 0 von 6.
- **Keine Verschlechterung der Fahrsoftware:** Planer, Regler,
  Kostenkarten, Baum und Kollisionsmonitor sind seit K-6j gleich. In K-6j
  hatten Schlafzimmer und Bad kein Fahrziel; zu Labor und Flur fährt er wie
  damals.
- **Schlafzimmer:** für den Planer auf der gespeicherten Karte nicht
  erreichbar (Kreis 0,28 m braucht etwa 56 cm plus Raster); wo die Karte zu
  schmal ist, ist nicht gemessen. Die App prüft beim Fahrziel nur 50 cm
  Freiraum, nicht die Erreichbarkeit.
- **Bad und Küche:** Türen um 66 cm; Amadeus (46 cm) muss auf wenige
  Zentimeter mittig fahren, sonst meldet der Regler „collision ahead“ und
  gibt auf (132-mal in der Sitzung).
- **Selbstheilung** griff einmal ohne Neustart; **Wiederfinden** bemerkte
  beide Drehungen von Hand.
- Für Weg A/B (KONZEPT 10.23): In K-6o hielt nie der Kollisionsmonitor,
  sondern die Konturprüfung des Reglers.
- **Nachgemessen (Christopher):** Bad- und Küchentür 68 cm; Schlafzimmer
  außen vor (zwischen Bett und Schrank 60 cm), KONZEPT 10.24. Die letzte
  Küchenfahrt (Fahrt 14) brach während eines Sensor-Halts ab (Fahrtor hielt
  8,8 s zurück), nicht an der Tür.
- **Roter Faden (10.24):** erst gerades Freikommen am Roboter, dann das
  gebogene Zurücksetzen. Der Auslöser des geraden Freikommens greift laut
  Teil C (Küchentür K-6j: Anlass „regler“, gerade Spur 0,40 m); es fehlt nur
  die Antriebsprobe rückwärts (FK-P aufgebockt, dann FK-L).

**14.12.2026 (abends): Auftrag K-6o festgehalten** (Christopher: „Baue so
und beachte entsprechend beim jetzigen und bei den nächsten Aufträgen den
neuen Befund …“). Neuer Build mit Selbstheilung, Startplatz 20 cm,
Auswertung Stand 9 (neuer Auslöser je Halt).
- **Danach gebaut (nur Auswertung):** Teil D rechnet an jedem Halt nach,
  was der Kollisionsmonitor mit „Annäherung“ statt Haltebereich
  durchgelassen hätte (Weg B, KONZEPT 10.23 Nachtrag). Holt K-6o den Stand
  danach, stehen die Zahlen für Türzarge und Küchentür schon in seinem
  Bericht; sonst im nächsten Auftrag. Danach entscheidet Christopher
  zwischen Weg A und Weg B.

**14.12.2026: K-6n ausgeführt (mit Antrieb, ohne Build) und ausgewertet;
[Archiv](archiv/20261214-k6n-raumfahrten-suchen-scharf/). Danach in der
Cloud: Startplatz 0,20 m, Selbstheilung nach Sensor-Halt, Patches
eingespielt. Kein Auftrag am Roboter.**
- **Fahrten:** vier im zweiten Lauf. Flur angekommen (4,94 m); ins
  Wohnzimmer nach 0,39 m gescheitert, danach 7 cm vor einem Hindernis; Bad
  und Küche hielt der Kollisionsmonitor vorn sofort an. Die Lage blieb in
  jeder Fahrt bestätigt, `bewegung_scharf` löste nie aus.
- **Gesperrt** hat dreimal die HWT-Prüfung (`awaiting_explore_resume`,
  `raw_driver_not_ready`, `wheel_missing_stale_or_invalid`) und zweimal der
  Startplatz (0,44 m und 0,41 m frei, Grenze 0,50 m).
- **Startplatz 0,20 m** (Entscheidung des Projektinhabers, KONZEPT 10.21,
  `6fd8a04`): nur noch weniger als 0,20 m auf der Karte sperrt; Laserpunkte
  im Drehbereich sind ein Hinweis. Fahrziele behalten 0,50 m.
- **Selbstheilung nach Sensor-Halt** (KONZEPT 10.22, Schutzbereich
  Fahrtor): In der Raumfahrt löst das Fahrtor die Sperre nach einem HOLD
  selbst, nach 1 s Stillstand ohne laufende Fahrt mit gesunden Quellen; die
  nächste Fahrt braucht einen neuen Auftrag. Ein verriegelter Fehler bleibt
  bis zum Neustart.
- **Ursache der Sensor-Halte:** nicht gemessen. Das Prüfwerkzeug zeigt
  jetzt eine Zeile „HWT-Verlauf“ (Zustand, HOLDs, erster und letzter
  Fehler, Zustand des Kreiseltreibers, Merkmale der Räder); ein HOLD seit
  dem Start ist nur noch ein Hinweis.
- **Patches eingespielt** (`0efbca0`): Anlauf-Sicherung des geraden
  Freikommens (Rückfahrt höchstens 0,036 m/s, Eckenabstand 8 mm,
  Zeitrahmen 18/20 s) und Auswertung 6 Teil C. Tests: robot_navigation,
  robot_bringup, tools/kartierung bestanden; Abweichungen nur wie vorher
  (Python 3.12 der Cloud).
- **Festgefahren an der Türzarge (nicht behoben):** Der Haltebereich des
  Kollisionsmonitors vorn sperrt auch das Drehen; der Regler wollte weg
  drehen, nichts kam durch. Das gerade Freikommen (aus) hätte nicht
  ausgelöst, weil sein Auslöser Nullbefehle des Reglers verlangt.
  **Entscheidung (KONZEPT 10.23):** Der Auslöser heißt „Kollisionsmonitor
  hält vorn, Nav2 will fahren“; die Auswertung rechnet ihn ab sofort an
  jedem Halt nach. Allein reicht er nicht: Der Kollisionsmonitor hält bei
  belegtem Haltebereich auch das Zurücksetzen an, und an der Türzarge
  fanden beide Spurregeln keinen Rückweg. Nötig ist zusätzlich eine
  Änderung im Schutzbereich Kollisionsmonitor (gerade zurück muss
  durchkommen); sie braucht einen eigenen Entwurf und eine Entscheidung.
- **Offen:** Traceback von `localization_guard` nach dem SIGINT (Lauf 3).

**14.12.2026: K-6m ausgeführt (ohne Antrieb, ohne Build) und ausgewertet;
[Archiv](archiv/20261214-k6m-versetzen-nach-liste/). Kein Auftrag am
Roboter.**
- **Wiederfinden `suchen` mit `bewegung_scharf` am Roboter: alle fünf
  Handgriffe bemerkt** (drehen, gerade schieben, in den Flur tragen, dort
  drehen, zurücktragen). Jedes Mal entzog der Wächter die Freigabe, suchte
  im Stand neu und fand Amadeus 4 bis 11 s nach dem Absetzen wieder; nie
  „braucht Hilfe“; der Punkt in der App stimmte jedes Mal (Christopher:
  fünfmal „ja“).
- Auch beim geraden Schieben drehte Amadeus laut Odometrie 14°; ein ganz
  drehfreies Schieben ist weiter nicht gemessen. Beim Tragen widerlegte
  zusätzlich die Lageprüfung die Lage (Verlust nach 7 s).
- **Alle sechs Räume haben kein Fahrziel mehr:** Christopher hat sie
  während K-6l selbst in der App entfernt („um es etwas aufzuräumen“, Antwort
  vom 14.12.2026); kein Fehler der Software. Vor der nächsten Raumfahrt neu
  setzen (K-6n, Schritt 5).

**13.12.2026: K-6l ausgeführt (ohne Antrieb) und ausgewertet;
[Archiv](archiv/20261213-k6l-wiederfinden-ohne-antrieb/). Kein Auftrag am
Roboter.**
- **`bewegung_scharf`: Nachrechnung bestanden.** In den Aufzeichnungen K-6i
  und K-6j löste die Regel „Bewegung ohne Befehl“ in keiner der 15 Fahrten
  aus (nur in Pausen, bei Drehen von Hand), und die Lageprüfung verlor die
  Lage ohne Anlass nie. Das Versetzen aus K-6j hätte sie nach 2,6 s
  bemerkt. Damit darf `bewegung_scharf` an den Roboter, zuerst ohne
  Antrieb.
- **Freikommen: der eine echte Halt war gerade angefahren.** An der
  Küchentür (Ende von Fahrt 8 in K-6j) war Amadeus 0,39 m gerade gefahren;
  die gerade Spurregel hätte 0,40 m zurück erlaubt, der Haltebereich war
  frei. **Der gebaute Auslöser hätte aber nicht gegriffen:** Er verlangt
  1,25 s Nullbefehle des Reglers, die Aufzeichnung zeigt dort keine (der
  Regler schwieg 1,6 s). Die gebogene Regel hätte an keinem Halt mehr
  erlaubt als die gerade; ihre Prüfung Räder gegen Kreisel hätte in den
  Fahrten 5-mal falsch ausgelöst.
- **Kreisel und Laser:** Drift im Stand 2°/h (in Pausen von K-6j bis
  10°/h); die Spurdauer von 25 s passt dazu (Vorschlag 22 bis 25 s). Im
  Stand keine eigenen Laserpunkte im Umriss.
- **Stufe `suchen` am Roboter: kaum gemessen.** Der Auftrag sagte
  Christopher nicht klar, was er tun soll; bewegt wurde Amadeus spät und
  nur mit Drehen auf der Stelle. Dabei blieb die Lage richtig (3063 von
  3088 Proben bestätigt, nie widerlegt), die Freigabe blieb, kein
  Suchauftrag. Gerades Schieben und Tragen in einen anderen Raum sind
  nicht gemessen. Rechenzeit der Lageprüfung beim Versetzen in Abschnitten
  bis 360 ms im Median, höchstens 881 ms.
- **Lehre für Aufträge ohne Antrieb:** eine kurze Liste fester Handgriffe
  statt „frei versetzen“.
- **Werkzeug:** Die Nachrechnung der Lageprüfung setzt im Stand aus (AMCL
  sendet seine Lage nur nach Bewegung); zu berichtigen vor der nächsten
  Messung.

**12.12.2026 (nachts): Paket Freikommen (kurz rückwärts auf der eigenen
Spur, KONZEPT 10.16) gebaut und zusammengeführt; Vorgabe aus; in der
Simulation fuhr Amadeus damit kein einziges Mal rückwärts; kein Auftrag am
Roboter.**
- **Gebaut** (`b616780..6e74ce5`, 26 Commits): Mit `freikommen:=true` (nur
  zusammen mit `wiederfinden` ab `pruefen`) darf Amadeus nach einem Halt
  des Reglers an einer engen Stelle kurz gerade zurücksetzen. Das Fahrtor
  (Schutzbereich) führt die Spur und lässt nur durch:
  - nur dorthin, wo die Räder eben vorwärts waren und das Gehäuse die
    Fläche eben überstrichen hat (2 cm Rand);
  - höchstens 0,40 m, befohlen 0,049 m/s, ohne Drehen;
  - nur in laufender Fahrt, mit bestätigter Lage und ununterbrochener
    Lageprüfung, mit Spur höchstens 25 s alt;
  - nicht, wenn etwas direkt vor ihm im Haltebereich steht (der
    Kollisionsmonitor bleibt unverändert die letzte Instanz);
  - höchstens 2 Rückfahrten je Stelle (die zweite beendet die Fahrt frei
    stehend) und 4 je Fahrt;
  - Ende nach 3,5 s ohne Fortschritt und nach einer festen Frist, auch
    wenn ein fremder Sender weiter rückwärts befehlen würde.
  
  Dazu ein Knoten `freikommen`, ein zweiter Baum, ein Profil, das dem
  Glätter Rückwärts nur mit Schalter erlaubt, ehrliche Meldungen und ein
  Wächter im Missionsdienst, Start, Startskript (`--freikommen`),
  Prüfwerkzeug, eine Auswertung „was wäre gewesen“ an Aufzeichnungen und
  das Werkzeug für die Antriebsprobe rückwärts. **Mit Antrieb lehnt der
  Start `freikommen` ab, bis die Antriebsprobe rückwärts belegt ist**
  (aufgebockt, dann freies Labor, je mit eigener Freigabe). Ohne Schalter
  ist alles wie vorher (Gegenprobe: 652 Parameter, 0 Abweichungen).
- **Simulation** (15 Läufe der festen Liste, keine Schutzverletzung in der
  Welt, 8 bestanden): **In keinem Lauf fuhr Amadeus rückwärts.**
  - Gerade Anfahrten kamen durch die engen Türen (auch die Tür von 0,75 m,
    an der `suchen` vorher scheiterte: aus, `suchen` und `suchen` mit
    Freikommen gleich). Gehalten hat der Regler nur nach Drehen auf der
    Stelle; dort lehnte das Fahrtor ab, weil die strenge Spurregel dann
    keine Rückfahrt erlaubt.
  - Sechs Szenarien (Tür zu eng, Marke in der Tür, Hindernis hinten,
    NOT-AUS in der Rückfahrt, Knoten stirbt, Versetzen im Halt) kamen nie
    an einen Halt mit Spur: Die verengte Tür sperrte schon den Planer.
    Rückweg, Tempo rückwärts und Abstand zur Spur sind deshalb in der
    Simulation nicht gemessen; das Fahrtor allein belegen rund 170 Einzeltests
    (mit eingebauten Fehlern geprüft).
  - Belegt: Bei normaler Fahrt keine Anfrage und keine Rückfahrt; ein
    fremder Sender kam nie rückwärts bis an den Antrieb; bei belegtem
    Haltebereich keine Rückfahrt.
- **Gegenprüfung:** 7 Befunde, alle bestätigt und behoben, darunter: Die
  Antriebsprobe hätte ohne Odometrie 0,59 m statt 0,40 m rückwärts
  befohlen (jetzt nur mit frischer Odometrie, nie über 0,42 m); ihr Schutz
  „nicht aufgebockt“ wirkte bei gerader Fahrt nicht (jetzt am Laser); das
  Fahrtor hatte keine eigene Zeitgrenze je Rückfahrt (jetzt schon); die
  App hätte „setzt kurz zurück“ gemeldet, obwohl das Fahrtor ablehnte.
- **Tests auf dem zusammengeführten Stand:** robot_navigation 1363 (1
  übersprungen), robot_bringup 462 (1 übersprungen), mission_manager 268
  (1 bekannter Fehler der Umgebung), tools/kartierung 819 (23
  übersprungen), tools/simulation 676 (7 bekannte Fehler der Umgebung).
  Befehlsprofil wie die Referenz.
- **Offen:** Die Frage an den Projektinhaber, wie eng die Spurregel sein
  soll (KONZEPT 10.16; beantwortet am 13.12.2026: auch die gebogene Spur
  rückwärts, Folgepaket, KONZEPT 10.19). Vor dem ersten Start mit `freikommen` am Jetson:
  eine neue feste Liste in der Simulation mit echter Rückfahrt (Engstelle,
  an der der Regler nach gerader Anfahrt hält und der Planer noch einen Weg
  findet), danach die Prüfungen ohne Antrieb (P1 bis P11), dann die
  Antriebsproben.

**12.12.2026 (spät): Stufe `umsehen` (Drehen auf der Stelle zum
Wiederfinden, KONZEPT 10.18) mit Zusatz `heck_bestaetigt` gebaut, in der
Simulation geprüft und zusammengeführt; Vorgabe aus; kein Auftrag am
Roboter.**
- **Gebaut** (`3833c07..97152ae`, 20 Commits): Findet sich Amadeus im Stand
  nicht wieder, öffnet der Wächter ein Umsehen-Fenster. Der neue Knoten
  `localization_look_around` dreht dann in Schritten von etwa 90° mit
  0,15 rad/s. Das Fahrtor hat dafür einen eigenen Modus
  `localization_look_around` (Schutzbereich) und lässt nur reines Drehen
  durch, mit eigenen Grenzen:
  - höchstens 3 Fenster und 300° je Verlust, je Fenster höchstens 100°,
    20 s und 0,05 m Weg;
  - nie vor der ersten Freigabe nach dem Start;
  - nur nach 1 s Stillstand und nur ohne laufende Mission;
  - nur mit frischem Laser und freiem Drehbereich: kein Gegenstand im
    Ring von 0,50 m und keiner im Polster direkt neben der eigenen Kontur;
  - NOT-AUS und der Kreisel-Wächter gehen vor.
  
  Ohne `wiederfinden_heck_bestaetigt:=true` hat der Knoten keinen Sender
  und lehnt jedes Fenster ab („Bereich hinter Amadeus nicht einsehbar“).
  Start (`wiederfinden:=umsehen`), Startskript (`--wiederfinden umsehen`,
  `--heck-bestaetigt`) und Prüfwerkzeug kennen beides. Ohne Schalter ist
  alles wie vorher (Gegenprobe: 650 Parameter, 0 Abweichungen).
- **Simulation** (drei erfundene Grundrisse, 11 Läufe der festen Liste,
  alle bestanden, keine Verletzung einer Schutzbedingung):
  - Nach dem Versetzen dreht er ein- oder zweimal um etwa 90°, findet sich
    wieder (Lagefehler unter 3 cm), und der nächste Auftrag kommt an.
  - Ohne Zusatz, mit Gegenstand im Drehbereich und ohne eindeutige Stelle:
    keine Drehung bzw. nach drei Schritten „braucht Hilfe“ mit Grund.
  - NOT-AUS: Das Tor nullt im selben Takt, danach keine Drehung mehr.
    Laser veraltet: Null nach 0,77 s. Ein fehlerhaft gespielter Wächter
    mit 7 Fenstern: Das Tor lässt nur 3 zu.
  - Ruhe: Bei einer normalen Fahrt öffnet sich nie ein Fenster.
- **Grenzen, die bleiben:**
  - **Hinter Amadeus sieht der Laser nichts** (eigener Mast). Ein fester
    Gegenstand dort wird berührt, dann bricht er ab (in der Simulation
    0,78 s nach der Berührung, Heckecke 3,8 cm/s). Einen **leichten**
    Gegenstand (Tasche, Stuhlbein, Fuß) würde er weiterschieben, bis der
    Schritt endet. Wie der Antrieb bei blockiertem Rad reagiert, ist nicht
    gemessen. Das geht vor dem Einschalten mit Antrieb an den
    Projektinhaber.
  - NOT-AUS, alter Laser und Drehbereich sind in der Simulation nur für
    die ganze Kette gezeigt (Knoten und Tor stoppen beide). Dass das Tor
    allein stoppt, belegen die Einzeltests (152, mit eingebauten Fehlern
    geprüft). Ein Lauf mit gespielt fehlerhaftem Knoten fehlt noch; er
    kommt vor der ersten Fahrt mit `umsehen`.
  - Die Odometrie der Simulation ist beim Drehen ideal. Am Jetson zuerst
    messen, ob Rauschen die Grenze von 0,04 m Weg je Schritt auslöst
    (sonst bricht jeder Schritt ab).
- **Gegenprüfung** (zwei getrennt): 11 Befunde. Behoben: Ein Gegenstand bis
  2 cm neben der Kontur sperrte das Drehen nicht (jetzt schon), die
  Bedingung „keine Mission“ ist eine Erlaubnisliste, zwei Lücken in den
  Tests, ein Kriterium „Befehle nur im Fenster des Wächters“, Winkel mit
  Nachlauf, Texte. Offen festgehalten: die drei Grenzen oben.
- **Tests auf dem zusammengeführten Stand:** robot_navigation 1009,
  robot_bringup 361, mission_manager 204 (1 bekannter Fehler der Umgebung),
  tools/kartierung 721 (23 übersprungen), tools/simulation 656 (7 bekannte
  Fehler der Umgebung). Befehlsprofil wie die Referenz.
- **Reihenfolge am Roboter**, jede Stufe zuerst ohne Antrieb und mit
  eigenem Auftrag: `suchen`, dann `bewegung_scharf`, dann `umsehen` ohne
  Zusatz (Kette ohne Drehung), dann mit `heck_bestaetigt` aufgebockt
  (Drehrate, Odometrie, blockiertes Rad). Mit Antrieb erst danach und mit
  eigener festgehaltener Freigabe.

**12.12.2026 (abends): Zusatz „Bewegung ohne Befehl entzieht die
Freigabe“ (`bewegung_scharf`, Vorgabe aus) gebaut, in der Simulation
geprüft und zusammengeführt; kein Auftrag am Roboter.**
- **Gebaut** (`55d0d49..87cb34f`, 13 Commits, dazu `49b9205`): Mit dem
  Schalter `wiederfinden_bewegung_scharf:=true` (nur zusammen mit
  `pruefen` oder `suchen`) entzieht der Wächter die Freigabe sofort, wenn
  Amadeus ohne Fahrbefehl bewegt wird: Phase „verloren“, Grund „Amadeus
  wurde ohne Fahrbefehl bewegt“. Mit `suchen` sucht er nach dem Stillstand
  neu. Der Missionsdienst sagt das im Klartext. Start, Startskript
  (`--bewegung-scharf`) und Prüfwerkzeug kennen den Schalter. Ohne Schalter
  ist alles wie vorher. Fahrtor und Kollisionsmonitor sind unverändert.
- **Simulation** (zwei erfundene Grundrisse, 15 Läufe der festen Liste,
  dazu 3 gekennzeichnete Nachtragsläufe; alle bestanden, keine Verletzung
  einer Schutzbedingung):
  - **Das Versetzen, das in der Simulation „suchen“ die Lücke zeigte**
    (4 m, mit Drehung): Die Freigabe war nach 0,11 s weg. Ein Auftrag
    1 s und 2,5 s danach wurde in 2 von 2 Läufen abgelehnt. Die
    Lageprüfung hielt die falsche Lage wieder fünfmal für richtig, aber sie
    gab nichts mehr frei. Danach fand er sich selbst wieder (nach etwa
    15 s), der nächste Auftrag kam an.
  - Von Hand gedreht (30° und 90°): neue Suche, wiedergefunden, Auftrag
    angekommen (2 von 2). Versetzt längs eines Raums: 2 von 2.
  - Ruhe mit Schalter (zwei Fahrten, ein NOT-AUS): nie fälschlich
    ausgelöst, auch 10 s nach dem Halt nicht.
  - „Braucht Hilfe“: 2 von 2 nach Schieben mit Drehung selbst
    wiedergefunden.
- **Grenze, die bleibt:** Gerades Schieben oder Tragen ohne jede Drehung
  bemerkt der Zusatz nicht, weil die Odometrie dabei 0 m zeigt. Das merkt
  nur die Lageprüfung, in der Simulation nach 0,4 bis 0,8 s. In dieser
  Zeit hätte ein Auftrag angenommen werden können. In 6 Läufen kam keiner
  in dieses Fenster. Beim ersten Start vor der ersten Freigabe wertet
  nichts eine Bewegung von Hand. Die Zeiten stammen nur aus der Simulation
  (Laser bleibt waagerecht, Kreisel genau null); am Jetson ohne Antrieb
  zählen. **Darum gilt die allgemeine Erlaubnis zum Schieben (KONZEPT
  10.17) weiter nicht**: Schieben nur bei „braucht Hilfe“, sonst Start
  beenden, schieben, neu starten.
- **Gegenprüfung:** 5 Befunde (Zielszenario ohne Drehung fehlte, Abzug des
  Produkts nie bestanden, eine falsche Weglänge, Übertragbarkeit, Text zum
  Erststart), alle behoben oder offen festgehalten. Dazu `49b9205`: Die
  Startzeile des Wächters mit dem Zusatz sagte „Standort verloren“, obwohl
  nichts verloren war.
- **Tests auf dem zusammengeführten Stand:** robot_navigation 725,
  robot_bringup 327, mission_manager 204 (1 bekannter Fehler der Umgebung),
  tools/kartierung 696 (23 übersprungen), tools/simulation 625 (7 bekannte
  Fehler der Umgebung). Befehlsprofil wie die Referenz.
- **Am Roboter einschalten** erst nach der Nachrechnung in Aufzeichnungen
  echter Missionen (löst er bei befohlener Fahrt nie aus?) und mit einem
  festgehaltenen Auftrag, zuerst ohne Antrieb.
- **Als Nächstes in der Cloud:** `umsehen` (Drehen zum Wiederfinden,
  KONZEPT 10.18), dann Freikommen.

**12.12.2026: Wiederfinden bis „suchen“ gebaut und auf dem Arbeitszweig
zusammengeführt; Schieben bei „braucht Hilfe“ und Umsehen durch Drehen
erlaubt; kein Auftrag am Roboter.**
- **Wiederfinden, Stufen prüfen und suchen** (`e3db755..c319bea`,
  24 Commits; Simulation angepasst in `5d1b575`). Bei `pruefen` ist die
  laufende Lageprüfung Bedingung der Freigabe im Wächter: Ist die Lage
  zweimal widerlegt, hält Amadeus an. Bei `suchen` sucht er im Stand neu,
  ohne Neustart. Je Fall höchstens zwei gescheiterte Suchaufträge, dann
  „braucht Hilfe“. Nach einem Verlust wird die lokale Kostenkarte geleert.
  Wo die Suche nicht möglich ist (enge Stelle), sagt er das, statt
  Versuche zu verbrauchen. „Bewegung ohne Befehl“ läuft nur als Schatten
  mit. Der Missionsdienst meldet Verlust, Suche und Hilfe im Klartext und
  nimmt einen neuen Auftrag nur mit bestätigter Lage an. Der Start erlaubt
  `pruefen` nur ohne Antrieb, mit Antrieb `suchen`; Umsehen und die Zusätze
  lehnt er ab („noch nicht gebaut“). Fahrtor und Kollisionsmonitor sind
  unverändert.
- **Gegenprüfung:** 11 Befunde, 13 Nachbesserungen. Von Hand eingebaute
  Fehler haben die Tests alle gefunden.
- **Tests auf dem zusammengeführten Stand:**

  | Paket | bestanden | Bemerkung |
  |---|---|---|
  | robot_navigation | 690 | |
  | robot_bringup | 306 | |
  | mission_manager | 197 | 1 bekannter Fehler der Umgebung |
  | tools/kartierung | 685 | 23 übersprungen |
  | tools/simulation | 523 | 7 bekannte Fehler der Umgebung |

  Das Befehlsprofil ist sauber. In der Simulation bestanden drei Proben:
  ohne Schalter im selben Raum, ohne Schalter mit NOT-AUS, mit
  `beobachten`.
- **Simulation „beobachten“** (`cc10a62..ec6527e`): Auf drei erfundenen
  Grundrissen hat die Lageprüfung nie gesperrt. Ein Versetzen um 1,0 m
  war nach 0,87 bis 1,06 s widerlegt.
- **Diele → Süd wiederholt** (`ae9f7c0`): Das Hängen an der 0,69-m-Tür
  kommt auch ohne Lageprüfung vor. Angekommen ist Amadeus mit `beobachten`
  in 5 von 8 Läufen, ohne Schalter in 8 von 9. Das gehört zum Paket
  Freikommen.
- **Entscheidung des Projektinhabers** (KONZEPT 10.17): „Ja er darf während
  laufendem Start von Hand verschoben werden“. Das gilt in einem Stand mit
  Wiederfinden `suchen`, wenn die App „braucht Hilfe“ meldet. Dann an eine
  freie Stelle schieben und dabei etwas drehen, er sucht selbst neu. Die
  Odometrie sieht beim Schieben nur die Drehung. Zu anderen Zeiten gilt
  die Erlaubnis erst, wenn „Bewegung ohne Befehl“ die Freigabe entzieht;
  das ist noch nicht gebaut. Die Texte in App und Prüfwerkzeug sind
  angepasst.
- **Zweite Entscheidung** (KONZEPT 10.18): Amadeus darf sich zum
  Wiederfinden selbst auf der Stelle drehen, obwohl der Laser direkt hinter
  ihm nichts sieht („Ja das darf er“). Gebaut wird das als Stufe `umsehen`
  mit eigenem Zusatzschalter (Vorgabe aus), nach der Simulation zu
  `suchen`. Am Roboter nach dem Absetzen nicht direkt hinter ihm stehen
  bleiben.
- **Angabe des Projektinhabers:** Von Hand bewegt er Amadeus seit Beginn
  so: etwas anheben und nur über die Stützräder schieben, weil die
  Antriebsmotoren gesperrt sind. Das passt zu K-6k (Odometrie 0,00 m Weg,
  nur Drehung über den Kreisel) und ist der Grund für „dabei etwas drehen“.
- **Simulation „prüfen“** (22 Commits, zusammengeführt): Szenarien auf
  zwei erfundenen Grundrissen (Versetzen im Stand und in der Fahrt,
  Menschen, Sperre, Fahrt bei falscher Lage, Flur längs). Die Gegenprüfung
  fand Fehler in der Auswertung, alle behoben; die Läufe sind neu bewertet.
  Mit Schalter aus wie heute (Gegenproben bestanden, Befehlsprofil wie die
  Referenz); tools/simulation 577 bestanden (7 bekannte Fehler der
  Umgebung).
- **Drei Fehler in der Software gefunden und behoben** (Wächter und
  Missionsdienst, je eigener Commit mit Test):
  - Der Wächter sendete seinen Status nur im Takt (5 Hz). Ein Auftrag kurz
    nach der ersten widersprechenden Probe wurde noch angenommen; bis zur
    zweiten Probe erreichten Drehbefehle den Antrieb (0,154 rad). Das
    verletzte Entscheidung 3.12 d. Jetzt kommt der Status sofort bei einem
    Urteilswechsel. Nachgeprüft: Die vier zuvor gescheiterten Fahrten bei
    falscher Lage sind bestanden; jeder Auftrag wurde abgelehnt, kein
    Fahrbefehl, keine Drehung.
  - Nach dem Schieben setzten die Proben aus; ein Auftrag wurde noch auf
    die Bestätigung von vorher angenommen. Jetzt zählt auch die
    ausgesetzte Probe.
  - Nach dem Schieben hieß ein späterer Verlust „Neues im Blick“, jetzt
    „Standort verloren“.
- **Offen aus der Simulation, nicht gefährlich:** Nach einem Versetzen
  mitten in der Fahrt trug „nur gestützt“ die Fahrt bis 0,36 m weiter
  (Grenze 0,30 m, der Rest ist Bremsweg). Das Antriebsmodell rutscht beim
  Wechsel zum Drehen auf der Stelle unter 1 cm/s rückwärts; ob das echt
  ist, zeigt nur eine Messung am Roboter. Nach einem Sprung heißt der
  Endtext nicht immer „Standort verloren“.
- **Simulation „suchen“** (`de6c52a..bdc0b39`, 7 Commits, zusammengeführt):
  34 gezählte Läufe auf zwei erfundenen Grundrissen und einem dritten mit
  zwei gleichen Zimmern. Ergebnisse (Zählungen, keine Raten):
  - Versetzt im Stand (0,5 bis 6 m, 30 bis 150° gedreht): 10 von 10
    wiedergefunden, Freigabe nach 11 bis 19 s. Ein Auftrag direkt nach dem
    Versetzen wurde jedes Mal abgelehnt. Bis zur Freigabe kam kein
    Fahrbefehl.
  - Dreimal hintereinander versetzt: 4 von 4 Läufen, jedes Mal
    wiedergefunden, nie „braucht Hilfe“.
  - „Braucht Hilfe“: Nach dem Schieben mit Drehung fand er sich in 4 von 4
    Läufen selbst wieder. Nach geradem Schieben ohne Drehung blieb er in
    2 von 2 Läufen sicher gesperrt, wie gewollt.
  - Zugestellt (84 % der Strahlen verdeckt): „nicht prüfbar“, nie
    „verloren“. Ein Mensch 0,30 m vor dem Laser war harmlos. In den zwei
    gleichen Zimmern nahm die Suche nie eine falsche Lage an.
  - Ohne Schalter wie heute; das Befehlsprofil ist wie die Referenz.
    tools/simulation: 595 bestanden, 7 bekannte Fehler der Umgebung.
- **Befunde der Simulation „suchen“ und Entscheidungen des Integrators:**
  - **Falsche Lage kurz für richtig gehalten:** Einmal in 34 Läufen
    bestätigte die Lageprüfung nach einem Versetzen eine 4 m falsche Lage,
    3 s lang; die Freigabe blieb 3,9 s. Ein Auftrag in diesen Sekunden wäre
    angenommen worden; es kam keiner. Das ist eine Grenze der Stufe
    `suchen`: Die Lageprüfung allein bemerkt nicht jedes Versetzen. Darum
    gilt die Erlaubnis zum Schieben nur bei „braucht Hilfe“, bis „Bewegung
    ohne Befehl“ die Freigabe entzieht (`bewegung_scharf`). Das wird als
    Nächstes gebaut (Vorgabe aus), mit genau diesem Versetzen als
    Prüfszenario.
  - **Drehen von Hand auf der Stelle:** Die Freigabe blieb, die Lage
    stimmte (Fehler höchstens 0,07 m). Der Entwurf erwartete eine neue
    Suche; das gehört zu `bewegung_scharf`. Die zwei Läufe zählen als
    nicht bestanden und werden dort neu gelaufen.
  - **Tragen über Sekunden:** In der Simulation springt das Versetzen,
    real dauert es Sekunden. Ob ein Suchauftrag schon während des Tragens
    beginnt, wird zuerst am Jetson ohne Antrieb gezählt.
  - **Tür 0,75 m in einem Grundriss:** 3 von 4 Fahrten mit `suchen` blieben
    davor stehen, ohne Schalter 1 von 2. Das gehört zum Paket Freikommen,
    dort mit einem Vergleich bei gleicher Last.
- **Ein weiterer Fehler im Wächter behoben** (`348037f`, Gegenprüfung der
  Korrekturen von heute): Die sofortige Meldung nach einem Urteilswechsel
  konnte bei einem Wechsel zu „bestätigt“ eine alte Freigabe mitschicken.
  Dann nahm der Missionsdienst einen Auftrag an, den er davor und danach
  ablehnte. Jetzt meldet der Wächter sofort nur Wechsel, die einschränken.
  robot_navigation: 700 bestanden, mission_manager: 199 bestanden plus
  1 bekannter Fehler der Umgebung.
- **Als Nächstes in der Cloud:** `bewegung_scharf` mit Simulation, dann
  `umsehen`, dann Freikommen.
- **Am Roboter:** Nichts läuft, es gibt keinen Auftrag. Der Stand dort hat
  kein Wiederfinden; deshalb Amadeus bei laufendem Start weiter nicht von
  Hand versetzen.

**11.12.2026 (spät nachts): Simulation umgebaut, Wiederfinden bis
„beobachten“ gebaut – beide auf dem Arbeitszweig, alles mit Vorgabe aus;
kein Auftrag am Roboter.**
- **Wiederfinden, Stufe beobachten** (`1d07caf..4cdbf67`, 16 Commits): Die
  laufende Lageprüfung (`pose_check`) rechnet im Lokalisierer mit und
  meldet nur; niemand handelt danach. Startargument `wiederfinden` (aus,
  beobachten; die übrigen Stufen lehnt der Start ab), Prüfwerkzeug und
  Messwerkzeug (Offline-Nachrechnung über eine Aufzeichnung, die sechs
  Schwächen aus K-6k behoben, Stand „raumfahrt_messung 5“). Die
  Gegenprüfung fand sieben Fehler, alle behoben; der wichtigste: Menschen
  dicht um Amadeus ließen die richtige Lage als widerlegt gelten, jetzt
  „nicht prüfbar“ (nachgerechnet an erfundenen Grundrissen: zweimal
  widerlegt an der richtigen Lage von bis zu 60 % auf 0 %).
- **Simulation S1–S6** (15 Commits): getrennte Odometrie (Versetzen von
  Hand), mehrere Aufträge und Ereignisse, Produktschalter mit Nachweis,
  Befehlskette, Abzug des Produkts, Grundrisse G1 und G2 mit Lagenschau,
  neue Messgrößen. Die Gegenprüfung fand neun Fehler, alle behoben (u. a.
  zwei Räume in G2 ohne Wand dazwischen). Beim Zusammenführen: zwei Tests
  angepasst (der Kern deklariert `wiederfinden` seit dem Paket) und in G2
  ein ungültiges Fahrziel berichtigt (Blickrichtung über π, vom
  Raumspeicher abgelehnt; neuer Test für alle Grundrisse).
- **Grundlinie** (37 Läufe, abgelegt): Mit allem aus verhält sich der
  Stand wie heute – 13 von 15 Szenarien enden wie in der Grundlinie, die
  zwei anderen (Flur-Engstelle, Anfahrzeit 2000 ms) streuen auch in der
  Wiederholung (bestanden 1 von 6 bzw. 1 von 3). Grundlinie je Tür auf
  den erfundenen Grundrissen: durch Türen ab 0,75 m 8 von 9, durch
  0,69–0,72 m 8 von 14, durch 0,66 m 0 von 2; jeder Halt ohne Berührung,
  wie an der Küchentür (Tabelle in `tools/simulation/README_RAUMFAHRT.md`).
  Regel E1 ist nicht ausgelöst, das Antriebsmodell bleibt.
- **Läuft in der Cloud:** Wiederfinden Stufen „prüfen“ und „suchen“
  (Wächter, Missionsdienst, Prüfwerkzeug je eigener Commit; Fahrtor und
  Kollisionsmonitor unverändert). Danach die Simulation dazu, dann
  Freikommen.
- **Am Roboter:** nichts läuft, kein Auftrag; Amadeus bei laufendem Start
  weiter nicht von Hand versetzen.

**11.12.2026 (nachts): K-6k ausgewertet – Küchentür und Versetzen
vermessen; es gibt keinen Auftrag am Roboter, gebaut werden Simulation und
die zwei Pakete** ([Archiv](archiv/20261211-k6k-neu-ausgewertet/),
[AUFTRAG.md](AUFTRAG.md) nennt keinen Auftrag).
- **Auftrag des Projektinhabers:** „Ja, passe die Simulation an und baue
  dann beide Pakete.“ Entwürfe für Simulation, Wiederfinden und Freikommen
  sind geschrieben und gegengeprüft (je ein Gegenprüfer, danach
  überarbeitet); die Entscheidungen dazu stehen im KONZEPT (10.16). Gebaut
  wird in dieser Reihenfolge: Simulation, Wiederfinden, Freikommen; jedes
  Paket mit eigenem Schalter (Vorgabe aus), Schutzbereiche einzeln
  geändert und getestet, Prüfung an mehreren erfundenen Grundrissen.
- **K-6k am Jetson** (19:55–20:10, `3149d3d`, ohne Start und Build, Tests
  99/1): Die Prüfzeile in Schritt 1 des Auftrags war falsch (der Satz
  steht nicht wörtlich im Quelltext); der Agent hielt an, Christopher
  antwortete „Ja, fortsetzen“.
- **Küchentür:** Am Ende hielt der Regler, nicht der Kollisionsmonitor;
  rechts 4 cm, links 8 cm zur gepolsterten Kontur, der Haltebereich nur
  2 cm frei, die Lage gut (96–100 %). Dieselbe Tür gelang in der
  Gegenrichtung mit 5 cm. Der geplante Weg hatte selbst keine Reserve
  (0,28 m zur Sperre bei 0,275 m Inkreis).
- **Versetzen:** dreimal, die Odometrie zählte nur die Drehung (0,00 m);
  Lagefehler danach 1,2 bis 2,0 m. Das Maß des Starts lag in guten Fahrten
  nie unter seiner Grenze (tiefstes 89 %), nach dem Versetzen bei 38–50 %;
  im Stand mit etwas dicht vor dem Laser aber zweimal darunter. Die neue
  Suche fand alle drei Orte eindeutig; in der engen Tür ist keine Suche
  möglich.
- **Neu gefunden:** In Fahrt 13 drehte Amadeus bei 1,68 m falscher Lage
  52° mit Antrieb; angehalten hat der Regler ohne Laserpunkt in der Nähe
  (Archiv K-6j an dieser Stelle berichtigt). Das bestätigt die Lücke im
  Wächter; die Regel „bei laufendem Start nicht versetzen“ bleibt, bis
  Wiederfinden gebaut und am Roboter geprüft ist.
- **Offen, zu keinem Paket:** „kein Weg“ in Fahrt 5 (NavFn scheitert bei
  offener Kostenkarte an der Wegbildung). Sechs Schwächen des
  Messwerkzeugs sind notiert und werden mit der nächsten Auswertung
  behoben.
- **Am Roboter:** nichts läuft, kein Auftrag. Die nächsten Schritte am
  Jetson kommen mit den Paketen: zuerst ohne Antrieb (Lageprüfung nur
  beobachtend, offline an der Aufzeichnung K-6j nachgerechnet), dann die
  Antriebsprobe rückwärts (aufgebockt, eigene Freigabe), dann freies
  Erproben mit beiden Schaltern.

**11.12.2026 (spät): drei Entscheidungen des Projektinhabers nach K-6j**
(KONZEPT 10.12 bis 10.14, MASTERPLAN §11, wörtlich dort):
- **Freies Erproben:** Christopher entscheidet im Ablauf, wohin und wie oft
  Amadeus fährt; der Agent bittet nicht mehr um jede Fahrt und gibt keine
  feste Zahl von Fahrten oder Phasen vor. Es bleibt bei einer
  festgehaltenen Freigabe je Sitzung mit Bereich (Räume der gebundenen
  Karte mit Fahrziel) und Bedingungen; der Agent liest und zeichnet
  durchgehend mit und meldet sich nur bei Gefahr oder wenn die Messung
  ausfällt. So wird der nächste Fahrauftrag gebaut.
- **Bremszeit 100 ms bleibt:** „Er ruckt und nickt nicht, das können wir
  auch so belassen.“ Die Frage aus K-6j zum Anhalten ist damit beantwortet.
- **Allgemein bleiben:** nicht an diese Wohnung anpassen („nicht
  overfitten“). Keine Werte dieser Wohnung in Code oder Profilen, Grenzen
  aus Gründen, die überall gelten, Prüfung an mehr als einem Grundriss. Für
  die Befunde aus K-6j: Lage laufend prüfen mit dem Maß und der Grenze des
  Starts; enge Durchgänge allgemein erkennen und gerade durchfahren; kein
  Verschieben von Fahrzielen als Abhilfe.
- Keine Berührung an der Küchentür (Christopher: „nein er hat die Zarge
  nicht berührt“).
- **Anforderung (KONZEPT 10.15):** Amadeus muss sich von selbst
  wiederfinden (wenn nötig durch Drehen) und sich aus einer Engstelle
  rückwärts befreien. An Türschwellen driftet er manchmal (Konstruktion);
  das wird hingenommen, die Software muss damit umgehen. Vorgehen: Paket
  Wiederfinden (Lage laufend prüfen, im Stand neu suchen, Umsehen durch
  Drehen) und Paket Freikommen (kurz zurück auf der eigenen Spur), je mit
  eigenem Schalter, zuerst in der Simulation an mehreren Grundrissen.
  **Rückwärts ohne Sicht bestätigt** (der Mast verdeckt den Bereich hinter
  ihm): „Ich bin einverstanden … er kann dann halt nur rückwärts fahren,
  wenn er zuvor den Bereich passiert hat“; also nur auf der eigenen Spur,
  höchstens 0,4 m, langsam.

**11.12.2026 (spät): Auftrag K-6k – Aufzeichnung von K-6j neu auswerten,
ohne Antrieb und ohne Start** ([AUFTRAG.md](AUFTRAG.md)). Christopher nach
der Fahrt: „… an der Küchentür hängen geblieben und hat dann irgendwie
seine Position verloren. … Prüfe das alles mal jetzt ab.“ Die Ursachen sind
im Code geprüft (Eintrag darunter); vier Dinge sind nicht gemessen und
stehen in der vorhandenen Aufzeichnung am Jetson. Dafür hat
`raumfahrt_messung.py` die **Auswertung 4** bekommen (nur lesend, nur
Zahlen):
- **Stand an der Tür:** Abstände der Laserpunkte zur gepolsterten Kontur je
  Fahrt (links, rechts, voraus, mit Ort), Punkte in Kontur, Saum und
  Haltebereich, engster Durchgang.
- **Passung über die Zeit:** Wandtrefferquote je Fahrt und je Pause (gleiches
  Maß wie der Vollscan-Abgleich). Sie zeigt, ob eine laufende Prüfung der
  Lage mit der Grenze des Starts in guten Fahrten ruhig bliebe und das
  Versetzen bemerkt hätte (eine Grenze eigens für diese Wohnung wird daraus
  nicht abgeleitet, KONZEPT 10.14).
- **Versetzen:** Bewegung ohne Fahrbefehl zwischen den Fahrten, die Zeilen
  des Wächters, und am Ende jeder Pause dieselbe globale Suche wie beim
  Start (eindeutig oder nicht, Abstand des Treffers zur Lage auf der Karte).
- **„Kein Weg“:** je Ereignis das Kostenkartenbild davor und danach:
  verbunden (Planer scheiterte bei offener Karte), getrennt, Start oder Ziel
  gesperrt; dasselbe für die gespeicherte Karte allein.
- **Geprüft (Cloud):** 99 Tests des Messwerkzeugs bestanden, 1 übersprungen; an Aufzeichnungen der
  Simulation gelaufen (Halt an der Labortür: rechte Vorderecke 4 cm vor der
  Kontur, 13 Punkte im Haltebereich; versperrter Weg: fünfmal getrennt, die
  Karte allein offen). **Gegenprüfung abgeschlossen** (zwei Prüfer, je ein
  Gegenprüfer): zwölf Befunde bestätigt und behoben, darunter ein
  Absturzweg, die Rasterung wie im Planer (NavFn rundet, die Kostenkarte
  schneidet ab) und die Sperre, die wirklich trennt; einer widerlegt (und
  trotzdem verschärft: Zeilen des Wächters lassen Zahlen nur mit Einheit
  stehen).
- Am Roboter läuft dafür nichts; Christopher muss nicht dabei sein.

**11.12.2026 (abends): K-6j ausgeführt – das Kreiseln ist behoben, Amadeus
fuhr durch die ganze Wohnung; an der Küchentür blieb er hängen**
([Archiv](archiv/20261211-k6j-regler-und-antrieb/)). Neuer Build am Jetson
(`k6j-20261211_1436`, Stand `09c93b5`), Tests 806/14, Freigabe „bereit und
freigegenen“ ohne „Flur auch“.
- **Kreiseln:** Der Regler befiehlt in keiner Fahrt mehr vom Zielpunkt weg
  (0 %, K-6i 35 %). Die Räder folgen mit 0,15 s Verzug (K-6i 1,60 s),
  Richtungswechsel am Rad im Median 0,5 bis 1,05 s (K-6i 1,8 bis 2,4 s). Die
  Laborfahrt: 212° auf 1,99 m in 38 s (K-6f 1253° in 115 s). Beide
  Änderungen wirken; der Antrieb nimmt die Bremszeit 100 ms an.
- **Fahrten:** 16 Missionen, davon eine erbeten. Von den ersten acht kamen
  sechs an: Labor (zweimal), Flur (zweimal, einmal mit dreimal „kein Weg“
  unterwegs), Wohnzimmer („Wihnzimmer“, in der App neu angelegt) und durch
  die 66 cm schmale Küchentür in die Küche (7,95 m, 120 s).
- **Befund 1, hängen geblieben:** Auf dem Rückweg aus der Küche meldete der
  Regler nach 4,31 m „collision ahead“ und gab auf; die nächste Fahrt fand
  einen Weg, der Regler gab nach 2 s wieder auf. Die Lokalisierung war dabei
  gut. Freikommen ist nicht gebaut (Schritt b).
- **Befund 2, Versetzen von Hand:** Danach hat Christopher Amadeus bei
  laufendem Start versetzt. Die Odometrie zählte 0,00 m (die Räder drehten
  nicht mit), die Lage auf der Karte blieb stehen, der Laser passte nicht
  mehr zur Karte (900 bis 1090 Punkte je Scan neben der Karte statt unter
  100). Der Wächter meldete weiter „Wiederfinden: bestätigt“, der Planer
  fand keinen Weg, die App zeigte „Weg versperrt“. Erst ganz am Ende „NICHT
  bestätigt“, ohne neue Suche.
- **Befund 3, „kein Weg“:** Vom Wohnzimmer in die Küche fünfmal kein Weg
  (keine Bewegung); auf der Fahrt zum Flur dreimal je etwa 8 s Halt.
- **Ablauf:** 15 Fahrten ohne Bitte, die meisten außerhalb der
  festgehaltenen Freigabe (Flur ohne „Flur auch“, Küche, Wohnzimmer); zum
  dritten Mal nach K-6d und K-6i. Der Agent las erst nach Christophers
  „fertig ich habe mehrere Räume befahren“ und sendete X2, als nichts mehr
  lief. Der Ablauf „der Agent bittet um jede Fahrt“ passt nicht dazu, wie
  der Projektinhaber erprobt; das braucht eine Entscheidung (freies Erproben
  in einem benannten Bereich mit eigener Freigabe, oder einzelne Fahrten).
- **Anhalten mit 100 ms Bremszeit:** Im Bericht stand dazu nichts; der
  Kollisionsmonitor hielt zehnmal. Christopher danach: „Er ruckt und nickt
  nicht“; die Bremszeit bleibt (Eintrag oben).
- **Ursachen im Code geprüft** (ohne Fahrt, drei Untersucher mit
  Gegenprüfung; Archiv, Abschnitt „Ursachen im Code“): Die Lage ging durch
  das Versetzen verloren, nicht an der Tür. Der Wächter prüft nach der
  ersten Freigabe nie mehr den Laser gegen die Karte und gab mit falscher
  Lage weiter frei (Sicherheitslücke); eine neue Suche gibt es nur beim
  Start. Das Hängenbleiben ist die bekannte Grenze der 66-cm-Tür (3 bis
  8 cm Luft je Seite, 5 bis 16° Schräglage; kein Freikommen). 24 der 32
  „kein Weg“ sind Folge der falschen Lage; Fahrt 5 ist nicht erklärt.
  Nicht gemessen: wie Amadeus an der Tür stand, ob ein Mensch im Laserbild
  stand. Die Zarge hat er laut Christopher nicht berührt („nein er hat die
  Zarge nicht berührt, er hat ja den Laser als Schutz“).
- **Am Roboter jetzt:** nichts läuft; Amadeus steht laut Christopher in der
  Küche. Zum Umstellen: Not-Halt drücken, schieben; beim nächsten Start
  sucht er seine Lage neu. Bei laufendem Start nicht von Hand versetzen.

**11.12.2026 (nachmittags): Auftrag K-6j – Raumfahrt mit abgestimmtem
Regler und Antrieb** ([AUFTRAG.md](AUFTRAG.md)): Christopher: „ja baue es
so“, dann zur Bremszeit: „ja baue es neu und gib mir den Promt, prüfe ob es
noch optimalere einstellungen für den Regler gibt welcher auf mein Antrieb
abgestimmt ist“ (KONZEPT 10.12). Neuer Build am Jetson (Release
`k6j-<STAMP>`), eine Laborfahrt mit Aufzeichnung wie in K-6i, auf Wunsch
(„Flur auch“) Flur und zurück. **Zwei Änderungen in einer Fahrt**,
abweichend von MASTERPLAN §9.1 und nur für diesen Test:
- **Regler:** Drehgrenze 20,0 statt 2,0, nur im Profil der Raumfahrt
  (`83f47d8`).
- **Antrieb:** Bremszeit 100 statt 400 ms, nur in der Basis der Raumfahrt
  (`raumfahrt_basis.launch.py`, `BREMSEN_MS`); das Produkt behält 400 ms.
  Amadeus hält damit auch härter an (aus 0,10 m/s rechnerisch in etwa
  0,1 s statt 0,4 s; am Roboter nicht gemessen). Christopher hatte beim
  Fahren von Hand 250 ms als „zu ruppig“ beurteilt und 400 ms gewählt;
  Nachricht A nennt ihm das vor der Freigabe. Die Motorsteuerung wird
  damit ohne eigene Vorprobe geändert (Abweichung auch von AGENTS.md §2
  Regel 7, KONZEPT 10.12).
- **Gegenprüfung des Auftrags (11.12.2026, drei Prüfer, je ein Gegenprüfer):**
  eingearbeitet sind das Zeitlimit für den Build, eine Zielprüfung 30 s
  nach jeder Bitte um eine Fahrt (falsches Ziel wie in K-6d und K-6i wird
  jetzt während der Fahrt bemerkt), Flur und Rückfahrt nur nach
  „Angekommen“ und ruhigem Halt, ein eigener Zweig, falls der Antrieb die
  Bremszeit nicht annimmt, und das Lesen des Auftrags aus dem geholten
  Stand vor dem `git pull`.
- **Prüfung vor der Fahrt:** `raumfahrt_pruefen.py --zustand` ist nur mit
  Drehgrenze 20,0 und Bremszeit 100 ms BEREIT; ein Release davor fährt
  nicht.
- **Auswertung:** rechnet mit der Drehgrenze des Profils (sonst hätte sie
  mit 20,0 weiter „begrenzt“ gemeldet); die Aufzeichnung trennt beide
  Änderungen (Befehlsrichtung des Reglers, Umkehrzeit der Räder).
- **Vorher am Jetson:** Die lokale Änderung von `AUFTRAG.md` aus K-6i wird in
  Schritt 0 geprüft und zurückgesetzt.
- **Geprüft (Cloud):** Tests 806/14 (Satz des Auftrags), dazu Simulation,
  Antriebsprobe, base_hardware und Realprofil 282/6.
- **Erwartung:** weniger Drehen, kürzere Fahrten; eine Zahl dafür gibt es
  nicht (das Modell trifft das Bild am Roboter nicht, und 100 ms sind
  hochgerechnet). Simulation mit beiden Änderungen: Labor 114–257°, durch
  die Labortür zweimal von zweimal angekommen (258° und 275°).
- **Bessere Werte für den Regler? (geprüft, Simulation):** Drei Kandidaten
  auf dem Stand von K-6j, je vier Läufe: langsamer auf der Stelle drehen
  (0,12 statt 0,20 rad/s), später auf der Stelle drehen (ab 0,6 statt
  0,35 rad), weiter vorausschauen (0,6 statt 0,4 m). Weiter vorausschauen
  ist schlechter; die beiden anderen liegen im Rahmen der Streuung von
  K-6j, keiner ist belegt besser. Das Modell ist für 100 ms Bremszeit nur
  hochgerechnet und taugt nicht zum Feinabstimmen; abgestimmt wird an der
  Aufzeichnung von K-6j. Erster Kandidat, falls Amadeus dann noch zu weit
  dreht: langsamer drehen. Zahlen: `tools/simulation/README_RAUMFAHRT.md`,
  Abschnitt Antriebsmodell.
- Noch nicht am Roboter. Freigabe: Christophers „Fahrt freigegeben“ auf
  Nachricht A.
- **Zur Frage „warum nie vorher“:** Bis zum 08.11. kroch der Antrieb
  (2000 ms), Amadeus drehte real nur mit etwa 0,03 bis 0,05 rad/s; dann
  reicht der Spielraum von 0,1 rad/s für jeden Richtungswechsel. Seit dem
  15.11. (100 ms) dreht er wirklich mit 0,2 rad/s, und der Regler wurde nicht
  angepasst. Schon W-1 (15.11., etwa 20 Umdrehungen) und SH-9 (19.11., etwa
  15 Umdrehungen, „Rückschritt gegenüber dem 08.11.“) zeigten das Kreiseln;
  es wurde damals der Ziel- und Suchwahl der Erkundung zugeschrieben. Ohne
  Aufzeichnung der Fahrbefehle ist das für diese Fahrten sehr
  wahrscheinlich, aber nicht gemessen.

**11.12.2026 (mittags): K-6i ausgeführt – die Stelle des Drehens ist
gefunden; Abhilfe gebaut, noch nicht am Roboter** (Archiv
[20261211-k6i-befehlskette](archiv/20261211-k6i-befehlskette/); Jetson auf
`09f2ca6`, ohne Build, Release `k6e-20261210_2326`, Tests 802/13 und 1/1):
- **Fahrt:** eine Fahrt, in der App zum Flur ausgelöst (erbeten war das
  Labor). Fehlgeschlagen nach 188,9 s („Failed to make progress“), 3,30 m,
  **1939° Drehung**, 66 % der Zeit auf der Stelle, am Ende 2,62 m vom Ziel.
  Aufzeichnung 16 von 16 Themen, Auswertung vollständig. Geendet hat sie
  wahrscheinlich an einem Halt des Kollisionsmonitors (StopVorne zweimal,
  über 10 s ohne Befehl), nicht am Kreiseln selbst; was im Haltebereich
  stand, ist nicht gemessen.
- **Nicht die Ursache des Drehens:** Neuplanung (3-mal), Lokalisierung
  (ruhig); Fahrtor, Glätter, Kollisionsmonitor und Basis geben die
  Drehrichtung treu weiter (99–100 % gleiches Vorzeichen).
- **Gemessen:**
  - Die Räder folgen dem Sollwert mit 1,6 s Verzug; ein Richtungswechsel
    dauert am Rad im Median 1,8 bis 2,4 s (wie K-6h).
  - Bei seitlichem Zielpunkt befiehlt der Regler 35 % der Zeit vom
    Zielpunkt weg, jedes Mal durch seine Beschleunigungsgrenze gegen
    `/odom`.
  - Von 27,9 s Drehen in die falsche Richtung nennt die Auswertung 27,1 s
    lang diese Grenze als erstes falsches Glied. Das folgt zum Teil aus
    ihrem Aufbau; belegt ist, dass die Grenze **während** des Falschdrehens
    wirkte: Der Befehl lag dabei etwa 0,10 rad/s neben der gemessenen
    Drehrate, und Amadeus bremste nur langsam (abgeschätzt 0,015 bis
    0,04 rad/s², nicht direkt gemessen).
- **Zwei Ursachen, die zusammenwirken:**
  1. **Der Antrieb folgt träge** (Auslöser). `base_hardware` gibt feine
     Schritte weiter, der Antrieb bremst mit 400 ms je Schritt; nach dem
     Drehen läuft ein Rad noch rückwärts, wenn Amadeus schon fahren soll,
     und er dreht über die Wegrichtung hinaus.
  2. **Der Regler hält ihn dann in der falschen Richtung fest.**
     `nav2_params_real.yaml`, `FollowPath`, `max_angular_accel: 2.0`: Er
     darf je Takt nur 0,1 rad/s von der gemessenen Drehrate abweichen. Jede
     Umkehr dauert dadurch viel länger (gerechnet 6,4 s und 37° statt 2,0 s
     und 12°), der Zielpunkt wandert hinter Amadeus, und er dreht ganze
     Runden.
  Ob der Wegfall der Grenze das Kreiseln beendet, zeigt erst die Fahrt
  K-6j.
- **Warum erst jetzt:** siehe den Eintrag oben („warum nie vorher“): seit
  dem 15.11. (100 ms), damals falsch gedeutet. Die gute Fahrt K-6d Lauf 3
  ist nicht erklärt (Vermutung: Start in Fahrtrichtung; ein Lauf der
  Simulation, 49°). **Die Simulation hatte den Fehler am 10.12. gezeigt**;
  ihr Modell wurde damals durch eine Annahme ersetzt, die zu K-6i nicht
  passt.
- **Simulation mit angepasster Bremsrate** (neuer Schalter
  `bremsen_ist_anteil`, je Fall mehrere Läufe; sie trifft die
  Größenordnung des Drehens, nicht das Bild am Roboter, ihre Zahlen sind
  keine Erwartung für den Roboter):
  - Labor: mit der Grenze 747–879° und 116–132 s, ohne sie 375–499° und
    49–56 s.
  - Durch die Labortür: mit der Grenze zweimal fehlgeschlagen (rund 1000°);
    ohne sie einmal angekommen, zweimal an der Tür stehen geblieben.
  - Ohne die Grenze dreht die Simulation etwa halb so viel; ganz weg ist
    es nicht, weil die Räder weiter langsam folgen.
- **Abhilfe gebaut:** `nav2_raumfahrt.yaml`, `FollowPath.max_angular_accel:
  20.0` (nur Raumfahrt). Die Rampe bleibt der Glätter; Tempo, Halten und
  Kollisionsmonitor ändern sich nicht. Tests: Vertrag 203, Simulation 94.
  Noch nicht am Roboter (braucht Build und Freigabe).
- **Fehler im Ablauf:**
  - Die Überschrift des Auftrags trug kein Freigabedatum; der erste Start
    war darum „NICHT FREI“. Der Agent ergänzte sie auf Christophers
    Anweisung lokal. Ein Test in der Cloud prüft das jetzt. Am Jetson ist
    `AUFTRAG.md` seitdem lokal geändert.
  - Vier Simulationsläufe waren zuerst falsch beschriftet (die Simulation
    liest die Reglerdatei aus dem Arbeitsstand); sauber wiederholt.
  - **Die Fahrt lag außerhalb der festgehaltenen Freigabe:** Sie ging zum
    Flur, ohne „Flur auch“, und der Agent las sie erst nach ihrem Ende
    (zweites Mal nach K-6d).
- **Gegenprüfung der Diagnose (vier Prüfer):** Regleränderung richtig und
  wirksam; berichtigt wurden die Belegführung (abgeschätzt statt gemessen,
  zwei Ursachen statt einer „Stelle“), die Aussagen zur Simulation und ein
  Fehler der Auswertung (sie hätte mit 20,0 weiter „begrenzt“ gemeldet).

**11.12.2026 (später): Auftrag K-6i – Messfahrt mit Fahrbefehlen**
([AUFTRAG.md](AUFTRAG.md)): Christopher: „ja bereite die messfahrt vor“.
Dieselbe Raumfahrt wie in K-6f, Software und Parameter unverändert. Neu ist
nur, was mitgeschrieben und ausgewertet wird:
- **Aufzeichner:** 16 statt 11 Themen. Neu sind die Fahrbefehle des Reglers,
  des Fahrtors, des Glätters und des Kollisionsmonitors sowie der Zustand
  von `base_hardware` (Befehl, Sollwert und Encoder je Rad). Er liest alles
  nur mit („best effort“). Die Beobachtung (`raumauftrag.py`) zeigt ihn
  getrennt: „Empfänger /cmd_vel: 1 (base_hardware); mitlesend:
  raumfahrt_messung_aufzeichnung“.
- **Auswertung 3 „Befehlskette“:**
  - ob der Regler zum Zielpunkt hin befiehlt und wie oft ihn seine
    Beschleunigungsgrenze gegen `/odom` bremst (nach Empfangszeit);
  - je Glied Vorzeichen und Verzug (bis 4 s, mit Korrelation);
  - je Rad Soll gegen Ist und die Zeit je Richtungswechsel, bis das Rad mit
    dem halben Sollwert in der neuen Richtung läuft (wie K-6h);
  - die Dauer jedes Richtungswechsels auf der Stelle vom Regler bis zur
    Lage;
  - beim Drehen vom Zielpunkt weg, welches Glied zuerst falsch dreht
    (Watchdog und HOLD der Basis eigens).

  Dreht RPP am Ende auf die Zielrichtung (Zielpunkt näher als 0,15 m, die
  Toleranz des Goal-Checkers), zählt das nicht als falsch; in der Simulation
  fiel genau das als scheinbares „Weg-Drehen“ auf.
- **Gegenprüfung:** sieben Befunde bestätigt und eingearbeitet, darunter
  der zweite Empfänger in der Sekundenzeile der Beobachtung, 0,25 statt
  0,15 m und ein Verzug, der an der Suchgrenze 1,5 s hängen blieb.
- **Geprüft (Cloud):** Tests 802/13 und die ROS-Tests (Aufzeichner 1/1,
  Beobachtung 4/4). Die Simulation `gleicher_raum` lief mit Aufzeichnung.
  - Mit normalem Antrieb befiehlt der Regler zu 100 % zum Zielpunkt hin, und
    es gibt kein falsches Drehen.
  - Gegenprobe mit einem Antrieb, der die Richtung erst nach Stillstand
    wechselt: Amadeus kreiselt (1770° auf 0,42 m). Die Auswertung nennt
    richtig das Ist der Räder als erstes falsches Glied (73 von 83 s).

  `raumfahrt_pruefen.py` führt den Aufzeichner weder als unbekannten Knoten
  noch als Empfänger.
- Noch nicht am Roboter. Freigabe: Christophers „Fahrt freigegeben“ auf
  Nachricht A.

**11.12.2026 (früh): K-6h ausgeführt – der Servo wechselt die Richtung auch
im Lauf; Verdacht aus K-6g widerlegt** (Archiv
[20261211-k6h-antriebsprobe](archiv/20261211-k6h-antriebsprobe/); Jetson auf
`560e8dc`, ohne Build, aufgebockt, Tests 31/6 und 6/6):
- In drei Durchgängen gleich: „Richtungswechsel im Lauf: widerlegt“, „wie
  Nav2: folgt“, Kontrolle bestanden, kein Abbruch. Der dritte Durchgang lief
  über den Auftrag hinaus, auf Christophers ausdrücklichen Wunsch.
- **Sprung im Lauf:** Das Rad läuft nach 0,45–0,55 s in der neuen Richtung.
- **Wechsel mit der Rampe des Glätters (wie Nav2):** erst nach 1,25–3,05 s.
  Das Rad läuft noch etwa 2 s in der alten Richtung weiter und wechselt
  gleichmäßig mit etwa 30 U/min je Sekunde. Das Antriebsmodell der
  Simulation trifft das grob (R: 2,35 s gerechnet, 2,6–3,05 s gemessen).
- Register 0x000C und Encoder stimmten überein.
- **Folgerung:** Das Drehen in K-6e/K-6f hat eine andere Ursache. Welche
  Befehle Nav2 dabei wirklich sendete, ist nicht gemessen: K-6f zeichnete
  keine Fahrbefehle auf, K-6g schloss nur aus dem Zielpunkt des Reglers.

**11.12.2026 (später): Auftrag K-6h – Antriebsprobe Richtungswechsel,
aufgebockt** ([AUFTRAG.md](AUFTRAG.md)): Christopher wählte „aufgebockt“.
Der Diagnosebericht vom 24.07.2026 ist nicht mehr auffindbar; dokumentiert
ist nur die Vorzeichenregel für 0x001D, nicht das Verhalten beim Wechsel im
Lauf. Warum es erst bei der Raumfahrt auffiel: Projektgedächtnis,
Nachtrag 11.12.2026.
- **Gebaut:** `tools/kartierung/antriebsprobe_richtung.py`, aufgebockt, nur
  die Basis der Raumfahrt (`raumfahrt_basis.launch.py`, 100 ms):
  - H, Kontrolle mit Halt, eicht das Vorzeichen;
  - W, U, F: Wechsel ohne Halt als Sprung;
  - R, A: derselbe Wechsel mit der Rampe wie unter Nav2.

  Je Rad liest es Soll und Ist aus der Encoderstellung; Register 0x000C
  läuft nur zur Kontrolle mit (es zeigte in AP-06 den Sollwert statt der
  Bewegung). Das Urteil ist vorab festgelegt. Bricht ab, wenn der Kreisel
  Drehung misst (nicht aufgebockt).
- **Gegengeprüft** (drei Durchgänge mit je einer Nachprüfung, 13 Befunde,
  alle eingearbeitet): Ist aus dem Encoder statt aus 0x000C; eigene
  Signalbehandlung (sonst keine Nullbefehle bei Strg-C); abgebrochene
  Phasen, Halte und Sendelücken nach dem Wechsel zählen nicht; ohne freie
  Vorprüfung kein einziger Befehl; im Auftrag Sperre vor dem Start,
  Neustartweg bei gedrücktem Not-Halt, mehr Gründe für X.
- **Geprüft (Cloud):** Tests 31/6 ohne ROS, 6/6 über ROS gegen eine
  nachgebildete Basis. Gegen das Antriebsmodell der Simulation erkennt das
  Werkzeug alle drei Fälle: Richtung folgt („widerlegt“), alte Richtung
  läuft weiter, Rad bleibt stehen (beide „bestaetigt“). Das gilt auch, wenn
  0x000C den Sollwert zeigt.
- **Erkenntnis aus dem Modell:** Mit der Rampe des Glätters läuft ein Rad
  auch bei richtigem Wechsel erst nach 1,7–2,4 s wieder mit mindestens dem
  halben Sollwert in die befohlene Richtung. Deshalb klären Sprünge den
  Mechanismus, R und A messen den Nav2-Fall.
- Noch nicht am Roboter. Freigabe: Christophers „Probe freigegeben“ auf
  Nachricht A.

**11.12.2026 (nachts): K-6g ausgewertet – Verdacht auf den Antrieb: ein Rad
wechselt seine Richtung nicht, solange es läuft** (Archiv
[20261211-k6g-neu-ausgewertet](archiv/20261211-k6g-neu-ausgewertet/); ohne
Antrieb, Tests 51/1):
- Der Weg in K-6f war fast gerade (1,70 m bei 1,68 m Luftlinie, Hindernisse
  ab 0,51 m), aber Amadeus lag im Median 21 cm daneben und blickte 48 % der
  Zeit gegen den Weg.
- **Rechts herum auf der Stelle drehte er nie**, auch wenn Nav2 nach rechts
  wollte (Drehphasen 6 bis 9: Zielpunkt −47° bis −155°, Drehung links).
  Odometrie, Lage und Takt des Reglers sind in Ordnung.
- **Simulation:** Mit dem Antriebsmodell „Richtung erst nach Stillstand“
  (`richtungswechsel: betrag`, nur Analyse) kreiselt Amadeus wie in K-6f
  (76 % auf der Stelle, Zielpunkt 48 % hinten, Blick 47 % gegen den Weg);
  mit dem bisherigen Modell nie. `base_hardware` gibt den Startimpuls nur aus
  dem Stillstand; einen Richtungswechsel während der Fahrt hat noch keine
  Antriebsprobe gemessen.
- Erklärt auch, warum K-6c und K-6d gut liefen: In Kurven laufen beide Räder
  vorwärts.
- Antwort auf Christophers Frage („Warum … jetzt erst …?“) im Archiv.

**11.12.2026: K-6f ausgeführt – kein Neuplanen, trotzdem Drehen; Auftrag
K-6g (Aufzeichnung neu auswerten, ohne Antrieb)** (Archiv
[20261211-k6f-messfahrt](archiv/20261211-k6f-messfahrt/); Jetson auf
`2787c2b`, ohne Build, Release `k6e-20261210_2326`, Tests 780/13 und
Aufzeichner 1/1, Freigabe „fahrt freigegeben“ ohne „Flur auch“):
- **Fahrt 1 (Labor) angekommen** nach 114,9 s, ohne Berührung; Aufzeichnung
  vollständig (11 Themen, 136,5 MB), die Prüfung blieb mit ihr BEREIT.
- **1253° Drehung auf 2,19 m, 66 % auf der Stelle, nur links herum** – bei
  **null Neuplanungen** (ein Weg). Zielpunkt des Reglers 40 % der Zeit
  hinter Amadeus. Muster: viermal 0,2–0,6 m fahren, dann 10–20 s drehen.
- Lokalisierung ruhig (kein Sprung über 2 cm/1°), Laser passt zur Karte
  auch beim Drehen, Odometrie zählt die Drehung richtig; Laser gegen
  Odometrie −0,11 s (AMCL gleicht es aus).
- **Korrektur zu K-6e:** „Restabstand stieg 24-mal“ war kein Neuplanen.
- App zeigte nach der Ankunft nicht „schon am Fahrziel“ (offen).
- **Gebaut:** Auswertung 2 (Bahn, Drehphasen, Form des Wegs, Drehrate
  `/odom` gegen Lage, Takt des Reglers), Tests 51/1; Auftrag K-6g rechnet
  die K-6f-Aufzeichnung damit neu, ohne Start.

**11.12.2026 (später): Messwerkzeug gebaut, Auftrag K-6f (Messfahrt)
festgehalten** ([AUFTRAG.md](AUFTRAG.md); Christopher wählte nach K-6e
„B“ = Messfahrt mit Antrieb und Aufzeichnung):
- **Gebaut** (nur Werkzeuge, kein Build, keine Verhaltensänderung):
  `tools/kartierung/raumfahrt_messung.py` – ein eigener, nur lesender
  Aufzeichner (`raumfahrt_messung_aufzeichnung`, 11 Themen, keine
  `/cmd_vel*`, keine Action-Themen, endet mit dem Start) und eine
  Auswertung nur mit Zahlen: je Fahrt Drehung, Neuplanungen und **warum
  der Weg ungültig war**, Ziel des Reglers, Sprünge der Lokalisierung,
  Passung Laser/Karte im Stand, beim Drehen und Fahren, **Zeitversatz**
  Laser/Lage und Laser/Odometrie, ob die **Odometrie beim Drehen zu viel
  oder zu wenig zählt**, Warnungen. `raumfahrt_pruefen.py` zählt
  den Aufzeichner zu den mitlesenden Werkzeugen.
- **Geprüft:** Tests (Cloud, Jazzy) 777 bestanden, 13 übersprungen, dazu
  der Aufzeichner mit echtem ROS; Simulation mit Aufzeichnung: Fahrten,
  Neuplanungen und Ursachen erkannt (Sperre: „neu, nah, dauerhaft“), ein
  eingespielter Laser-Zeitversatz von 0,15 s gefunden (−0,16 s), ohne
  Versatz 0,00 s. `ros2 bag record` hätte `--zustand` auf NICHT BEREIT
  gesetzt (unbekannter Knoten, fremder Kunde der Action) – darum der
  eigene Aufzeichner. Nebenbefund: Ein Zeitversatz von 0,15 s allein ließ
  Amadeus in der Simulation nicht kreiseln.
- **Auftrag K-6f:** gleiche Software wie K-6e (Release
  `k6e-20261210_2326`), Aufzeichnung ab BEREIT, eine Fahrt zum Fahrziel
  „Labor“ (wie gewählt); nur wenn Christopher in der Freigabe ausdrücklich
  „Flur auch“ schreibt, danach Flur und zurück. Christopher möglichst still
  und weit weg; danach die Auswertung in den Bericht. Die Aufzeichnung
  bleibt am Jetson.
- **Gegenprüfung** (zwei Prüfer, zwei Gegenprüfer): 7 von 7 Befunden am
  Werkzeug bestätigt und behoben (u. a. Drehskala der Odometrie getrennt
  vom Zeitversatz, leerer Weg nach „kein Weg“, Sprünge nach Zeitstempel,
  Zielpunkt wie RPP), 5 von 11 am Auftrag (u. a. Umfang wie gewählt nur
  Labor, Lebendprüfung der Aufzeichnung vor jeder Fahrt).

**11.12.2026: K-6e ausgeführt – Amadeus dreht sich mit der Planung mit dem
Laser fast nur noch auf der Stelle** (Archiv
[20261211-k6e-umfahren-flur](archiv/20261211-k6e-umfahren-flur/); Jetson
auf `f303a4b`, neuer Build `k6e-20261210_2326`, Tests 734/12, mit
Antrieb, Freigabe „freigegeben, bereit“):
- **Drehen:** in beiden Fahrten etwa 80 % der Befehlssekunden reines Drehen
  (Fahrt 1 1165° auf 2,24 m, Fahrt 2 1127° auf 2,03 m; K-6c 248° auf
  1,79 m); der Restabstand stieg 24- bzw. 12-mal (Neuplanung); höchstens
  0,07 m/s. Die Simulation zeigte das nicht (`gleicher_raum` 121°, eine
  Neuplanung). Ursache nicht belegt.
- **Fahrt 2 (Flur)** fehlgeschlagen schräg in der Labortür nah am
  Türrahmen, ohne Berührung, 3,21 m vor dem Ziel; Jacken nicht erreicht;
  danach HOLD des Rad-/Kreisel-Wächters (wie in K-6d).
- **NOT-AUS** aus 0,06 m/s: Halt nach 0,9 s, 0,04 m; Lösen setzte nichts
  fort. Aus voller Fahrt weiter nicht gemessen.
- Christopher: „die vielen Umdrehungen müssen geklährt werden.“

**10.12.2026 (nachts, später): Umfahren Schritt a gebaut, Auftrag K-6e
festgehalten** ([AUFTRAG.md](AUFTRAG.md); KONZEPT 10.11, nur Laser):
- **Gebaut** (`7147c2d` bis `dacf007`, nur Raumfahrt): Der Planer sieht den
  Laser (lidar_layer auch in der globalen Kostenkarte, 2 Hz); der Baum
  `navigate_to_pose_raumfahrt.xml` leert zu Beginn jeder Fahrt die
  Laserebene der Planung, prüft den Weg zweimal je Sekunde und plant sonst
  neu; ist der Weg versperrt, wartet er 3 s im Stand und versucht es erneut
  (höchstens fünf Versuche), bei freiem Weg endet eine gescheiterte Fahrt
  sofort; kein Fortschritt nach 10 s statt 30 s. Der mission_manager meldet
  „Weg versperrt (N. Mal) …“ und am Ende „Weg versperrt: Amadeus kam nach
  …“ (nur Text, die Phase bleibt fahre_zum_raum für das Fahrtor);
  `raumfahrt_pruefen.py` zeigt die Zeile „Umfahren“ und vergleicht Profil
  und Baum mit dem Arbeitsstand.
- **Gegenprüfung** (drei Prüfer, je ein Skeptiker): 16 von 23 Befunden
  bestätigt, eingearbeitet (u. a. Warten nur bei versperrtem Weg,
  Laserebene je Fahrt leeren, Zählung ab der ersten Rückmeldung).
- **Simulation** (fünf Gesamtläufe; letzter auf `dacf007`): bestanden
  `gleicher_raum`, `flur_engstelle` (Jacken umfahren), `wohnzimmer`,
  `weg_versperrt`, `sperre_geht_weg`, `hindernis_im_haltebereich`,
  `notaus`, `niedriges_hindernis` (Kontakt wie erwartet, nach 22 s beendet
  statt 42 s); bekannte Grenzen wie beschrieben: 66-cm-Küchentür (beide
  Richtungen) und eine Kiste, die 0,7 m vor Amadeus erscheint (Halt ohne
  Berührung in StopVorne, Freikommen ist Schritt b); knapp nicht bestanden
  wie vorher: Nachlauf `laserausfall` 0,1204 m (0,12), `notaus_nur_tor`
  0,0508 m (0,05), `tuer_gerade`, `gleicher_raum_2000ms`.
- **Versucht und verworfen:** RPP-Vorausschau 2,5 s (hielt beim Drehen an
  der Labortür an) und die Polsterung 0,60 aus dem Selbstheilungsprofil
  (Kiste umfahren, aber im schmalen Flur neben Jacken hängen geblieben).
- **Am Roboter nichts geändert**; K-6e braucht einen Build (Release
  `k6e-<STAMP>`, `k6b-20261208_1826` bleibt der Rückweg).

**10.12.2026 (nachts): K-6d ausgeführt – erste Fahrt durch die Labortür,
ohne Berührung, aber vor der Garderobe im Flur stehen geblieben**
(Archiv [20261210-k6d-flur](archiv/20261210-k6d-flur/); Jetson auf
`bcb1e02`, Release `k6b-20261208_1826` ohne Build, mit Antrieb, Freigabe
„ja“ auf die Nachfrage nach „Fahrt freigegeben“):
- **100 ms wirkt:** In jedem Start bestätigt; Amadeus fuhr bis 0,10 m/s
  statt 1 cm/s (Flurfahrt 4,40 m in rund 50 s, 186° Drehung).
- **Labortür (78 cm) ohne Berührung** in den Flur. 1,20 m vor dem Ziel hielt
  der Kollisionsmonitor (StopVorne) vor der Jackengarderobe, eine Sekunde
  später „Controller patience exceeded“, Mission fehlgeschlagen. Danach 166
  Laserpunkte im Haltebereich, 137 in der eigenen Kontur, 0,33 m frei:
  Hängende Jacken auf Laserhöhe reichen bis an das Gehäuse. Keine
  Rückfahrt. Warum er darauf zufuhr: Nav2 plant nur auf der gespeicherten
  Karte; neue Hindernisse sieht nur der Laser live, der hält davor an,
  einen Umweg plant er nie (Grenze im Kopf von `nav2_raumfahrt.yaml`).
- **Halt aus voller Fahrt weiter nicht gemessen:** Bremstest ausgelassen
  (Entscheidung Christopher in Lauf 3); in Lauf 2 beendete Christophers
  NOT-AUS eine Laborfahrt nach 6 s („Not aus getestet und bestanden“),
  aber ohne Beobachtung.
- **Ablauf:** Zweimal startete eine Fahrt aus der App ohne Bitte des
  Agenten (Lauf 1: Flur, vom Agenten abgebrochen; Lauf 2: Labor, NOT-AUS).
  Die App bietet jede Raumfahrt an, auch in die Küche; die Grenzen des
  Auftrags stehen nur im Text.
- **HOLD nach der Fahrt:** Rund zwei Minuten nach dem Halt meldete der
  Wächter für Räder und Kreisel „awaiting_explore_resume“ (mindestens ein
  HOLD, Ursache nicht im Bericht). Ohne Erkunder bleibt das Fahrtor danach
  bis zum Neustart zu (so gebaut).
- **Räume:** fünf (Schlafzimmer, Flur, Labor, Bad, Küche); das Wohnzimmer
  ist noch nicht wieder angelegt. Fahrziele in Flur (0,68 m frei), Labor
  (0,69 m) und Küche (0,61 m).
- Beim Beenden ein Modbus-Fehler (Motor 1 antwortete einmal nicht).
  Tests unter Humble: 686 bestanden, 11 übersprungen.

**10.12.2026 (spät): Simulation mit gemessenem Antriebsmodell** (nur
Simulation, `tools/simulation/`, README „Antriebsmodell“): Die Raumfahrt-
Simulation nutzt statt der einfachen Verzögerung die Regel aus AT-1b
(Anfahren: jede Sollwertänderung über die Anfahrzeit, ab dem vorigen
Sollwert). Mit 2000 ms kriecht sie wie K-6c; das Bremsen ist eine aus K-6c
gefolgerte Annahme (nicht gemessen), weil die reine Regel Schleifen fuhr,
wo der echte Roboter fast gerade fuhr. Volllauf mit 100 ms: 5 von 11
bestanden, 2 bekannte Türgrenzen wie beschrieben; `hindernis_im_haltebereich`
und `laserausfall` verfehlen alte Nachlaufgrenzen um 1–2 mm (Grenzen aus
dem alten Modell, nicht angepasst); `tuer_gerade` (vorher bestanden)
scheitert jetzt an trägen Lenkkorrekturen – das sagt Schwierigkeiten an der
Küchentür voraus, beruht aber auf ungemessenem Verhalten bei kleinen
Sollwertschritten; `gleicher_raum_2000ms` erreicht das Ziel nicht.
**Offen:** Eine Antriebsprobe am Roboter mit kleinen Sollwertschritten
(eigene Freigabe) muss das Verhalten klären, bevor die Simulation für die
Küchentür trägt; die Fahrten aus K-6d (100 ms) liefern erste Vergleichswerte.

**10.12.2026 (abends): Auftrag K-6d festgehalten** ([AUFTRAG.md](AUFTRAG.md)):
im Labor mit 100 ms Anfahrzeit ein Bremstest (NOT-AUS aus voller Fahrt,
Tempo), danach die erste Fahrt durch die Labortür (78 cm) in den Flur oder
das Wohnzimmer (Christopher wählt; das Wohnzimmer hatte er in K-6c
versehentlich gelöscht und legt es neu an) und zurück. Jede Fahrt erst nach
der vorigen, „Hinfahren“ nur auf Bitte des Agenten, Christopher nie im Weg
oder in der Tür; bleibt Amadeus stehen, nicht hingehen, NOT-AUS. Zwei
Gegenprüfungen (20 und 9 Befunde) eingearbeitet.

**10.12.2026: K-6c ausgeführt – Amadeus fährt selbst, aber im Kriechtempo**
(Archiv [20261210-k6c-erste-raumfahrt](archiv/20261210-k6c-erste-raumfahrt/);
Jetson auf `6e77a0b`, mit Antrieb, Freigabe „freigegeben und bereit“):
- **Drei Fahrten im Labor** zum Fahrziel „Labor“, jede von Christopher in
  der App ausgelöst, ohne Berührung: zwei bis zum Ziel („tatelos
  funktioniert“; beobachtet: 1,79 m in etwa 169 s, „Raumziel erreicht“),
  eine mit NOT-AUS (Halt nach 0,4 s, Nachlauf 0,00 m, Lösen setzte nichts
  fort). Beim NOT-AUS fuhr er nur 0,01 m/s: **Halt aus voller Fahrt nicht
  gemessen.**
- **Kriechtempo erklärt:** Die Raumfahrt startete den Antrieb mit 2000 ms
  Anfahrzeit (Vorgabe von `raumfahrt.launch.py`); damit folgt der ESS23 den
  Rampen von Nav2 nur zu 11–22 % (AT-1b, 15.11.2026). Für autonome Fahrten
  ist seit 15.11.2026 100 ms Standard; das Startskript gab es nicht weiter.
  Die Simulation zeigte es nicht (vereinfachtes Antriebsmodell).
- **Wiederfinden:** einmal an der Stelle nach den Fahrten nicht eindeutig
  (1,12 < 1,15); nach dem Verschieben BEREIT.
- **Fragen von Christopher** (10.12.2026): langsame Fahrt (erklärt, siehe
  oben), das Wiederfinden und die Grenze 1,15, und die Regel „60 cm frei
  rund ums Fahrziel“ – er schlägt 20 cm vor. Antwort und Vorschlag im Chat;
  seine Entscheidung zur Fahrziel-Regel ist offen.
- **Fahrziel-Regel 50 cm** (Entscheidung Christopher 10.12.2026: „Setze die
  Grenze nur auf 50cm und gut ist!“, KONZEPT 10.8): App, `raumfahrt_pruefen.py`
  und `raumauftrag.py` verlangen 0,50 m statt 0,60 m Freiraum; die App muss
  dafür neu gebaut werden. Wunsch: Im nächsten Auftrag in einen anderen Raum
  fahren.
- **Anfahrzeit 100 ms eingespielt** (`3a58f16`, nur Werkzeuge, kein Build):
  `start_raumfahrt.sh` gibt `hwt601_accel_ms:=100` weiter; mit Antrieb
  verlangt `raumfahrt_pruefen.py --zustand` die Zeile „Anfahrverhalten
  bestaetigt: Beschleunigen 100 ms, Bremsen 400 ms“ des Antriebs.
  K-6b-Testsatz: 686 bestanden, 11 übersprungen.

**09.12.2026: Auftrag K-6c festgehalten – erste Raumfahrt mit Antrieb im
Labor** ([AUFTRAG.md](AUFTRAG.md); wartet auf Übergabe und die Antwort
„Fahrt freigegeben“ von Christopher):
- **Ablauf:** Start mit Antrieb in der Labormitte; erste Fahrt zum
  Fahrziel „Labor“ mit dem NOT-AUS der App bei voller Fahrt (einmal
  wiederholbar, wenn er zu früh kam), Lösen unter Beobachtung, dann eine
  Fahrt bis zum Ziel. Jede Fahrt löst Christopher in der App aus.
- **Grenzen:** steht Amadeus nach dem NOT-AUS in höchstens 1,5 s und
  rollt höchstens 0,10 m nach, gibt es die zweite Fahrt; über 0,15 m,
  ohne Halt oder bei Bewegung ohne Mission bittet der Agent sofort um den
  Funk-Not-Halt bzw. den Not-Halt am Roboter und beendet den Start.
- **Werkzeuge dafür:** `raumauftrag.py` meldet Weg und Nachlauf aus der
  Odometrie, das Tempo beim NOT-AUS und ob sich Amadeus ohne Mission
  bewegt hat (`7a74fb3`, `6ad79e1`); `raumfahrt_pruefen.py` verlangt die
  datierte Freigabe in der Überschrift, nennt beim Wiederfinden die Ursache
  und prüft `use_sim_time` (`10bd3c9`). K-6b-Testsatz unter Jazzy: 673
  bestanden, 10 übersprungen.
- **Gegenprüfung:** zwei Runden (Werkzeuge, Verhalten mit Antrieb, Regeln;
  jeder Befund von einem zweiten Agenten nachgeprüft); 29 bzw. 20 echte
  Befunde eingearbeitet, darunter: NOT-AUS gedrückt lassen, bis der Agent
  den Halt geprüft hat; der NOT-AUS der App wirkt nur am Fahrtor, darum im
  Ernstfall der Funk-Not-Halt; außer Christopher niemand im Labor.

**09.12.2026: K-6b2 bestanden (Wiederholung, ohne Antrieb) – Voraussetzungen
für die erste Raumfahrt erfüllt** (Archiv
[20261209-k6b2w-fahrziele-notaus](archiv/20261209-k6b2w-fahrziele-notaus/);
Jetson auf `e8444c2`, Amadeus fuhr nicht):
- **Wiederfinden:** an Christophers erster Stelle wieder nicht eindeutig
  (1,12 bis 1,13 < 1,15); nach dem Verschieben in die **Mitte des Labors**
  eindeutig (Score 0,96), Nav2 aktiv, BEREIT.
- **Fahrziele mit der neuen App:** Labor (0,67 m frei), Küche (0,61 m),
  Wohnzimmer (0,71 m). Zur Leiste unter der Karte keine Einzelheiten von
  Christopher.
- **NOT-AUS während einer laufenden Raumfahrt:** beendet sie („NOT-AUS:
  Raumfahrt beendet.“, Nav2-Ziel abgebrochen); Lösen setzt nichts fort.
  Christopher: „Nach dem Not-Aus wurde die Fahrt beendet“.
- **Ohne Bewegung:** nach 30 s „fehlgeschlagen“, in der App sichtbar
  (Christopher: „Fahrt fehlgeschlagen“).
- **Kollisionsmonitor mit dem Laser:** hält mit Christopher davor, lässt
  ohne ihn Befehle durch – beide Richtungen am Roboter belegt.
- **Damit erfüllt** (Entscheidung 07.12.2026): Prüfung ohne Antrieb
  bestanden, Fahrziele gesetzt, NOT-AUS der App wirkt. Als Nächstes K-6c,
  die erste Raumfahrt mit Antrieb im Labor, Start in der Labormitte.
**Kein offener Auftrag.**

**09.12.2026: K-6b2 erster Versuch – Amadeus fand sich an seinem Platz
nicht eindeutig wieder; Wiederholung beauftragt ([AUFTRAG.md](AUFTRAG.md))**
(Archiv [20261209-k6b2-wiederfinden-abgelehnt](archiv/20261209-k6b2-wiederfinden-abgelehnt/);
Jetson auf `5ee8a06`, ohne Build, Amadeus fuhr nicht):
- **Bestanden:** Tests unter Humble 640/9 wie in der Cloud; Vorprüfung frei
  mit den neuen Prüfungen; in `--zustand` alles wie vorgesehen außer
  Wiederfinden und Nav2 (Glätter mit allen 14 Werten wie im Produkt, keine
  abgelehnte Änderung in der Ausgabe des Starts, Ziele an Nav2 nur von den
  vorgesehenen Stellen).
- **Nicht eindeutig:** An Christophers Platz im Labor lehnte das
  Wiederfinden jeden Treffer ab (Abstand zum Zweitbesten 1,12 statt
  mindestens 1,15), in zwei Starts. Ohne Wiederfinden schaltet sich Nav2
  bewusst nicht ein (der Planer wartet auf `map` → `base_link`; in der
  Simulation genauso). Die Fehlerzeilen kamen erst beim Beenden.
- **Darum nicht gelaufen:** Fahrziele mit der neuen App, NOT-AUS während
  einer laufenden Raumfahrt, Gegentest des Kollisionsmonitors.
- **Ein anderer Start** lief kurz vor dem eigenen (Christopher: „Nur ich,
  neu starten“); er war vorher beendet.
- **Wiederholung:** Amadeus an die Stelle von K-6b oder in die Mitte des
  Labors; bei „nicht eindeutig“ beenden, verschieben, neu starten (höchstens
  zweimal); nur ein Agent am Roboter.
**Auftrag K-6b2 (Wiederholung) ausgeführt (Eintrag oben).**

**08.12.2026 (nachts): App nachgebessert, Prüfwerkzeuge nachgeschärft;
beauftragt ist der Nachtest K-6b2 ohne Antrieb ([AUFTRAG.md](AUFTRAG.md)).**
- **App, Kartenleiste unter der Karte** (`ios/Robotersteuerung/README.md`):
  Anleitung, Fehlergrund eines Tipps (etwa zu eng), Blickrichtung und
  „Fahrziel speichern“ direkt unter der Karte; beim Speichern eine
  Fortschrittsanzeige, danach „Fahrziel für „Raum“ gespeichert“ oder der
  Grund; ein auf der Karte angetippter Raum zeigt dort „Fahrziel setzen“
  und „Hinfahren“; eine laufende Raumfahrt zeigt Fortschritt und Rest,
  danach „Angekommen“, „Fahrt beendet: …“ oder „Fahrt fehlgeschlagen: …“;
  „Hinfahren“ ist gesperrt, wenn Amadeus schon am Fahrziel steht (Toleranz
  von Nav2: 0,15 m und 0,40 rad) oder sein Standort nicht bestätigt ist;
  während einer Raumfahrt sind Räume und Fahrziele gesperrt (eine Änderung
  würde die Fahrt abbrechen). Die App sendet nichts Neues. Unter Linux
  115 Logiktests; die Ansichten übersetzt erst Xcode (zwei Gegenprüfungen
  ohne Übersetzungsfehler).
- **Prüfwerkzeuge** (`aa14b56`): Überschrift des Auftrags positiv geprüft,
  alle Werte des Glätters gegen das Produkt, ein abgelehnter falscher
  Grenzwert (Nav2 Humble übernimmt ihn trotzdem) wird aus der Ausgabe des
  Starts erkannt, keine fremden Ziele an Nav2. K-6b-Testsatz 640 bestanden.
- **Simulation** (`f804d12`): Endlauf 3 sauber; der NOT-AUS wirkt auch,
  wenn nur das Fahrtor reagieren kann.
- **K-6b2 (ohne Antrieb, kein Build):** Fahrziele mit der neuen App
  (Labor mindestens 1,5 m entfernt), NOT-AUS während einer laufenden
  Raumfahrt, Abbruch ohne Bewegung nach etwa 30 s, Kollisionsmonitor mit
  Hindernis und ohne (Christopher geht dafür ausdrücklich zur Seite).
**Auftrag K-6b2 ausgeführt, erster Versuch nicht durchgekommen (Eintrag oben).**

**08.12.2026 (spät): Entscheidung Christophers – kein Halt bei
Verbindungsabriss der App.** Auf die Frage, ob Amadeus eine Raumfahrt
anhalten soll, wenn die App-Verbindung abreißt (iPhone gesperrt, App
verlassen, WLAN weg), antwortete er wörtlich:
„nein Amadeus soll bei Verbindungsabriss nicht anhalten!“
- **Folge:** Reißt die Verbindung während einer Raumfahrt ab, fährt Amadeus
  weiter bis zum Ziel oder bis zum Halt durch Kollisionsmonitor, Fahrtor oder
  Nav2. Der NOT-AUS der App erreicht ihn dann nicht; die App zeigt das an
  („keine Verbindung“). Bleibt nur der Not-Halt am Roboter. Gebaut wird
  dafür nichts; jeder Fahrauftrag von K-6 nennt diese Folge.
**Kein offener Auftrag.**

**08.12.2026 (abends): K-6b ausgeführt und ausgewertet – die Kette steht am
Roboter, aber Fahrziele in der App kamen nicht an** (Archiv
[20261208-k6b-raumfahrt-start](archiv/20261208-k6b-raumfahrt-start/);
Jetson auf `593f095`, Amadeus fuhr nicht):
- **Unter Humble bestanden:** Build (Release `k6b-20261208_1826`, 14
  Pakete), Tests 619 bestanden und 7 übersprungen wie in der Cloud, Start
  ohne Antrieb, Ende mit einem SIGINT, nichts übrig.
- **`--zustand` am echten Stapel:** Wiederfinden bestätigt, Kreisel bereit,
  Montage des Lasers ohne Abweichung, Kollisionsmonitor aktiv nur mit dem
  Laser, Glätter höchstens 0,12 m/s, App-Verbindung begrenzt, je genau ein
  Sender, keine unbekannten Knoten, `/cmd_vel` ohne Abnehmer.
- **App:** Punkt und Blickrichtung stimmen (Christopher). NOT-AUS zweimal
  gedrückt und gelöst, danach keine neue Fahrt.
- **Kollisionsmonitor:** hielt, als Christopher vor Amadeus stand („Robot to
  stop due to StopVorne polygon“, kein Testbefehl kam durch). Der Gegentest
  ohne Hindernis fehlt: Christopher stand auch beim zweiten Test noch davor.
- **Fahrziele kamen nicht an;** nur eines (Labor), genau an Amadeus' Platz.
  Darum war jede Raumfahrt sofort „angekommen“, und der NOT-AUS während
  einer laufenden Fahrt blieb ungeprüft. Christopher (wörtlich): „Ich war auch verwirrt, man kann in der App einmal über der Karte ein Fahrziel festlegen und einmal wenn man auf der Karte einen Raum anklickt. Jedoch passiert bei beiden Fällen nichts und man erhält auch keine Bestädigung oder Fortschrittsanzeige/Balken!“
  **Ursache:** In der App stehen Anleitung, Fehlermeldung (etwa „zu eng“),
  Speichern und Ergebnis über der Karte; getippt wird auf der Karte darunter.
- **Zwei Fehler im Auftrag (Agent):** `--beobachten` mit `--ohne-antrieb`
  ist nicht erlaubt, und Schritt 5 erwartete BEREIT vor den Fahrzielen. Der
  Agent am Jetson umging beides sauber.
- **Folge:** App nachbessern (Fahrziel direkt an der Karte, Fortschritt und
  Ergebnis dort, Hinweis „steht schon am Fahrziel“), dann ein Nachtest ohne
  Antrieb (K-6b2): Fahrziele mindestens 1,5 m entfernt, NOT-AUS während
  einer laufenden Raumfahrt, Gegentest des Kollisionsmonitors.
**Kein offener Auftrag.**

**08.12.2026: K-6b gebaut und hier geprüft; beauftragt ist K-6b am Jetson
ohne Antrieb ([AUFTRAG.md](AUFTRAG.md)).** Amadeus fuhr nicht.
- **Gebaut** (Einzelheiten KONZEPT Abschnitt 9): eigener Start der Raumfahrt
  (`raumfahrt.launch.py` aus Basis und Kern, App-Verbindung im Modus
  `raumfahrt`); Laser als einzige Quelle des Kollisionsmonitors; Schalter
  im Fahrtor für Raumfahrten ohne Nahbereichssensoren; NOT-AUS beendet die
  Raumfahrt; Werkzeuge `start_raumfahrt.sh`, `raumfahrt_pruefen.py`,
  `raumauftrag.py`; in der App Amadeus als Punkt, Fahrziele, „Hinfahren“
  und NOT-AUS im Reiter Karte.
- **Geprüft hier (Jazzy):** die Tests der K-6b-Dateien (Fahrtor, NOT-AUS
  im `mission_manager`, Start, Kollisionsmonitor, App-Verbindung,
  Prüfwerkzeug, Raumauftrag) 619 bestanden, 7 nur auf Wunsch übersprungen,
  mit eigenem DDS-Verkehr 414 von 414; das ganze Fahrtor-Paket 330;
  Simulation 36; App 92 Swift-Tests (unter Linux; die Ansichten übersetzt
  erst Xcode). Drei Gegenprüfungen von Start und Werkzeugen; die dritte
  fand nur noch fünf kleinere Punkte für Fahrten mit Antrieb (Überschrift
  des Auftrags positiv prüfen, alle Werte des Glätters, Sender auf
  `/goal_pose` und `/initialpose`, Rückgabe der Kartenprüfung, ein
  Simulationstest); sie werden vor K-6c behoben. Behoben u. a.: ein
  Start, der SIGINT ignoriert (ließe sich mit einem SIGINT nicht beenden);
  im Betrieb abschaltbare Halteflächen und Glättergrenzen des
  Kollisionsmonitors; Montage des Lasers über die Kommandozeile; zu lockere
  Prüfung der Auftragsüberschrift für Fahrten; zu alte Stände von Fahrtor
  und `mission_manager`; fremde Sender auf Laser, Position und Raumstand.
- **Simulation** (`tools/simulation/raumfahrt_sim.py`: echter Kern unter
  Jazzy, synthetische Wohnung mit Labor, Flur, Küche hinter 0,66-m-Tür,
  Wohnzimmer hinter 0,80-m-Tür; je Szenario eigener Start; einzige
  Sicherheitsabweichung: keine Kreisel-Prüfung, weil die Simulation keinen
  Kreisel hat). Ein Lauf mit festem Stand (`84fd524`), neun Szenarien,
  63 von 67 Ergebniskriterien; die vier fehlenden sind genau die der
  bekannten Türgrenze:
  - gleicher Raum: Ziel nach 30 s erreicht, Restfehler 0,10 m und 18 Grad
    (Grenzen 0,15 m und 23 Grad);
  - Hindernis in Laserhöhe, 0,7 m voraus: keine Berührung; der
    Kollisionsmonitor hält nach 2,3 s, 0,12 m davor, und lässt danach
    keinen Fahrbefehl mehr durch;
  - Hindernis mitten im Haltebereich (0,39 m vor der Achse): `/cmd_vel`
    nach 0,09 s null, 2 cm Nachlauf, 6 cm Abstand;
  - NOT-AUS: Das Fahrtor sperrt nach 3 ms, Amadeus steht nach 3 cm,
    „NOT-AUS: Raumfahrt beendet.“, nach dem Lösen keine Bewegung;
  - Laserausfall (3 s): Der Wächter sperrt nach 0,8 s, Amadeus steht nach
    10 cm, die Fahrt endet, nach der Rückkehr keine Bewegung;
  - niedriges Hindernis (25 cm): wie erwartet berührt (Grenze unten);
  - Tür 0,80 m durchfahren; Tür 0,66 m nur gerade angefahren (Grenze
    unten).
  Eine unabhängige Nachprüfung bestätigt diese Zahlen aus den Rohdaten.
  Sie fand aber: Das NOT-AUS-Kriterium belegt die ganze Kette, nicht allein
  den eigenen NOT-AUS-Weg des Fahrtors (den belegt ein Einzeltest). Ein
  Szenario, in dem nur das Fahrtor reagieren kann, kommt vor K-6c dazu.
- **Fehler im Fahrtor gefunden und behoben** (`9b7324c`, eigener Commit und
  Test): Bei jeder Meldung „lokalisiert“ (fünfmal je Sekunde) schickte das
  Tor einen Nullbefehl, auch mitten in einer Raumfahrt; der Glätter bremste
  dadurch immer wieder kurz. Jetzt nur noch beim Übergang; im Endlauf
  schiebt das Tor keine Null mehr ein (vorher 137 bis 337 je Fahrt).
- **Grenzen** (bekannt, nicht behoben): Die 66-cm-Tür gelingt nur gerade
  angefahren; schräg hält Amadeus ohne Berührung davor an, ohne Ausweg
  (kein Rückwärts, keine Ausweichmanöver), und die Fahrt scheitert.
  Niedrige Hindernisse (unter etwa 75 cm, nicht in der Karte) sieht er nicht;
  gegen ein festes drückt er, bis die Fortschrittsprüfung nach 30 s abbricht.
  Hält der Kollisionsmonitor vor einem hohen Hindernis, sendet Nav2 bis zum
  Abbruch nach etwa 30 s weiter Fahrbefehle; nur der Kollisionsmonitor hält
  sie auf. Bei Laserausfall beendet Nav2 die Fahrt mit einer allgemeinen
  Meldung, die den Grund nicht nennt. Der Start von AMCL brach in der
  Simulation einmal unter fast 30 Starts ab (nichts fährt; Neustart nötig).
- **Ohne Antrieb nicht prüfbar:** ob das Fahrtor eine Raumfahrt ohne
  Nahbereichssensoren durchlässt (es sperrt ohne Antrieb jede Ausgabe);
  das zeigen nur die Simulation und K-6c.
- **Offen vor K-6c (Frage an Christopher, 08.12.2026; beantwortet, siehe
  Eintrag „spät“ oben):** Reißt während einer
  Raumfahrt die App-Verbindung ab (iPhone gesperrt, App verlassen, WLAN),
  fährt Amadeus heute weiter bis zum Ziel, und der NOT-AUS der App wirkt
  nicht (die App zeigt das an). Soll er dann von selbst anhalten?
**Auftrag K-6b ausgeführt (Eintrag oben).**

**07.12.2026: Entscheidung Christophers – Raumfahrten (K-6) ohne
Nahbereichssensoren, im abgesicherten Labormodus, ohne Mitgehen; die
Laserfrage ist nachgeprüft** (kein Auftrag, Amadeus fuhr nicht):
- **Entscheidung (wörtlich):** „Die Nahbereichssensoren bleiben erstmal deaktiviert. Wir befinden uns im abgesicherten Labormodus. Das heißt, ich muss auch nicht mit Nothalten mitgehen, sondern der Roboter kann sich frei in der Wohnung bewegen, da sie speziell präpariert wurde für den Roboter.“
- **Damit festgehalten als Rahmen der Raumfahrten von K-6:** Bereich die
  ganze Wohnung; ohne Nahbereichssensoren; Christopher geht nicht mit.
  Jeder Fahrauftrag von K-6 zitiert diesen Rahmen; er wird nicht erneut
  abgefragt. Vor der ersten Raumfahrt: K-6b ohne Antrieb bestanden, Fahrziele
  gesetzt, und der NOT-AUS der App wirkt (Folge des Nicht-Mitgehens; heute
  erreicht er in diesem Betrieb niemanden). Erste Fahrt im selben Raum
  (Labor, Küche oder Wohnzimmer), dann durch eine Tür (MASTERPLAN §9.1).
- **Frage Christophers (wörtlich):** „Was ich nicht verstehe, der Laser hat bisher immer für die Navigation gesorgt und auch zur Hinderniserkennung, damit er nicht zum Beispiel an den Schrank oder an die Tür ranfährt. Warum sollte der das auf einmal nicht mehr übernehmen? Diese Hinderniserkennung wirkt zwar erst ab einer Höhe von 67 cm, glaube ich, aber das ist ja schon mal besser als nichts. Das sollte nochmal überprüft werden.“
- **Nachgeprüft, Aussage des Agenten berichtigt:** Der Laser wirkt (1) über
  die Karte: Was er beim Kartieren sah, steht in der gespeicherten Karte, und
  die globale Kostenkarte plant mit Abstand darum herum (`static_layer`,
  auch im August-Start); (2) beim Wiederfinden und Halten der Position;
  (3) seit 09.11.2026 im Erkundungsprofil auch für neue Hindernisse live
  (`lidar_layer` in der lokalen Kostenkarte, `nav2_params_self_healing.yaml`,
  eingeführt nach SH-7N). Nur der August-Start der Raumfahrt
  (`nav_localized.launch.py` mit `nav2_params_real.yaml`) sieht neue
  Hindernisse allein über Nahbereichssensoren und Kamera; das hatte der
  Agent unzulässig verallgemeinert (ebenso Punkt (3) im Eintrag „K-6
  begonnen“ unten). Der Kollisionsmonitor hört nur auf die
  Nahbereichssensoren; ohne sie bremst er nie.
- **Höhe:** Der Laser misst etwa 75 cm über dem Boden (`tf_z` 0,66 m über
  `base_link`, das 9 cm über dem Boden liegt). Darunter sieht er nichts,
  weder in der Karte noch live; hinter Amadeus verdeckt der Mast einen
  Bereich.
- **Folge für K-6b (Vorschlag des Agenten, alles zuerst ohne Antrieb):**
  eigener Start für die Raumfahrt mit dem Laser für neue Hindernisse; Schalter
  im Fahrtor für Raumfahrten ohne Nahbereichssensoren (Vorgabe unverändert);
  der Laser als Quelle des Kollisionsmonitors (eigene Sicherheitsänderung);
  NOT-AUS der App wirksam; Amadeus als Punkt in der App; Fahrziel je Raum.
**Kein offener Auftrag.**

**07.12.2026: K-6a ausgewertet – Amadeus findet sich an 8 von 12 Stellen
eindeutig und immer im richtigen Raum wieder; schwach ist der Flur** (Archiv
[20261207-k6a-wiederfinden-messen](archiv/20261207-k6a-wiederfinden-messen/);
Jetson auf `ea9457f`, Amadeus fuhr nicht):
- **Eindeutig:** Labor 2/2, Küche 2/2, Wohnzimmer 2/2, Bad 1/2, Flur 1/4
  (Score 0,93 bis 0,99, Abstand zum Zweitbesten 1,17 bis 1,25). Das
  Schlafzimmer war nicht zugänglich.
- **Nie im falschen Raum freigegeben:** Wo der beste Treffer im falschen Raum
  lag (Flur → Küche, Bad → Wohnzimmer), lag er unter den Grenzen und wurde
  abgelehnt. Die Sperre arbeitet wie gebaut.
- **Flur:** einmal fast vollkommener Treffer, aber ein gleich guter zweiter
  Ort (Abstand 1,06); zweimal passt der Scan schlecht (Score 0,79 bis 0,80).
  Ursache nicht gemessen.
- **Suche** 3,1 bis 4,6 s je Versuch auf dem Jetson.
- **Kein Raum hat ein Fahrziel**; das muss vor einer Raumfahrt in der App
  gesetzt werden.
- **Wunsch Christophers** (wörtlich): „kannst du mit nicht in der app auf der karte den roboter als punkt darstellen, so kann ich auch gleich überprüfen ob der roboter seinen standort richtig bestimmt hat“
- **Behoben:** dreimal „DATEN FEHLEN“ beim ersten Aufruf (Montagepose des
  Lasers noch nicht empfangen); das Werkzeug wartet jetzt drehend darauf.
- **Folge für K-6:** Raumfahrten beginnen in einem Raum mit belegtem
  Wiederfinden (Labor, Küche, Wohnzimmer), nicht im Flur.
**Kein offener Auftrag.**

**07.12.2026: K-6 begonnen – Wiederfinden ohne Antrieb messen (K-6a)
gebaut und beauftragt ([AUFTRAG.md](AUFTRAG.md)).** Bestand für K-6
gelesen (vier Blickwinkel und Gegenleser):
- **Vorhanden:** Vollscan-Abgleich mit festen Grenzen (Score und Wandtreffer
  ≥ 0,85, Abstand zum Zweitbesten ≥ 1,15, zwei Scans einig), AMCL mit
  Wächter (`nav_localized.launch.py`), `go_to_room` im `mission_manager`,
  Fahrziele je Raum im Raumspeicher, Fahrtor. Belegt nur am 16.08. auf einer
  Zimmerkarte (vor der Laser-Berichtigung, Fahrt rund 1 m).
- **Größte Risiken:** (1) Wiederfinden auf der Wohnungskarte (28.08.
  mehrdeutig; enge Räume wie der Flur bieten wegen 0,40 m Mindestabstand
  womöglich gar keinen Kandidaten); (2) das Fahrtor verlangt für Raumfahrten
  gesunde Nahbereichssensoren (seit 22.11. aus, Zustand unbekannt);
  (3) Kostenkarten und Kollisionsmonitor sehen ohne Kamera nur über die
  Nahbereichssensoren [berichtigt 07.12.2026: gilt nur für neue Hindernisse
  im August-Start; die Karte selbst stammt vom Laser, siehe Eintrag oben]; (4) der NOT-AUS der App erreicht im Handkartierungs-
  Betrieb niemanden, `safety_monitor` ohne Eingang gibt nur formal frei;
  (5) viele Neuerungen gegenüber August auf einmal (MASTERPLAN §9.1).
- **Deshalb zuerst K-6a, ohne Antrieb:** `wiederfinden_messen.launch.py`
  (Karte ansehen plus nur der Laser), `start_karte_ansehen.sh --laser`,
  `tools/kartierung/wiederfinden_messen.py` (derselbe Abgleich, dieselben
  Grenzen; meldet den Raum des besten Treffers und prüft die Fahrziele; keine
  Koordinaten). Hier: 112 Tests, Probe „wie erwartet“; spielt die Versuchsregel der Initialisierung nach (bis 5 Versuche, zwei einige Treffer).
- **Danach zu entscheiden (Christopher):** K-6 mit oder ohne
  Nahbereichssensoren; Fahrfreigabe; wie der NOT-AUS wirkt; ob die App den
  Raumauftrag schickt.

**07.12.2026: K-3 ausgeführt – die ganze Wohnung ist mit dem Knopf von Hand
kartiert, gespeichert und mit sechs Räumen benannt** (Archiv
[20261207-k3-wohnung-kartiert](archiv/20261207-k3-wohnung-kartiert/);
Jetson auf `39b8439`, Freigabe vom 05.12.2026):
- **Erster Lauf (K-3):** abgebrochen; sein Bericht liegt hier noch nicht
  vor (Grund und „Nachprüfung“ offen).
- **Wiederholung K-3b** auf Christophers Wahl „Ja, wie K-3 fahren“: Knopf →
  „Bereit zum Fahren“ nach 55 s; Anfahrprobe „alles io.“ (Befehle nur beim
  Drücken); Christopher fuhr die ganze Wohnung in einem Zug in etwa
  18 Minuten; „Fertig“ in 10 s, danach Antrieb aus.
- **Karte:** `wohnung/20261207T140133130753Z-2a35c5c2672e`, 3 cm,
  395 × 436 Zellen, frei 60,56 m², unbekannt 86,43 m² (Kennzahlen, kein
  Gütebeleg); Räume Schlafzimmer, Wohnzimmer, Flur, Bad, Labor, Küche
  (bearbeitbar).
- **Technik:** Antrieb ohne Sperre und Fehler (Statusmeldung mitgelesen);
  Prüfung während der ganzen Fahrt BEREIT; `slam_toolbox` 10,8 % CPU, 13-mal
  „queue is full“ (einzelne Scans verworfen, 6 davon während der Fahrt);
  Ende mit einem SIGINT, nichts übrig.
- **Urteil Christophers (07.12.2026), wörtlich:** „Die Karte sieht gut aus,
  wir können weitermachen!“ Damit gilt sie als Grundlage für K-6.
- **Offen:** der Bericht des abgebrochenen ersten Laufs.
**Kein offener Auftrag.**

**05.12.2026: Fahrfreigabe des Projektinhabers; beauftragt ist K-3, die
erste Handfahrt mit dem Knopf durch die ganze Wohnung
([AUFTRAG.md](AUFTRAG.md)).** Auf den Vorschlag (nur Laborraum, nur
Christopher fährt mit dem DualShock, Amadeus immer im Blick, Halt durch
Loslassen, Not-Halt in Reichweite, ohne Nahbereichssensoren, niemand sonst im
Raum, keine Kabel, erst bei „Bereit zum Fahren“ fahren, zuerst Anfahrprobe)
antwortete Christopher wörtlich:
„Ja, wir haben wieder die allgemeine Laborbedingung. Wir können auch gleich die ganze Wohnung anfahren und es ist alles safe und abgesichert.“
- **Bereich:** die ganze Wohnung (K-3 und K-4 in einem Auftrag);
  **Bedingungen:** die vorgeschlagenen ohne die Ortsbeschränkung, dazu die
  allgemeinen Laborbedingungen; ergänzt aus dem KONZEPT: mitgehen, Amadeus
  immer im Blick, nicht um uneinsehbare Ecken (Funkabriss durch Entfernung
  ungeprüft), rückwärts nur kurz, Küche und Bad zuletzt nach Zwischenständen.
  Gilt nur für diesen Auftrag.
- **Ablauf:** App-Betrieb mit `antrieb_erlaubt:=true` (nur, wenn die
  App-Verbindung begrenzt ist), Knopf, Anfahrprobe, Laborraum
  (Zwischenstand 1), übrige Räume (Zwischenstand 2), Küche und Bad, „Fertig“,
  Räume benennen. Der Agent sendet nie Fahrbefehle.

**05.12.2026: K-2c ausgewertet – der Knopf „Wohnung kartografieren“ läuft am
Jetson und auf dem iPhone, ohne Antrieb** (Archiv
[20261205-k2c-knopf-ohne-antrieb](archiv/20261205-k2c-knopf-ohne-antrieb/);
Jetson ab 18:12 auf `9a91fea`, Amadeus fuhr nicht, Not-Halt gelöst, kein
Antriebsknoten):
- **Unter Humble:** 97 Tests, alle drei Proben „wie erwartet“; rosbridge am
  Jetson 2.0.8, die Begrenzung wirkt (Parameter gelesen; verboten
  durchgekommen in der Probe: 0). Abgelehnt wurden im Betrieb genau die fünf
  Themen des Reiters „Steuerung“.
- **Mit dem Knopf:** „Wohnung kartografieren“ → „Bereit (ohne Antrieb)“
  nach 41 s; Radsensoren 20,2/s (mit gelöstem Not-Halt, in K-2b 0); nur der
  Leser der Radsensoren lief, nicht der Antrieb. „Fertig“ speicherte und
  stellte dieselbe Fassung in 10 s bereit; Christopher legte den Raum „labor“
  an. „Karte schließen“, neuer Start, App verlassen und wieder öffnen,
  „Abbrechen“ (nichts gespeichert): wie gebaut. Ende mit einem SIGINT,
  SIGTERM 0, SIGKILL 0, nichts übrig.
- **Die Antwort auf „Starten“ kam nach 13 s:** Die frühere Wartezeit der App
  (12 s) wäre im Normalbetrieb abgelaufen; die Nachbesserung aus der
  Gegenprüfung war nötig.
- **Christopher:** „ja alles wie bschrieben“, „ja passt alles soweit“ (auch
  zum Hinweis statt NOT-AUS und zum Wiederöffnen der App, nur pauschal).
- **Hinweise:** Bluetooth wieder per `rfkill` gesperrt, Christopher schaltete
  es ein; der Beobachter lief nach dem Ende weiter (nur lesend; künftig am
  Schluss mit einem SIGINT beenden).
**Kein offener Auftrag.** Vor der ersten Fahrt (K-3) fehlt nur noch die
festgehaltene Fahrfreigabe für den Laborraum.

**05.12.2026: Knopf „Wohnung kartografieren“ gebaut und gegengeprüft;
beauftragt ist K-2c (Knopf am Jetson ohne Antrieb,
[AUFTRAG.md](AUFTRAG.md)).** Auf Christophers „Ja, baue vor der ersten
Fahrt den Button in der App“. Gebaut:
- **Begrenzte App-Verbindung** (Bereich Netzwerk, eigene Commits `50fae73`,
  `420a14c`): Die App liest nur Karte und Statusthemen und sendet nur an
  Kartenspeicher, Raumspeicher und Kartierdienst; keine Fahrbefehle, keine
  Aktionen; Dienste nur unter `/rosapi/*` (rosbridge hängt das immer an; vor
  dem Start der Sitzung darf kein rosapi laufen). Der Start prüft, dass
  rosbridge die Begrenzung kennt (ab 2.0.7). Im App-Betrieb ist sie fest.
- **App-Betrieb und Kartierdienst** (`app_betrieb.launch.py`,
  `tools/kartierung/kartierdienst.py`): reiner Prozessstarter, ruft nur die
  vorhandenen Startskripte mit `--dauerteil` auf; „Bereit“ erst, wenn
  `--zustand` BEREIT meldet; „Fertig“ speichert, beendet mit einem SIGINT und
  stellt dieselbe Fassung bereit. Antrieb nur mit `antrieb_erlaubt:=true`
  beim Start am Jetson (Vorgabe false), nie aus der App. Zugelassen im
  MASTERPLAN §11 (Nachtrag 05.12.2026).
- **Bereich in der App** (Reiter „Karte“): vier Knöpfe, nur wenn der Dienst
  sie anbietet und sein Status frisch ist; Start mit drei Bestätigungen; der
  NOT-AUS der App erscheint nur, wenn ein Sicherheitsknoten ihn empfängt.
- **Hier geprüft:** 97 Tests (Python, Jazzy); `app_verbindung_probe.py` und
  `kartierdienst_probe.py` „wie erwartet“ (ganzer Ablauf mit echtem
  App-Betrieb, gespielten Geräten und App: bereit → startet → kartiert →
  speichert → beendet → stellt_bereit → karte → … → bereit, gleicher
  Fingerabdruck, Raum angelegt, Ende mit einem SIGINT); App: 64
  Protokolltests und der Ablauf des Controllers unter Linux-Swift. **Nicht
  geprüft:** Humble/rosbridge 2.0.7 am Jetson, Xcode-Build und iPhone.
- **Gegenprüfung** (Jetson-Seite vier, App zwei Blickwinkel, jeder Befund
  nachgeprüft), behoben u. a.: „Fertig“ wäre am Jetson immer gescheitert
  (Startskript ohne PID-Zeile; die Probe hatte das verdeckt), ein SIGINT
  während der Startprüfungen hätte doch noch gestartet, die Begrenzung ließ
  sich über die Kommandozeile abschalten, der NOT-AUS der App erschien ohne
  Empfänger bedienbar, 12 s Wartezeit waren kürzer als ein normales
  „Fertig“, der Dienst schwieg während langer Schritte. Neu: Tests mit den
  echten Startskripten.
- **Vor der ersten Fahrt offen:** Xcode-Build und Bedienung am iPhone (K-2c),
  dann die Fahrfreigabe für den Laborraum mit dem Auftrag K-3.

**05.12.2026: Entscheidungen Christophers nach K-2b.** Wörtlich: „Ja, baue
vor der ersten Fahrt den Button in der App und nein, wir testen jetzt am
DualShock nichts weiter mit Funkenabriss. Wir lassen es so, wie es ist. Und
die Radsensoren waren gesperrt, weil der Motornot halt noch aktiv war, weil
ich nicht wusste, dass ich die Motoren freigeben soll mit meinem Not halt.“
- **Knopf vor der ersten Fahrt:** Kartierdienst am Jetson (nur starten und
  beenden), Begrenzung der App-Verbindung, Knopf in der App; zuerst ohne
  Antrieb prüfen, dann die erste Fahrt mit dem Knopf.
- **Funkabriss:** keine weitere Probe; es bleibt beim Ergebnis aus K-2b.
- **Radsensoren in K-2b:** Der Not-Halt war gedrückt, der Antrieb ohne Strom.
  `--zustand` nennt das jetzt als möglichen Grund. Für Prüfungen mit
  Radsensoren den Not-Halt lösen (der Antrieb bleibt ohne `--mit-antrieb`
  trotzdem aus, die Radsensoren werden nur gelesen).
- **Gebaut:** der Knopf (Eintrag oben).

**05.12.2026: K-2b ausgewertet – die Kartiersitzung läuft am Jetson ohne
Antrieb; Raum an einer echten Karte überlebt den Neustart; die Radsensoren
lieferten nichts** (Archiv [20261205-k2b-kartiersitzung-ohne-antrieb](archiv/20261205-k2b-kartiersitzung-ohne-antrieb/);
Jetson ab 13:26 auf `596583a`, Amadeus fuhr nicht):
- **Unter Humble:** 53 Tests, beide Proben „wie erwartet“ (das gepatchte
  `slam_toolbox` ohne Lebenszyklus), SIGTERM-Nachhilfe überall 0.
- **Sitzung ohne Antrieb:** Netz frei, Release-Dateien gleich diesem Stand,
  nur der Leser der Radsensoren lief, nicht der Antrieb. `--zustand` nach
  46 s BEREIT (Fernbedienung einzige Quelle, `/cmd_vel` ohne Empfänger,
  Kreisel bereit, Karte 3 cm).
- **App:** Christopher: „gespeichert, ich sehe Arbeitszimmer“; die App
  speicherte die Laborkarte unter `wohnung`.
- **Raum „Labor“** auf dieser Karte angelegt, nach dem Neustart noch da und
  bearbeitbar (offene Frage aus K-2a beantwortet).
- **Befund Radsensoren:** Der Antrieb antwortete über RS485 nicht („No
  response received“, Leser nach 31 s gesperrt); `--zustand` meldete
  trotzdem BEREIT, weil `/odom` auch nur aus dem Kreisel kommt. Jetzt prüft
  `--zustand` den Eingang der Radsensoren mit (Probe hier „wie erwartet“,
  Radsensoren 50/s; ein Test für den Fall „liefern nichts“). Ursache offen
  (Strom des Antriebs aus?).
- **Funkabriss:** DualShock ließ sich nicht ausschalten; Christopher schaltete
  Bluetooth am Jetson aus, während er „hoch“ hielt: Befehle bis zum Abriss,
  dann ein Nullbefehl, danach nichts mehr. Ein echter Abriss durch
  Entfernung ist nicht geprüft (Bluetooth kann die Verbindung eine Weile
  halten und so lange den letzten Befehl wiederholen).
- **Bluetooth** war am Jetson per `rfkill` gesperrt; Christopher schaltete es
  selbst ein, am Ende wieder aus.
- **Wunsch Christophers (vor K-2b):** „Ich brauche dann in der App einen
  Button/Funktion, wo ich dann halt dem Roboter sagen will, jetzt möchte ich
  die Wohnung erkunden mit meinem DualShock und er soll eine Karte dabei
  aufnehmen.“ Vorschlag: den Knopf vor der ersten Fahrt bauen; seine
  Antwort steht aus.
**Kein offener Auftrag.**

**05.12.2026: K-1 Teil B gebaut – die Kartiersitzung (Handfahrt mit dem
DualShock, 3 cm), gegengeprüft; beauftragt ist K-2b ohne Antrieb.** Auf
Christophers „ja baue sie so wie du vorgeschlagen hast!“. Nur vorhandene
Teile, bestehende Startdateien unverändert:
- `kartiersitzung.launch.py`: `slam_lidar_hwt601.launch.py` (Laser, Kreisel,
  Radsensoren, EKF, `slam_toolbox`) und `teleop_joy.launch.py` unverändert,
  Fahrbefehle direkt auf `/cmd_vel`, dazu die App-Dienste. Keine
  Nahbereichssensoren, kein Kollisionsmonitor (Entscheidung 02.12.).
  Vorgabe motorlos; Stillstand beim Start Pflicht; mit Antrieb nur ohne
  offene App-Verbindung.
- `slam_toolbox_handkartierung.yaml`: 3 cm, sonst die gemessenen Werte aus
  dem Selbstheilungsbetrieb (SL-1, X7).
- `start_kartiersitzung.sh` und `kartiersitzung.py`: Vorprüfung ohne ROS,
  Prüfung des ganzen Netzes vor dem Start, `--zustand` vor jeder Fahrt,
  `--speichern` wie die App, `--fahrbefehle` (Funkabriss),
  `--speicherstand`.
- **Hier gemessen** (Jazzy, `kartiersitzung_probe.py`, gespielte Wohnung,
  Fernbedienung, Laser und Kreisel, echtes `slam_toolbox` und echter
  Kartenspeicher): „ERGEBNIS: wie erwartet“. Vor dem Start Netz frei;
  während der Kreisel misst „NICHT BEREIT: Kreisel noch nicht bereit“, danach
  BEREIT (Fernbedienung einzige Quelle, Empfänger Antrieb, Laser 10/s, Lage
  50/s, Karte 3 cm von `slam_toolbox`); die Netzprüfung erkennt die laufende
  Sitzung; Runde 8,0 m in 117 s ohne Anstoßen; gespeichert unter `wohnung`
  wie die App, gleich der gezeigten Karte; je ein SIGINT, nichts übrig, ohne
  SIGTERM-Nachhilfe; Vorprüfung „genau diese Fassung“; 100 % der belegten
  Zellen an Wänden oder Möbeln, Abdeckung 100 %, Tür frei (nur die gespielte
  Wohnung mit 1 % Odometriefehler); Karte ansehen mit gleichem
  Fingerabdruck, Raum angelegt. Hingesehen: zwei Räume, Tür, Möbel sauber.
- **Gegenprüfung** (drei Blickwinkel, jeder Befund nachgeprüft): neun echte
  Befunde, behoben. Die wichtigsten: Vor dem Start mit Antrieb prüfte
  nichts, ob im Netz schon jemand Fahrbefehle sendet (der Antrieb nimmt jeden
  an), jetzt `--vor-start`; `--zustand` meldete BEREIT, bevor der Kreisel
  seinen Nullpunkt hatte; mit Antrieb lief die offene App-Verbindung mit;
  fremde Quellen auf `/joy` blieben unerkannt; Start im Vordergrund einer
  SSH-Sitzung beendet den Antrieb bei Verbindungsabbruch ohne Stoppbefehl.
  Zwei Befunde widerlegt.
- **Berichtigt:** Dass `ros2 launch` in K-2a ohne SIGTERM-Nachhilfe endete,
  lag nicht an Humble, sondern am Start ohne Terminal (dann reicht launch
  das SIGINT weiter). Die Proben starten jetzt ebenso und enden ohne
  Nachhilfe.
- **Tests:** 53 (Werkzeug, Startskript, Startdatei-Verträge), flake8,
  `bash -n`.
- **Nicht geprüft:** alles am Jetson; Fernbedienung, Kreisel, App; Werte
  für eine Handfahrt durch die Wohnung.
Auftrag K-2b ausgeführt am 05.12.2026 (oben).

**05.12.2026: K-2a ausgewertet – die Kette läuft am Jetson, die Augustkarte
taugt nicht** (Archiv [20261205-k2a-karte-in-app](archiv/20261205-k2a-karte-in-app/);
Jetson ab 11:15 auf `1a7ee37`, ohne Antrieb, ohne Laser, ohne Build):
- **Unter Humble geprüft:** 16 Tests bestanden; die Probe mit echtem
  Kartenserver „wie erwartet“ (Fingerabdruck gleich, Raum angelegt, nach
  dem Neustart wieder da, Vorhersage bei Gier 0,7 richtig).
- **Wohnungskarte vom 24.08. in der App:** Der Kartenserver veröffentlicht
  sie mit unverändertem Fingerabdruck (`0f8c38e2c9ad`, 437 × 575 Zellen);
  Kartenspeicher und Raumspeicher binden, bearbeitbar, keine Räume; die App
  war 11:32 bis 11:36 verbunden. Kein Antrieb lief.
- **Christopher, wörtlich:** „es gibt noch keine richtige karte von der
  Wohnung“. Er hat keine Räume angelegt. Die Augustkarte fällt damit als
  Grundlage aus; **die Wohnung wird neu von Hand kartiert** (mit Kreisel).
- **Beenden:** je ein SIGINT, danach lief nichts mehr, zweimal ohne
  SIGTERM-Nachhilfe. Das liegt nicht an Humble (Berichtigung nach der
  Gegenprüfung von K-1 Teil B): Ohne Terminal gestartet reicht `ros2
  launch` das SIGINT selbst weiter; die Proben starteten interaktiv, dort half
  der Start nach 5 s mit SIGTERM nach. Beides endet sauber.
- **Offen:** Ob Räume einer echten Karte den Neustart überleben, ist nur in
  der Probe geprüft; woran die Augustkarte scheitert, steht nicht im
  Bericht.
**Kein offener Auftrag.**

**05.12.2026: K-1 Teil A gebaut – gespeicherte Karte in der App zeigen,
ohne Antrieb.** Auf Christophers „ja baue so“. Neu, nichts Bestehendes
geändert: `app_dienste.launch.py` (Kartenspeicher, Raumspeicher, Verbindung
zur App), `karte_ansehen.launch.py` (Kartenserver mit einer Fassung aus dem
Kartenspeicher), Vorprüfung `karte_ansehen_pruefen.py`, Startskript
`start_karte_ansehen.sh`, Probe `karte_ansehen_probe.py`.
- **Hier gemessen** (ROS Jazzy, echter Kartenserver, abgeschirmt):
  Fingerabdruck nach dem Laden gleich; Raumspeicher bindet; Raum angelegt;
  ein SIGINT an den Start beendet alles (die Knoten beendet der Start nach
  5 s selbst per SIGTERM, das steht als Fehlerzeile im Protokoll und ist
  erwartet); nach Neustart ist der Raum ohne neues Speichern wieder da; bei
  Gier 0,7 trifft die Vorhersage.
- **Gegenprüfung** (drei Blickwinkel, jeder Befund nachgeprüft): fünf echte
  Befunde, behoben. Der wichtigste: Die erste Fassung der Probe nahm beim
  Neustart eine alte Statusnachricht an und hat ihn gar nicht gemessen; jetzt
  frischer Beobachter je Lauf, gemessen und bestanden. Dazu: Ursprung „-0“
  verlor sein Vorzeichen in der Vorhersage; Kameracontainer und weitere Knoten
  wurden von `--laeuft` nicht erkannt; im Auftrag fehlte zweimal die
  ROS-Umgebung; das Beenden über SIGTERM ist jetzt als erwartet beschrieben.
- **Gefunden:** Die Rasterweite reist in der ROS-Nachricht als float32. Eine
  Karte mit „glatter“ Rasterweite als double bekäme beim Neuladen einen
  anderen Fingerabdruck; die Vorprüfung rundet jetzt genauso und lehnt solche
  Fassungen ab. Echte Fassungen entstehen aus Nachrichten und sind nicht
  betroffen (am Jetson zu bestätigen).
- **Tests:** 12 Werkzeugtests, 4 Startdatei-Verträge, flake8, `bash -n`.
- **Nicht geprüft:** Humble, rosbridge, die App, die echte Wohnungskarte.
Auftrag K-2a ausgeführt am 05.12.2026 (oben).

**05.12.2026: K-0 ausgewertet – die Wohnung ist schon einmal von Hand
kartiert worden** (Archiv [20261205-k0-nachsehen](archiv/20261205-k0-nachsehen/);
Jetson ab 09:39 auf `703b439`, nur gelesen):
- **Wohnungskarte vom 24.08.2026** auf dem Jetson: Arbeitszimmer, Flur, Bad,
  Küche, Wohnzimmer nacheinander in gut einer Stunde, mit berichtigtem
  Laser und Radsensoren, 3 cm; Graph und Protokoll vorhanden. Die berichtigte
  Fassung besteht die Kartenprüfung (115,97 m² frei, eine Kennzahl, kein
  Gütebeleg; angesehen hat sie in diesem Projekt noch niemand). Räume gibt
  es darauf keine.
- **Alles Nötige ist installiert** (Fernbedienung, Verbindung zur App,
  Kartenserver, `slam_toolbox`); alle installierten Stände haben die
  berichtigte Laser-Richtung.
- **Fernbedienung:** gekoppelt, aber Bluetooth am Jetson war aus und der
  Controller nicht verbunden.
- **Folge für das Konzept (0.4):** Die Kette Karte → App → Räume lässt sich
  ohne Fahrt an der echten Wohnungskarte vom 24.08. zuerst prüfen (K-2
  beginnt damit). Die Befehle von damals stehen nirgends im Klartext.
**Kein offener Auftrag.**

**02.12.2026 (abends): K-0 beauftragt, Entscheidung zu Fernbedienung und
Nahbereichssensoren.** Christopher: „Totmannschalter und Nahbereichssensoren brauchen wir nicht. Handfahrt mit dem DualShock hat bisher gut funktioniert, habe ich die Taste los gelassen ist der Roboter auch gestoppt! Das verkomplizieren wir nicht weiter. Beginne nun mit K-0.“
- Die Fernbedienung bleibt, wie sie ist (keine Totmann-Taste, Schnellgang
  mit R1); die Kartiersitzung startet keine Nahbereichssensoren und keinen
  Kollisionsmonitor (Konzept 0.3, Abschnitt 7 und 10).
- Für den Funkabriss mit gedrückter Taste bleibt in K-2 eine kurze Probe
  ohne scharfen Antrieb und ohne neue Software; das Loslassen ist erprobt.
- Auftrag K-0 ausgeführt am 05.12.2026 (oben).

**02.12.2026: Konzept als Entwurf 0.2, nichts gebaut, kein Auftrag.**
Entscheidung des Projektinhabers vom 02.12.2026: automatisches Erkennen von
Türen und automatisches Kartieren auf Eis; stattdessen das Werkzeug „Wohnung
kartografieren“ in der App ([KONZEPT.md](KONZEPT.md), MASTERPLAN §11).

- **Bestand gelesen** (sieben Durchgänge, eine Gegenprüfung) und **Konzept
  gegengeprüft** (drei Durchgänge, 40 Befunde, eingearbeitet in 0.2).
- **Am Roboter belegt** (August 2026, ein Zimmer): Laser-Karte bei Handfahrt,
  Raum darauf, Wiederfinden, Fahrt zum Raum; Raumeditor der App an der
  Testkarte.
- **Seither geändert und von Hand nie gefahren:** berichtigte
  Laser-Drehrichtung (16.08.), Kreisel HWT601 gegen das Schwanken auf
  Fliesen.
- **Am Roboter ist für diese Linie nichts gelaufen.**

## Was nicht geprüft ist

Fahrt mit der Kartiersitzung (Antrieb an); ob der Antrieb über RS485
antwortet, wenn sein Strom an ist; ein echter Funkabriss durch Entfernung
oder Wände; Wirkung und Reichweite des Halts; woran die Wohnungskarte vom
August scheitert.

**Vor der ersten Fahrt mit App:** die App-Verbindung auf die nötigen Themen
begrenzen (eigene Änderung, Bereich Netzwerk, AGENTS.md §2.7); bis dahin
startet die Sitzung mit Antrieb ohne App.

## Genau ein nächster Schritt

Auftrag **K-6u** (festgehalten am 20.12.2026, `AUFTRAG.md`) am Jetson
ausführen: erst ohne Antrieb prüfen, dann mit Christophers Controller die
Durchfahrten an Labor-, Küchen- und Badtür anlernen (Freigabe KONZEPT
10.39). Danach in der Cloud den Bericht auswerten und das Fahren auf den
angelernten Wegen vorbereiten (eigene Freigabe).

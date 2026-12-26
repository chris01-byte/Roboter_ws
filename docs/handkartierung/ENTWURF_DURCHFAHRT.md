# Entwurf: Durchfahrt anlernen

Stand 19.12.2026. Richtung und Schutz-Grundsatz hat der Projektinhaber
bestätigt (KONZEPT 10.37: „ja passt soweit“). Gebaut wird in den Stufen aus
Abschnitt 8; den Stand nennt [STATUS.md](STATUS.md).

## 1. Anlass

- Mit der Fernbedienung kommt Christopher durch jede Tür der Wohnung, auch
  durch Küche und Bad. Der Platz reicht also.
- Allein scheitert Amadeus dort meist, auch mit Haltepunkt
  ([Prüfbericht Laborwohnung](PRUEFBERICHT_LABORWOHNUNG.md)): Vor der
  Küchennische kann er sich mit dem Haltebereich des Kollisionsmonitors
  nicht drehen, und auf der geraden Linie bleiben 8,0 cm (Küche) und 6,8 cm
  (Bad), die Polster, Felder, Laserrauschen und Schlingern aufbrauchen.
- Der Mensch löst genau den schwierigen Teil (den richtigen Bogen, knapp an
  der Zarge). Das soll Amadeus einmal gezeigt bekommen und dann wiederholen.

## 2. Begriffe

Eine **Durchfahrt** ist ein vom Menschen vorgefahrener Weg durch eine
schwierige Stelle, je Fahrtrichtung einer:

- **Anfahrpunkt:** Lage mit Blickrichtung, an der die Aufnahme beginnt. Er
  liegt dort, wo Amadeus Platz für eine ganze Drehung hat.
- **Weg:** die gefahrenen Lagen (Ort und Blick) auf der gespeicherten Karte,
  geglättet, alle 2 bis 3 cm, dazu das Laserbild beim Anlernen.
- **Endpunkt:** hinter der Stelle, wo wieder Platz ist.

Durchfahrten sind Daten der Wohnung (eine Datei je Karte, benannt nach dem
Fingerabdruck, wie die Haltepunkte), kein Code (KONZEPT 10.14). Der
Haltepunkt (10.35) ist der Sonderfall „Durchfahrt als gerade Linie“:
gleiche Ablage, gleiche Zuordnung zur Engstelle, gleiche Etappen.

## 3. Ablauf

### 3.1 Anlernen (einmal je Stelle und Richtung)

1. App: „Durchfahrt anlernen“. Amadeus kennt seinen Standort auf der
   gespeicherten Karte; ohne sicheren Standort keine Aufnahme.
2. Christopher fährt mit der Fernbedienung zum Anfang, tippt „Aufnahme“,
   fährt langsam hindurch und tippt hinter der Stelle „Fertig“. Die Aufnahme
   beginnt mit 30 bis 50 cm geradeaus.
3. Amadeus glättet den Weg, prüft ihn und zeigt das Urteil: Platz am Anfang
   und Ende, engste Stelle (Abstand der Kontur zur Karte), Länge, nur
   vorwärts gefahren, Standort durchgehend sicher.
4. Speichern mit Namen („Küche hinein“). Die Gegenrichtung wird eigens
   angelernt (Amadeus ist vorn länger als hinten; derselbe Weg rückwärts
   gelesen passt nicht).

Dafür gibt es seit 20.12.2026 einen eigenen Start (`start_anlernen.sh`,
KONZEPT 2.44); vorher hatte die Handfahrt keine Lokalisierung auf der
gespeicherten Karte und die Raumfahrt keinen Eingang für die Fernbedienung.
Er ist eine **Anlern-Sitzung** (Lokalisierung und Wächter laufen, die
Fernbedienung fährt wie bei der Handfahrt direkt, ein Aufzeichner schreibt
mit, sendet nie Fahrbefehle). Der Mensch ist dabei der Schutz; wie jede
Handfahrt braucht sie eine eigene Freigabe.

### 3.2 Fahren

1. Der Planer plant wie immer. Führt der Weg durch eine Engstelle, für die
   es in dieser Richtung eine Durchfahrt gibt, plant der Knoten in Etappen
   (wie beim Haltepunkt).
2. **Etappe 1, normal:** zum Anfahrpunkt, dort halten und in die
   Blickrichtung drehen.
3. **Vorprüfung:** Standort sicher? Steht er genau genug (Vorschlag: 3 cm,
   3 Grad)? Ist der Streifen des Wegs laut Laser frei? Sonst fährt er nicht
   ein (noch einmal anfahren, warten oder melden).
4. **Etappe 2, Durchfahrtmodus:** genau auf dem angelernten Weg, im
   Schritttempo (Vorschlag 0,04 bis 0,05 m/s), mit eigener, ruhiger
   Einstellung des Reglers.
5. **Etappe 3, normal:** ab dem Endpunkt wie immer zum Fahrziel.

Hält er in der Durchfahrt an: kurz warten; wird es frei, weiter. Sonst
Meldung „Durchfahrt versperrt“. Spätere Stufe: auf dem angelernten Weg
rückwärts zum Anfahrpunkt (das ist die bekannte freie Spur, die dem
Zurücksetzen bisher fehlte; setzt `RUECKWAERTS_PROBE` voraus).

## 4. Schutz in der Durchfahrt (Grundsatz bestätigt, Bau in Stufe D-2)

Grundsatz des Entwurfs: **Nichts wird abgeschaltet. Pauschale Abstände
werden durch genaue Prüfungen ersetzt, nur in der angelernten Durchfahrt
und nur im Schritttempo.**

| Schutz | heute | im Durchfahrtmodus |
|---|---|---|
| Laser | an | an, unverändert |
| NOT-AUS, Fahrtor (frische Sensoren) | aktiv | unverändert |
| Tempo | bis 0,10 m/s | Schritttempo; Bremsweg rund 1 cm (Nachlauf bei 0,036 m/s gemessen höchstens 1 cm, K-6r/K-6s, dort rückwärts) |
| Regler „collision ahead“ (Kostenkarte, 2 cm Polster, Felder 2,5 cm) | hält | ersetzt durch die Korridorprüfung |
| Kollisionsmonitor, fester Haltebereich 12 cm vor der Kontur | hält ab 4 Laserpunkten, auch beim Drehen | ersetzt durch „Annäherung“: Halt, wenn die echte Kontur mit der jetzigen Bewegung gleich etwas berühren würde |
| **neu: Korridorprüfung** | – | Der Streifen, den die Kontur auf dem angelernten Weg überstreicht (plus 1 bis 2 cm), muss laut Laser frei sein. Zarge und Wand liegen außerhalb (dort fuhr der Mensch vorbei); alles Neue darin hält an. |
| **neu: Spurtreue** | – | mehr als etwa 3 cm oder 3 Grad neben dem angelernten Weg: Halt |
| **neu: Standort** | Wächter | ohne sicheren Standort keine Einfahrt; springt der Standort in der Durchfahrt: Halt |

Was das bedeutet, offen gesagt:

- Die Reserve wird kleiner. Heute hält Amadeus 12 cm vor einem Hindernis,
  in der Durchfahrt erst kurz davor. Dafür fährt er dort halb so schnell
  und nur auf einem Weg, den ein Mensch frei gefahren hat.
- Unverändert: Der Laser sieht nur in seiner Höhe; seitlich und hinten gibt
  es heute keinen Haltebereich und in der Durchfahrt auch keinen.
- Kollisionsmonitor und Regler sind Schutzbereiche (AGENTS.md, Regel 7):
  eigener Commit, eigene Prüfung, Rückfallweg (Durchfahrten löschen oder
  Schalter aus; dann fährt er wie heute).
- Technisch offen: wie zwischen den beiden Schutzarten umgeschaltet wird
  (der Kollisionsmonitor von Nav2 Humble kennt „Annäherung“, aber kein
  Umschalten je Wegstück) und wer das Umschalten überwacht.

## 5. Genauigkeit (die offene Kernfrage)

In der Küche bleiben Amadeus 8 cm je Seite. Er muss den angelernten Weg also
auf etwa 2 bis 3 cm wiederholen, den ganzen Weg lang. Zwei Fehlerquellen:

- **Regler und Antrieb:** Heute schlingert er beim Anfahren bis 5,6 cm (der
  Antrieb folgt kleinen Lenkbefehlen träge, K-6i). Ob die ruhige
  Einstellung im Schritttempo das auf 1 bis 2 cm bringt, misst Stufe D-1.
- **Standort:** Stufe 1 nimmt den Standort der Lokalisierung wie heute. Es
  zählt die Wiederholbarkeit, nicht der Kartenfehler (Anlernen und Fahren
  nutzen dieselbe Karte). In der Simulation steht Amadeus am Haltepunkt im
  Median 2,4 cm genau; am Roboter ist die Streuung nicht gemessen (messbar
  ohne Antrieb).
- **Nachtrag nach Stufe D-1 (KONZEPT 2.41): Stufe 2 ist nötig.** In der
  Simulation lag der Standort im Mittel 1,4 bis 3,2 cm daneben, höchstens
  5,4 cm (auf erfundenen Grundrissen bis 11,5 cm). Das Lenken selbst kostet
  weniger. Für die Küche (8 cm Luft) reichte es meist, für das Bad (6,8 cm)
  nicht.
- **Stufe 2:** Führung am Laserbild vom Anlernen. Amadeus
  vergleicht, was der Laser jetzt sieht, mit dem, was er beim Anlernen an
  derselben Stelle sah, und richtet sich daran aus (Zarge links und rechts),
  unabhängig von der Karte. Für schmalere Luft als heute wird das nötig.

## 6. Allgemein bleiben (10.14, 10.25)

- Keine Werte dieser Wohnung in Code oder Profilen; Grenzen aus den Maßen
  von Amadeus.
- Prüfung zuerst auf erfundenen Grundrissen (dort fährt ein Suchverfahren
  die Lehrfahrt, wie in KONZEPT 2.39), die Karte der Laborwohnung ist die
  Gegenprobe; danach eine echte Aufnahme von Christopher.
- Durchfahrten nur dort, wo Amadeus sonst scheitert (Prüfbericht
  Laborwohnung, Abschnitt 7: Haltepunkte überall schadeten).

## 7. Was es nicht löst

- Eine Stelle, durch die auch der Mensch nicht kommt.
- Veränderte Umgebung: Steht das Türblatt anders als beim Anlernen, hält die
  Korridorprüfung („Durchfahrt versperrt“); er weicht in der Durchfahrt nie
  aus.
- Die Sensor-Aussetzer aus K-6q.

## 8. Stufen (Vorschlag)

| Stufe | Wo | Inhalt | Schutz |
|---|---|---|---|
| D-1 | Cloud | Datenformat und Ablage, Regel (glätten, prüfen, zuordnen), Knoten (Etappe „angelernter Weg“), ruhige Reglereinstellung. Simulation: Wie genau folgt er? Wo hält der heutige Schutz? **Gebaut und gemessen 19.12.2026 (KONZEPT 2.41): Küche 7 von 8, Bad 1 von 8.** | unverändert |
| D-2a | Cloud | Führung am Laserbild vom Anlernen (Abschnitt 5). **Gebaut und gemessen 19.12.2026 (KONZEPT 2.42): mit einer Lehrfahrt, die gerade und mittig durch die Engstelle geht, Küche 4 von 4 und Bad hinein 2 von 2; Bad hinaus 0.** | unverändert |
| D-2b | Cloud | Vorschau des Schutzes beim Anlernen: Aus Weg und Laserbild vorhersagen, wo Kollisionsmonitor oder Regler halten würden, damit die App eine bessere Linie verlangen kann. **Gebaut 19./20.12.2026 (KONZEPT 2.43), trifft die Simulation aus 2.42.** | unverändert |
| D-2c | Cloud | Durchfahrtmodus des Schutzes (Abschnitt 4) für Stellen, an denen die beste Linie nicht reicht; unter Humble machbar (Feld des Kollisionsmonitors im Betrieb schaltbar, Aktion `approach`), offen bleibt, wer umschaltet und wie der Rückfall bei Ausfall gesichert ist. Störfälle in der Fahrt | Grundsatz bestätigt (10.37); eigener Commit, eigene Prüfung |
| D-3a | Cloud | Aufnahme beim Anlernen (Knoten `durchfahrt_aufnahme`, sendet nie Fahrbefehle) und Messung im Stand (`laserbild_messen.py`). **Gebaut 19./20.12.2026 (KONZEPT 2.43).** | unverändert |
| D-3b | Jetson ohne Antrieb | Auftrag K-6t: Build, Tests unter Humble, Start mit Einparken, Zittern der Führung und der Ortung vor den engen Türen messen, Aufnahme im Stand | – |
| D-3c | Cloud, dann Jetson | Anlern-Start (Fernbedienung mit Ortung auf der gespeicherten Karte, Aufnahme). **Gebaut 20.12.2026, in der Simulation einmal Anlernen → Speichern → Fahren durchlaufen (KONZEPT 2.44).** Teil in der App fehlt | Handfahrt: eigene Freigabe |
| D-4 | Jetson mit Antrieb | Anlernen durch Christopher, dann Fahrten; zuerst an einer abgesteckten breiteren Engstelle. Vorher: Grenze der Führung bei grob falscher Schätzung im Flur beheben (KONZEPT 2.43) | eigene Freigabe |

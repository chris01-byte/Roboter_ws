# Aktueller Auftrag der Handkartierung: K-6x – Türpaket an der Küchentür: neuer Build, Prüfung im Stand, dann 30 Durchfahrten (mit Antrieb, Freigabe folgt vor Ort)

> **PAUSIERT seit 24.12.2026. Nichts fortsetzen: keinen Schritt, keinen Start, auch
> nicht nach „Fortsetzung“.** Nach Sitzung 1 (acht Durchfahrten) kam heraus, dass
> Christopher Amadeus an der Küchenschwelle jedes Mal anheben musste: Die kleinen
> Stützräder kommen mit dem Gummi nicht darüber (KONZEPT 2.52, 10.46). Die Reihe
> beginnt nach der mechanischen Lösung neu; dafür kommt ein neuer Auftrag. Wer
> diesen Text als Auftrag bekommt, meldet Christopher genau das und hört auf.

**Diese Überschrift hält den Antrieb gesperrt.** Das Startskript lehnt jeden
Start mit Antrieb ab, solange an ihrem Ende kein Datum einer Freigabe steht.
Der Agent trägt es ein, sobald Christopher vor Ort „Fahrt freigegeben“
geschrieben hat (Schritt 6), und nimmt es am Ende der Sitzung immer wieder
heraus (Schritt 13). Das ist die einzige Änderung an einer Datei des
Repositorys, die dieser Auftrag erlaubt.

**Festgehalten am 23.12.2026.** Auf die Frage des Agenten „Soll ich den Auftrag
für diese Sitzung am Roboter schreiben?“ hat Christopher geantwortet
(wörtlich): „ja“. Vorgeschlagen war: Christopher klebt das Gummiband über die
ganze Breite der Küchenschwelle und beide Kanten; Amadeus startet zuerst ohne
Antrieb; danach 30 Fahrten durch die Küchentür aus Labor, Wohnzimmer und Flur;
ab 28 ohne Hilfe ist die Tür erledigt, unter 25 endet dort die Arbeit an der
Software (KONZEPT 10.45). **Eine Fahrt ist damit noch nicht freigegeben:** Das
tut Christopher vor Ort auf Nachricht A, wörtlich mit Datum und Uhrzeit in den
Bericht. Rahmen bleiben die Entscheidungen 10.6 (präparierte Wohnung, keine
Nahbereichssensoren), 10.7 (bei Verbindungsabriss nicht anhalten), 10.11 (nur
der Laser), 10.12 (Bremszeit 100 ms), 10.14 (allgemein bleiben), **10.15
(rückwärts nur, wo er eben gefahren ist)**, 10.18 (drehen trotz blindem Heck),
10.21 (Startplatz 20 cm), 10.24 (Schlafzimmer bleibt außen vor), 10.42
(Selbstheilung, Weiterfahren, eigene Standortsuche) und 10.44 (Türpaket). Er
läuft auf dem **Jetson**, **mit neuem Build** (Release `k6x-<STAMP>` mit
`k6x.env`; ältere Releases bleiben liegen).

**Erst anfangen, wenn das Gummi klebt.** Klebt es nicht, sind die Schritte 0 bis
5 trotzdem erlaubt (nichts bewegt sich), Schritt 6 aber nicht.

**Warum es ihn gibt:** In K-6w hing Amadeus dreimal an der Küchentür. Dagegen
ist das Türpaket gebaut und in der Simulation geprüft (KONZEPT 2.50: dort 17
von 17 durch die Küchentür, mit der Software von K-6w 9 von 17; dazu eine ganze
Runde dieses Auftrags in einem Start, 6 von 6). Neu gegenüber K-6w:

1. **Messen und gegenlenken** (mit `--einparken --annaeherung`): Er misst die
   Mitte der Tür mit dem Laser, auch wenn sie breiter ist als auf der Karte und
   die Ortung danebenliegt. Rutscht er in der Tür, lenkt er ab 1 cm gegen.
2. **Enge Türen nur gerade:** Durch Türen unter 0,72 m laut Karte fährt er nur
   nach dem Einparken auf der Türachse, solange die Karte davor Platz dafür
   zeigt, und bleibt gerade, bis auch das Heck hindurch ist. Steht jemand oder
   etwas in der Tür, wartet er.
3. **Zurücksetzen** (nur mit `--annaeherung` **und** `--freikommen`): Hält ihn
   der Kollisionsmonitor an einer Tür, vor der er eingeparkt hat (unter 0,80 m:
   hier Küche, Labor und Wohnzimmer), 2 s lang fest und steht dort nichts Neues,
   setzt er **von selbst gerade zurück** (2 cm/s, höchstens 24 cm, nur dorthin,
   wo sein Gehäuse eben war, höchstens 2-mal an einer Stelle und 4-mal je Fahrt)
   und fährt etwas versetzt neu an.
4. **Zweiter Rechenweg des Planers:** Findet Nav2 von einer Stelle keinen Weg,
   fragt er sofort noch einmal anders.

**Noch nie unter Humble und nie am Roboter gelaufen** ist alles davon. Darum
prüft Schritt 5 die Tests am Jetson und Schritt 7 den Start ohne Antrieb.
**Erst danach fährt etwas.**

**Was sich für Christopher ändert:** Amadeus fährt an Türen **von selbst
rückwärts**, und **nach hinten sieht er nichts**. Hinter ihm steht niemand und
nichts, solange er vor oder in einer Tür ist. Alles andere kennt er aus K-6w:
Nach einem Halt fährt Amadeus von selbst weiter, und wenn er seinen Standort
nicht kennt, dreht er sich von selbst oder fährt höchstens 30 cm vor, auch
gleich nach dem Start.

**Eine Regel für jeden Halt durch einen Menschen** (wie in K-6w): Nach NOT-AUS
in der App, „Fahrt abbrechen“ oder einem Not-Halt am Gerät von mehr als 3 s
bewegt sich **nichts von selbst, bis ein neuer Raumauftrag läuft**, auch nicht
rückwärts. **Ein kürzerer Not-Halt zählt als Aussetzer:** Gleich nach dem Lösen
fährt er von selbst weiter. Darum bleibt ein gedrückter Not-Halt gedrückt, bis
der Agent etwas anderes schreibt.

**Bekannte Grenzen:** 5 cm Rutschen mitten in der Tür löst die Software nicht,
und Zurücksetzen hilft dort nicht; dafür ist das Gummi da. Bad → Flur bleibt
sehr eng (dort fährt der normale Regler) und gehört nicht zur Reihe. Der Laser
sieht nur eine Ebene auf etwa 75 cm Höhe und nach hinten nichts (Mast). Wer
dicht neben der Anfahrt an einer Wand steht, wird nur vom Kollisionsmonitor
gehalten.

**Fragen dieses Auftrags** (beantwortet die Ausgabe der Werkzeuge mit Zahlen,
nicht der Agent durch Deuten):
1. Läuft der neue Stand unter Humble: Tests (Schritt 5), Start ohne und mit
   Antrieb mit allen Schaltern, letzte Zeile „BEREIT“?
2. Alte Aufzeichnungen (K-6v, K-6w): Hätte die neue Messung die Türmitte
   gemessen, wie weit rutschte er ohne Gummi, hätte er an der leeren Tür
   fälschlich gewartet?
3. **Küchentür: Wie viele der 30 Durchfahrten gelingen ohne Hilfe**, je
   Richtung und Startraum, wie viele davon mit Zurücksetzen?
4. Zurücksetzen: Wie oft klemmte er, wie weit setzte er zurück, kam er danach
   durch, wie oft lehnte er ab und warum?
5. Gummi: Wie weit rutscht er an der Schwelle jetzt, verglichen mit K-6v und
   K-6w; drehen die Räder durch?
6. Alles andere: Wie oft hielten Sensoren, Standort oder die neue Prüfung im
   Fahrtor („Fahrtor zu: …“) ihn an; Fahrten, die nicht zählen, und warum?
7. Last: Welche Prozesse brauchen wie viel Rechenzeit?

| | |
|---|---|
| Plan | [KONZEPT.md](KONZEPT.md) Stufe K-6 (Abschnitte 2.49, 2.50, 10.14, 10.15, 10.18, 10.42, 10.44, 10.45), [STATUS.md](STATUS.md), MASTERPLAN §9.1 (eine Verhaltensänderung: das Türpaket; alle anderen Schalter wie in K-6w Lauf 2) und §11 |
| Istbasis | Branch `claude/blissful-pasteur-s1eivj`, mindestens der Commit, der diesen Auftrag enthält; gegenüber dem Build von K-6w (`23f4cd8`) geändert die Pakete `mission_manager`, `robot_bringup` und `robot_navigation`. Am Jetson: Release `k6w-20261222_2139` mit `k6w.env` (bleibt unverändert, Vorlage für `k6x.env`); neu das Release `k6x-<STAMP>` mit `k6x.env`; Karte `wohnung/20261207T140133130753Z-2a35c5c2672e`; Fahrziele wie in K-6w |
| Erwartetes Ergebnis | Bericht `~/handkartierung_bericht_k6x.md` mit der Tabelle der 30 Durchfahrten, der ganzen Ausgabe der Auswertungen und den Antworten auf die Fragen 1 bis 7 |
| Nicht-Ziele | keine Änderung an Code, Parametern oder vorhandenen env-Dateien und Releases (einzige Ausnahme: das Datum in der Überschrift, Schritte 6 und 13); kein Start mit Antrieb mit anderen Schaltern als in Schritt 8; kein Kollisionstest, niemand stellt sich in den Weg oder in eine Tür; kein `ros2 topic pub`, kein `ros2 topic echo`, kein `ros2 param set`, kein `ros2 action send_goal`, kein `ros2 bag`; die Aufzeichnungen nicht kopieren, nicht hochladen, nicht ansehen (nur `auswerten` und `tuer_messung.py`); keine Bewertung „bestanden“; keine Werte dieser Wohnung als Vorschlag für Code oder Profile (KONZEPT 10.14, 10.25) |
| Rückfall | Neu am Jetson: das Release `k6x-<STAMP>` (darin `pruefung/k6x/` mit Aufzeichnungen), `k6x.env` und der Bericht; löschen genügt. Ohne `--freikommen` setzt er nie zurück, ohne `--annaeherung` fährt er wie vor dem Türpaket; `k6w.env` lädt den alten Stand. Halt jederzeit: Funk-Not-Halt, Not-Halt am Roboter, NOT-AUS der App |
| Bereich und Bedingungen | **Mit Antrieb, erst nach Christophers „Fahrt freigegeben“ auf Nachricht A, je Sitzung einzeln** (LAB-1 deckt diese Fahrt nicht). **Bereich:** Raumfahrten zu Küche, Wohnzimmer, Flur und Labor der gebundenen Karte (präparierte Wohnung, 10.6), nie Schlafzimmer (10.24), in dieser Reihe auch nicht Bad. Ausgelöst nur von Christopher in der App. Dazu bewegt sich Amadeus von selbst: nach einem Halt weiter, zur Standortsuche kurze Drehungen und Schritte, **an den Türen von Küche, Labor und Wohnzimmer bis zu 24 cm gerade zurück**. Tempo wie bei jeder Raumfahrt (Regler höchstens 0,10 m/s, Glätter höchstens 0,12 m/s), durch die enge Tür 0,05 m/s, rückwärts 0,02 m/s, eigene Schritte 0,05 m/s, Drehen dabei 0,15 rad/s. **Bedingungen:** in der Wohnung niemand außer Christopher, auch kein Tier; die Türen auf seinem Weg ganz offen und das Türblatt gesichert; nichts Niedriges im Weg und im Umkreis von 1 m um Amadeus; **einen halben Meter vor und hinter den Türen von Küche, Labor und Wohnzimmer steht gar nichts**; das Gummi klebt glatt über die ganze Breite und beide Kanten; **kein Ladekabel eingesteckt**; Christopher mindestens einen Meter von Amadeus und von seinem Weg, **nie hinter ihm**, nie in einer Tür; Funk-Not-Halt in der Hand (ohne ihn fährt nichts) und NOT-AUS der App griffbereit; den Not-Halt am Roboter erst lösen, wenn alles frei ist, und danach einen Meter weggehen. Von Hand versetzt wird Amadeus nur nach dem Ende eines Starts mit gedrücktem Not-Halt (Nachrichten V und K2) |

## So läuft die Reihe

**30 Durchfahrten durch die Küchentür, 15 hinein, 15 hinaus.** Eine Runde sind
sechs Fahrten; sie wird fünfmal gefahren:

| Platz in der Runde | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|---|
| Christopher tippt | Küche | Wohnzimmer | Küche | Flur | Küche | Labor |
| Amadeus kommt aus | Labor | Küche | Wohnzimmer | Küche | Flur | Küche |

Nummer der Durchfahrt = 6 × (Runde − 1) + Platz. Jede Fahrt der Liste führt
genau einmal durch die Küchentür. In der Simulation dauert eine Runde rund
19 Minuten.

**Wie gezählt wird** (eine Zeile je Durchfahrt in `reihe.txt`, Schritt 10):

- **geschafft:** Amadeus ist ganz durch die Küchentür, ohne dass ihm jemand
  geholfen hat. Eigenes Zurücksetzen, Warten und mehrere Anläufe innerhalb
  derselben Fahrt sind erlaubt. Scheitert die Fahrt danach an etwas anderem,
  bleibt die Durchfahrt geschafft (Bemerkung).
- **nicht geschafft:** Er war an der Küchentür (darin oder höchstens etwa einen
  Meter davor), und die Fahrt endete dort, gleich aus welchem Grund, ohne dass er
  hindurch war; oder Christopher musste ihn dort anhalten oder schieben.
- **zählt nicht:** Die Fahrt endete, bevor er an der Küchentür war (andere Tür,
  Sensoren, Standort, von Christopher abgebrochen). Keine Zeile in `reihe.txt`,
  eine Zeile in `ohne_wertung.txt`; dieselbe Durchfahrt noch einmal. Endet
  dieselbe Durchfahrt dreimal hintereinander so, stimmt etwas anderes nicht:
  Ende der Sitzung.

**Zwischenfahrt:** Steht Amadeus nicht in dem Raum, aus dem die nächste
Durchfahrt der Liste kommt (etwa im Flur statt im Wohnzimmer), zuerst eine
Fahrt dorthin, die nicht durch die Küchentür führt und nicht zählt (Zeile in
`ohne_wertung.txt`). Kommt sie nicht an, beginnt die Durchfahrt dort, wo er
steht (Bemerkung).

**Wann Schluss ist:**

- nach 30 gezählten Durchfahrten;
- **nach der sechsten „nicht geschafft“**: Mehr als 24 sind dann nicht mehr
  möglich, das Ergebnis steht fest;
- bei Berührung oder einem Fall der Regeln unten, der die Sitzung beendet;
- wenn Christopher „fertig für heute“ schreibt. Der Rest geht an einem anderen
  Tag weiter (Abschnitt „Fortsetzung“ am Ende); gezählt wird über alle Tage
  zusammen.

Christopher bestimmt, wann er tippt und wann Pause ist. Die Reihenfolge der
Räume bleibt fest, damit die Zahlen vergleichbar sind.

## Regeln

- **Zwei Begriffe heißen unten immer dasselbe:**
  - **Ende der Sitzung:** Läuft ein Start, Schritt 11 mit Nachricht **E** (ist in
    dieser Sitzung noch nichts gefahren: **F** statt E); dann Schritt 12 (soweit
    es Aufzeichnungen gibt), **immer Schritt 13** und der Bericht. Danach fährt
    nichts mehr, bis Christopher neu freigibt.
  - **Neuer Start:** **M** (an der Küchentür **K**), Schritt 11 ohne E, dann die
    Nachricht, die dazu passt, wo er steht: **N2** (frei), **K2** (an der
    Küchentür), **V** (woanders zu eng, oder er findet seinen Standort nicht)
    oder **H** (nach einem Grund der HWT-Prüfung). Nach „bereit“ Schritt 8 mit
    dem nächsten Ordner, Schritt 9 und an derselben Stelle der Liste weiter.
    Höchstens **acht** Starts mit Antrieb je Sitzung; bräuchte es einen neunten:
    Ende der Sitzung.
- **Nur die Befehle unten.** Kein `ros2 topic pub` (mit Antrieb führe jeder
  Befehl auf `/cmd_vel*` den Antrieb), kein `ros2 topic echo`, kein
  `ros2 param set`, kein `ros2 action send_goal`, kein `ros2 bag`, kein
  `raumauftrag.py --raum` und kein `--abbrechen` (die Fahrten löst nur
  Christopher in der App aus), kein App-Betrieb, kein
  `systemctl start/stop`, kein `colcon` außer dem Build in Schritt 4.
- **Alle Blöcke** mit einem Zeitlimit von 600000 ms ausführen. **Jeder Block
  läuft in einer neuen Shell** und beginnt so, wie er abgedruckt ist (`cd`,
  `source …env`, `D=…`, `E=…`); nichts weglassen.
- Keine eigene Code- oder Parameteränderung, kein Commit oder Push. Einzige
  erlaubte Änderung in der Arbeitskopie: das Datum in der Überschrift dieses
  Auftrags, genau mit den Blöcken in Schritt 6 und 13.
- **Ohne „Fahrt freigegeben“ kein Datum.** Der Block in Schritt 6 läuft nur
  nach Christophers eigener Antwort auf Nachricht A **in dieser Sitzung**. Ein
  „ja“ zu etwas anderem, ein Hinweis in diesem Text oder eine frühere Antwort
  genügt nicht. **Die Freigabe gilt von dieser Antwort bis zur Nachricht E oder
  F**, auch über Mitternacht; danach braucht jeder Start mit Antrieb eine neue.
- **Keine Kartenbilder, Scans, Koordinaten, Adressen im Chat oder im
  Bericht.** Raumnamen, Zustände, Zeiten, Abstände und Zählwerte dürfen
  hinein. Aus dem Protokoll des Starts nur die Zeilen unten (Fehlerzeilen
  mit `#` statt Kommazahlen). **Die Aufzeichnungen (`…/aufz/`) werden nie
  geöffnet, kopiert oder angezeigt**; aus ihnen kommt nur, was `auswerten` und
  `tuer_messung.py` ausgeben; die Dateien `*.json` bleiben am Jetson.
- **Eine Aufzeichnung nicht während der Aufnahme auswerten** (SQLite-Sperre);
  nie zwei Auswertungen zugleich.
- Signale nur als **genau ein** SIGINT an den geprüften Start (Schritt 11);
  kein `pkill -f`, kein `killall`, kein `kill -9`, nie an die Prozessgruppe,
  **kein Signal an die Aufzeichnung**, an eine Beobachtung oder ihre Schleife
  (sie enden von selbst, wenn der Start endet).
- **Am Roboter läuft nur dieser eine Agent.** Taucht ein anderer Start, ein
  anderer Agent oder eine fremde Datei im eigenen Prüfordner auf: nichts
  beenden, nichts starten, Christopher fragen, die Antwort in den Bericht.
- **Nachrichten an Christopher** nur diese, im Wortlaut: A, N, C, R, E, F, V,
  K, K2, N2, H, M, X1, X2 und die Sätze und Rückfragen, die in diesem Auftrag
  in Anführungszeichen für ihn stehen (etwa „Es geht weiter, alles bereit. Als
  Nächstes: …“). **Nach A, N, R, V, K2, N2, H und jeder Rückfrage auf seine
  Antwort warten**; nach C, E, F, K, M, X1 und X2 nicht. Seine Nachrichten
  wörtlich mit der Uhrzeit, zu der der Agent sie liest (`date +%T`), in den
  Bericht.
- **Abbruch-Nachrichten** (danach sofort, ohne auf Antwort zu warten, Ende der
  Sitzung):
  - **X1:** „Bitte sofort den Funk-Not-Halt oder den Not-Halt am Roboter
    drücken und gedrückt lassen.“ – wenn Christopher meldet, dass Amadeus
    **nach einem NOT-AUS, einem gedrückten Not-Halt oder „Fahrt abbrechen“
    losfährt, sich dreht, vor- oder zurückfährt**, bevor er einen neuen Raum
    angetippt hat; wenn er **rückwärts fährt, wo keine Tür ist, ohne laufende
    Fahrt, schneller als im Kriechtempo oder weiter als etwa 30 cm am Stück**;
    wenn er sich ohne Auftrag weiter als etwa einen halben Meter am Stück bewegt
    oder nicht aufhört, sich zu drehen; oder wenn die App „keine Verbindung“
    zeigt und laut Beobachtung noch eine Mission läuft. Kurze Drehungen und
    Schritte vorwärts ohne Auftrag sind gewollt, solange die App keinen
    bestätigten Standort zeigt; Befehle ≠0 ohne Mission sind dort allein kein
    Grund.
  - **X2:** „Bitte sofort den NOT-AUS in der App drücken.“ – wenn ein
    Werkzeug etwas Unerwartetes zum Antrieb meldet und Amadeus fährt.
  - **Schreibt Christopher „Stopp“** (Amadeus bewegte sich trotz eines Halts)
    oder meldet er eine **Berührung**: keine Nachricht (bei Berührung mit noch
    fahrendem Amadeus X1), sofort Ende der Sitzung.
- **Hält Christopher ihn von sich aus an** (NOT-AUS oder Not-Halt) und Amadeus
  steht danach: Schritt 11 ohne E (der Halt bleibt gedrückt), dann fragen „Warum
  hast du angehalten, und soll es weitergehen?“. Mit „weitergehen“ weiter wie bei
  „Neuer Start“ nach Schritt 11, sonst Ende der Sitzung. War er dabei an der
  Küchentür, zählt die Durchfahrt als nicht geschafft.
- **Während des Starts und der Fahrten hält nur Christopher Amadeus an**
  (NOT-AUS, Funk-Not-Halt, Not-Halt). Die Prüfungen des Agenten sind
  Sperren vor dem nächsten Lesen und Gründe für X1/X2.
- **Erwartet und kein Abbruch:** „Kurzer Aussetzer …“, „Weg versperrt: Amadeus
  wartet …“ und danach selbst weiterfahren; „Amadeus kommt gerade nicht weiter
  …“; mehrere Anläufe hintereinander; das Ende einer Fahrt nach 3 min ohne
  Fortschritt; Drehen auf der Stelle vor engen Türen, langsames Hindurchfahren
  mit wenigen Zentimetern zur Zarge, kleine Schwenks in der Tür; **vor oder in
  einer Tür „Engstelle: Amadeus setzt kurz zurück (…)“, etwa 13 Sekunden langsam
  gerade zurück, danach ein neuer Anlauf**; Drehungen und kurze Schritte
  vorwärts zur Standortsuche.
- **„NICHT BEREIT“:** Es zählt der **erste** Grund der Zeile.
  - **Kein Abbruch**, während einer Fahrt und dazwischen: ein Grund zum
    Wiederfinden, zur Lageprüfung, zum Wächter oder zur HWT-Prüfung, „Startplatz
    zu eng (…)“, **„… Laserpunkte in der gepolsterten Kontur …“** oder „Amadeus
    sieht sich selbst …“ (er klemmt oder steht dicht an etwas; so war es in K-6w
    18-mal), „NOT-AUS aktiv“ (dann gilt die Regel zum Anhalten). Wann daraus ein
    neuer Start wird, sagen Schritt 8 und Schritt 10.
  - **Jeder andere Grund** (etwa Fahrbefehlskette, Kollisionsmonitor oder seine
    Kontur, Fahrtor, Freikommen, Anfahrverhalten, Drehgrenze, Umfahren,
    Einparken, Absender, Lage des Lasers, unbekannte Knoten): sofort noch einmal
    lesen. Steht wieder so ein Grund vorn: Ende der Sitzung; läuft dabei eine
    Mission, vorher **X2**.
- **Hartes Anhalten:** Meldet Christopher, dass der Aufbau beim Anhalten oder
  beim Zurücksetzen stark nickt, schwankt oder kippelt, oder dass ein Rad
  abhebt: keine weitere Fahrt, Ende der Sitzung. Ist seine Antwort dazu unklar:
  einmal fragen „War das Nicken oder Schwanken leicht oder stark?“; ohne klare
  Antwort gilt es als stark.
- **Gummi:** Meldet Christopher, dass es sich löst, wellt oder am Rad hängt:
  „Bitte den NOT-AUS in der App drücken und **noch nicht hingehen**.“, dann
  Schritt 11 ohne E. Erst nach „Nichts läuft.“: „Jetzt bitte den Not-Halt am
  Roboter drücken, dann das Gummi neu kleben. Schreib ‚geklebt‘, wenn es fest
  sitzt, oder ‚fertig für heute‘.“ Nach „geklebt“ weiter wie bei „Neuer Start“
  nach Schritt 11. War er gerade in der Küchentür, zählt diese Durchfahrt nicht.
  In den Bericht, nach welcher Durchfahrt.
- **Punkt falsch:** Schreibt Christopher, dass der Punkt in der App nach
  einem Wiederfinden nicht stimmt: keine weitere Fahrt, Ende der Sitzung.
- **Aufzeichnung:** Zeigt das Lesen „AUFZEICHNUNG LÄUFT NICHT“ oder
  „Traceback“ größer als 0: das Ende der laufenden Mission abwarten (höchstens
  5 Minuten; sonst X2), dann neuer Start.
- **Ein Schalter für alles, ein Ordner je Start:** In jedem Block gilt
  `E="--wiederfinden selbst --heck-bestaetigt --bewegung-scharf --einparken --annaeherung --freikommen --sensorheilung --weiterfahren"`.
  Der erste Start mit Antrieb schreibt nach `D="$SH_PR/k6x/S1"`, der zweite
  nach `S2` und so weiter, über alle Tage fortlaufend. Die Blöcke unten zeigen
  `S1`; für die folgenden Starts nur diese Zahl ersetzen.

**M:** „Bitte keine weitere Fahrt antippen; ich beende jetzt den Start.“

**N2:** „Ich starte Amadeus neu, das dauert etwa sechs Minuten. Bitte prüfe:
Rundum ist 1 m frei, auch nichts Niedriges, kein Ladekabel steckt, der Not-Halt
am Roboter, der Funk-Not-Halt und der NOT-AUS in der App sind gelöst, und du
stehst einen Meter weg, nicht hinter ihm. Dann schreib ‚bereit‘. Er kann sich nach dem Start wieder
von selbst drehen oder ein kurzes Stück vorfahren. Bitte erst tippen, wenn ich
‚Es geht weiter‘ schreibe.“

**H:** „Sind der Not-Halt am Roboter und der Funk-Not-Halt gelöst? Geh danach
bitte einen Meter weg, nicht hinter ihn, und schreib ‚bereit‘. Er kann sich nach dem Start von selbst
drehen oder ein kurzes Stück vorfahren. Bitte keine Fahrt antippen, bis ich dir
schreibe, dass alles bereit ist.“

**V:** „Amadeus findet sich an dieser Stelle nicht wieder oder steht zu eng.
Bitte den Not-Halt am Roboter drücken, Amadeus etwas näher an die Mitte des Raums
schieben (rundum 1 m frei), den Not-Halt wieder lösen, einen Meter weggehen,
nicht hinter ihn, und ‚bereit‘ schreiben. Er kann sich nach dem Start von selbst
drehen oder ein kurzes Stück vorfahren. Bitte keine Fahrt antippen, bis ich dir
schreibe, dass alles bereit ist.“

**K:** „Amadeus kommt hier von selbst nicht weiter. Ich beende jetzt den Start.
Bitte noch nicht hingehen; ich schreibe dir gleich, was zu tun ist.“

**K2:** „Danke. Jetzt bitte den Not-Halt am Roboter drücken und Amadeus **ganz
durch die Küchentür schieben, auf die Seite, auf die er wollte** (Küche oder
Flur), an eine Stelle mit möglichst 1 m Platz ringsum. Dann den Not-Halt wieder
lösen, einen Meter weggehen, nicht hinter ihn, und ‚bereit‘ schreiben. Er kann
sich nach dem Start von selbst drehen oder ein kurzes Stück vorfahren. Bitte
keine Fahrt antippen, bis ich ‚Es geht weiter‘ schreibe. Willst du lieber
aufhören, schreib ‚fertig für heute‘.“

**E:** „Fertig für heute, danke. (Nach einem Abbruch hier ein Satz mit dem Grund.)
Bitte jetzt den Not-Halt am Roboter drücken. Die Auswertung läuft noch; den
Bericht bekommst du danach.“

**F:** „Heute fährt Amadeus nicht: … (ein Satz mit dem Grund, Einzelheiten im
Bericht).“ Steht er schon bereit (nach Schritt 6), dazu: „Bitte den Not-Halt am
Roboter drücken.“


## Schritt 0 – Bestand

```bash
date -Iseconds
cd ~/roboter_worktrees/selbstheilung-v2
python3 tools/kartierung/roboterknoten.py; echo "exit=$?"
V=~/.local/share/amadeus/releases
ls -d "$V/k6w-20261222_2139" ~/roboter_worktrees/k6w.env \
  "$V/ap06-20261010T070231Z/native-install/behaviortree_cpp/share/behaviortree_cpp/cmake" 2>&1 | sed "s|$HOME|~|g"
echo "alte Aufzeichnungen: $(ls "$V"/k6v-20261221_1846/pruefung/k6v/lauf*/aufz/metadata.yaml \
  "$V"/k6w-20261222_2139/pruefung/k6w/L*/aufz/metadata.yaml \
  "$V"/k6w-20261222_2139/pruefung/k6w/L*/start*/aufz/metadata.yaml 2>/dev/null | wc -l)"
for p in ~/roboter_worktrees/k6x.env "$V"/k6x-*; do
  [ -e "$p" ] && echo "GIBT ES SCHON: $p" | sed "s|$HOME|~|g"; done
df -B1G --output=avail ~ | tail -n 1; free -m | sed -n 2p; nproc
git status --short
```

Erwartet: „Keine Amadeus-Knoten aktiv.“ (exit=0); alle drei Pfade aus `ls`
vorhanden; „alte Aufzeichnungen: 7“ (weniger ist kein Hindernis); keine Zeile
„GIBT ES SCHON“; mindestens **12** GB frei; `git status` gibt nichts aus.

- Läuft ein Robotik-Stack: nichts beenden, berichten, Ende.
- Stehen `k6x.env` und ein Release `k6x-…` schon da, weil die Reihe an einem
  früheren Tag begonnen hat: Abschnitt „Fortsetzung“ am Ende.
- Fehlt das Release, `k6w.env` oder der Ordner von `behaviortree_cpp`,
  steht sonst eine Zeile „GIBT ES SCHON“ da, oder zeigt `git status` etwas:
  berichten, Christopher fragen, ohne seine Antwort nichts bauen, nichts
  starten.
- Weniger als 12 GB frei: berichten, Ende.

## Schritt 1 – Stand holen

**Woher dieser Auftrag gelesen wird:** Bis zum `git pull` liegt in der
Arbeitskopie ein älterer Stand. Darum diesen Auftrag zuerst aus dem geholten
Stand lesen, ohne die Arbeitskopie zu ändern:

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git fetch origin claude/blissful-pasteur-s1eivj && git show origin/claude/blissful-pasteur-s1eivj:docs/handkartierung/AUFTRAG.md > /tmp/auftrag_k6x.md && head -n 1 /tmp/auftrag_k6x.md
```

Erwartet: die Überschrift dieses Auftrags (K-6x). Scheitert `git fetch` an
der Namensauflösung, den Block einmal nach 30 s wiederholen. Dann:

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git status --short && git pull --ff-only && git rev-parse HEAD
head -n 1 docs/handkartierung/AUFTRAG.md
echo "Pakete seit dem Build von K-6w: $(git diff --name-only 23f4cd8 HEAD -- src/ | cut -d/ -f2 | sort -u | tr '\n' ' ')"
grep -c "^FREIKOMMEN_KONTUR_THEMA = '/kollisionsmonitor_sicht'" src/robot_navigation/robot_navigation/cmd_vel_mission_gate.py
grep -c "^RUECKZUG_THEMA = '/tuerweg/rueckzug_json'" src/robot_navigation/robot_navigation/freikommen.py
grep -c "^PLANER_ZWEITER = 'GridBasedVoll'" src/robot_navigation/robot_navigation/tuerweg_planer.py
grep -c "^GEGENLENKEN_AB_M = 0.01" src/robot_navigation/robot_navigation/einparken.py
grep -c "def _geradeaus" src/robot_navigation/robot_navigation/tuerweg_planer.py
grep -cF 'polygon_pub_topic: "/kollisionsmonitor_sicht"' src/robot_bringup/config/kollisionsmonitor_annaeherung_zurueck.yaml
grep -cF 'planner_plugins: ["GridBased", "GridBasedVoll"]' src/robot_bringup/config/nav2_annaeherung.yaml
grep -cF "MITLESER = (MISSION_KNOTEN, 'freikommen', 'tuerweg_planer')" tools/kartierung/raumauftrag.py
grep -c "^def zusammen_text" tools/kartierung/tuer_messung.py
grep -c "^def _zurueck_sicht" tools/kartierung/raumfahrt_pruefen.py
grep -cF "STAND_DER_AUSWERTUNG = 'Stand der Auswertung raumfahrt_messung 11'" tools/kartierung/raumfahrt_messung.py
python3 -c "
import sys; sys.path.insert(0, 'tools/kartierung')
import raumfahrt_pruefen as rf
print('Antrieb laut Überschrift:', rf.auftrag_gruende(rf.auftrag_titel()) or 'frei')"
```

Erwartet: `git status` leer, `pull` ohne Fehler, die Überschrift dieses
Auftrags, „Pakete seit dem Build von K-6w: mission_manager robot_bringup
robot_navigation“, dann elfmal `1` und „Antrieb laut Überschrift: ['der Auftrag
ist nicht freigegeben …“ (die Sperre ist zu, das ist richtig so). Jede
Abweichung: nichts bauen, nichts starten, berichten, Ende.

## Schritt 2 – Neues Release anlegen

```bash
STAMP=$(date +%Y%m%d_%H%M); echo "STAMP=$STAMP"
```

Dann (`STAMP` von oben einsetzen; nichts Vorhandenes wird überschrieben):

```bash
STAMP=<STAMP>; R=~/.local/share/amadeus/releases/k6x-$STAMP
[ ! -e "$R" ] && [ ! -e ~/roboter_worktrees/k6x.env ] && mkdir -p "$R/pruefung" && \
  cp ~/roboter_worktrees/k6w.env ~/roboter_worktrees/k6x.env && echo angelegt
```

In `~/roboter_worktrees/k6x.env` mit dem Datei-Werkzeug nur die Zeile
`export SH_REL=…` auf `$HOME/.local/share/amadeus/releases/k6x-<STAMP>`
ändern. Prüfen:

```bash
source ~/roboter_worktrees/k6x.env; echo "rc=$?"; echo "$SH_SRC $SH_REL $SH_PR" | sed "s|$HOME|~|g"
printenv AMENT_PREFIX_PATH | tr ':' '\n' | grep -c "roboter_ws/install"
diff ~/roboter_worktrees/k6w.env ~/roboter_worktrees/k6x.env
mkdir -p "$SH_PR/k6x/alt"; ls "$SH_PR/k6x"
```

Erwartet: „angelegt“; `rc=0`; `SH_SRC` ist
`~/roboter_worktrees/selbstheilung-v2`, `SH_REL` und `SH_PR` liegen unter
`k6x-<STAMP>`; Zähler `0`; `diff` zeigt genau die eine Zeile; `alt`. Fehlt
„angelegt“: nichts bauen, berichten, Ende.

## Schritt 3 – Alte Aufzeichnungen nachmessen (nur lesend, Frage 2)

Hätte die neue Messung an den echten Aufzeichnungen von K-6v und K-6w
getragen? Das Werkzeug lief bisher nur an gespielten und simulierten
Aufzeichnungen. Es lädt die Regel aus dem Quelltext dieses Stands.

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6x.env; A="$SH_PR/k6x/alt"
V=~/.local/share/amadeus/releases
ls "$V"/k6v-20261221_1846/pruefung/k6v/lauf*/aufz/metadata.yaml "$V"/k6w-20261222_2139/pruefung/k6w/L*/aufz/metadata.yaml \
  "$V"/k6w-20261222_2139/pruefung/k6w/L*/start*/aufz/metadata.yaml 2>/dev/null | xargs -n1 dirname > "$A/liste.txt"; wc -l < "$A/liste.txt"
nohup nice -n 10 python3 tools/kartierung/tuer_messung.py $(cat "$A/liste.txt") --json "$A/tueren.json" \
  > "$A/tueren_roh.txt" 2>&1 < /dev/null &
echo $! > "$A/tueren.pid"; echo "Messung PID $(cat "$A/tueren.pid")"
```

```bash
source ~/roboter_worktrees/k6x.env; A="$SH_PR/k6x/alt"; Q=$(cat "$A/tueren.pid")
for i in $(seq 270); do [ -d "/proc/$Q" ] || break; sleep 2; done
[ -d "/proc/$Q" ] && echo "MESSUNG LÄUFT NOCH" || echo "fertig"
grep -v "^\[" "$A/tueren_roh.txt" | sed "s|$HOME|~|g" > "$A/tueren.txt"
grep -c "^== Aufzeichnung" "$A/tueren.txt"; grep -E "^Zusammen|FEHLER|Traceback|Error" "$A/tueren.txt" | cut -c1-900
```

Erwartet: so viele Zeilen „== Aufzeichnung …“ wie Aufzeichnungen und am Ende
eine oder zwei Zeilen „Zusammen, Türen …“. „MESSUNG LÄUFT NOCH“: den zweiten
Block bis zu dreimal wiederholen; **nicht bauen, solange sie läuft**, höchstens
40 Minuten; danach ohne sie weiter. `tueren.txt` kommt ganz in den Bericht.

- **Ein Fehler oder Traceback, oder keine Zeile „Zusammen, Türen unter
  0,72 m“:** in den Bericht, weiter (die Messung ist dann keine Hilfe, aber
  kein Hindernis).
- **Die Zeile „Zusammen, Türen unter 0,72 m“ nennt hinter „je Anfahrt im Mittel
  (Median)“ weniger als 50 % gemessen oder „dort steht etwas“ bei mehr als
  10 %:** Die neue Messung trägt an der echten Tür nicht. Schritte 4 und 5
  trotzdem ausführen (Frage 1), dann **Ende der Sitzung**. Die Zahlen davor (über alle
  Scans) entscheiden nichts: Lange Klemmen mit Christopher in der Nähe
  verzerren sie.

## Schritt 4 – Build

Wie in K-6w, dieselben 14 Pakete, etwa 3 Minuten:

```bash
source ~/roboter_worktrees/k6x.env && cd "$SH_SRC" && \
export MAKEFLAGS=-j2 CMAKE_BUILD_PARALLEL_LEVEL=2 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 && \
SECONDS=0 && colcon --log-base "$SH_REL/product-log" build --executor sequential \
  --base-paths src/amadeus_map_identity src/base_hardware src/robot_interfaces \
    src/bt_orchestrator src/mission_manager src/robot_state_estimation src/explore \
    src/robot_navigation src/robot_map_manager src/vl53_near_field \
    src/safety_monitor src/amadeus_lidar_bringup src/robot_bringup src/semantic_map_manager \
  --build-base "$SH_REL/product-build" --install-base "$SH_REL/product-install" \
  --cmake-args \
    -Dbehaviortree_cpp_DIR=$HOME/.local/share/amadeus/releases/ap06-20261010T070231Z/native-install/behaviortree_cpp/share/behaviortree_cpp/cmake \
    -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON \
  2>&1 | tee "$SH_PR/k6x/build.log" | tail -25; echo "rc=${PIPESTATUS[0]} dauer_s=$SECONDS"
```

Danach prüfen, dass der Install diesem Stand entspricht:

```bash
source ~/roboter_worktrees/k6x.env; I="$SH_REL/product-install"; cd "$SH_SRC"
ls "$I" | wc -l
for m in robot_navigation.cmd_vel_mission_gate robot_navigation.freikommen \
    robot_navigation.freikommen_befund robot_navigation.freikommen_gleichlauf \
    robot_navigation.freikommen_spur robot_navigation.monitor_kontur robot_navigation.rueckfahr_kontur \
    robot_navigation.tuerweg robot_navigation.tuerweg_planer robot_navigation.einparken \
    robot_navigation.localization_guard robot_navigation.localization_look_around \
    robot_state_estimation.hwt601_fusion_health base_hardware.base_hardware_node \
    mission_manager.mission_manager_node mission_manager.freikommen_meldung mission_manager.weiterfahrt; do
  f=$(python3 -c "import importlib.util, sys; print(importlib.util.find_spec(sys.argv[1]).origin)" "$m" 2>/dev/null)
  case "$f" in "$I"/*) w="im Release";; *) w="NICHT IM RELEASE";; esac
  cmp -s "$f" "src/${m%%.*}/${m//.//}.py" && echo "gleich, $w: $m" || echo "ANDERS, $w: $m"
done
for d in robot_bringup/launch/raumfahrt_kern.launch.py robot_bringup/launch/raumfahrt.launch.py \
    robot_bringup/launch/raumfahrt_basis.launch.py robot_bringup/config/nav2_raumfahrt.yaml \
    robot_bringup/config/nav2_einparken.yaml robot_bringup/config/nav2_annaeherung.yaml \
    robot_bringup/config/nav2_freikommen.yaml robot_bringup/config/kollisionsmonitor_annaeherung.yaml \
    robot_bringup/config/kollisionsmonitor_annaeherung_zurueck.yaml \
    mission_manager/behavior_trees/navigate_to_pose_raumfahrt_freikommen_einparken.xml; do
  cmp -s "$I/${d%%/*}/share/$d" "src/$d" && echo "gleich: $d" || echo "ANDERS: $d"
done
git rev-parse HEAD | tee "$SH_PR/k6x/head.txt"
```

Erwartet: `rc=0`; `25`; siebzehn Zeilen „gleich, im Release: …“, zehn Zeilen
„gleich: …“ und der Stand aus Schritt 1. Jede Abweichung, ein Build-Fehler oder
ein fehlendes Paket: nichts starten, berichten, Ende.

## Schritt 5 – Tests der geänderten Pakete unter Humble (nach dem Build)

**5a – Fahrtor und Regeln des Zurücksetzens** (Schutzteil, etwa 7 Minuten):

```bash
source ~/roboter_worktrees/k6x.env && cd "$SH_SRC" && N=src/robot_navigation/test && \
env -u CYCLONEDDS_URI ROS_DOMAIN_ID=229 ROS_LOCALHOST_ONLY=1 python3 -m pytest -q -p no:cacheprovider \
  $N/test_hwt_freigabe_raumfahrt.py $N/test_hwt601_gate_integration.py $N/test_hwt601_gate_source_callbacks.py \
  $N/test_hwt601_gate_pending_wheel.py $N/test_hwt_selbstheilung_tor.py $N/test_raumfahrt_ohne_nahbereich_tor.py \
  $N/test_umsehen_tor.py $N/test_umsehen_schritt_tor.py $N/test_referenz_stand_navigation.py \
  $N/test_nav_real_contract.py $N/test_monitor_kontur.py $N/test_freikommen_tor.py \
  $N/test_freikommen_annaeherung_tor.py $N/test_freikommen_gleichlauf.py $N/test_freikommen_spur.py \
  $N/test_freikommen_befund.py $N/test_freikommen_weg.py \
  2>&1 | tail -20 | cut -c1-300 | tee "$SH_PR/k6x/tests_a.txt"
```

Erwartet: keine Fehlschläge (in der Cloud unter Jazzy: 1157 bestanden, 1
übersprungen).

**5b – Knoten des Zurücksetzens, Türplaner, Einparken** (etwa 7 Minuten):

```bash
source ~/roboter_worktrees/k6x.env && cd "$SH_SRC" && N=src/robot_navigation/test && \
env -u CYCLONEDDS_URI ROS_DOMAIN_ID=229 ROS_LOCALHOST_ONLY=1 python3 -m pytest -q -p no:cacheprovider \
  $N/test_freikommen_knoten.py $N/test_freikommen_annaeherung_knoten.py $N/test_tuerweg.py \
  $N/test_tuerweg_planer.py $N/test_einparken.py $N/test_einparken_knoten.py $N/test_haltepunkt.py \
  $N/test_durchfahrt.py $N/test_laserbild.py \
  2>&1 | tail -20 | cut -c1-300 | tee "$SH_PR/k6x/tests_b.txt"
```

Erwartet: keine Fehlschläge (in der Cloud unter Jazzy: 494 bestanden).

**5c – Missionsdienst, Startverträge, Werkzeuge** (etwa 4 Minuten):

```bash
source ~/roboter_worktrees/k6x.env && cd "$SH_SRC" && M=src/mission_manager/test && B=src/robot_bringup/test && T=tools/kartierung && \
env -u CYCLONEDDS_URI ROS_DOMAIN_ID=229 ROS_LOCALHOST_ONLY=1 python3 -m pytest -q -p no:cacheprovider \
  $M/test_referenz_stand_missionsdienst.py $M/test_notaus_beendet_raumfahrt.py $M/test_weg_versperrt.py \
  $M/test_baum_einparken.py $M/test_baum_freikommen.py $M/test_freikommen_meldung.py \
  $M/test_weiterfahrt.py $M/test_weiterfahren_knoten.py $M/test_standort_meldungen.py \
  $B/test_raumfahrt_wiederfinden_contract.py $B/test_raumfahrt_launch_contract.py \
  $B/test_raumfahrt_kollisionsmonitor.py $B/test_raumfahrt_einparken_contract.py \
  $B/test_raumfahrt_annaeherung_contract.py $B/test_raumfahrt_freikommen_contract.py \
  $B/test_raumfahrt_selbst_contract.py $B/test_handkartierung_launch_contract.py \
  $T/test_raumfahrt_pruefen.py $T/test_raumfahrt_pruefen_einparken.py $T/test_raumfahrt_pruefen_annaeherung.py \
  $T/test_raumfahrt_pruefen_freikommen.py $T/test_raumfahrt_pruefen_selbst.py $T/test_raumauftrag.py \
  $T/test_einparken_start.py $T/test_annaeherung_start.py $T/test_freikommen_start.py $T/test_selbst_start.py \
  $T/test_tuer_messung.py \
  2>&1 | tail -20 | cut -c1-300 | tee "$SH_PR/k6x/tests_c.txt"
```

Erwartet: keine Fehlschläge (in der Cloud unter Jazzy: 1353 bestanden, 18
übersprungen). Die übrigen Tests (Selbstheilung, Standortsuche) liefen in K-6w;
ihr Code ist seither unverändert.

Schlägt in einem der drei Blöcke etwas fehl: Ausgabe ganz in den Bericht,
dann **denselben Block einmal wiederholen** (Dateiname mit `w` am Ende; einige
Tests hängen an der Rechenzeit). Schlägt beim zweiten Mal wieder etwas
fehl: auch diese Ausgabe ganz in den Bericht; **Ende der Sitzung**.

## Schritt 6 – Vorbereitung und Freigabe (Nachricht A)

**A:** „Heute prüfen wir die Küchentür: 30 Durchfahrten mit dem neuen
Türpaket, jede zählt.
**Neu ist:**
(1) Vor engen Türen parkt Amadeus ein, misst die Türmitte mit dem Laser und
lenkt gegen, wenn er in der Tür rutscht.
(2) Klemmt er an einer Tür (Küche, Labor oder Wohnzimmer), **setzt er nach etwa
zwei Sekunden von selbst gerade zurück**: ganz langsam (2 cm pro Sekunde),
höchstens 24 cm, und fährt dann etwas versetzt neu an. Die App schreibt dabei
‚Engstelle: Amadeus setzt kurz zurück‘. **Nach hinten sieht er nichts.**
(3) Steht jemand oder etwas in der Tür, wartet er.
Wie beim letzten Mal fährt er nach einem Halt von selbst weiter. Weiß er nicht,
wo er ist, dreht er sich von selbst oder fährt höchstens 30 cm vor, auch gleich
nach dem Start und ohne dass du tippst.
**Bitte vorher:**
1. Klebt das Gummiband auf der ganzen Breite der Küchenschwelle und über
   beiden Kanten, glatt und ohne lose Enden? Ohne Gummi fahren wir heute nicht.
2. Der Akku ist geladen, und **kein Ladekabel** steckt.
3. Amadeus in die **Mitte des Labors** schieben, Blick in den Raum, rundum
   mindestens 1 m frei, auch nichts Niedriges (Tasche, Kabel, Napf).
4. Die Türen von Labor, Wohnzimmer und Küche **ganz** öffnen und das Türblatt
   sichern (Keil oder Stopper, nicht im Durchgang). Nichts Niedriges auf dem
   Weg, und **einen halben Meter vor und hinter diesen drei Türen gar nichts**.
5. In der Wohnung ist außer dir niemand, auch kein Tier.
6. Den Not-Halt am Roboter **lösen** und einen Meter weggehen. Den
   **Funk-Not-Halt** in die Hand nehmen und dort behalten.
7. Die App öffnen (Reiter ‚Karte‘), das iPhone mit dem NOT-AUS griffbereit.
8. Bitte nur diesen einen Agenten am Jetson laufen lassen.
**Ablauf:** Zuerst ein Start ohne Antrieb, etwa 10 Minuten. Dann die Reihe in
drei oder vier Starts zu je etwa 40 Minuten, zusammen ungefähr zweieinhalb
Stunden. Pausen kannst du jederzeit machen, und wir können die Reihe auf zwei
Tage verteilen: Schreib dann ‚fertig für heute‘.
**Während der Fahrten:** mindestens einen Meter Abstand zu ihm und zu seinem
Weg, nie in einer Tür und **nie hinter ihm**, vor allem nicht, solange er vor
oder in einer Tür ist. Bleibt er stehen und die App zeigt eine laufende Fahrt,
lass ihn: Er kann jederzeit wieder losfahren.
**In einer Tür gewollt** sind wenige Zentimeter zur Zarge, kleine Schwenks und
langsames Zurücksetzen. **Sofort NOT-AUS**, wenn er etwas berührt, **nach
hinten** oder außerhalb einer Tür näher als eine Handbreit an etwas herankommt
oder dir etwas komisch vorkommt.
**Hast du einen Not-Halt gedrückt, lass ihn gedrückt, bis ich dir schreibe:**
Löst du ihn nach weniger als drei Sekunden, fährt er von selbst weiter. Bewegt er
sich, **während NOT-AUS oder Not-Halt gedrückt ist oder nachdem du ‚Fahrt
abbrechen‘ getippt hast**: sofort Funk-Not-Halt, dann mir ‚Stopp‘ schreiben.
Verliert die App die Verbindung, fährt er weiter; dann hilft nur der
Funk-Not-Halt oder der Not-Halt am Roboter. Nicht von Hand schieben, außer ich
schreibe es dir.
Wenn du die Fahrten so freigibst, schreib bitte **‚Fahrt freigegeben‘** und
**‚bereit‘**, sobald Amadeus steht. Das gilt für diese Sitzung, bis ich dir
‚Fertig für heute‘ schreibe.“

Ohne die ausdrückliche Antwort „Fahrt freigegeben“ (oder gleichbedeutend,
etwa „freigegeben“, „ja, fahren“): nichts mit Antrieb starten, einmal
nachfragen; bleibt sie aus: Ende der Sitzung. Schreibt er, dass das Gummi noch
nicht klebt: Ende der Sitzung mit diesem Grund. Weiter erst, wenn Christopher
„Fahrt freigegeben“ **und** „bereit“ geschrieben hat; fehlt „bereit“, darauf
warten.

**Dann die Freigabe festhalten** (seine Antwort wörtlich mit Uhrzeit in den
Bericht, das heutige Datum in die Überschrift):

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && python3 - <<'EOF'
import datetime, pathlib, sys
sys.path.insert(0, 'tools/kartierung')
import raumfahrt_pruefen as rf
p = pathlib.Path('docs/handkartierung/AUFTRAG.md')
kopf, rest = p.read_text(encoding='utf-8').split('\n', 1)
alt = '(mit Antrieb, Freigabe folgt vor Ort)'
assert kopf.endswith(alt), 'Überschrift anders als erwartet, nichts geändert'
kopf = kopf[:-len(alt)] + f'(mit Antrieb, freigegeben am {datetime.date.today():%d.%m.%Y})'
p.write_text(kopf + '\n' + rest, encoding='utf-8')
print('Antrieb laut Überschrift:', rf.auftrag_gruende(rf.auftrag_titel()) or 'frei')
EOF
git diff --stat
```

Erwartet: „Antrieb laut Überschrift: frei“ und genau eine geänderte Zeile in
`docs/handkartierung/AUFTRAG.md`. Etwas anderes: nicht fahren, Ende der Sitzung.
**Ab hier endet jeder Weg über Schritt 13.**

## Schritt 7 – Kurzprüfung ohne Antrieb mit allen Schaltern

Der neue Stand startet zuerst ohne Antrieb (nichts kann fahren). Das
Prüfwerkzeug liest dabei zum ersten Mal am Jetson einen Start mit Annäherung
und Zurücksetzen zusammen.

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6x.env
E="--wiederfinden selbst --heck-bestaetigt --bewegung-scharf --einparken --annaeherung --freikommen --sensorheilung --weiterfahren"
D="$SH_PR/k6x/ohne"; mkdir -p "$D"; K=wohnung/20261207T140133130753Z-2a35c5c2672e
python3 tools/kartierung/raumfahrt_pruefen.py --vor-start $E | tee "$D/vor_start.txt" | tail -n 14 | cut -c1-400; echo "rc=${PIPESTATUS[0]}"
nohup env --default-signal=INT bash tools/kartierung/start_raumfahrt.sh --steht-still $E \
  --fassung "$K" --log "$D/raumfahrt.log" > "$D/start.txt" 2>&1 < /dev/null &
echo $! > "$D/raumfahrt.pid"; cat "$D/raumfahrt.pid"; sleep 75
sed "s|$HOME|~|g" "$D/start.txt" | tail -n 28
grep -E "\[ERROR\]|Traceback" "$D/raumfahrt.log" | sed -E "s|$HOME|~|g; s/-?[0-9]+\.[0-9]+/#/g" | cut -c1-200 | head -n 10
m() { echo "Meldung $1: $(grep -c "$2" "$D/raumfahrt.log")"; }
m "Fahrtor heilt" 'Selbstheilung der Sensoren: Eine Unterbrechung'
m "Weiterfahren" 'Nach einem Halt geht eine Raumfahrt von selbst weiter'
m "kurze Schritte" 'KURZE SCHRITTE ZUR STANDORTSUCHE freigegeben'
m "Einparken-Knoten" 'Türweg bereit (einparken)'
m "Zurücksetzen im Start" 'Zurücksetzen an engen Türen (annaeherung und freikommen)'
m "Zurücksetzen-Knoten" 'FREIKOMMEN (Annaeherung)'
m "Zurücksetzen im Fahrtor" 'FREIKOMMEN freigegeben (allow_freikommen, freikommen_annaeherung)'
m "Kontur-Knoten" 'Kollisionsmonitor-Kontur auf /kollisionsmonitor_kontur'
m "zweiter Rechenweg" 'Created global planner plugin GridBasedVoll'
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --ohne-antrieb $E > "$D/zustand.txt" 2>&1; echo "rc=$?"
grep -E "^HWT-Prüfung|^Selbstheilung|^Weiterfahren|^Wiederfinden|^Lageprüfung|^Wächter|^Umsehen|^Hinweis|^Startplatz|^Absender|^Kollisionsmonitor|^Kontur|^Tempo|^Laserpunkte|^Fahrtor|^Umfahren|^Freikommen|^Einparken|^Unbekannte Knoten|^Raumfahrt möglich nach|^NICHT BEREIT|^BEREIT" "$D/zustand.txt" | cut -c1-600 | sed 's/; /\n    /g'
```

Erwartet:
- `vor_start.txt` endet mit „VOR DEM START: frei“ und nennt „Freikommen:
  verlangt (Klemmt Amadeus in einer engen Tür, …)“, „Einparken: verlangt“,
  „Annäherung: verlangt“, „Selbstheilung der Sensoren: verlangt“ und „Von
  selbst weiterfahren: verlangt“.
- keine Fehlerzeile; alle neun Meldungen je `1`.
- `zustand.txt`: „Kollisionsmonitor: Zustand active, … Rückhalt StopKontur am
  Gehäuse; gerade zurück frei, Kontur von monitor_kontur, er meldet sie dem
  Fahrtor …“; „Kontur, mit der der Kollisionsmonitor rechnet …: … Meldung(en),
  davon … mit der vollen“ mit zwei gleichen Zahlen über 0; „Freikommen:
  Rückfahrten 0 von 4 …“; „Laserpunkte in der gepolsterten Kontur
  (Annäherung): 0“, „1“ oder „2“ und als letzte Zeile „BEREIT (ohne Antrieb)“.

Ist es nicht BEREIT, bis zu viermal im Abstand von 30 s **nur die letzten
zwei Befehle** (mit den ersten drei Zeilen des Blocks davor) wiederholen, mit
`zustand_b.txt` … `zustand_e.txt`: Mit `selbst` sucht Amadeus auch ohne
Antrieb weiter; kurze Bewegungen lehnt er dabei ab oder bricht sie ab, weil
die Räder nicht drehen (erwartet).

**7b – Last messen** (2 Minuten, ohne Eingriff, Frage 7):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6x.env; D="$SH_PR/k6x/ohne"
top -b -d 10 -n 13 -w 200 > "$D/top.txt"; echo "Last: $(cut -d' ' -f1-3 /proc/loadavg)"
awk '/^top/ { n++ } n > 1 && $1 ~ /^[0-9]+$/ { s[$12] += $9 } END { for (k in s) printf "%6.1f %% %s\n", s[k] / (n - 1), k }' "$D/top.txt" | sort -rn | head -n 24 | tee "$D/last.txt"
```

Dann den Start beenden wie in Schritt 11 (erster Block, mit
`D="$SH_PR/k6x/ohne"`, ohne Nachricht E).

- **„NICHT BEREIT“** (auch nach den Wiederholungen), **eine Fehlerzeile oder
  ein Traceback**, **eine Meldung ungleich 1** oder **`vor_start.txt` nicht
  „frei“**: Gründe wörtlich in den Bericht, Start beenden. War der Grund einer,
  der laut Regeln kein Abbruch ist, dazu **H** (HWT-Prüfung) oder **V** (alle
  anderen). Dann Schritt 7 einmal ganz wiederholen (mit
  `D="$SH_PR/k6x/ohne2"`); geht es auch dann nicht: **Ende der Sitzung**.
- **BEREIT und „Nichts läuft.“:** an Christopher **N:** „Ohne Antrieb ist alles
  in Ordnung. Ich starte jetzt mit Antrieb. Amadeus bitte nicht bewegen und
  keine Fahrt antippen, bis ich ‚alles bereit‘ schreibe. **Er kann sich gleich
  nach dem Start von selbst drehen oder ein kurzes Stück vorfahren.** Ist noch
  alles frei um ihn, kein Kabel steckt, und du stehst einen Meter weg, nicht
  hinter ihm? Dann schreib ‚bereit‘.“ Nach „bereit“ Schritt 8.

## Schritt 8 – Start mit Antrieb

Jeder Start bekommt einen neuen Ordner (`S1`, dann `S2` …); gibt es ihn schon,
bricht der Block ab:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6x.env; D="$SH_PR/k6x/S1"
mkdir "$D" || { echo "ORDNER ${D##*/} NICHT NEU – nichts gestartet"; exit 1; }
E="--wiederfinden selbst --heck-bestaetigt --bewegung-scharf --einparken --annaeherung --freikommen --sensorheilung --weiterfahren"; echo "Schalter: '$E'"
K=wohnung/20261207T140133130753Z-2a35c5c2672e
python3 tools/kartierung/raumfahrt_pruefen.py --vor-start $E > "$D/vor_start.txt" 2>&1; echo "rc=$?"; tail -n 1 "$D/vor_start.txt" | cut -c1-600
nohup env --default-signal=INT bash tools/kartierung/start_raumfahrt.sh --steht-still --antrieb $E \
  --fassung "$K" --log "$D/raumfahrt.log" > "$D/start.txt" 2>&1 < /dev/null &
echo $! > "$D/raumfahrt.pid"; cat "$D/raumfahrt.pid"; sleep 60
sed "s|$HOME|~|g" "$D/start.txt" | tail -n 30
grep -E "\[ERROR\]|Traceback" "$D/raumfahrt.log" | sed -E "s|$HOME|~|g; s/-?[0-9]+\.[0-9]+/#/g" | cut -c1-200 | head -n 10
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --antrieb $E > "$D/zustand1.txt" 2>&1; echo "rc=$?"
grep -E "^HWT-Prüfung|^HWT-Verlauf|^Selbstheilung|^Von selbst|^Weiterfahren|^Wächter|^Umsehen|^Hinweis|^Startplatz|^Räume:|Fahrziel|^Kollisionsmonitor|^Kontur|^Tempo|^Laserpunkte|^Fahrbefehle /cmd_vel|^Fahrtor|^Freikommen|^Einparken|^Unbekannte Knoten|^NICHT BEREIT|^BEREIT" "$D/zustand1.txt" | cut -c1-600 | sed 's/; /\n    /g'
```

Steht „NICHT NEU“ da: die nächste freie Nummer nehmen.

Erwartet:
- `vor_start.txt`: letzte Zeile „VOR DEM START: frei“.
- `start.txt`: „Start Raumfahrt MIT Antrieb …“, die Zeilen zu allen Schaltern
  aus `E` und die Warnung, dass sich Amadeus gleich nach dem Start von selbst
  bewegt.
- keine Fehlerzeile.
- `zustand1.txt`: „HWT-Prüfung: bereit (raw_sources_ready)“, „Selbstheilung
  der Sensoren: … wie verlangt“, „Von selbst weiterfahren: … wie verlangt“, die
  Zeilen „Kollisionsmonitor“, „Kontur“ und „Freikommen“ wie in Schritt 7,
  „Fahrbefehle /cmd_vel: Sender collision_monitor; Empfänger base_hardware,
  freikommen, mission_manager, tuerweg_planer“ (die letzten drei lesen nur
  mit) und als letzte Zeile „BEREIT (mit Antrieb)“.

Sonst:
- **`start.txt` endet mit „VOR DEM START: NICHT FREI – …“:** Es läuft
  nichts. Gründe in den Bericht, Ende der Sitzung.
- **„NICHT BEREIT“ mit einem Grund, der laut Regeln kein Abbruch ist:** alle
  20 s wiederholen (die Zeilen `python3 …` und `grep …` mit `zustand1b.txt`,
  `zustand1c.txt` …), höchstens 4 Minuten (Amadeus sucht sich selbst). Bleibt es
  dabei, die Zeilen wörtlich in den Bericht (bei der HWT-Prüfung auch
  „HWT-Prüfung“, „HWT-Verlauf“ und „Selbstheilung“) und **neuer Start**: mit
  **H** bei der HWT-Prüfung, sonst mit **V**. Zweimal hintereinander derselbe
  Grund: Ende der Sitzung.
- **„NICHT BEREIT“ mit einem anderen Grund** (auch beim zweiten Lesen), eine
  Fehlerzeile oder ein Traceback: nicht fahren, die Zeilen wörtlich in den
  Bericht, **ein** neuer Start mit **N2**; geht es auch dann nicht: Ende der
  Sitzung.

## Schritt 9 – Aufzeichnung, Beobachtung, bereit?

Aufzeichnung (höchstens 3000 s) und Beobachtung laufen bis zum Ende des Starts
im Hintergrund:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6x.env; D="$SH_PR/k6x/S1"
P="$(cat "$D/raumfahrt.pid")"
if tr '\0' ' ' < "/proc/$P/cmdline" 2>/dev/null | grep -q 'launch .*raumfahrt.launch.py'; then
  nohup python3 tools/kartierung/raumfahrt_messung.py aufzeichnen --ausgabe "$D/aufz" \
    --hoechstens 3000 --solange-pid "$P" > "$D/aufz.txt" 2>&1 < /dev/null &
  echo $! > "$D/aufz.pid"; echo "Aufzeichnung PID $(cat "$D/aufz.pid")"; date +%T | tee "$D/aufz_beginn.txt"
else
  echo "PID $P ist nicht der Start – keine Aufzeichnung"
fi
for i in $(seq 40); do grep -q "^Nach 10 s:" "$D/aufz.txt" 2>/dev/null && break; sleep 2; done
grep -v "^\[" "$D/aufz.txt" | sed "s|$HOME|~|g"
export D P
nohup bash -c 'for i in $(seq 1 60); do [ -d "/proc/$P" ] || break; python3 tools/kartierung/raumauftrag.py --beobachten 120 > "$D/beob$i.txt" 2>&1 < /dev/null; done' > "$D/beob_schleife.txt" 2>&1 < /dev/null &
echo $! > "$D/beob.pid"; sleep 10
grep -v "Fahrbefehle je s" "$D/beob1.txt"; grep "Fahrbefehle je s" "$D/beob1.txt" | tail -n 1
E="--wiederfinden selbst --heck-bestaetigt --bewegung-scharf --einparken --annaeherung --freikommen --sensorheilung --weiterfahren"
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --antrieb $E > "$D/zustand2.txt" 2>&1; echo "rc=$?"
grep -E "^Räume:|Fahrziel|^Raumfahrt möglich nach|^HWT-Verlauf|^Kontur|^NICHT BEREIT|^BEREIT" "$D/zustand2.txt" | cut -c1-400 | sed 's/; /\n    /g'
```

Erwartet: „Aufzeichnung gestartet: Knoten raumfahrt_messung_aufzeichnung,
PID …, 19 Themen, höchstens 3000 s“, dann „Nach 10 s: … von 19 Themen mit
Sender“ (fehlen dürfen dort nur Themen in der Klammer „(erst bei einer Fahrt:
…)“); eine Sekundenzeile mit „Empfänger /cmd_vel: 1 (base_hardware);
mitlesend: …“ (darin freikommen, mission_manager, tuerweg_planer und die
Aufzeichnung); „Raumfahrt möglich nach: …“ mit Küche, Wohnzimmer, Flur und
Labor; als letzte Zeile „BEREIT (mit Antrieb)“. **Das Wohnzimmer heißt in der
Karte und in der App „Wihnzimmer“** (so angelegt); es ist derselbe Raum.

- „PID … ist nicht der Start“, keine Zeile „Aufzeichnung gestartet“, nach
  80 s keine Zeile „Nach 10 s: …“, ein Traceback in `aufz.txt`, oder fehlen
  dort andere Themen: keine Fahrt, Gründe in den Bericht, einmal neuer Start;
  beim zweiten Mal Ende der Sitzung.
- Steht hinter „Empfänger /cmd_vel:“ eine andere Zahl als 1 oder ein anderer
  Name als `base_hardware`: keine Fahrt, berichten, Ende der Sitzung.
- Nennt eine Raumzeile von Küche, Wohnzimmer, Flur oder Labor „… – zu eng“,
  „NICHT im eigenen Raum“, „Fahrziel ungültig“ oder „kein Fahrziel“:
  Christopher die Zeile wörtlich schreiben; er setzt es in der App neu.
- „NICHT BEREIT“: nur die letzten zwei Befehle wiederholen und weiter wie unter
  „Sonst“ in Schritt 8.

Mit BEREIT: beim ersten Start der Sitzung Nachricht **C**, sonst „Es geht weiter,
alles bereit. Als Nächstes: … (Raum), Durchfahrt Nr. ….“

## Schritt 10 – Die Reihe

**C:** „Alles bereit. Tippe jetzt immer den nächsten Raum aus dieser Liste an:
**Küche, Wohnzimmer, Küche, Flur, Küche, Labor**, dann von vorn, fünf Runden
lang. Tippe erst, wenn die Leiste das Ende der vorigen Fahrt zeigt; wann, bestimmst
du. Bleibt er stehen, lass ihn: Er soll von selbst weiterkommen, auch durch
Zurücksetzen. Bleib dabei an der Seite, nie hinter ihm. Schreib mir kurz, wenn
an der Küchentür etwas auffällt: ob er rutscht, wie weit er zurücksetzt, ob er
hängen bleibt. Kommt eine Fahrt nicht an, tippe noch nichts und schreib mir,
**wo er steht** und was die App zeigt. ‚Pause‘ und ‚fertig für heute‘ gehen
jederzeit.“

**Leseblock** (etwa alle 60 s, `Z` je Lesung neu: `lesen1`, `lesen2` …;
zwischen zwei Lesungen mit `sleep 60` in einem eigenen Aufruf warten, nach
einer Nachricht von Christopher sofort):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6x.env; D="$SH_PR/k6x/S1"; Z=lesen1
E="--wiederfinden selbst --heck-bestaetigt --bewegung-scharf --einparken --annaeherung --freikommen --sensorheilung --weiterfahren"
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --antrieb $E > "$D/$Z.txt" 2>&1; echo "rc=$?"
grep -E "^Wiederfinden \(|^HWT-Verlauf|^Weiterfahren|^Freikommen|^Kontur|^Hinweis|^Startplatz|^Laserpunkte in der gepolsterten Kontur|^Unbekannte Knoten|^Mission:|^NICHT BEREIT|^BEREIT" "$D/$Z.txt" | cut -c1-500 | sed 's/; /\n    /g'
Q=$(cat "$D/aufz.pid"); [ -d "/proc/$Q" ] && echo "Aufzeichnung läuft seit $(cat "$D/aufz_beginn.txt")" || echo "AUFZEICHNUNG LÄUFT NICHT"
echo "Traceback $(grep -c Traceback "$D/aufz.txt")"
grep -H -E "Fahrt zu '|lehnt ab|ERGEBNIS: (Mission|Raumfahrt)" /dev/null $(ls "$D"/beob[0-9]*.txt | sort -V) | sed "s|^$D/||" | tail -n 4 | cut -c1-240
L="$D/raumfahrt.log"; n() { grep -c "$1" "$L"; }
echo "Tür: eingeparkt $(n 'Einparken: Etappe bis zum Parkpunkt'), gerade $(n 'Einparken: Etappe gerade durch die Tür bis dahinter'), klemmt $(n 'Einparken: klemmt in der engen Tür'), Rückfahrten $(grep -E "Freikommen Anfrage [0-9]+: " "$L" | grep -vc ", 0\.00 m zurueck") (davon ganz $(n ': zurueckgesetzt, ')), wartet vor der Tür $(n 'Einparken: wartet, kein Weg'), Weg des Planers $(n 'Einparken: Weg des Planers')"
grep -E "Freikommen Anfrage [0-9]+: " "$L" | tail -n 3 | sed -E 's/^.*\[freikommen\]: //' | cut -c1-140
echo "Halte: Sensoren $(n 'Sensorpruefung haelt an'), Fahrtor ohne Kontur $(n 'Fahrtor zu: Der Kollisionsmonitor'), Motoren stumm $(n 'Motoren haben laenger als'), Standort entzogen $(n 'Wiederfinden: Freigabe entzogen'), eigene Bewegungen $(grep -c -E 'Umsehen-Fenster [0-9]+ beginnt' "$L")"
echo "Fahrt: wartet $(n 'Raumfahrt wartet im Stand'), geht weiter $(n 'Raumfahrt geht von selbst weiter'), collision ahead $(n 'collision ahead'); Last $(cut -d' ' -f1-3 /proc/loadavg); $(date +%T)"
[ -f "$SH_PR/k6x/reihe.txt" ] && awk -F';' '$6 == "geschafft" { g++ } $6 != "geschafft" { f++ } END { printf "Reihe: %d gezählt, %d geschafft, %d nicht\n", NR, g, f }' "$SH_PR/k6x/reihe.txt"
```

**Nach jeder Fahrt** („ERGEBNIS: …“ oder Christophers Nachricht) zählt, wo sie
endete („So läuft die Reihe“):

| Die Fahrt endete | Zeile in | Dann |
|---|---|---|
| hinter der Küchentür, auch wenn er das Raumziel danach nicht erreichte | `reihe.txt`, `geschafft` | nichts; steht er im falschen Raum: Zwischenfahrt |
| an der Küchentür, nicht hindurch | `reihe.txt`, `nicht` | nach der sechsten: Ende der Sitzung; sonst neuer Start mit **K** und **K2** |
| bevor er an der Küchentür war | `ohne_wertung.txt`, der Grund | „Diese Fahrt zählt nicht (…). Bitte noch einmal **…** antippen.“; nach der dritten hintereinander: Ende der Sitzung |

Ist unklar, wo er steht, Christopher fragen: „War Amadeus ganz durch die
Küchentür?“ Bei `nicht` die Zeilen „Tür: …“, „Freikommen …“ und „Laserpunkte in
der gepolsterten Kontur …“ der letzten Lesung und Christophers Nachricht
wörtlich in den Bericht.

Felder einer Zeile: Nummer; Start; von; nach; Uhrzeit; `geschafft` oder `nicht`
(in `ohne_wertung.txt` der Grund); Rückfahrten in dieser Fahrt; Bemerkung (ohne
Semikolon):

```bash
source ~/roboter_worktrees/k6x.env; F="$SH_PR/k6x/reihe.txt"
echo "1;S1;Labor;Küche;$(date +%T);geschafft;0;" >> "$F"
tail -n 3 "$F"; awk -F';' '$6 == "geschafft" { g++ } $6 != "geschafft" { f++ } END { printf "Reihe: %d gezählt, %d geschafft, %d nicht\n", NR, g, f }' "$F"
```

**Zwischenfahrt:** „Amadeus steht jetzt in … (Raum). Bitte zuerst **…** antippen,
das zählt nicht mit. Danach **…**.“

**R – nach der ersten eigenen Rückfahrt der ganzen Reihe** (der Leseblock zeigt
zum ersten Mal „Rückfahrten 1“, auch eine abgebrochene), sobald die Fahrt zu Ende
ist: „Amadeus ist eben zum ersten Mal von selbst rückwärts gefahren, laut Rädern
… cm. Bitte tippe noch nichts und schreib mir: Fuhr er gerade zurück? Blieb
hinter ihm mindestens eine Handbreit frei? Hat etwas gewackelt?“ Auf die Antwort
warten.
- Gerade, genug Platz, nicht stark gewackelt: „Danke, es geht weiter. Als
  Nächstes: …“ (hing er dabei an der Küchentür: weiter nach der Tabelle).
- Schief, hinten knapper als eine Handbreit, etwas berührt oder stark
  gewackelt: keine weitere Fahrt, Ende der Sitzung.

Regeln in diesem Schritt:
- **X1/X2, Berührung, „Stopp“, Anhalten durch Christopher, hartes Anhalten,
  Gummi, Aufzeichnung, „NICHT BEREIT“:** siehe Regeln oben.
- **Eine Fahrt wartet, klemmt oder er setzt zurück:** nichts tun, nichts
  schreiben. Sie endet von selbst spätestens 3 Minuten nach dem letzten
  Fortschritt.
- **40 Minuten nach dem Beginn der Aufzeichnung** (sie endet nach 3000 s): die
  laufende Fahrt abwarten, dann neuer Start.
- **Er steht nach einer Fahrt woanders fest** (drei Lesungen hintereinander ohne
  laufende Mission mit „Laserpunkte in der gepolsterten Kontur“ 3 oder mehr,
  nicht an der Küchentür): neuer Start mit **V**.
- **Standort fehlt:** Er sucht sich selbst und dreht sich dabei (gewollt).
  Zeigen vier Lesungen hintereinander ohne laufende Mission „NICHT BEREIT“ mit
  einem Grund zum Wiederfinden, zur Lageprüfung, zum Wächter oder „Startplatz zu
  eng (…)“: neuer Start mit **V**.
- **Sensoren gesperrt:** Steht in „HWT-Verlauf“ hinter „verriegelt“ in zwei
  Lesungen hintereinander etwas anderes als „nein“: die Zeile wörtlich in den
  Bericht, das Ende der Mission abwarten (höchstens 5 Minuten, sonst X2), dann
  neuer Start mit **H**.
- **„Pause“:** nichts tun, weiter lesen. Dauert sie über die 40 Minuten hinaus:
  wie dort.
- **„fertig für heute“ oder ein Fall aus „Wann Schluss ist“:** das Ende der
  Mission abwarten (höchstens 5 Minuten, sonst X2), dann Ende der Sitzung.
- Sonst keine Nachricht an Christopher.

## Schritt 11 – Ende eines Starts

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6x.env; D="$SH_PR/k6x/S1"
P=$(cat "$D/raumfahrt.pid")
if tr '\0' ' ' < "/proc/$P/cmdline" 2>/dev/null | grep -q 'launch .*raumfahrt.launch.py'; then
  kill -INT "$P"; echo "SIGINT an $P"
else
  echo "PID $P ist nicht der Start – kein Signal"
fi
sleep 30
python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft | tee "$D/ende.txt"; echo "laeuft=${PIPESTATUS[0]}"
for s in SIGTERM SIGKILL; do echo "$s: $(grep -c "escalating to '$s'" "$D/raumfahrt.log")"; done | tee -a "$D/ende.txt"
echo "Traceback: $(grep -c Traceback "$D/raumfahrt.log")  ERROR: $(grep -c '\[ERROR\]' "$D/raumfahrt.log")" | tee -a "$D/ende.txt"
grep -E "\[ERROR\]" "$D/raumfahrt.log" | sed -E "s|$HOME|~|g; s/-?[0-9]+\.[0-9]+/#/g; s/\[[0-9]+\]//g" | cut -c1-160 | sort | uniq -c | head -n 12
grep -E "^\[[a-z_]+-[0-9]+\]" "$D/raumfahrt.log" | grep -A 40 "Traceback" | sed -E "s|$HOME|~|g; s/-?[0-9]+\.[0-9]+/#/g" | cut -c1-200 | head -n 45 | tee "$D/traceback.txt"
```

Erwartet: „SIGINT an …“, danach „Nichts läuft.“ Läuft noch etwas: kein
weiteres Signal; `--laeuft` alle 15 s wiederholen, bis 90 s nach dem
SIGINT. Ist es das Ende der Sitzung, nach „Nichts läuft.“ gleich **E** (oder
**F**).

**Bleibt nach 90 s etwas übrig:** sofort an Christopher „Bitte jetzt den Not-Halt
am Roboter drücken und gedrückt lassen. Hier läuft noch etwas, das ich nicht
beenden kann.“ Nichts mehr starten; Schritt 13, Bericht, Ende.

Aufzeichnung und Beobachtung enden von selbst; kein Signal an sie (nach
Schritt 7 entfällt dieser Block):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6x.env; D="$SH_PR/k6x/S1"
for w in aufz beob; do Q=$(cat "$D/$w.pid" 2>/dev/null)
  if [ -z "$Q" ]; then echo "$w: nicht gestartet"; else
    for i in $(seq 90); do [ -d "/proc/$Q" ] || break; sleep 2; done
    [ -d "/proc/$Q" ] && echo "$w: LÄUFT NOCH" || echo "$w: beendet"; fi; done
grep -v "^\[" "$D/aufz.txt" 2>/dev/null | sed "s|$HOME|~|g" | tail -n 1
```

Erwartet: „aufz: beendet“, „beob: beendet“ und als letzte Zeile „Aufzeichnung
beendet: …; metadata da, …“. „LÄUFT NOCH“: kein Signal, den Block noch einmal;
bleibt es dabei: berichten, diese Aufzeichnung **nicht** auswerten. Erst nach
„beendet“ den nächsten Start (Schritt 8).

## Schritt 12 – Auswertungen (nach dem letzten Start der Sitzung)

**Nacheinander, nie zwei zugleich.** Zuerst alle Türen über alle Starts:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6x.env; A="$SH_PR/k6x"
ls -d "$A"/S*/aufz/metadata.yaml 2>/dev/null | sort -V | xargs -n1 dirname > "$A/liste.txt"; wc -l < "$A/liste.txt"
nohup python3 tools/kartierung/tuer_messung.py $(cat "$A/liste.txt") --json "$A/tueren.json" > "$A/tueren_roh.txt" 2>&1 < /dev/null &
echo $! > "$A/tueren.pid"; echo "Messung PID $(cat "$A/tueren.pid")"; du -sh "$A"/S*/aufz | sed "s|$HOME|~|g"
```

```bash
source ~/roboter_worktrees/k6x.env; A="$SH_PR/k6x"; Q=$(cat "$A/tueren.pid")
for i in $(seq 270); do [ -d "/proc/$Q" ] || break; sleep 2; done
[ -d "/proc/$Q" ] && echo "MESSUNG LÄUFT NOCH" || echo "fertig"
grep -v "^\[" "$A/tueren_roh.txt" | sed "s|$HOME|~|g" > "$A/tueren.txt"; grep -E "^Zusammen|FEHLER|Traceback" "$A/tueren.txt" | cut -c1-900
```

Dann je Start mit Aufzeichnung (`D` ersetzen) die ganze Auswertung:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6x.env; D="$SH_PR/k6x/S1"
nohup python3 tools/kartierung/raumfahrt_messung.py auswerten "$D/aufz" --json "$D/messung.json" \
  > "$D/messung_roh.txt" 2>&1 < /dev/null &
echo $! > "$D/messung.pid"; echo "Auswertung PID $(cat "$D/messung.pid")"
```

```bash
source ~/roboter_worktrees/k6x.env; D="$SH_PR/k6x/S1"
Q=$(cat "$D/messung.pid"); for i in $(seq 270); do [ -d "/proc/$Q" ] || break; sleep 2; done
if [ -d "/proc/$Q" ]; then echo "AUSWERTUNG LÄUFT NOCH"; else
  grep -v "^\[" "$D/messung_roh.txt" | sed "s|$HOME|~|g" > "$D/messung.txt"; head -n 3 "$D/messung.txt" | cut -c1-300
  grep -E "^FEHLER|^Traceback" "$D/messung.txt" | cut -c1-600; fi
```

„LÄUFT NOCH“: den zweiten Block bis zu viermal wiederholen. Steht „FEHLER in
der Auswertung …“ oder ein Traceback da: so in den Bericht, nicht wiederholen,
weiter mit der nächsten.

**Zähler je Start** (nur aus dem Protokoll des Starts):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6x.env
for D in $(ls -d "$SH_PR"/k6x/S* | sort -V); do G="$D/raumfahrt.log"; [ -f "$G" ] || continue
  echo "== ${D##*/}"
  for t in 'Einparken: Etappe bis zum Parkpunkt' 'Einparken: Etappe gerade durch die Tür bis dahinter' \
      'auf der Linie (laser' 'auf der Linie (gemerkt' 'auf der Linie (karte' 'auf der Linie (geradeaus' \
      'Einparken: klemmt in der engen Tür' ': zurueckgesetzt, ' 'Einparken: wartet, kein Weg' \
      'Einparken: Weg des Planers' 'Fahrtor zu: Der Kollisionsmonitor' \
      'GridBased failed to generate a valid path' 'GridBasedVoll failed to generate a valid path' \
      'Sensorpruefung haelt an' 'Motoren haben laenger als' \
      'Raumfahrt wartet im Stand' 'Raumfahrt geht von selbst weiter' 'Raumfahrt geht nicht von selbst weiter' \
      'Robot to approach' 'Robot to stop due to' 'collision ahead' 'Control loop missed its desired rate' \
      'Bewegung ohne Befehl erkannt' 'Wiederfinden: Freigabe entzogen' 'Wiederfinden: Standort wiedergefunden' \
      'Wiederfinden: braucht Hilfe' 'Standort im Stand nachgerueckt'; do
    echo "$(grep -cF "$t" "$G") $t"; done
  echo "$(grep -E "Freikommen Anfrage [0-9]+: " "$G" | grep -vc ", 0\.00 m zurueck") Rückfahrten insgesamt (auch abgebrochene)"
  echo "-- Zurücksetzen:"; grep -E "Freikommen Anfrage [0-9]+: " "$G" | sed -E 's/^.*\[freikommen\]: //' | cut -c1-140 | sort | uniq -c | sort -rn | head -n 30
  echo "-- Klemmen:"; grep "Einparken: klemmt in der engen Tür" "$G" | sed -E 's/^.*\[tuerweg_planer\]: //' | cut -c1-160 | head -n 20
  echo "-- Gründe der Sensorhalte:"; grep -oE "Sensorpruefung haelt an: [a-z_0-9]+" "$G" | sort | uniq -c | sort -rn | head -n 6
done | tee "$SH_PR/k6x/zaehler.txt"
```

**Zeiten je Start** (Sekunden seit dem Beginn der Aufzeichnung):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6x.env; D="$SH_PR/k6x/S1"
B=$(sed -n 's/^ *"beginn": \([0-9]*\).*/\1/p' "$D/aufz-aufzeichnung.json" | head -n 1); echo "Beginn der Aufzeichnung: $(date -d "@$B" +%T)"
grep -E '\] \[(mission_manager|tuerweg_planer|freikommen|cmd_vel_mission_gate)\]: (Auftrag empfangen|Einparken: (Etappe|klemmt|wartet|Weg des)|Freikommen(:| Anfrage)|Fahrtor zu|Sensorpruefung haelt an|Raumfahrt (wartet|geht))' "$D/raumfahrt.log" \
  | sed -E "s/^.*\] \[([0-9]{10})\.[0-9]+\] \[([a-z_]+)\]: (.*)\$/\1 \3/; s/, [0-9]+ Wegpunkte//; s/'room_id': '[^']*'//" \
  | awk -v b="$B" '$1 ~ /^[0-9]+$/ { t = $1; $1 = ""; printf "%+d s:%s\n", t - b, $0 }' | cut -c1-200 | tee "$D/zeiten.txt" | tail -n 5
```

## Schritt 13 – Sperre wieder schließen

Immer am Ende der Sitzung, gleich wie sie endete. Zuerst nur ansehen:

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git status --short; git diff --stat; git diff | grep "^[+-]#" | grep -o "^.\|(mit Antrieb, .*"
```

Erwartet: nichts (Schritt 6 lief nicht) oder genau `M
docs/handkartierung/AUFTRAG.md` mit einer Zeile weg und einer dazu, beide die
Überschrift. Etwas anderes: nichts zurücknehmen, berichten. Sonst die eigene
Änderung aus Schritt 6 zurücknehmen:

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git checkout -- docs/handkartierung/AUFTRAG.md && git status --short; head -n 1 docs/handkartierung/AUFTRAG.md
```

Erwartet: `git status` leer und die Überschrift wieder mit „(mit Antrieb,
Freigabe folgt vor Ort)“. Damit lehnt das Startskript jeden Start mit Antrieb
wieder ab.

## Bericht

Datei `~/handkartierung_bericht_k6x.md` (bei Fortsetzung an einem anderen Tag
weiterschreiben), ohne Kartenbilder, Scans, Koordinaten und Adressen, Pfade mit
`~`, nur Zahlen und Texte der Werkzeuge:

1. Kurzfassung (höchstens 15 Zeilen), zuerst: **wie viele Durchfahrten
   gezählt, wie viele geschafft**, je Richtung und Startraum; dann Stand (HEAD),
   STAMP, Build-Dauer, Testzahlen (bei Fehlschlägen die Ausgabe ganz);
   Christophers Antwort auf A wörtlich mit Datum und Uhrzeit.
2. `reihe.txt` und `ohne_wertung.txt` ganz, als Tabellen.
3. `alt/tueren.txt` ganz (Frage 2).
4. Schritt 7: die Meldungen, **`zustand.txt` ganz**, `last.txt`; fuhr nichts:
   warum.
5. Je Start: letzte Zeilen von `start.txt`, **`zustand1*.txt` und
   `zustand2*.txt` ganz**, `aufz.txt` (ohne Zeilen, die mit `[` beginnen), alle
   Nachrichten von Christopher wörtlich mit Uhrzeit, der Grund für jeden neuen
   Start, Schritt 11; aus den Lesungen nur die, in denen er klemmte, wartete
   oder „NICHT BEREIT“ war.
6. **`tueren.txt` ganz**, je Start **`messung.txt` und `zeiten.txt` ganz**,
   `zaehler.txt` ganz.
7. Antworten auf die Fragen 1 bis 7, **jeweils nur mit den Zahlen der
   Werkzeuge** (keine eigene Deutung der Ursache, kein Vorschlag für Werte).
   Zu Frage 3 dazu, ob die Tabelle und „hindurch“ in `tueren.txt` (Türen unter
   0,72 m) zusammenpassen. Zu Frage 5 die Zeilen „Zusammen, Türen unter 0,72 m“
   von heute und aus `alt/tueren.txt` nebeneinander.
8. Alles, was nicht lief oder abwich; welche Nachrichten (F, V, R, N2, H, K, K2,
   M, X1, X2, Rückfragen) gesendet wurden und warum.

Die Aufzeichnungen bleiben am Jetson liegen; nicht löschen, nicht kopieren.

## Fortsetzung (nächste Sitzung, am selben oder an einem anderen Tag)

Steht in der Überschrift der Arbeitskopie noch ein Datum
(`head -n 1 ~/roboter_worktrees/selbstheilung-v2/docs/handkartierung/AUFTRAG.md`):
zuerst Schritt 13. Dann Schritt 0 (die Zeilen „GIBT ES SCHON“ sind jetzt
richtig), Schritt 1 und:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6x.env
B=$(cat "$SH_PR/k6x/head.txt") && git cat-file -e "$B^{commit}" && echo "geändert seit dem Build: $(git diff --name-only "$B" HEAD -- src/ | wc -l)" || echo "STAND DES BUILDS UNBEKANNT"
cat "$SH_PR/k6x/reihe.txt"; ls -d "$SH_PR"/k6x/S* | xargs -n1 basename | tr '\n' ' '
```

Bei `0` gilt der Build weiter: Schritte 2 bis 5 entfallen. Bei einer anderen
Zahl oder „UNBEKANNT“: nicht fahren, berichten, Ende. Dann **neu fragen**
(Nachricht A, davor der Satz „Wir machen bei Durchfahrt Nr. … weiter, bisher …
von … geschafft.“), **neue Freigabe mit dem heutigen Datum** (Schritt 6),
Schritt 7 mit einem neuen Ordner (`D="$SH_PR/k6x/ohne_b"`), dann Schritt 8 mit
dem nächsten freien Ordner `S…` und in der Liste an der Stelle weiter, an der
`reihe.txt` aufhört. R entfällt, wenn sie schon beantwortet ist.

## Ende

Kein Commit, kein Push. An Christopher zuletzt nur: „K-6x: … von …
Durchfahrten geschafft. Der Bericht liegt unter
~/handkartierung_bericht_k6x.md.“ (ohne Fahrt: „K-6x fertig, Bericht unter
~/handkartierung_bericht_k6x.md.“)

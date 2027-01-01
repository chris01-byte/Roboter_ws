# Aktueller Auftrag der Handkartierung: K-6y – Vier Verbesserungen vom 24.12.2026: neuer Build, Prüfung im Stand, dann zwölf Fahrten durch die Küchentür (mit Antrieb, Freigabe folgt vor Ort) – ausgeführt am 31.12.2026 (zwei von zwölf gezählten Fahrten, dann von Christopher beendet), archiviert

**Christopher nennt diese Sitzung K-7.** In der Überschrift steht K-6y, weil das
Startskript nur Aufträge der Stufe K-6 mit Antrieb fahren lässt. Ordner, Umgebung
und Bericht heißen `k7`.

**Diese Überschrift hält den Antrieb gesperrt.** Das Startskript lehnt jeden Start
mit Antrieb ab, solange an ihrem Ende kein Datum einer Freigabe steht. Der Agent trägt
es erst direkt vor einem Start mit Antrieb ein (Schritt 7), und nur, wenn Christopher in
dieser Sitzung „Fahrt freigegeben“ geschrieben hat. Gleich nach dem Ende jedes Starts nimmt
er es wieder heraus (Schritt 11). Das ist die einzige Änderung an einer Datei des
Repositorys, die dieser Auftrag erlaubt.

**Festgehalten am 25.12.2026.** Christopher (wörtlich): „Schreibe mir den Prompt für
K-7 für den lokalen Agenten“. Am selben Tag, bevor etwas gestartet war: „Amadeus kann
jetzt doch in die Küche fahren, da ich mit dem Gummi eine kleine Rampe über die Schwelle
gebaut habe. Dazu müsstest du den Auftrag etwas umändern, bevor ich ihn starte.“
(KONZEPT 10.50). Damit ist das Einfrieren (KONZEPT 10.47) für diesen
einen Auftrag aufgehoben: bauen, prüfen, fahren, nichts am Code ändern. **Eine Fahrt
ist damit noch nicht freigegeben:** Das tut Christopher vor Ort auf Nachricht A,
wörtlich mit Datum und Uhrzeit in den Bericht. Rahmen bleiben die Entscheidungen 10.6
(präparierte Wohnung, keine Nahbereichssensoren), 10.7 (bei Verbindungsabriss nicht
anhalten), 10.11 (nur der Laser), 10.12, 10.14 (allgemein bleiben), 10.15 (rückwärts
nur, wo er eben gefahren ist), 10.18, 10.21, 10.24 (Schlafzimmer bleibt außen vor),
10.42, 10.44, 10.45 (Zählregel) und 10.48. Er läuft auf dem **Jetson**, **mit neuem
Build** (Release `k7-<STAMP>` mit `k7.env`; ältere Releases bleiben liegen).

**Jede Fahrt führt durch die Küchentür, über die neue Rampe.** In K-6x kamen die kleinen
Stützräder nicht über das Gummi auf der Schwelle, und Christopher hob Amadeus jedes Mal an.
Ob er mit der Rampe allein hinüberkommt, weiß noch niemand: Zuerst rollt Christopher ihn von
Hand darüber (Nachricht **P**), dann fährt er. **Angehoben, geschoben oder angefasst wird er
bei laufendem Start nicht;** eine Durchfahrt zählt nur, wenn er sie allein schafft. Bad und
Schlafzimmer bleiben außen vor.

**Neu gegenüber K-6x** (KONZEPT 10.48, 2.53; geprüft nur in der Simulation):

1. **Türen von 0,72 bis 0,80 m (hier Labor und Wohnzimmer):** Ging das Einparken von
   seinem Planungsort aus nicht, sieht er unterwegs alle 30 cm neu nach, statt mit dem
   normalen Regler bis vor die Tür zu fahren. Das ist selten; vielleicht kommt es heute
   nicht vor.
2. **Zurücksetzen** an engen Türen beginnt erst, wenn der letzte Fahrbefehl ausgelaufen
   ist. Vorher konnte es gleich am Anfang mit „anlauf“ abbrechen.
3. **Die Prüfung vor dem Start** nennt Programme, die nebenher viel Rechenzeit
   brauchen. Sie sperrt deswegen nie. **Der Agent beendet keins davon.**

Alles andere ist wie in K-6x, auch die Schalter. **Für Christopher heißt das:** Nach
einem Halt fährt Amadeus von selbst weiter. Kennt er seinen Standort nicht, dreht er
sich von selbst oder fährt höchstens 30 cm vor, auch gleich nach dem Start. Klemmt er
an der Tür von Küche, Labor oder Wohnzimmer, setzt er **von selbst bis zu 24 cm gerade
zurück, und nach hinten sieht er nichts**.

**Eine Regel für jeden Halt durch einen Menschen:** Nach NOT-AUS in der App, „Fahrt
abbrechen“ oder einem Not-Halt am Gerät von mehr als 3 s bewegt sich **nichts von
selbst, bis ein neuer Raumauftrag läuft**. **Ein kürzerer Not-Halt zählt als
Aussetzer:** Gleich nach dem Lösen fährt er von selbst weiter. Darum bleibt ein
gedrückter Not-Halt gedrückt, bis der Agent etwas anderes schreibt.

**Fragen dieses Auftrags** (beantwortet die Ausgabe der Werkzeuge mit Zahlen, nicht der
Agent durch Deuten):
1. Läuft der neue Stand unter Humble: Tests, Start ohne und mit Antrieb, „BEREIT“?
2. Wie viele der zwölf Fahrten kommen an, ohne Hilfe und ohne Berührung, und wie lange
   dauert jede?
3. **Küchentür: Wie viele Durchfahrten schafft er allein**, hinein und hinaus, und wie viele
   davon mit Zurücksetzen?
4. Rampe: Wie weit rutscht er an der Schwelle zur Seite, und wie viel Weg zählen die Räder
   dort zu viel? (K-6v und K-6w ohne Gummi: seitlich im Mittel 2,2 cm, Räder höchstens 49 cm
   zu viel; K-6x mit Gummi und Anheben: 4,9 cm und 67 cm.)
5. Wie oft ging das Einparken vor einer Tür zuerst nicht („Ankunft am Parkpunkt nicht
   frei“ oder „kein Platz zum Drehen davor“), und parkte er danach doch noch ein?
6. Setzte er zurück, und endete eine Rückfahrt mit „anlauf“ (erwartet: nie)?
7. Was brauchte nebenher Rechenzeit, und wie hoch war die Last?
8. Wie lange braucht ein Richtungswechsel am Rad (K-6x: Median 0,45 s)?

| | |
|---|---|
| Plan | [KONZEPT.md](KONZEPT.md) 2.52, 2.53, 10.45 bis 10.50, [STATUS.md](STATUS.md), MASTERPLAN §11. Abweichung von §9.1 (eine Verhaltensänderung je Realtest): zwei seltene Änderungen zusammen, weil Christopher K-7 als ein Paket entschieden hat; im Protokoll sind sie getrennt zu erkennen |
| Istbasis | Branch `claude/blissful-pasteur-s1eivj`, mindestens der Commit, der diesen Auftrag enthält; gegenüber dem Build von K-6x (`45d8e82`) ist nur das Paket `robot_navigation` geändert. Am Jetson: Release `k6x-20261224_1111` mit `k6x.env` (bleibt unverändert, Vorlage für `k7.env`); Karte `wohnung/20261207T140133130753Z-2a35c5c2672e`; Fahrziele wie in K-6x |
| Erwartetes Ergebnis | Bericht `~/handkartierung_bericht_k7.md` mit der Tabelle der Fahrten, der ganzen Ausgabe der Auswertungen und den Antworten auf die Fragen 1 bis 8 |
| Nicht-Ziele | keine Änderung an Code, Parametern oder vorhandenen env-Dateien und Releases (einzige Ausnahme: das Datum in der Überschrift); kein Start mit Antrieb mit anderen Schaltern als unten; keine Fahrt in Bad oder Schlafzimmer; kein Kollisionstest, niemand stellt sich in den Weg; kein `ros2 topic pub`, kein `ros2 topic echo`, kein `ros2 param set`, kein `ros2 action send_goal`, kein `ros2 bag`; Aufzeichnungen nicht kopieren, nicht hochladen, nicht ansehen (nur `auswerten` und `tuer_messung.py`); keine Bewertung „bestanden“ |
| Rückfall | Neu am Jetson: das Release `k7-<STAMP>` (darin `pruefung/k7/` mit Aufzeichnungen), `k7.env` und der Bericht; löschen genügt. `k6x.env` lädt den Stand vorher. Halt jederzeit: Funk-Not-Halt, Not-Halt am Roboter, NOT-AUS der App |
| Bereich und Bedingungen | **Mit Antrieb, erst nach Christophers „Fahrt freigegeben“ auf Nachricht A, nur für diese Sitzung** (LAB-1 deckt diese Fahrt nicht). **Bereich:** Raumfahrten zu Küche, Wohnzimmer, Flur und Labor der gebundenen Karte (präparierte Wohnung, 10.6), ausgelöst nur von Christopher in der App. Dazu bewegt sich Amadeus von selbst wie oben beschrieben. Tempo: höchstens 0,12 m/s, durch die Türen 0,05 m/s, rückwärts 0,02 m/s, eigene Schritte 0,05 m/s, Drehen dabei 0,15 rad/s. **Bedingungen:** in der Wohnung niemand außer Christopher, auch kein Tier; die Türen von Küche, Labor und Wohnzimmer ganz offen und das Türblatt gesichert; **die Rampe von Hand geprüft und fest** („Rampe gut“); nichts Niedriges im Weg und im Umkreis von 1 m um Amadeus; einen halben Meter vor und hinter diesen Türen außer der Rampe gar nichts; **kein Ladekabel eingesteckt**; Christopher mindestens einen Meter von Amadeus und von seinem Weg, **nie hinter ihm**, nie in einer Tür; Funk-Not-Halt in der Hand (ohne ihn fährt nichts) und NOT-AUS der App griffbereit; den Not-Halt am Roboter erst lösen, wenn alles frei ist. Von Hand bewegt wird Amadeus nur, wenn kein Start läuft, mit gedrücktem Not-Halt (Nachrichten P und V, Regel „Rampe“) |

## So laufen die Fahrten

**Zwölf Fahrten, zweimal dieselbe Runde.** Jede Fahrt führt genau einmal durch die
Küchentür, sechsmal hinein und sechsmal hinaus; die Türen von Labor und Wohnzimmer kommen
je viermal vor:

| Fahrt | 1 / 7 | 2 / 8 | 3 / 9 | 4 / 10 | 5 / 11 | 6 / 12 |
|---|---|---|---|---|---|---|
| Christopher tippt | Küche | Wohnzimmer | Küche | Flur | Küche | Labor |
| Amadeus kommt aus | Labor | Küche | Wohnzimmer | Küche | Flur | Küche |

**Welcher Raum als Nächstes kommt, richtet sich nach Amadeus' Platz:** von draußen immer
**Küche**; aus der Küche der Reihe nach **Wohnzimmer, Flur, Labor**, dann wieder Wohnzimmer.
Wurde aus der Küche ein anderer Raum getippt, kommt der ausgelassene beim nächsten Mal aus der
Küche dran. In K-6x war dreimal Flur statt des Raums der Liste getippt; darum nennt der Agent
nach jeder Fahrt den nächsten Raum, und Christopher wartet darauf.

In der Simulation kamen alle zwölf Fahrten in einem Start an; das dauerte 38 Minuten.
**Das Wohnzimmer heißt in der Karte und in der App „Wihnzimmer“** (so angelegt); es
ist derselbe Raum. Christopher bestimmt, wann er tippt und wann Pause ist.

Je Fahrt eine Zeile in `fahrten.txt` (Schritt 9) mit zwei Ergebnissen. **Hilfe** heißt dabei
und überall unten: Christopher hat Amadeus angefasst, geschoben oder angehoben.

| Die Fahrt | heißt |
|---|---|
| `an` | angekommen, ohne Hilfe |
| `hilfe` | angekommen, irgendwo mit Hilfe |
| `nicht` | nicht angekommen, gleich warum, auch nach Hilfe, einem Halt oder „Fahrt abbrechen“ |
| `ohne` | zählt nicht zu den zwölf: Sie sollte gar nicht durch die Küchentür führen (falscher Raum getippt), oder Christopher brach sie in der App ab, bevor Amadeus an der Küchentür war |

| Die Küchentür | heißt |
|---|---|
| `durch` | ganz hindurch, dort ohne Hilfe; eigenes Zurücksetzen, Warten und mehrere Anläufe sind erlaubt |
| `hilfe` | hindurch, aber dort mit Hilfe |
| `nein` | Er war dort (darin, auf der Rampe oder höchstens etwa einen Meter davor) und kam in dieser Fahrt nicht hindurch |
| `-` | Er war gar nicht dort, oder die Fahrt zählt nicht (`ohne`) |

Was nach der Küchentür geschieht, ändert ihr Ergebnis nicht mehr.

**Schluss ist** nach der zwölften Fahrt, wenn Christopher nicht weiterfahren mag, spätestens
nach Fahrt 30; nach der dritten Fahrt `nicht` (zusammengezählt); bei Berührung oder einem Fall
der Regeln unten; oder wenn er „fertig für heute“ schreibt. Nach der zwölften geht dieselbe
Runde einfach weiter. Die Durchfahrten sind der Anfang der neuen Reihe von 30 (KONZEPT 10.45:
ab 28 ohne Hilfe ist die Tür erledigt). Eine Fortsetzung an einem anderen Tag gibt es in
diesem Auftrag nicht.

## Regeln

- **Diese Begriffe heißen unten immer dasselbe:**
  - **Ende der Sitzung:** Läuft ein Start, Schritt 10. Dann Nachricht **E** (ist in dieser
    Sitzung noch nichts gefahren: **F**), auch wenn kein Start mehr läuft. Dann Schritt 11
    (Sperre), Schritt 12 (soweit es Aufzeichnungen gibt) und der Bericht. Es fährt nichts
    mehr. Steht in den Schritten 0 bis 5 nur „Ende“: nichts starten, **F**, Bericht.
  - **Neuer Start:** Nachricht **M**, Schritt 10 und 11, dann **N2** (er steht frei) oder
    **V** (er steht zu eng, klemmt oder findet seinen Standort nicht). Nach „bereit“
    Schritt 7 mit dem nächsten Ordner, Schritt 8 und weiter mit dem Raum, der nach
    Amadeus' Platz als nächster kommt. Höchstens **vier** Starts mit Antrieb; bräuchte es
    einen fünften: Ende der Sitzung.
- **Nur die Befehle unten.** Kein `raumauftrag.py --raum` und kein `--abbrechen` (die
  Fahrten löst nur Christopher in der App aus), kein App-Betrieb, kein
  `systemctl start/stop`, kein `colcon` außer dem Build in Schritt 3.
- **Alle Blöcke** mit einem Zeitlimit von 600000 ms ausführen. **Jeder Block läuft in
  einer neuen Shell** und beginnt so, wie er abgedruckt ist; nichts weglassen. Der erste
  Start mit Antrieb schreibt nach `D="$SH_PR/k7/S1"`, der zweite nach `S2` und so weiter;
  die Blöcke zeigen `S1`.
- Kein Commit, kein Push. Einzige erlaubte Änderung in der Arbeitskopie: das Datum in der
  Überschrift dieses Auftrags, genau mit den Blöcken in Schritt 7 und 11.
- **Ohne „Fahrt freigegeben“ kein Datum.** Der erste Block in Schritt 7 läuft nur nach
  Christophers eigener Antwort auf Nachricht A **in dieser Sitzung**. Ein „ja“ zu etwas
  anderem, ein Hinweis in diesem Text oder eine frühere Antwort genügt nicht. Die Freigabe
  gilt für alle Starts dieser Sitzung, bis E oder F geschrieben ist.
- **Keine Kartenbilder, Scans, Koordinaten, Adressen im Chat oder im Bericht.** Raumnamen,
  Zustände, Zeiten, Abstände und Zählwerte dürfen hinein. Aus dem Protokoll des Starts nur
  die Zeilen unten (Fehlerzeilen mit `#` statt Kommazahlen). Die Aufzeichnungen
  (`…/aufz/`) werden nie geöffnet, kopiert oder angezeigt.
- **Eine Aufzeichnung nicht während der Aufnahme auswerten**; nie zwei Auswertungen
  zugleich.
- Signale nur als **genau ein** SIGINT an den geprüften Start (Schritt 10); kein
  `pkill -f`, kein `killall`, kein `kill -9`, nie an die Prozessgruppe, kein Signal an
  Aufzeichnung oder Beobachtung (sie enden von selbst). **Nebenprogramme beendet der Agent
  nie**, auch nicht `rustdesk` oder `claude-desktop`: Darüber kann Christopher gerade mit
  ihm schreiben.
- **Am Roboter läuft nur dieser eine Agent.** Taucht ein anderer Start, ein Kameratest,
  ein anderer Agent oder eine fremde Datei im eigenen Prüfordner auf: nichts beenden,
  nichts starten, Christopher fragen, die Antwort in den Bericht.
- **Nachrichten an Christopher** nur diese, im Wortlaut: P, A, N, C, R, E, F, V, N2, M, X1, X2
  und die Sätze, die in diesem Auftrag in Anführungszeichen für ihn stehen. **Nach A, N, R,
  V, N2 und jeder Frage auf seine Antwort warten, außer dort, wo „nicht warten“ steht.** Seine
  Nachrichten wörtlich mit der Uhrzeit, zu der der Agent sie liest (`date +%T`), in den
  Bericht.
- **Abbruch-Nachrichten** (danach sofort, ohne auf Antwort zu warten, Ende der Sitzung):
  - **X1:** „Bitte sofort den Funk-Not-Halt oder den Not-Halt am Roboter drücken und
    gedrückt lassen.“ – wenn Christopher meldet, dass Amadeus **nach einem NOT-AUS, einem
    gedrückten Not-Halt oder „Fahrt abbrechen“ losfährt, sich dreht, vor- oder
    zurückfährt**, bevor er einen neuen Raum angetippt hat; wenn er **rückwärts fährt, wo
    keine Tür ist, ohne laufende Fahrt, schneller als im Kriechtempo oder weiter als etwa
    30 cm am Stück**; wenn er sich ohne Auftrag weiter als etwa einen halben Meter am Stück
    bewegt oder nicht aufhört, sich zu drehen; oder wenn die App „keine Verbindung“ zeigt
    und laut Beobachtung noch eine Mission läuft. Kurze Drehungen und Schritte vorwärts
    ohne Auftrag sind gewollt, solange die App keinen bestätigten Standort zeigt.
  - **X2:** „Bitte sofort den NOT-AUS in der App drücken.“ – wenn ein Werkzeug etwas
    Unerwartetes zum Antrieb meldet und Amadeus fährt.
  - **Schreibt Christopher „Stopp“** oder meldet er eine **Berührung**: keine Nachricht
    (bei Berührung mit noch fahrendem Amadeus X1), sofort Ende der Sitzung. **Berührung**
    heißt hier überall: Amadeus stößt irgendwo an. Räder an Rampe oder Schwelle zählen nicht,
    und fasst Christopher ihn an, ist das Hilfe.
- **Hilfe:** Nennt Christopher den Grund nicht, fragen: „Hing ein Rad an der Rampe?“ Wenn ja:
  Regel „Rampe“, **auch wenn die Fahrt ankam**. Sonst fragen: „Stimmt der Punkt in der App noch
  mit seinem Platz überein?“ Bei „ja“ und einer Lesung „BEREIT“: „Danke, es geht weiter. Als
  Nächstes bitte **…** antippen.“ Sonst neuer Start mit **V**.
- **Rampe:** Zu richten ist sie, wenn sie sich bewegt, löst, wellt oder an einem Rad hängt; wenn
  die Räder sich dort eine Minute lang drehen, ohne dass er vorankommt; wenn eine Fahrt `nicht`
  endet, weil ein Rad an ihr hing; oder wenn Christopher ihm half, weil ein Rad an ihr hing.
  Hängt er nur kurz, nichts tun. **Beim ersten Mal:** „Bitte den Funk-Not-Halt drücken und
  gedrückt lassen, falls noch nicht geschehen, und **noch nicht hingehen**.“, Schritt 10 und 11,
  dann: „Jetzt bitte auch den Not-Halt am Roboter drücken und die Rampe richten. Schieb Amadeus
  danach zweimal in die Küche und zweimal hinaus, ohne ihn anzuheben, und lass ihn in der Mitte
  des nächsten freien Raums stehen. Klappt das, schreib ‚Rampe gut‘ und in welchem Raum er
  steht, sonst ‚fertig für heute‘.“ Nach „Rampe gut“ Nachricht **N2** und weiter wie bei „Neuer
  Start“ nach „bereit“. **Beim zweiten Mal in dieser Sitzung:** Ende der Sitzung.
- **Bad oder Schlafzimmer angetippt** (Leseblock: „Fahrt zu 'Bad'“ oder entsprechend): sofort
  „Bitte ‚Fahrt abbrechen‘ tippen, dorthin fahren wir heute nicht.“ Ergebnis immer `ohne`.
- **Hält Christopher ihn mit NOT-AUS oder einem Not-Halt von sich aus an** (ein „Fahrt
  abbrechen“ in der App gehört nicht dazu): Lief eine Fahrt, ist sie `nicht` (Zeile
  eintragen). Schritt 10 und 11, der Halt bleibt gedrückt. Hat er den Grund nicht schon
  geschrieben, fragen: „Warum hast du angehalten?“ Dann je nach Grund:
  - Berührung, „Stopp“ oder starkes Wackeln: Ende der Sitzung.
  - Rampe: Regel „Rampe“ ab „Jetzt bitte auch …“, beim zweiten Mal Ende der Sitzung.
  - Etwas anderes: „Soll es weitergehen?“ Bei „ja“ weiter wie bei „Neuer Start“ mit **N2** oder
    **V**, sonst Ende der Sitzung.
- **Während des Starts und der Fahrten hält nur Christopher Amadeus an.** Die Prüfungen
  des Agenten sind Sperren vor dem nächsten Schritt und Gründe für X1/X2.
- **Erwartet und kein Abbruch:** „Kurzer Aussetzer …“, „Weg versperrt: Amadeus wartet …“
  und danach selbst weiterfahren; „Amadeus kommt gerade nicht weiter …“; das Ende einer
  Fahrt nach 3 min ohne Fortschritt; Drehen auf der Stelle vor den Türen, langsames
  Hindurchfahren mit wenigen Zentimetern zur Zarge; in der Küchentür kleine Schwenks und
  mehrere Anläufe, in der Simulation einmal knapp eine Minute lang; **vor oder in einer Tür
  „Engstelle: Amadeus setzt kurz zurück (…)“, etwa 13 Sekunden langsam gerade zurück, danach
  ein neuer Anlauf**; Drehungen und kurze Schritte vorwärts zur Standortsuche; **vor der
  Wohnzimmertür etwa eine halbe Minute Warten**, weil er dort etwas sieht, das nicht zur
  Karte gehört (so in der Simulation, danach fuhr er von selbst weiter).
- **„NICHT BEREIT“:** Es zählt der **erste** Grund der Zeile.
  - **Kein Abbruch**, während einer Fahrt und dazwischen: ein Grund zum Wiederfinden, zur
    Lageprüfung, zum Wächter oder zur HWT-Prüfung, „Startplatz zu eng (…)“, „…
    Laserpunkte in der gepolsterten Kontur …“, „Amadeus sieht sich selbst …“, „NOT-AUS
    aktiv“ (dann gilt die Regel zum Anhalten).
  - **Jeder andere Grund** (etwa Fahrbefehlskette, Kollisionsmonitor oder seine Kontur,
    Fahrtor, Freikommen, Einparken, Absender, unbekannte Knoten): sofort noch einmal
    lesen. Steht wieder so ein Grund vorn: Ende der Sitzung; läuft dabei eine Mission,
    vorher **X2**.
- **Hartes Anhalten:** Meldet Christopher, dass der Aufbau beim Anhalten, beim Zurücksetzen oder
  auf der Rampe **stark** nickt oder schwankt, oder dass beim Anhalten ein Rad abhebt: keine
  weitere Fahrt, Ende der Sitzung.
- **Punkt falsch:** Schreibt Christopher, dass der Punkt in der App nach einem
  Wiederfinden nicht stimmt: keine weitere Fahrt, Ende der Sitzung.
- **Aufzeichnung:** Zeigt das Lesen „AUFZEICHNUNG LÄUFT NICHT“ oder „Traceback“ größer als
  0: das Ende der laufenden Fahrt abwarten, dann neuer Start. Endet sie nicht in 5 Minuten:
  X2.

**P** (gleich nach Schritt 0, nicht warten): „Ich baue und prüfe jetzt etwa 25 Minuten, dabei
bewegt sich nichts. Bitte prüf in der Zeit die Rampe an der Küchenschwelle: Not-Halt am
Roboter drücken, dann Amadeus langsam **dreimal in die Küche und dreimal wieder hinaus**
schieben, mitten durch die Tür und **ohne ihn anzuheben**. Achte darauf, dass kein Stützrad
hängen bleibt, dass die Rampe über die ganze Türbreite geht und danach noch fest liegt, und
dass die Küchentür damit ganz aufgeht. Such dir dabei je einen Platz in der Küche und davor,
von dem du die Rampe später siehst: mindestens einen Meter neben seinem Weg, nicht in einer
Tür. Klappt es jedes Mal, stell ihn in die Mitte des Labors und schreib mir ‚Rampe gut‘. Wenn
nicht, bitte zuerst nachbessern und noch einmal prüfen; ich warte so lange.“

**M:** „Bitte keine weitere Fahrt antippen und **noch nicht hingehen**; ich beende jetzt den
Start und schreibe dir gleich, was zu tun ist.“

**N2:** „Ich starte Amadeus neu, das dauert etwa sechs Minuten. Bitte prüfe: Rundum ist
1 m frei, auch nichts Niedriges, kein Ladekabel steckt, der Not-Halt am Roboter, der
Funk-Not-Halt und der NOT-AUS in der App sind gelöst, und du stehst einen Meter weg, nicht
hinter ihm. Dann schreib ‚bereit‘. Er kann sich nach dem Start wieder von selbst drehen
oder ein kurzes Stück vorfahren. Bitte erst tippen, wenn ich ‚Es geht weiter‘ schreibe.“

**V:** „Amadeus kommt an dieser Stelle nicht weiter. Bitte den Not-Halt am Roboter drücken,
Amadeus in die Mitte des nächsten freien Raums schieben (Küche, Labor, Wohnzimmer oder Flur,
rundum möglichst 1 m frei; hängt er an der Küchentür, **ganz hindurch auf die Seite, auf die
er wollte**), alle Halte wieder lösen, einen Meter weggehen, nicht hinter ihn, und ‚bereit‘
und den Raum schreiben. Er kann sich nach dem Start von selbst drehen oder ein kurzes Stück
vorfahren. Bitte erst tippen, wenn ich ‚Es geht weiter‘ schreibe. Willst du lieber aufhören,
schreib ‚fertig für heute‘.“

**E:** „Fertig für heute, danke. (Nach einem Abbruch hier ein Satz mit dem Grund.) Bitte
jetzt den Not-Halt am Roboter drücken. **Für die Auswertung brauche ich noch zwei Antworten:**
Bei welchen Fahrten hast du Amadeus angefasst, geschoben oder angehoben, auch nur kurz an der
Rampe? Schreib mir die Nummern oder ‚keine‘. Und liegt die Rampe noch fest? Den Bericht bekommst
du nach der Auswertung.“ Darunter die Fahrten als Liste (Nummer, von, nach). Nicht auf die
Antwort warten. Kommt sie bis zum Bericht, die Zeilen in `fahrten.txt` berichtigen (Befehle in
Schritt 9); sonst steht in der Kurzfassung und in der letzten Nachricht „Hilfe nicht bestätigt“.

**F:** „Heute fährt Amadeus nicht: … (ein Satz mit dem Grund, Einzelheiten im Bericht).“
Steht er schon bereit (nach Schritt 5), dazu: „Bitte den Not-Halt am Roboter drücken.“

## Schritt 0 – Bestand

```bash
date -Iseconds
cd ~/roboter_worktrees/selbstheilung-v2
python3 tools/kartierung/roboterknoten.py; echo "exit=$?"
V=~/.local/share/amadeus/releases
ls -d "$V/k6x-20261224_1111" ~/roboter_worktrees/k6x.env \
  "$V/ap06-20261010T070231Z/native-install/behaviortree_cpp/share/behaviortree_cpp/cmake" 2>&1 | sed "s|$HOME|~|g"
for p in ~/roboter_worktrees/k7.env "$V"/k7-*; do
  [ -e "$p" ] && echo "GIBT ES SCHON: $p" | sed "s|$HOME|~|g"; done
df -B1G --output=avail ~ | tail -n 1; free -m | sed -n 2p; nproc
git status --short
```

Erwartet: „Keine Amadeus-Knoten aktiv.“ (exit=0); alle drei Pfade vorhanden; keine Zeile
„GIBT ES SCHON“; mindestens **10** GB frei; `git status` gibt nichts aus.

- Läuft ein Robotik-Stack oder die Kamera: nichts beenden, berichten, Ende. Der
  Maßband-Test der OAK (S-2, Linie `ki_sehen`) läuft nie gleichzeitig mit diesem Auftrag;
  welcher zuerst kommt, entscheidet Christopher.
- Fehlt ein Pfad, steht eine Zeile „GIBT ES SCHON“ da, oder zeigt `git status` etwas:
  berichten, Christopher fragen, ohne seine Antwort nichts bauen, nichts starten.
- Weniger als 10 GB frei: berichten, Ende.
- **Alles wie erwartet: Nachricht P** an Christopher, dann ohne zu warten weiter mit Schritt 1.

## Schritt 1 – Stand holen

Bis zum `git pull` liegt in der Arbeitskopie ein älterer Stand. Darum diesen Auftrag
zuerst aus dem geholten Stand lesen, ohne die Arbeitskopie zu ändern:

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git fetch origin claude/blissful-pasteur-s1eivj && git show origin/claude/blissful-pasteur-s1eivj:docs/handkartierung/AUFTRAG.md > /tmp/auftrag_k7.md && head -n 1 /tmp/auftrag_k7.md
```

Erwartet: die Überschrift dieses Auftrags (K-6y). Scheitert `git fetch` an der
Namensauflösung, den Block einmal nach 30 s wiederholen. Dann:

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git status --short && git pull --ff-only && git rev-parse HEAD
head -n 1 docs/handkartierung/AUFTRAG.md
echo "Pakete seit dem Build von K-6x: $(git diff --name-only 45d8e82 HEAD -- src/ | cut -d/ -f2 | sort -u | tr '\n' ' ')"
grep -c "^NACHSEHEN_WEG_M = 0.30" src/robot_navigation/robot_navigation/einparken.py
grep -c "def _nachsehen_faellig" src/robot_navigation/robot_navigation/tuerweg_planer.py
grep -c "^RUHE_NACH_BEFEHL_S = 0.4" src/robot_navigation/robot_navigation/freikommen.py
grep -c "^def nebenprogramme(" tools/kartierung/raumfahrt_pruefen.py
python3 -c "
import sys; sys.path.insert(0, 'tools/kartierung')
import raumfahrt_pruefen as rf
print('Antrieb laut Überschrift:', rf.auftrag_gruende(rf.auftrag_titel()) or 'frei')"
```

Erwartet: `git status` leer, `pull` ohne Fehler, die Überschrift dieses Auftrags, „Pakete
seit dem Build von K-6x: robot_navigation“, dann viermal `1` und „Antrieb laut Überschrift:
['der Auftrag ist nicht freigegeben …“ (die Sperre ist zu, das ist richtig so). Jede
Abweichung: nichts bauen, nichts starten, berichten, Ende.

## Schritt 2 – Neues Release anlegen

```bash
STAMP=$(date +%Y%m%d_%H%M); R=~/.local/share/amadeus/releases/k7-$STAMP; echo "STAMP=$STAMP"
[ ! -e "$R" ] && [ ! -e ~/roboter_worktrees/k7.env ] && mkdir -p "$R/pruefung/k7" && \
  sed "s|^export SH_REL=.*|export SH_REL=\$HOME/.local/share/amadeus/releases/k7-$STAMP|" \
    ~/roboter_worktrees/k6x.env > ~/roboter_worktrees/k7.env && echo angelegt
```

Prüfen:

```bash
source ~/roboter_worktrees/k7.env; echo "rc=$?"; echo "$SH_SRC $SH_REL $SH_PR" | sed "s|$HOME|~|g"
printenv AMENT_PREFIX_PATH | tr ':' '\n' | grep -c "roboter_ws/install"
diff ~/roboter_worktrees/k6x.env ~/roboter_worktrees/k7.env; ls -d "$SH_PR/k7" | sed "s|$HOME|~|g"
```

Erwartet: „angelegt“; `rc=0`; `SH_SRC` ist `~/roboter_worktrees/selbstheilung-v2`, `SH_REL`
und `SH_PR` liegen unter `k7-<STAMP>`; Zähler `0`; `diff` zeigt genau die eine Zeile mit
`SH_REL`; der Ordner `…/pruefung/k7` ist da. Fehlt etwas davon: nichts bauen, berichten,
Ende.

## Schritt 3 – Build

Wie in K-6x, dieselben 14 Pakete, etwa 3 Minuten:

```bash
source ~/roboter_worktrees/k7.env && cd "$SH_SRC" && \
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
  2>&1 | tee "$SH_PR/k7/build.log" | tail -25; echo "rc=${PIPESTATUS[0]} dauer_s=$SECONDS"
```

Danach prüfen, dass der Install diesem Stand entspricht:

```bash
source ~/roboter_worktrees/k7.env; I="$SH_REL/product-install"; cd "$SH_SRC"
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
git rev-parse HEAD | tee "$SH_PR/k7/head.txt"
```

Erwartet: `rc=0`; `25`; siebzehn Zeilen „gleich, im Release: …“, zehn Zeilen „gleich: …“
und der Stand aus Schritt 1. Jede Abweichung, ein Build-Fehler oder ein fehlendes Paket:
nichts starten, berichten, Ende.

## Schritt 4 – Tests unter Humble (nach dem Build)

**4a – Fahrtor und Regeln des Zurücksetzens** (Schutzteil, etwa 6 Minuten):

```bash
source ~/roboter_worktrees/k7.env && cd "$SH_SRC" && N=src/robot_navigation/test && \
env -u CYCLONEDDS_URI ROS_DOMAIN_ID=229 ROS_LOCALHOST_ONLY=1 python3 -m pytest -q -p no:cacheprovider \
  $N/test_freikommen_tor.py $N/test_freikommen_annaeherung_tor.py $N/test_freikommen_gleichlauf.py \
  $N/test_freikommen_spur.py $N/test_freikommen_befund.py $N/test_umsehen_tor.py \
  $N/test_hwt_selbstheilung_tor.py $N/test_raumfahrt_ohne_nahbereich_tor.py $N/test_monitor_kontur.py \
  2>&1 | tail -20 | cut -c1-300 | tee "$SH_PR/k7/tests_a.txt"
```

Erwartet: keine Fehlschläge (in der Cloud unter Jazzy: 821 bestanden, 1 übersprungen).

**4b – Knoten des Zurücksetzens, Türplaner, Einparken** (etwa 5 Minuten):

```bash
source ~/roboter_worktrees/k7.env && cd "$SH_SRC" && N=src/robot_navigation/test && \
env -u CYCLONEDDS_URI ROS_DOMAIN_ID=229 ROS_LOCALHOST_ONLY=1 python3 -m pytest -q -p no:cacheprovider \
  $N/test_freikommen_knoten.py $N/test_freikommen_annaeherung_knoten.py \
  $N/test_freikommen_annaeherung_zusammen.py $N/test_tuerweg.py $N/test_tuerweg_planer.py \
  $N/test_einparken.py $N/test_einparken_knoten.py $N/test_haltepunkt.py $N/test_durchfahrt.py \
  $N/test_laserbild.py \
  2>&1 | tail -20 | cut -c1-300 | tee "$SH_PR/k7/tests_b.txt"
```

Erwartet: keine Fehlschläge (in der Cloud unter Jazzy: 512 bestanden).

**4c – Startverträge und Werkzeuge** (etwa 3 Minuten):

```bash
source ~/roboter_worktrees/k7.env && cd "$SH_SRC" && B=src/robot_bringup/test && T=tools/kartierung && \
env -u CYCLONEDDS_URI ROS_DOMAIN_ID=229 ROS_LOCALHOST_ONLY=1 python3 -m pytest -q -p no:cacheprovider \
  $B/test_raumfahrt_wiederfinden_contract.py $B/test_raumfahrt_launch_contract.py \
  $B/test_raumfahrt_kollisionsmonitor.py $B/test_raumfahrt_einparken_contract.py \
  $B/test_raumfahrt_annaeherung_contract.py $B/test_raumfahrt_freikommen_contract.py \
  $B/test_raumfahrt_selbst_contract.py $T/test_raumfahrt_pruefen.py \
  $T/test_raumfahrt_pruefen_einparken.py $T/test_raumfahrt_pruefen_annaeherung.py \
  $T/test_raumfahrt_pruefen_freikommen.py $T/test_raumfahrt_pruefen_selbst.py $T/test_raumauftrag.py \
  $T/test_einparken_start.py $T/test_annaeherung_start.py $T/test_freikommen_start.py \
  $T/test_selbst_start.py $T/test_raumfahrt_messung_teilc.py $T/test_antriebsmodell.py \
  $T/test_tuer_messung.py \
  2>&1 | tail -20 | cut -c1-300 | tee "$SH_PR/k7/tests_c.txt"
```

Erwartet: keine Fehlschläge (in der Cloud unter Jazzy: 1054 bestanden, 18
übersprungen).

Schlägt in einem Block etwas fehl: Ausgabe ganz in den Bericht, dann **denselben Block
einmal wiederholen** (Dateiname mit `w` am Ende; einige Tests hängen an der Rechenzeit).
Schlägt beim zweiten Mal wieder etwas fehl: auch diese Ausgabe in den Bericht; **Ende der
Sitzung**.

## Schritt 5 – Vorbereitung und Freigabe (Nachricht A)

**Zuerst die Rampe:** A erst schicken, wenn Christopher auf P „Rampe gut“ geschrieben hat (oder
gleichbedeutend); seine Antwort wörtlich in den Bericht. Fehlt sie noch: „Wie war die Probe an
der Rampe?“ und warten. Bessert er nach, gilt seine neue Probe. Geht es heute nicht: Ende der
Sitzung mit diesem Grund.

**A:** „**K-7 ist auf dem Roboter.** Wir fahren zwölfmal durch die Küchentür über deine Rampe,
aus Labor, Wohnzimmer und Flur hinein und wieder hinaus, nicht in Bad oder Schlafzimmer. Magst
du danach weiterfahren, geht das bis höchstens 30.
**Er bewegt sich auch von selbst:** Nach einem Halt fährt er weiter. Weiß er nicht, wo er ist,
dreht er sich oder fährt höchstens 30 cm vor, auch gleich nach dem Start. Klemmt er an einer
Tür, setzt er langsam bis zu 24 cm zurück. **Nach hinten sieht er nichts.**
**Bitte vorher:**
1. Der Akku ist geladen, und **kein Ladekabel** steckt.
2. Amadeus steht in der **Mitte des Labors**, Blick in den Raum, rundum mindestens 1 m frei,
   auch nichts Niedriges (Tasche, Kabel, Napf).
3. Die Türen von Küche, Labor und Wohnzimmer sind **ganz** offen und das Türblatt gesichert
   (Keil oder Stopper, nicht im Durchgang). Auf dem Weg liegt nichts Niedriges, und **einen
   halben Meter vor und hinter diesen drei Türen gar nichts** außer der Rampe.
4. In der Wohnung ist außer dir niemand, auch kein Tier.
5. Der Not-Halt am Roboter ist **gelöst**, du stehst einen Meter weg und hast den
   **Funk-Not-Halt** in der Hand.
6. Die App ist offen (Reiter ‚Karte‘), das iPhone mit dem NOT-AUS griffbereit. Am Jetson läuft
   nur dieser eine Agent, auch kein Kameratest.
**Ablauf:** zuerst ein Start ohne Antrieb, etwa 10 Minuten, dann die Fahrten, etwa eine
Dreiviertelstunde. Die Regeln für die Fahrten schicke ich dir direkt davor. Aufhören kannst du
jederzeit: Schreib ‚fertig für heute‘.
Gibst du die Fahrten so frei, schreib bitte **‚Fahrt freigegeben‘** und **‚bereit‘**, sobald
Amadeus steht. Das gilt für diese Sitzung, bis ich dir ‚Fertig für heute‘ schreibe.“

Ohne die ausdrückliche Antwort „Fahrt freigegeben“ (oder gleichbedeutend, etwa
„freigegeben“, „ja, fahren“): nichts mit Antrieb starten, einmal nachfragen; bleibt sie aus:
Ende der Sitzung. Weiter erst, wenn Christopher „Fahrt freigegeben“ **und** „bereit“
geschrieben hat; fehlt „bereit“, darauf warten. Seine Antwort wörtlich mit Uhrzeit in den
Bericht. **Das Datum kommt erst in Schritt 7 in die Überschrift.**

## Schritt 6 – Kurzprüfung ohne Antrieb mit allen Schaltern

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k7.env
E="--wiederfinden selbst --heck-bestaetigt --bewegung-scharf --einparken --annaeherung --freikommen --sensorheilung --weiterfahren"
D="$SH_PR/k7/ohne"; mkdir -p "$D"; K=wohnung/20261207T140133130753Z-2a35c5c2672e
python3 tools/kartierung/raumfahrt_pruefen.py --vor-start $E | tee "$D/vor_start.txt" | tail -n 15 | cut -c1-400; echo "rc=${PIPESTATUS[0]}"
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
- `vor_start.txt` endet mit „VOR DEM START: frei“; davor steht eine Zeile „Nebenprogramme
  …“ (gleich welcher Text; sie sperrt nie).
- keine Fehlerzeile; alle neun Meldungen je `1`.
- `zustand.txt`: „Kollisionsmonitor: Zustand active, …“; „Freikommen: Rückfahrten 0 von 4
  …“; als letzte Zeile „BEREIT (ohne Antrieb)“.

Ist es nicht BEREIT, bis zu viermal im Abstand von 30 s **nur die letzten zwei Befehle**
(mit den ersten drei Zeilen des Blocks davor) wiederholen, mit `zustand_b.txt` …
`zustand_e.txt`: Er sucht sich auch ohne Antrieb weiter.

**6b – Last messen** (2 Minuten, ohne Eingriff):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k7.env; D="$SH_PR/k7/ohne"
top -b -d 10 -n 13 -w 200 > "$D/top.txt"; echo "Last: $(cut -d' ' -f1-3 /proc/loadavg)"
awk '/^top/ { n++ } n > 1 && $1 ~ /^[0-9]+$/ { s[$12] += $9 } END { for (k in s) printf "%6.1f %% %s\n", s[k] / (n - 1), k }' "$D/top.txt" | sort -rn | head -n 24 | tee "$D/last.txt"
grep "^Nebenprogramme" "$D/vor_start.txt"
```

Dann den Start beenden wie in Schritt 10 (erster Block, mit `D="$SH_PR/k7/ohne"`, ohne
Nachricht E).

- **„NICHT BEREIT“** (auch nach den Wiederholungen), **eine Fehlerzeile oder ein
  Traceback**, **eine Meldung ungleich 1** oder **`vor_start.txt` nicht „frei“**: Gründe
  wörtlich in den Bericht, Start beenden. Ist der Grund einer, der laut Regeln kein Abbruch
  ist: bei der HWT-Prüfung **N2**, sonst **V** schreiben. Dann Schritt 6 einmal ganz
  wiederholen (mit
  `D="$SH_PR/k7/ohne2"`); geht es auch dann nicht: **Ende der Sitzung**.
- **BEREIT und „Nichts läuft.“:** an Christopher **N**, nach „bereit“ Schritt 7.

**N:** „Ohne Antrieb ist alles in Ordnung. Nebenher brauchen am Jetson Rechenzeit: … (die Namen
und Zahlen aus der Zeile ‚Nebenprogramme‘, oder ‚nichts Nennenswertes‘). Schließ davon bitte,
was du gerade nicht brauchst, aber **nicht** das Programm, über das du mir schreibst (etwa
RustDesk oder Claude).
**Jetzt kommt der Start mit Antrieb. Für die Fahrten gilt:**
1. Einen Meter Abstand zu ihm und zu seinem Weg, nie in einer Tür, **nie hinter ihm**.
2. **Fass ihn nicht an und heb ihn nie an, auch nicht an der Rampe:** Die Räder drehen weiter,
   und er kann jederzeit losfahren. Bleibt er stehen, lass ihn: Nach etwa drei Minuten endet die
   Fahrt von selbst. Fass ihn auch dann nicht an, sondern schreib mir.
3. **Funk-Not-Halt drücken, gedrückt lassen und mir schreiben,** wenn er etwas berührt, wenn er
   nach hinten oder außerhalb einer Tür näher als eine Handbreit an etwas herankommt, wenn die
   Rampe sich bewegt, wenn die Räder sich eine Minute lang drehen, ohne dass er vorankommt, oder
   wenn dir etwas komisch vorkommt.
4. Einen Halt erst lösen, wenn ich es schreibe: Nach weniger als drei Sekunden gelöst, fährt er
   von selbst weiter.
5. Bewegt er sich, obwohl du ‚Fahrt abbrechen‘ oder NOT-AUS getippt hast: sofort Funk-Not-Halt,
   dann mir ‚Stopp‘ schreiben. Ohne Verbindung zur App hilft nur ein Not-Halt.
**Gleich nach dem Start kann er sich von selbst drehen oder ein kurzes Stück vorfahren.** Bitte
bewege ihn nicht und tippe noch nichts an, bis ich ‚alles bereit‘ schreibe. Ist um ihn noch alles
frei, steckt kein Kabel, und stehst du einen Meter weg, nicht hinter ihm? Dann schreib
‚bereit‘.“

## Schritt 7 – Start mit Antrieb

**Zuerst die Sperre öffnen**, nur wenn Christopher in dieser Sitzung auf A „Fahrt freigegeben“
und zuletzt „bereit“ geschrieben hat (auf N, N2 oder V). Für jeden weiteren Start der Sitzung
noch einmal, ohne neu nach der Freigabe zu fragen:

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
`docs/handkartierung/AUFTRAG.md`. Etwas anderes: nicht fahren, Ende der Sitzung. Gleich danach:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k7.env; D="$SH_PR/k7/S1"
mkdir "$D" || { echo "ORDNER ${D##*/} NICHT NEU – nichts gestartet"; exit 1; }
E="--wiederfinden selbst --heck-bestaetigt --bewegung-scharf --einparken --annaeherung --freikommen --sensorheilung --weiterfahren"; echo "Schalter: '$E'"
K=wohnung/20261207T140133130753Z-2a35c5c2672e
python3 tools/kartierung/raumfahrt_pruefen.py --vor-start $E > "$D/vor_start.txt" 2>&1; echo "rc=$?"; tail -n 2 "$D/vor_start.txt" | cut -c1-600
nohup env --default-signal=INT bash tools/kartierung/start_raumfahrt.sh --steht-still --antrieb $E \
  --fassung "$K" --log "$D/raumfahrt.log" > "$D/start.txt" 2>&1 < /dev/null &
echo $! > "$D/raumfahrt.pid"; cat "$D/raumfahrt.pid"; sleep 60
sed "s|$HOME|~|g" "$D/start.txt" | tail -n 30
grep -E "\[ERROR\]|Traceback" "$D/raumfahrt.log" | sed -E "s|$HOME|~|g; s/-?[0-9]+\.[0-9]+/#/g" | cut -c1-200 | head -n 10
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --antrieb $E > "$D/zustand1.txt" 2>&1; echo "rc=$?"
grep -E "^HWT-Prüfung|^HWT-Verlauf|^Selbstheilung|^Von selbst|^Weiterfahren|^Wächter|^Umsehen|^Hinweis|^Startplatz|^Räume:|Fahrziel|^Kollisionsmonitor|^Kontur|^Tempo|^Laserpunkte|^Fahrbefehle /cmd_vel|^Fahrtor|^Freikommen|^Einparken|^Unbekannte Knoten|^NICHT BEREIT|^BEREIT" "$D/zustand1.txt" | cut -c1-600 | sed 's/; /\n    /g'
```

Steht „NICHT NEU“ da: die nächste freie Nummer nehmen.

Erwartet: `vor_start.txt` endet mit „VOR DEM START: frei“; `start.txt` nennt „Start
Raumfahrt MIT Antrieb …“ und alle Schalter aus `E`; keine Fehlerzeile; `zustand1.txt`:
„HWT-Prüfung: bereit (raw_sources_ready)“, „Fahrbefehle /cmd_vel: Sender collision_monitor;
Empfänger base_hardware, freikommen, mission_manager, tuerweg_planer“ (die letzten drei
lesen nur mit) und als letzte Zeile „BEREIT (mit Antrieb)“.

Sonst:
- **`start.txt` endet mit „VOR DEM START: NICHT FREI – …“:** Es läuft nichts. Gründe in den
  Bericht, Ende der Sitzung.
- **„NICHT BEREIT“ mit einem Grund, der laut Regeln kein Abbruch ist:** alle 20 s
  wiederholen (die Zeilen `python3 …` und `grep …` mit `zustand1b.txt`, `zustand1c.txt` …),
  höchstens 4 Minuten. Bleibt es dabei, die Zeilen wörtlich in den Bericht und **neuer
  Start**: mit **N2** bei der HWT-Prüfung, sonst mit **V**. Zweimal hintereinander derselbe
  Grund: Ende der Sitzung.
- **„NICHT BEREIT“ mit einem anderen Grund** (auch beim zweiten Lesen), eine Fehlerzeile oder
  ein Traceback: nicht fahren, die Zeilen wörtlich in den Bericht, **ein** neuer Start mit
  **N2**; geht es auch dann nicht: Ende der Sitzung.

## Schritt 8 – Aufzeichnung, Beobachtung, bereit?

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k7.env; D="$SH_PR/k7/S1"
P="$(cat "$D/raumfahrt.pid")"
if tr '\0' ' ' < "/proc/$P/cmdline" 2>/dev/null | grep -q 'launch .*raumfahrt.launch.py'; then
  nohup python3 tools/kartierung/raumfahrt_messung.py aufzeichnen --ausgabe "$D/aufz" \
    --hoechstens 3600 --solange-pid "$P" > "$D/aufz.txt" 2>&1 < /dev/null &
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

Erwartet: „Aufzeichnung gestartet: … 19 Themen, höchstens 3600 s“, dann „Nach 10 s: … von 19
Themen mit Sender“ (fehlen dürfen dort nur Themen in der Klammer „(erst bei einer Fahrt:
…)“); eine Sekundenzeile mit „Empfänger /cmd_vel: 1 (base_hardware); mitlesend: …“;
„Raumfahrt möglich nach: …“ mit Küche, Labor, Wohnzimmer und Flur; als letzte Zeile „BEREIT
(mit Antrieb)“.

- „PID … ist nicht der Start“, keine Zeile „Aufzeichnung gestartet“, nach 80 s keine Zeile
  „Nach 10 s: …“, ein Traceback in `aufz.txt`, oder fehlen dort andere Themen: keine Fahrt,
  Gründe in den Bericht, einmal neuer Start; beim zweiten Mal Ende der Sitzung.
- Steht hinter „Empfänger /cmd_vel:“ eine andere Zahl als 1 oder ein anderer Name als
  `base_hardware`: keine Fahrt, berichten, Ende der Sitzung.
- Nennt eine Raumzeile von Küche, Labor, Wohnzimmer oder Flur „… – zu eng“, „NICHT im eigenen
  Raum“, „Fahrziel ungültig“ oder „kein Fahrziel“: Christopher die Zeile wörtlich
  schreiben; er setzt es in der App neu.
- „NICHT BEREIT“: nur die letzten zwei Befehle wiederholen und weiter wie unter „Sonst“ in
  Schritt 7.

Mit BEREIT: vor der ersten Fahrt der Sitzung Nachricht **C**, sonst „Es geht weiter, alles
bereit. Als Nächstes bitte **…** (Raum) antippen, das ist Fahrt ….“

## Schritt 9 – Die Fahrten

**C:** „Alles bereit. Die Reihenfolge ist **Küche, Wohnzimmer, Küche, Flur, Küche, Labor**,
danach dieselbe Runde noch einmal. **Warte nach jeder Fahrt auf meine Nachricht;** sie kommt nach
etwa einer Minute und nennt dir den nächsten Raum. Bleibt er stehen, lass ihn: In der
Küchentür setzt er manchmal mehrmals neu an, vor der Wohnzimmertür kann er eine halbe Minute
warten. Kommt eine Fahrt nicht an, tippe noch nichts und schreib mir, **wo er steht** und was die
App zeigt. ‚Pause‘ und ‚fertig für heute‘ gehen jederzeit; gehst du in der Pause weg, schreib es
dazu. Tippe jetzt bitte **Küche** an, und schau dir an, wie er zum ersten Mal über die Rampe
fährt.“

**Leseblock** (etwa alle 60 s, `Z` je Lesung neu: `lesen1`, `lesen2` …; außerdem sofort, wenn
der Warteblock darunter „FAHRT ZU ENDE“ zeigt oder Christopher schreibt). Erlaubt ist auch, beide
Blöcke unverändert als Skript in `$SH_PR/k7/` abzulegen und in einer Schleife im Hintergrund zu
wiederholen, die bei jeder Änderung anhält und sie zeigt; sie liest nur und endet mit dem Start:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k7.env; D="$SH_PR/k7/S1"; Z=lesen1
E="--wiederfinden selbst --heck-bestaetigt --bewegung-scharf --einparken --annaeherung --freikommen --sensorheilung --weiterfahren"
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --antrieb $E > "$D/$Z.txt" 2>&1; echo "rc=$?"
grep -E "^Wiederfinden \(|^HWT-Verlauf|^Weiterfahren|^Freikommen|^Kontur|^Hinweis|^Startplatz|^Laserpunkte in der gepolsterten Kontur|^Unbekannte Knoten|^Mission:|^NICHT BEREIT|^BEREIT" "$D/$Z.txt" | cut -c1-500 | sed 's/; /\n    /g'
Q=$(cat "$D/aufz.pid"); [ -d "/proc/$Q" ] && echo "Aufzeichnung läuft seit $(cat "$D/aufz_beginn.txt")" || echo "AUFZEICHNUNG LÄUFT NICHT"
echo "Traceback $(grep -c Traceback "$D/aufz.txt")"
grep -H -E "Fahrt zu '|lehnt ab|ERGEBNIS: (Mission|Raumfahrt)" /dev/null $(ls "$D"/beob[0-9]*.txt | sort -V) | sed "s|^$D/||" | tail -n 4 | cut -c1-240
L="$D/raumfahrt.log"; n() { grep -c "$1" "$L"; }
echo "Tür: eingeparkt $(n 'Einparken: Etappe bis zum Parkpunkt'), gerade $(n 'Einparken: Etappe gerade durch die Tür bis dahinter'), klemmt $(n 'Einparken: klemmt in der engen Tür'), wartet vor der Tür $(n 'Einparken: wartet, kein Weg'), Einparken ging zuerst nicht $(n 'Einparken: .*\(Ankunft am Parkpunkt nicht frei\|kein Platz zum Drehen davor\)')"
echo "Zurück: Rückfahrten $(grep -E "Freikommen Anfrage [0-9]+: " "$L" | grep -vc ", 0\.00 m zurueck") (davon ganz $(n ': zurueckgesetzt, ')), mit anlauf abgebrochen $(n 'Freikommen beendet: anlauf')"
grep -E "Freikommen Anfrage [0-9]+: " "$L" | tail -n 3 | sed -E 's/^.*\[freikommen\]: //' | cut -c1-140
echo "Halte: Sensoren $(n 'Sensorpruefung haelt an'), Fahrtor ohne Kontur $(n 'Fahrtor zu: Der Kollisionsmonitor'), Motoren stumm $(n 'Motoren haben laenger als'), Standort entzogen $(n 'Wiederfinden: Freigabe entzogen')"
echo "Fahrt: wartet $(n 'Raumfahrt wartet im Stand'), geht weiter $(n 'Raumfahrt geht von selbst weiter'), collision ahead $(n 'collision ahead'); Last $(cut -d' ' -f1-3 /proc/loadavg); $(date +%T)"
[ -f "$SH_PR/k7/fahrten.txt" ] && tail -n 2 "$SH_PR/k7/fahrten.txt"
```

**Warteblock** (zwischen zwei Lesungen, höchstens 50 s; endet sofort, wenn eine Fahrt zu Ende
ist):

```bash
source ~/roboter_worktrees/k7.env; D="$SH_PR/k7/S1"
e() { cat "$D"/beob[0-9]*.txt 2>/dev/null | grep -cE "ERGEBNIS: (Mission|Raumfahrt)"; }
A=$(cat "$D/ende_zahl" 2>/dev/null || echo 0)
for i in $(seq 25); do N=$(e); [ "$N" != "$A" ] && { echo "FAHRT ZU ENDE ($N in diesem Start)"; echo "$N" > "$D/ende_zahl"; break; }; sleep 2; done; date +%T
```

**Nach jeder Fahrt zuerst eine Zeile** (bei `nicht` erst, wenn klar ist, wo er war; Fragen in
Punkt 6). Felder: Nummer (nach `ohne` dieselbe noch einmal); Start; von; nach; Uhrzeit; die
Fahrt; die Küchentür (beides nach den Tabellen oben); Rückfahrten in dieser Fahrt; Bemerkung
(ohne Semikolon):

```bash
source ~/roboter_worktrees/k7.env; F="$SH_PR/k7/fahrten.txt"
echo "1;S1;Labor;Küche;$(date +%T);an;durch;0;" >> "$F"
tail -n 3 "$F"; awk -F';' '{ z[$6]++; k[$7]++ } END { printf "Fahrten %d (Ziel 12): an %d, hilfe %d, nicht %d; dazu ohne Wertung %d\nKüchentür: %d von %d allein geschafft\n", NR - z["ohne"], z["an"], z["hilfe"], z["nicht"], z["ohne"], k["durch"], k["durch"] + k["hilfe"] + k["nein"] }' "$F"
```

Meldet Christopher später Hilfe, die Zeile ersetzen, nie eine zweite anhängen (hier Fahrt 3).
Hilfe an der Küchentür:

```bash
source ~/roboter_worktrees/k7.env; F="$SH_PR/k7/fahrten.txt"
sed -i '/^3;/{s/;an;durch;/;hilfe;hilfe;/;s/;nicht;durch;/;nicht;hilfe;/}' "$F"; grep "^3;" "$F"
```

Hilfe woanders:

```bash
source ~/roboter_worktrees/k7.env; F="$SH_PR/k7/fahrten.txt"
sed -i '/^3;/s/;an;durch;/;hilfe;durch;/' "$F"; grep "^3;" "$F"
```

**Dann gilt nur der erste Punkt, der zutrifft.** Läuft schon die nächste Fahrt, nur die Zeile
eintragen, keinen Raum nennen und ihr Ende abwarten; erst dann gilt die Liste (die Regel „Rampe“
und jeder Halt gelten sofort).

1. **Schluss** (dritte Fahrt `nicht`, Fahrt 30, „fertig für heute“ oder eine Regel): Ende der
   Sitzung.
2. **Christopher hat angehalten:** Regel „Hält Christopher ihn … an“.
3. **Die Regel „Rampe“ trifft zu:** wie dort.
4. **R – die erste eigene Rückfahrt der Sitzung** (der Leseblock zeigt zum ersten Mal
   „Rückfahrten 1“): „Amadeus ist eben von selbst rückwärts gefahren, laut Rädern … cm. Bitte
   tippe noch nichts und schreib mir: Fuhr er gerade zurück? Blieb hinter ihm mindestens eine
   Handbreit frei? Hat etwas gewackelt?“ Gerade, genug Platz, nicht stark gewackelt: weiter mit
   dem nächsten Punkt, der zutrifft. Sonst Ende der Sitzung.
5. **Fahrt 12 ist eingetragen,** einmal: „Das waren die zwölf Fahrten. Magst du weiterfahren
   (dieselbe Runde, höchstens bis Fahrt 30), schreib ‚weiter‘ und tippe noch nichts, sonst
   ‚fertig für heute‘.“ Keine Antwort in 5 Minuten: Ende der Sitzung. Nach „weiter“ gelten die
   Punkte darunter; tippt er einfach, gilt das als „weiter“.
6. **`nicht`:** Die Zeilen „Tür: …“, „Zurück: …“ und „Laserpunkte in der gepolsterten Kontur …“
   der letzten Lesung und Christophers Nachricht wörtlich in den Bericht. Ist es unklar, fragen:
   „War Amadeus ganz durch die Küchentür?“ und, wenn er dort hängen blieb: „Hing ein Rad an der
   Rampe, oder stand er zu dicht an der Zarge?“ (Rad an der Rampe: Regel „Rampe“). Steht er frei
   und zeigt die Lesung „BEREIT“: „Als Nächstes bitte **…** antippen.“ Klemmt er oder steht er in
   einer Tür: neuer Start mit **V**.
7. **`ohne`:** Steht er frei und zeigt die Lesung „BEREIT“: „Diese Fahrt zählt nicht mit. Als
   Nächstes bitte **…** antippen.“ Steht er in einer Tür, in Bad oder Schlafzimmer: neuer Start
   mit **V**.
8. **Die erste angekommene Fahrt hinein und die erste hinaus,** am Anfang und nach jedem Richten
   der Rampe: „Fahrt … ist angekommen. Tippe bitte noch nichts und schreib mir: Kam er **ohne
   deine Hilfe** über die Rampe? Ging es glatt, oder hing er, rutschte er oder wackelte der
   Aufbau? Liegt die Rampe noch richtig, soweit du es von deinem Platz aus siehst? Bitte nicht
   hingehen.“ Alles gut: „Danke. Als Nächstes bitte **…** antippen.“ Sonst die Regel „Rampe“,
   „Hilfe“ oder „Hartes Anhalten“.
9. **Die Aufzeichnung begann vor mehr als 45 Minuten** (sie endet nach 60): neuer Start mit
   **N2**. Fehlt zu den zwölf nur noch eine Fahrt, erst danach.
10. **Sonst:** „Fahrt … ist angekommen. Kam er **ohne deine Hilfe** durch die Küchentür, tippe
    jetzt **…** (Raum) an. Hast du ihn angefasst, geschoben oder angehoben: Schreib ‚geholfen‘,
    wo und warum, und tippe noch nichts.“ Tippt er, bleibt es bei `durch`; „geholfen“: Zeile
    berichtigen, dann die Regel „Hilfe“.

**Während der Fahrten und dazwischen:**

- **Eine Fahrt wartet, klemmt oder er setzt zurück:** nichts tun, nichts schreiben. Sie endet
  von selbst spätestens 3 Minuten nach dem letzten Fortschritt.
- **Standort fehlt oder zu eng:** Zeigen vier Lesungen hintereinander ohne laufende Mission
  „NICHT BEREIT“ mit einem Grund zum Wiederfinden, zur Lageprüfung, zum Wächter, „Startplatz
  zu eng (…)“ oder „Laserpunkte in der gepolsterten Kontur“: neuer Start mit **V**.
- **Sensoren gesperrt:** Steht in „HWT-Verlauf“ hinter „verriegelt“ in zwei Lesungen
  hintereinander etwas anderes als „nein“: die Zeile wörtlich in den Bericht, das Ende der
  Mission abwarten, dann neuer Start mit **N2**. Endet sie nicht in 5 Minuten: X2.
- **„Pause“:** nichts tun, weiterlesen; er kann sich auch in der Pause von selbst bewegen.
  Schreibt Christopher, dass er dabei weggeht: „Dann beende ich den Start so lange.“, Schritt
  10 und 11, und wenn er zurück ist, weiter wie bei „Neuer Start“ mit **N2**.
- **„fertig für heute“:** das Ende der Mission abwarten (höchstens 5 Minuten, sonst X2), dann
  Ende der Sitzung.
- Sonst keine Nachricht an Christopher.

## Schritt 10 – Ende eines Starts

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k7.env; D="$SH_PR/k7/S1"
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

Erwartet: „SIGINT an …“, danach „Nichts läuft.“ Läuft noch etwas: kein weiteres Signal;
`--laeuft` alle 15 s wiederholen, bis 90 s nach dem SIGINT. Ist es das Ende der Sitzung, nach
„Nichts läuft.“ gleich **E** (oder **F**). **Danach immer sofort Schritt 11** (nach Schritt 6
nicht nötig: Dort war die Sperre nie offen).

**Bleibt nach 90 s etwas übrig:** sofort an Christopher „Bitte jetzt den Not-Halt am Roboter
drücken und gedrückt lassen. Hier läuft noch etwas, das ich nicht beenden kann.“ Nichts mehr
starten; Schritt 11, Bericht, Ende.

Aufzeichnung und Beobachtung enden von selbst (nach Schritt 6 entfällt dieser Block):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k7.env; D="$SH_PR/k7/S1"
for w in aufz beob; do Q=$(cat "$D/$w.pid" 2>/dev/null)
  if [ -z "$Q" ]; then echo "$w: nicht gestartet"; else
    for i in $(seq 90); do [ -d "/proc/$Q" ] || break; sleep 2; done
    [ -d "/proc/$Q" ] && echo "$w: LÄUFT NOCH" || echo "$w: beendet"; fi; done
grep -v "^\[" "$D/aufz.txt" 2>/dev/null | sed "s|$HOME|~|g" | tail -n 1
```

Erwartet: „aufz: beendet“, „beob: beendet“ und als letzte Zeile „Aufzeichnung beendet: …;
metadata da, …“. „LÄUFT NOCH“: kein Signal, den Block noch einmal; bleibt es dabei:
berichten, diese Aufzeichnung **nicht** auswerten. Erst nach „beendet“ den nächsten Start.

## Schritt 11 – Sperre wieder schließen

Gleich nach jedem Schritt 10 eines Starts mit Antrieb, und am Ende der Sitzung **vor** der
Auswertung noch einmal zur Kontrolle. Zuerst nur ansehen:

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git status --short; git diff --stat; git diff | grep "^[+-]#" | grep -o "^.\|(mit Antrieb, .*"
```

Erwartet: nichts (die Sperre ist schon zu) oder genau `M docs/handkartierung/AUFTRAG.md` mit
einer Zeile weg und einer dazu, beide die Überschrift. Steht dort noch eine andere Datei: stehen
lassen und berichten. **Die Überschrift in jedem Fall zurücknehmen:**

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git checkout -- docs/handkartierung/AUFTRAG.md && git status --short; head -n 1 docs/handkartierung/AUFTRAG.md
```

Erwartet: `git status` leer und die Überschrift wieder mit „(mit Antrieb, Freigabe folgt vor
Ort)“. Damit lehnt das Startskript jeden Start mit Antrieb wieder ab.

## Schritt 12 – Auswertung (nach dem letzten Start der Sitzung)

**Nacheinander, nie zwei zugleich.** Zuerst alle Türen über alle Starts (Fragen 3 und 4):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k7.env; A="$SH_PR/k7"
ls -d "$A"/S*/aufz/metadata.yaml 2>/dev/null | sort -V | xargs -n1 dirname > "$A/liste.txt"; wc -l < "$A/liste.txt"
nohup python3 tools/kartierung/tuer_messung.py $(cat "$A/liste.txt") --json "$A/tueren.json" > "$A/tueren_roh.txt" 2>&1 < /dev/null &
echo $! > "$A/tueren.pid"; echo "Messung PID $(cat "$A/tueren.pid")"; du -sh "$A"/S*/aufz | sed "s|$HOME|~|g"
```

```bash
source ~/roboter_worktrees/k7.env; A="$SH_PR/k7"; Q=$(cat "$A/tueren.pid")
for i in $(seq 270); do [ -d "/proc/$Q" ] || break; sleep 2; done
[ -d "/proc/$Q" ] && echo "MESSUNG LÄUFT NOCH" || echo "fertig"
grep -v "^\[" "$A/tueren_roh.txt" | sed "s|$HOME|~|g" > "$A/tueren.txt"; grep -E "^Zusammen|FEHLER|Traceback" "$A/tueren.txt" | cut -c1-900
```

„MESSUNG LÄUFT NOCH“: den zweiten Block bis zu viermal wiederholen. „FEHLER“ oder ein
Traceback: so in den Bericht, weiter. Dann je Start mit Aufzeichnung (`D` ersetzen) die ganze
Auswertung:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k7.env; D="$SH_PR/k7/S1"
nohup python3 tools/kartierung/raumfahrt_messung.py auswerten "$D/aufz" --json "$D/messung.json" \
  > "$D/messung_roh.txt" 2>&1 < /dev/null &
echo $! > "$D/messung.pid"; echo "Auswertung PID $(cat "$D/messung.pid")"
```

```bash
source ~/roboter_worktrees/k7.env; D="$SH_PR/k7/S1"
Q=$(cat "$D/messung.pid"); for i in $(seq 270); do [ -d "/proc/$Q" ] || break; sleep 2; done
if [ -d "/proc/$Q" ]; then echo "AUSWERTUNG LÄUFT NOCH"; else
  grep -v "^\[" "$D/messung_roh.txt" | sed "s|$HOME|~|g" > "$D/messung.txt"; head -n 3 "$D/messung.txt" | cut -c1-300
  grep -E "^FEHLER|^Traceback" "$D/messung.txt" | cut -c1-600; fi
```

„LÄUFT NOCH“: den zweiten Block bis zu viermal wiederholen. Steht „FEHLER in der Auswertung
…“ oder ein Traceback da: so in den Bericht, nicht wiederholen.

**Zähler je Start:**

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k7.env
for D in $(ls -d "$SH_PR"/k7/S* | sort -V); do G="$D/raumfahrt.log"; [ -f "$G" ] || continue
  echo "== ${D##*/}"; grep "^Nebenprogramme" "$D/vor_start.txt"
  for t in 'Einparken: Etappe bis zum Parkpunkt' 'Einparken: Etappe gerade durch die Tür bis dahinter' \
      'auf der Linie (laser' 'auf der Linie (gemerkt' 'auf der Linie (karte' 'auf der Linie (geradeaus' \
      'Einparken: klemmt in der engen Tür' ': zurueckgesetzt, ' 'Freikommen beendet: anlauf' \
      'Einparken: wartet, kein Weg' 'Einparken: Weg des Planers' 'Fahrtor zu: Der Kollisionsmonitor' \
      'Sensorpruefung haelt an' 'Motoren haben laenger als' \
      'Raumfahrt wartet im Stand' 'Raumfahrt geht von selbst weiter' 'Raumfahrt geht nicht von selbst weiter' \
      'collision ahead' 'Control loop missed its desired rate' \
      'Bewegung ohne Befehl erkannt' 'Wiederfinden: Freigabe entzogen' 'Wiederfinden: Standort wiedergefunden' \
      'Standort im Stand nachgerueckt'; do
    echo "$(grep -cF "$t" "$G") $t"; done
  echo "-- Klemmen:"; grep "Einparken: klemmt in der engen Tür" "$G" | sed -E 's/^.*\[tuerweg_planer\]: //' | cut -c1-160 | head -n 20
  echo "-- Einparken ging zuerst nicht:"; grep -oE "Einparken: .*(Ankunft am Parkpunkt nicht frei|kein Platz zum Drehen davor).*" "$G" | sed -E "s/, [0-9]+ Wegpunkte//; s/Versatz [-+]?[0-9]+ cm, //" | cut -c1-200 | sort | uniq -c | sort -rn | head -n 12
  echo "-- Zurücksetzen:"; grep -E "Freikommen Anfrage [0-9]+: |Freikommen beendet: " "$G" | sed -E 's/^.*\]: //' | cut -c1-140 | sort | uniq -c | sort -rn | head -n 20
done | tee "$SH_PR/k7/zaehler.txt"
```

**Zeiten je Start** (Sekunden seit dem Beginn der Aufzeichnung):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k7.env; D="$SH_PR/k7/S1"
B=$(sed -n 's/^ *"beginn": \([0-9]*\).*/\1/p' "$D/aufz-aufzeichnung.json" | head -n 1); echo "Beginn der Aufzeichnung: $(date -d "@$B" +%T)"
grep -E '\] \[(mission_manager|tuerweg_planer|freikommen|cmd_vel_mission_gate)\]: (Auftrag empfangen|Einparken: (Etappe|klemmt|wartet|Weg des)|Freikommen(:| Anfrage| beendet)|Fahrtor zu|Sensorpruefung haelt an|Raumfahrt (wartet|geht))' "$D/raumfahrt.log" \
  | sed -E "s/^.*\] \[([0-9]{10})\.[0-9]+\] \[([a-z_]+)\]: (.*)\$/\1 \3/; s/, [0-9]+ Wegpunkte//; s/'room_id': '[^']*'//" \
  | awk -v b="$B" '$1 ~ /^[0-9]+$/ { t = $1; $1 = ""; printf "%+d s:%s\n", t - b, $0 }' | cut -c1-200 | tee "$D/zeiten.txt" | tail -n 5
```

## Bericht

Datei `~/handkartierung_bericht_k7.md`, ohne Kartenbilder, Scans, Koordinaten und Adressen,
Pfade mit `~`, nur Zahlen und Texte der Werkzeuge:

1. Kurzfassung (höchstens 12 Zeilen), zuerst: **wie viele Fahrten, wie viele an, mit Hilfe,
   nicht; Küchentür: wie viele von wie vielen allein, hinein und hinaus**; dann Stand (HEAD),
   STAMP, Build-Dauer, Testzahlen (bei Fehlschlägen die Ausgabe ganz); Christophers Antworten
   auf P und A wörtlich mit Datum und Uhrzeit.
2. `fahrten.txt` ganz, als Tabelle, dazu wörtlich alles, was Christopher zu Hilfe und Rampe
   geschrieben hat.
3. Schritt 6: die Meldungen, **`vor_start.txt` und `zustand.txt` ganz**, `last.txt`; fuhr
   nichts: warum.
4. Je Start: letzte Zeilen von `start.txt`, **`vor_start.txt`, `zustand1*.txt` und
   `zustand2*.txt` ganz**, `aufz.txt` (ohne Zeilen, die mit `[` beginnen), alle Nachrichten
   von Christopher wörtlich mit Uhrzeit, der Grund für jeden neuen Start, Schritt 10; aus den
   Lesungen nur die, in denen er klemmte, wartete oder „NICHT BEREIT“ war.
5. **`tueren.txt` ganz**, je Start **`messung.txt` und `zeiten.txt` ganz**, `zaehler.txt` ganz.
6. Antworten auf die Fragen 1 bis 8, **jeweils nur mit den Zahlen der Werkzeuge** (keine
   eigene Deutung der Ursache, kein Vorschlag für Werte). Zu Frage 3 dazu, ob die Tabelle und
   „hindurch“ in `tueren.txt` (Türen unter 0,72 m) zusammenpassen. **In `messung.txt` zählt jeder
   neue Anlauf nach einem Halt als eigene „Fahrt … Fortsetzung desselben Auftrags“;** ihre
   Nummern passen dann nicht zu `fahrten.txt`. Für die Dauer einer Fahrt zusammenzählen.
7. Alles, was nicht lief oder abwich; welche Nachrichten gesendet wurden und warum.

Die Aufzeichnungen bleiben am Jetson liegen; nicht löschen, nicht kopieren.

## Ende

Kein Commit, kein Push. An Christopher zuletzt nur: „K-7: … von … Fahrten angekommen, …
davon mit Hilfe; durch die Küchentür … von … allein. (Ohne Antwort auf E dazu: „Hilfe nicht
bestätigt.“) Der Bericht liegt unter
~/handkartierung_bericht_k7.md. Bitte lade ihn in der Cloud-Session hoch.“ (ohne Fahrt: „K-7
fertig, Bericht unter ~/handkartierung_bericht_k7.md.“)

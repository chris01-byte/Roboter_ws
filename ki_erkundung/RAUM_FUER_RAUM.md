# Raum für Raum – Entwurf der Logik

**Entwurf 0.2 · 29.11.2026 · Vorschlag, nichts davon ist gebaut.** Gehört zum
[Konzept](KONZEPT.md) (Stufe KI-3). Den Stand führt nur [STATUS.md](STATUS.md).
Dieser Entwurf ist keine Software- oder Realabnahme und keine Fahrfreigabe.

Grundlage: eine Bestandsaufnahme (vier Prüfungen am Code und mit eigenen
Messungen) und eine Gegenprüfung des ersten Entwurfs aus drei Blickwinkeln
(Sicherheit und Regeln, Logik, Anwender und Zahlen), bei der jeder Befund
von einem zweiten Prüfer nachgeprüft wurde. Was sich dadurch geändert hat,
steht in Abschnitt 8.

## 0. Auftrag des Projektinhabers (29.11.2026, wörtlich)

„Genau, der nächste Schritt wäre, dass der Roboter in den Flur fährt und dann
weiter nach neuen Räumen sucht. Jetzt müssen wir aber sehen, dass der Flur
eng ist und er gezwungenermaßen wahrscheinlich auch Bögen fahren muss, um
durch die Tür zu kommen. Genau, er darf die Tür nicht nehmen, durch die er
schon gefahren ist. Und wir brauchen insgesamt eine gute Logik, die
entscheidet, wie viele Räume gibt es, wie viele Türen gibt es. Vielleicht
wäre es gut, wenn der Anwender, bevor er den Roboter startet, kurz ein paar
Fragen zur Wohnung beantwortet, damit der Roboter und die KI besser weiß,
woran sie sich orientieren müssen. Nicht, dass er nach super vielen Räumen
und Türen sucht, es aber gar nicht so viele gibt. […] Die
Nahbereichssensoren werden wir erstmal weiter abgeschalten lassen.“

## 1. Die Antworten in Kürze

1. **Angaben des Anwenders vor dem Start: ja, sinnvoll.** Sie sagen Amadeus,
   wie viele Zimmer und Türen es gibt, wann er aufhört zu suchen und wo er
   nicht mehr weitersucht. Sie wählen keine Tür und ersetzen keine Prüfung:
   Durch eine neue Tür fährt er nur, wenn die KI sie wählt und die
   Vermessung sie bestätigt. Aber: Zwei der Antworten kann Amadeus nicht
   prüfen (ob die anderen Türen zu sind, ob es eine Stufe gibt). Eine offen
   gelassene Tür ist für ihn eine Tür wie jede andere.
2. **Bögen braucht er nicht.** Gerechnet aus dem Gehäuse: Drehen auf der
   Stelle braucht quer 0,61 m (90°) bis 0,74 m (ganze Drehung mit der Regel
   0,37 m ringsum). Ein Bogen braucht mehr Platz, nicht weniger. Erst wenn
   vor einer Seitentür weniger als 0,74 m frei wäre, ginge es nur mit einem
   Bogen bis in die Türöffnung; das wäre eine neue Bewegungsart im Erkunder.
   Was im Flur wirklich fehlt: Das Fahrwerkzeug verlangt heute 1,5 m Platz
   vor jeder Tür.
3. **Die Tür, durch die er kam, ist nie ein neues Ziel.** Als Rückweg braucht
   er sie trotzdem: Aus einem Zimmer mit nur einer Tür käme er sonst nicht
   mehr heraus.
4. **Ein Rundblick am Flureingang reicht nicht.** Von dort sieht die
   Vermessung im 1,3 m breiten Flur nur die Tür genau gegenüber und die Tür,
   durch die er kam. Er muss im Flur vorrücken und sich mehrmals umsehen.
   Dafür sind die Angaben wertvoll: Er weiß, wie viele Türen noch fehlen.
5. **Die größte Lücke ist das Sehen der Türen vom Flur aus.** Steht ein
   Türblatt offen im Zimmer (der übliche Fall), vermisst der Laser die Tür
   von vorn nie richtig: zu breit und einen halben Meter im Zimmer. Ohne
   eine neue Regel dafür bleibt Amadeus im Flur stehen.
6. **Ohne Nahsensoren trägt der Schutz aus dem Labor in Flur und Zimmern
   nicht von selbst.** Was dafür gelten muss, steht in Abschnitt 4; was der
   Projektinhaber dazu entscheiden muss, in Abschnitt 7.

## 2. Bestand – was heute gilt (geprüft am 29.11.2026)

Gemessen wurde an künstlichen, idealen Wänden mit den echten Funktionen der
KI-Linie und Einzelfunktionen des Erkunders: kein Stacklauf, kein Roboter.
Ein echter Flur ist schlechter. „Gelesen“ heißt: aus dem Code, nicht
beobachtet. „Gerechnet“ heißt: aus Maßen abgeleitet.

**Mehrere Türen in einem Lauf**
- Der Erkunder nimmt im selben Stacklauf eine weitere Mission an. Jede
  Mission beginnt mit einem vollen Rundblick und wartet dann auf ein
  Fahrziel (gelesen). Am Roboter und in der Simulation ist eine zweite
  Mission bisher nur ohne Rundblick gefahren (KI-F6, KI-F7).
- Die Karte bleibt nur, solange der Stack läuft. Ein Neustart beginnt mit
  leerer Karte (gelesen).
- Je Mission: höchstens 3 Fahrziele mit je 3 Punkten, 2,5 m je Strecke,
  4 m je Ziel, zusammen 16 Etappen, real 5 bis 6 m (gemessen); ein
  Folgeziel muss in 120 s kommen (gelesen). Die Grenzen sind Parameter.
- Es gibt kein reines Drehen, keine Blickrichtung am Ziel, kein Rückwärts.
  Er dreht nur zu einem Punkt, der mehr als 0,35 m entfernt ist, und fährt
  danach mindestens 0,36 m (gemessen).
- **Beim Drehen prüft der Erkunder keinen Platz** (gelesen). Der Kreis der
  vorderen Ecken hat 0,36 bis 0,39 m Halbmesser. Im Stand liegen etwa 110°
  dieses Kreises im Schatten des Masts hinter dem Laser (gerechnet).
- **Ein einziger Halt wegen Radsensor oder Kreisel sperrt in der
  Etappenfahrt alles bis zum Neustart** (gelesen; während einer Fahrt am
  Roboter nicht beobachtet, beim Hochfahren kam die Sperre vor). Nach dem
  Neustart ist die Karte weg.

**Der enge Flur**
- Mittig im 1,3-m-Flur bleiben beim Drehen 0,26 m Luft, an einer Stelle mit
  1,0 m noch 0,11 m (gerechnet).
- Fährt er quer auf eine Wand zu, hält der Erkunder ab 0,59 bis 0,63 m
  Abstand. Die Einfahrt in den Flur mit 0,45 m Auslauf braucht 1,10 m freie
  Tiefe hinter der Türlinie (gemessen). Die Flurmitte eines 1,3-m-Flurs
  liegt mit 0,65 m nur 2,5 bis 6 cm über dieser Schwelle.
- **Was in 75 cm Höhe nicht zu sehen ist, sieht ohne Nahsensoren keine
  Prüfung.** Ein 30 cm tiefes Schuhregal im 1,3-m-Flur liegt 4 cm im
  Drehkreis (gerechnet).
- Die Wegmessung einer Etappe mit dem Laser misst in einem glatten Flur
  ohne Merkmal auf 4 m voraus keinen Weg. Die Etappe fährt dann etwa 0,5
  bis 0,6 m statt 0,4 m und bricht nach 12 s ab; der Halt auf Laserhöhe
  läuft dabei weiter (gemessen an nachgebildeten Laserbildern). Eine offene
  Tür 1,5 m voraus, ein Regal oder eine Stirnwand bis 3,9 m reichen als
  Merkmal.

**Das Fahrwerkzeug im Flur**
- Mit den heutigen Regeln fährt es im Flur von 1,0 bis 1,5 m Breite durch
  keine Seitentür: „zu nah an der Tür … bitte auf 1.5 bis 2.6 m
  zurückstellen“. Die Anfahrt stellt ihn 1,6 bis 2,1 m vor die Tür; das
  geht erst ab etwa 2,6 m Flurbreite. Nur eine Tür in der Stirnwand geht
  manchmal (gemessen).
- Hängen nur Abstand und Winkel der Aufstellung vom Platz ab, nehmen
  dieselben Prüfungen die gerade Durchfahrt aus der Flurmitte an: 5 von 5
  (fünf Rauschfolgen, Türen 0,72 und 0,85 m, ohne Türblatt und Zarge).
- Nach hinten ist der Laser blind (Mast). Die Tür im Rücken wird im Stand
  nie vermessen.

**Was ein Rundblick im Flur sieht** (Flur 5 m, sieben Türen 0,85 m)
- Vom Platz 0,45 m hinter der Labortür, Flur bis 1,3 m: angeboten werden
  nur die Labortür selbst und die Tür genau gegenüber, dazu eine
  **Scheinöffnung quer über den Flur** (0,96 bis 1,28 m breit, der
  Flurquerschnitt zwischen zwei Türpfosten). Sie verdrängt alle Türen
  dahinter: Die Tür in der Stirnwand wurde bei 1,20 bis 1,32 m Flurbreite
  in 0 von 24 Läufen angeboten. Der Flur des Projektinhabers liegt mit
  1,3 m genau auf der Kippe dieser Regel.
- Eine Seitentür wird nur gefunden, wenn der Blick mindestens 38 bis 42°
  zur Wand hat (schmaler Raum dahinter) oder 18 bis 20° (weiter Raum).
  Auf der Flurmitte heißt das: je Tür ein Standplatz höchstens 0,5 bis
  0,75 m längs versetzt. **Ohne Türblatt** finden Rundblicke alle 1,0 m
  jede Tür mindestens einmal.
- **Mit einem Türblatt, das 45 bis 110° offen im Zimmer steht, wird die Tür
  von vorn nie richtig vermessen** (0 von 96): 1,07 bis 1,32 m breit, die
  Mitte 0,45 bis 0,5 m im Zimmer. Dichteres Schauen hilft nicht; bei 1,0 m
  Abstand fehlen im 1,3-m-Flur bis zu 3 von 7 Türen. Das trifft auch das
  Neumessen direkt vor der Tür und den Rückweg.
- An einer Engstelle von 1,0 m freier Breite kann der Flur selbst als
  türbreit durchgehen (mit Regal im 1,0-m-Flur in 13 von 18 Läufen). Im
  1,3-m-Flur mit Regal bleiben 1,03 bis 1,11 m, nicht türbreit.
- Fotos: Bei Türen neben ihm steht die Nummer am unteren Bildrand, und das
  Foto zeigt aus der Flurmitte nur 0,44 bis 0,75 m der 0,85 m breiten Tür,
  ohne Rahmen und Boden. Ob die KI daran eine offene Tür erkennt, ist nicht
  gemessen.

**Türgedächtnis**
- Mitte und Achse der gefahrenen Tür stehen heute in keiner Datei.
- Ohne Türblatt wird die Labortür vom Flur aus immer wieder angeboten (35
  von 35), seitlich auf 1 cm genau; ohne eigene Regel könnte die KI sie
  wählen. Mit dem Blatt 85 bis 90° offen im Labor (so steht die echte Tür)
  erscheint statt der Tür eine 1,08 bis 1,15 m breite Öffnung, einen halben
  Meter im Labor. Mitten zu vergleichen reicht nicht.
- In der Simulation liegt dieselbe Tür in der Karte 1 bis 7,5 cm
  auseinander. Am Roboter ist das über mehrere Räume nie gemessen.

## 3. Die Logik

### 3.1 Grundsätze

1. **Die KI wählt, die Vermessung prüft, die Schutzkette fährt.** Bleibt.
   Durch eine neue Tür fährt Amadeus nur nach einer gültigen Wahl der KI.
2. **Die Buchführung verwirft, begrenzt und beendet.** Sie führt Türbuch und
   Raumbuch und kennt die Angaben. Sie ändert kein Missionsergebnis und
   keine Schutzprüfung.
3. **Jede Fahrt nennt ihre Quelle.** Eine Fahrt gibt es nur, wenn die KI sie
   gewählt oder der Mensch sie bestätigt hat. Fahrten nach Regel
   (Blickpunkt, Rückweg) laufen bis zu einer eigenen Entscheidung nur nach
   dem Ja des Menschen (Abschnitt 7, Punkt 3).
4. **Das Gedächtnis liegt beim Roboter**, nicht bei der KI. Die KI bekommt
   jede Frage neu.
5. **Eine Mission je Standort:** einmal umsehen, dann genau eine
   Entscheidung.
6. **Er fährt nur durch offene Türen.** Was er nicht betreten soll, bleibt
   zu. Das ist eine Zusage des Menschen, die Amadeus nicht prüfen kann.
7. **Jede Unsicherheit endet im Stand mit einem genannten Grund.** Nach einer
   Fahrt, die nicht am Ziel endet, startet nichts von selbst.

### 3.2 Angaben zur Wohnung (vor dem Start)

Erste Fassung: nur Wohnungen, in denen alle Zimmer direkt am Flur liegen.
Ein Zimmer hinter einem Zimmer, zwei offene Türen in denselben Raum und
Durchgänge ohne Tür kann die erste Fassung nicht; dort bleibt eine Tür zu
oder der Raum wird ausgenommen.

| Nr. | Frage | Wozu |
|---|---|---|
| 1 | In welchem Zimmer steht Amadeus? Liegt es direkt am Flur? | Anfang des Raumbuchs |
| 2 | Wie viele Zimmer soll er finden, das Startzimmer mitgezählt? Der Flur zählt nicht mit. | Er hört auf, wenn er so viele betreten hat |
| 3 | Wie viele Türen stehen dafür im Flur offen, die Tür des Startzimmers mitgezählt? | Wie viele Türen er im Flur finden muss. Stimmen 2 und 3 nicht überein, fährt er nicht los und fragt nach |
| 4 | Wie heißen die Zimmer? (freiwillig) | Namen für den Bericht; die KI bekommt immer die ganze Liste |
| 5 | Sind zu: die Wohnungstür? Balkon oder Terrasse? Abstellraum oder Keller? Jede Tür, hinter die er nicht soll? | Zusage. Eine Glastür zählt nicht als zu (nicht gemessen); sie wird verstellt oder der Raum ausgenommen |
| 6 | Gibt es eine Stufe oder Treppe nach unten, die er durch eine offene Tür erreichen könnte? | Bei Ja kein Start |

Daraus folgt in der ersten Fassung ohne weitere Fragen: Im Startzimmer geht
genau eine Tür ab (zum Flur). Im Flur fehlen danach so viele Türen wie in
Frage 3 genannt, minus eine. In jedem weiteren Zimmer geht keine weitere ab.

Die Antworten liegen in einer Datei auf dem Roboter, nicht im Repository.

**Wie die Angaben wirken:**
- **Obergrenze:** Er betritt höchstens so viele Zimmer wie angegeben.
- **Suchziel:** Solange im Flur noch Türen fehlen, sucht er weiter (3.6),
  bis seine Grenze erreicht ist. Dann meldet er, was fehlt.
- **Sackgasse:** In einem Zimmer, in dem kein Ausgang mehr fehlt (jedes
  Zimmer nach dem Startzimmer), wird eine Wahl der KI nicht gefahren. Das
  schützt vor Spiegelschrank, Fenster und Balkontür.
- **Ohne Angaben** fährt Amadeus wie heute durch höchstens eine Tür. Die
  Angaben schalten also mehr Fahrten frei.

**Wenn die Angaben nicht stimmen:**

| Fall | Folge |
|---|---|
| Zahl zu niedrig | Er hört früher auf und meldet offene Türen, die er noch gesehen hat |
| Zahl zu hoch | Er sucht bis zur Grenze und meldet „nicht gefunden“. Der Zusatzschutz (Obergrenze) greift später |
| eine Tür, die zu sein sollte, steht offen | **Für Amadeus ist sie eine Tür wie jede andere.** Sieht er vor der Fahrt mehr Türen als angegeben, meldet er das und nimmt nur die angegebene Zahl; welche, bestimmt die Wahl der KI. Sieht er die falsche zuerst, fährt er hindurch |
| eine Stufe ist nicht genannt | Keine Prüfung sieht sie. Die waagerechte Kamera sieht den Boden erst ab etwa 3,8 m |

Gegen eine offene Wohnungstür oder eine Stufe schützen deshalb nur die
geschlossene Tür und der Mensch mit dem Not-Halt (Abschnitt 4).

**Die Zahlen bekommt die Buchführung, nicht die KI.** Das weicht vom
Wortlaut „der Roboter und die KI“ ab und steht deshalb als Entscheidung in
Abschnitt 7. Grund: In KI-F9 übernahm das Modell bei unklarem Bild das
Beispiel aus der Frage ([Bewertung](BEWERTUNG_KIF9.md), Lauf 2). Eine KI,
der man sagt „hier müssen noch zwei Türen sein“, findet leicht zwei. Die
Namensliste bekommt sie immer ganz, auch mit schon gefundenen Zimmern;
dann steckt keine Zahl darin. Ob ein Hinweis ihr hilft oder schadet, lässt
sich an gespeicherten Runden messen.

### 3.3 Türbuch

Eine Datei auf dem Roboter, gebunden an den laufenden Stack (nach einem
Neustart gilt sie nicht mehr, weil die Karte neu beginnt).

Je Tür: Ort beider Pfosten und der Mitte in der Karte, Achse, vermessene
Breite, die Blickrunde, aus der sie stammt, und ein Zustand:

| Zustand | Bedeutung | Danach |
|---|---|---|
| gesehen | vermessen und von der KI als Tür oder Durchgang eingeordnet | kann gewählt werden |
| versucht | ein Fahrversuch, der nicht am Ziel endete | Ende der Erkundung an Ort und Stelle (3.1 Nr. 7) |
| gefahren | hindurchgefahren, mit seiner eigenen Spur durch die Tür | nie wieder ein neues Ziel; nur noch Rückweg |
| abgelehnt | mit Grund: laut KI keine Tür; nicht türbreit vermessen; laut Angaben nicht erwartet | keine Nummer mehr; steht im Bericht |
| erkannt, nicht befahrbar | Tür laut Laser und KI, aber das Fahrwerkzeug findet keinen Weg hinein (Grund) | nicht gefahren; im Bericht; der Mensch kann von Hand nachfahren (3.10) |

**Geschrieben** wird nach jeder Fahrt, nicht nur nach „Durchfahrt
abgeschlossen.“: Aus seiner Lage in der Karte folgt, auf welcher Seite der
Türlinie er steht. Steht er dahinter, ist die Tür gefahren und der Raum
gewechselt, auch wenn die Mission als Fehlschlag endete.

**Wiedererkannt** wird eine Tür in dieser Reihenfolge:
1. Jede Öffnung, deren Linie zwischen den Kanten seine eigene Spur kreuzt,
   ist die Tür, durch die er kam.
2. Jede Öffnung, deren Mitte im Blickwinkel zwischen den gemerkten Pfosten
   liegt, gehört zu dieser Tür, auch wenn sie mit offenem Blatt zu breit
   oder zu tief vermessen ist.
3. Sonst der Vergleich der Mitten wie bei der Wahl (0,40 m); die Wandstärke
   (gemessen 0,13 m Unterschied zwischen beiden Seiten) ist darin enthalten.

Eine wiedererkannte gefahrene Tür bekommt **keine Nummer**. Die KI kann sie
nicht wählen. Fällt eine Wahl beim Nachmessen doch auf eine gefahrene Tür,
lehnt das Fahrwerkzeug ab.

### 3.4 Raumbuch und Zählen

Je Raum: laufende Nummer, die Tür, durch die er hineinkam, seine Standplätze
mit Blickrunden, wie viele Türen dort laut Angaben abgehen und wie viele
gefahren sind, und der Name „laut KI“ aus der Namensliste.

**Gezählt werden betretene Räume, nicht Namen.** Ein Raum gilt als betreten,
wenn Amadeus nach einer Fahrt hinter der Türlinie steht (3.3). „Hier fehlt
noch ein Ausgang“ heißt: Es sind weniger Türen gefahren, als laut Angaben
abgehen. Den Namen bestätigt später der Mensch (Stufe KI-4).

### 3.5 Ablauf

**Wer die Mission startet:** wie heute der Bediener am Roboter, nicht die
KI-Linie von selbst. Missionen in Kette von selbst sind eine eigene
Entscheidung (Abschnitt 7, Punkt 4).

**Vor jedem Missionsstart** prüft die KI-Linie:
- **Ankunft:** Steht er dort, wo die letzte Fahrt enden sollte? Wenn nicht:
  keine Mission, Meldung, Ende.
- **Drehplatz:** Ist der ganze Drehkreis frei? Dafür zählen das Laserbild im
  Stand, die Karte dieses Stacklaufs und die Pfosten aus dem Türbuch
  zusammen; was weder gesehen noch kartiert ist, gilt nicht als frei. Der
  Teil im Schatten des Masts gilt nur dann als frei, wenn er auf einer
  vorher geprüften geraden Linie ankam. Der Platz für den nächsten Rundblick
  wird vor der Fahrt dorthin geprüft.

**Je Mission:**
1. Rundblick, Vermessung der Öffnungen.
2. Abgleich mit dem Türbuch.
3. Die KI ordnet die Nummern ein, wählt eine oder keine und nennt den Raum.
4. Die Buchführung entscheidet, in dieser Reihenfolge:

| | Lage | Entscheidung | Quelle der Fahrt |
|---|---|---|---|
| a | keine gültige Antwort der KI | nicht fahren, melden, Ende | – |
| b | eine Grenze ist erreicht (Zimmer, Zeit, Missionen) | Ende mit Bericht | – |
| c | die KI nennt Gefahren | nichts fahren, auch nicht nach Regel; Ende mit Bericht | – |
| d | das Ziel liegt außerhalb des freigegebenen Fahrbereichs des Auftrags | nicht fahren, melden | – |
| e | die KI wählt eine neue Tür, und hier fehlt laut Angaben noch ein Ausgang | hindurch; in den ersten Aufträgen nach Ansage des Ziels und Ja des Menschen (Abschnitt 7, Punkt 3) | KI |
| f | die KI wählt eine Tür, aber hier fehlt kein Ausgang mehr | nicht fahren, als „nicht erwartet“ merken, weiter mit h | – |
| g | hier fehlt noch ein Ausgang, und es gibt einen Blickpunkt (3.6) | Fahrt nach Regel zum Blickpunkt, nur nach Ja des Menschen | Mensch |
| h | der Raum ist erledigt, in einem Raum davor fehlt noch ein Ausgang | Rückweg, genau einen Raum zurück (3.8), nur nach Ja des Menschen | Mensch |
| i | sonst | Ende mit Bericht | – |

5. Nach jeder Fahrt: Lage prüfen, Türbuch und Raumbuch schreiben.

„Umgesehen, kein neuer Ausgang“ ist ein normales Ergebnis. Der Erkunder
meldet es als gescheiterte Mission; der Bericht zeigt beides nebeneinander,
das Ergebnis der Mission unverändert und die Wertung der Buchführung.

### 3.6 Suchen im Flur: Blickpunkte

Fehlt im Flur noch eine Tür, schlägt die Vermessung Blickpunkte vor:
Stellen auf der Flurmitte, höchstens 1,0 m entfernt, mit freiem Weg dorthin
und freiem Drehkreis dort.

Regeln der ersten Fassung:
- **Nie hinter einer Türlinie.** Ein Blickpunkt liegt nie hinter der Linie
  zwischen zwei Kanten, die in derselben Wand liegen, gleich wie breit die
  Lücke vermessen ist, und nie hinter einer Öffnung, die die KI als Tür oder
  Durchgang einordnet. Er liegt mindestens 0,6 m davor.
- **„Flur geht weiter“ ist keine Tür.** Die Öffnung quer über den Flur
  (Kanten an gegenüberliegenden Längswänden) wird eigens geführt: weder
  Türnummer noch Grenze, und sie verdrängt keine Kanten dahinter. Das ist
  ein neuer Baustein der Vermessung.
- **Blickpunkte nur im Flur**, nicht in Zimmern.
- Das Budget richtet sich nach der Wandlänge, die noch nicht aus der Nähe
  gesehen ist; die Fahrt zum anderen Flurende ist eine eigene Fahrt.
- An jedem Blickpunkt eine neue Mission mit Rundblick.

**Ehrlich dazu:** Mit Türblättern, die offen im Zimmer stehen, findet auch
dichteres Schauen nicht alle Türen. Zuerst muss die Vermessung das Türblatt
hinter der Wand können (Abschnitt 5, Punkt 1).

Später: an Zwischenpunkten nur im Stand messen (2 s) und den Rundblick nur
dort drehen, wo der Laser etwas findet; und die KI „Flur geht weiter“ selbst
wählen lassen, sobald gemessen ist, wie sie diese Nummer einordnet.

### 3.7 Fahren im engen Flur

**Kein Bogen.** Gerade Stücke und Drehen auf der Stelle (Abschnitt 1,
Punkt 2).

**Halt im Flur** als zweite Form der Anfahrt: den Flur entlang bis vor die
Tür, dort im Stand neu messen, dann gerade hindurch. Der Erkunder dreht beim
Ausrichten selbst zur Tür.

**Unverändert bleiben** (das ist der Schutz, der in KI-F12 statt des Ja
galt): Türbreite 0,65 bis 0,95 m, zwei gemessene Kanten, Türachse aus der
Wand, Neumessen vor der Durchfahrt, 0,30 m frei neben der Linie, 0,37 m zum
Drehen, Wiederfinden, Kostenkarte auf dem ganzen Weg.

**Zu ändern** (Entscheidung in Abschnitt 7, Punkt 5):

| Regel | heute | Vorschlag | gemessene Untergrenze (ideale Wände) |
|---|---|---|---|
| Abstand der Aufstellung zur Türlinie | 1,5 bis 2,6 m | nach dem freien Platz vor der Tür | 0,43 bis 0,52 m |
| Winkel der Aufstellung | bis 25° | bis 90°, mit Prüfung des Drehplatzes am Standplatz | – |
| Endpunkt der Anfahrt | 1,6 bis 2,1 m mittig vor der Tür | Halt im Flur vor der Tür | – |
| Auslauf hinter der Tür | fest 0,45 m | so, dass er dort drehen kann und der Erkunder nicht vor der Gegenwand hält; im 1,3-m-Flur 0,54 bis 0,80 m hinter der Türlinie (Annahme zur Wandstärke 12 cm) | – |

Dazu: Wege an die Grenzen des Erkunders binden (Etappen vorher zählen,
Stücke nach einem Knick länger als 0,35 m, höchstens 3 Ziele je Mission).

Das alles liegt in `ki_erkundung/`, ohne Build. Am Erkunder und an der
Schutzkette ändert der Entwurf nichts. Die Reichweite der Laser-Wegmessung
für den glatten Flur ist dagegen ein Parameter des Erkunders: eigener
Auftrag im Sicherheitsbereich, nach der Simulation.

### 3.8 Rückweg

Erste Fassung: Im Zimmer nur Auslaufpunkt, Rundblick, zurück. Das Ziel
schreibt die Buchführung aus dem Türbuch; gefahren wird nach dem Ja des
Menschen mit demselben Werkzeug und denselben Prüfungen, und nicht, wenn die
KI in der Runde eine Gefahr genannt hat.

Offen ist das Wenden: Die Tür liegt im Schatten hinter ihm, und mit offenem
Blatt wird sie von hinten falsch vermessen. Vorschlag ohne Änderung am
Erkunder: den Rückweg aus den Scans des Rundblicks und dem Türbuch planen.
Das ist nicht gemessen und gehört zuerst in die Simulation.

Für den ersten Schritt im Flur wird kein Rückweg gebraucht.

### 3.9 Ende und Bericht

| Ende | Bericht |
|---|---|
| alle angegebenen Zimmer betreten | „Gefunden: …“ |
| keine Tür mehr zu finden, aber Zimmer fehlen | wie viele fehlen und wo er gesucht hat |
| eine Grenze erreicht | was bis dahin gefunden ist und wo er steht |
| keine gültige Antwort der KI, Gefahr laut KI, Halt der Schutzkette, Not-Halt, Fahrt nicht am Ziel | Grund im Wortlaut; er bleibt stehen |

Dazu immer: je Tür Zustand und Grund aus dem Türbuch; nicht erwartete
Öffnungen mit der Einordnung der KI; Zimmernamen als „laut KI“.

Grenzen der ersten Fassung: ein Versuch je Tür; 45 Minuten als
Schutzgrenze, bis die Dauer eines langen Laufs gemessen ist (geschätzt 2
bis 3 Minuten je Standplatz).

Am Ende bleibt er stehen, wo er ist. „Zurück zum Start“ kommt später.

### 3.10 Zwei Grundsätze vom 29.11.2026 (Projektinhaber, nach KI-R0)

**Allgemein statt passend gemacht.** Der Projektinhaber: „Wir sollten jetzt
die Software nicht konkret an den Flur anpassen, weil sie dann ja in anderer
Wohnung nicht funktionieren würde, sondern wir müssen ja immer
generalisieren.“ Daraus:
- **Zwei Fragen getrennt.** „Ist das eine Tür?“ beantworten Laser und KI
  gemeinsam: Kanten in einer geraden Wand, Wandstärke an der Öffnung,
  Türblatt, Breite, das Foto. Eine Öffnung mit wenig freier Tiefe dahinter
  bekommt trotzdem eine Nummer, mit Vermerk („dahinter nach 0,2 m
  belegt“). „Kann er hinein?“ beantwortet das Fahrwerkzeug so streng wie
  heute, nach dem Platz, den sein eigener Weg braucht. Gelockert wird nur,
  was angeboten wird, nicht, was gefahren wird.
- **Grenzen aus Amadeus, nicht aus der Wohnung.** Untergrenzen wie die
  kleinste befahrbare Türbreite folgen aus Gehäuse, Drehkreis und
  Messfehler, nicht aus einer bestimmten Tür. Die Küchentür (68,5 cm) ist
  ein Prüffall unter vielen.
- **Geprüft an allem, was es gibt.** Jede neue Regel wird vorher an allen
  gespeicherten echten Runden mit Angaben des Menschen (`wahrheit.json`)
  und an künstlichen Zufallszimmern geprüft (Schrank hinter der Tür,
  schmale Tür, Möbellücken, Nischen). Vorab festgelegt: mehr echte Türen,
  höchstens wenige neue falsche, und jede neue falsche lehnt das
  Fahrwerkzeug ab.

**Nicht befahrbar: der Mensch fährt nach.** Der Projektinhaber: „dass man
Räume, die der Roboter für sich als nicht befahrbar einstuft, weil zu wenig
Platz oder wegen was anderem, man dann halt manuell nachfahren kann und die
Karte dann erweitert wird.“ Daraus:
- Das Türbuch kennt den Zustand **„erkannt, nicht befahrbar“** mit Grund
  (zu schmal, dahinter belegt, kein Platz zum Ausrichten, nicht türbreit
  vermessen). Der Bericht am Ende nennt jede solche Tür mit Grund.
- Danach kann der Mensch Amadeus von Hand durch diese Tür fahren. Solange
  derselbe Stack läuft, schreibt die Kartierung dabei weiter; die Karte
  wächst um den Raum. Das Raumbuch führt ihn als **„vom Menschen
  erschlossen“**.
- Amadeus fährt dorthin später nie selbst, solange die Tür als nicht
  befahrbar gilt; ein Ziel in diesem Raum endet vor der Tür.
- Offen, vor dem Bau zu klären: ob die Handsteuerung im Stack der KI-Linie
  (Fahrtor, `nahsensoren:=false`) überhaupt freigegeben ist; dass dabei der
  Mensch allein bremst (ohne Nahsensoren sieht der Kollisionsmonitor
  nichts); und dass die Karte einen Neustart heute nicht übersteht (sie muss
  im selben Lauf erweitert werden oder später gespeichert und fortgeführt
  werden können).

**Die KI als zweites Auge für Türen ohne Nummer (gebaut 29.11.2026, Schalter `--tuer-ohne-nummer`, Vorgabe aus; Messung an den gespeicherten Runden: KI-R0S, Teil B).**
Der Projektinhaber fragte, warum die KI die Küchentür und die
Schlafzimmertür nicht auf dem Foto erkannt habe. Sie bekommt nur die
vermessenen Nummern und wählt nur aus ihnen; eine Tür ohne Nummer kann sie
heute nicht melden. Vorschlag: Die Frage bekommt ein Feld „Tür ohne
Nummer“ (Foto, links, Mitte oder rechts). Das ist ein Hinweis, kein
Fahrziel: Die Vermessung sieht in dieser Richtung genauer nach und schreibt
den Grund, warum dort keine Lücke entstand; gefahren wird weiter nur durch
eine vermessene, vom Fahrwerkzeug geprüfte Öffnung. Wie oft die KI dabei
Türen sieht, die keine sind, wird an den gespeicherten Runden gemessen,
bevor es gebaut wird.

**Zweitblick (gebaut 30.11.2026, Schalter `--zweitblick`, Vorgabe aus).**
KI-R0S Teil B zeigte: Das Feld in der ersten Frage findet Türen ohne
Nummer, verschlechtert aber die Einordnung der Nummern. Der Laser allein
trennt eine Tür mit Schrank dahinter nicht von einer Lücke zwischen Möbeln
(Versuch `tuer_belegt`). Deshalb Laser und Foto zusammen, in drei Schritten
nach der unveränderten ersten Frage: (1) eigene Frage „Siehst du offene
Türen ohne Nummer?“ (Foto, Seite); (2) nur in diesen Richtungen misst die
Vermessung mit `tuer_belegt` nach; (3) nur zu dort neu gefundenen
Öffnungen fragt die KI, was sie sind. Das Ergebnis ist der Zustand
„erkannt, nicht befahrbar“ (3.10) mit Maßen und Art; gefahren wird weiter
nur durch eine Öffnung der ersten Frage. Wahl, Wahl-Datei und
Fahrwerkzeug bekommen nichts davon.

## 4. Schutz ohne Nahsensoren über mehrere Räume

**Geltung heute:** Der Schalter `nahsensoren:=false` gilt laut Konzept §6a
und MASTERPLAN §10.3 nur für Laborproben mit freigeräumtem Weg („kein
Betrieb für die Wohnung“). Flur und Zimmer brauchen dafür eine ausdrückliche
Entscheidung des Projektinhabers mit Nachtrag in beiden Unterlagen
(Abschnitt 7, Punkt 1).

**Was sich gegenüber KI-F12 ändert:** Dort gab es einen Raum, ein Ziel, eine
Drehung, und der Mensch erklärte vorher „rundherum 50 cm frei“. Jetzt gibt
es mehrere Drehungen (üblich 7 bis 9 je Lauf, meist im Flur), mehrere Ziele,
und der Mensch sieht nicht mehr alles.

| Phase | Was Amadeus selbst prüft | Was niemand sieht | Bedingung |
|---|---|---|---|
| Rundblick | Drehplatz aus Laser, Karte und Türbuch (3.5) | alles, was in 75 cm Höhe nicht zu sehen ist | Im Flur steht nichts dergleichen; hinter jeder offenen Tür ist eine Zone frei, die der Mensch vor dem Start erklärt hat |
| Fahrt im Flur | Laserstreifen, Halt auf Laserhöhe | Niedriges; Schwellen, Teppichkanten, Kabel | Flur frei; der Mensch steht mit Abstand hinter ihm |
| Durchfahrt | wie KI-F12 | den Boden hinter der Tür sieht auch der Mensch nicht: Amadeus füllt die Tür | Zone hinter der Tür vorher frei erklärt; das Ziel wird angesagt |
| im Zimmer | Drehplatz | Bett, Sofa, Tisch, Wanne | Er fährt nur bis zum Auslaufpunkt in der Zone; dort kein Weiterfahren, keine Blickpunkte |
| Rückweg | Neumessen, Laserbild, Kostenkarte | was seit dem Hinweg dazukam | Der Mensch steht nicht in der Tür und nicht im Flur davor |

Dazu für den ganzen Lauf: keine weiteren Personen und keine Tiere in den
offenen Räumen; Türblätter stehen fest; der Mensch hat den Funk-Not-Halt in
der Hand und bleibt bis zu 45 Minuten aufmerksam statt 5.

**Der Platz des Menschen im Flur ist offen.** Neben dem drehenden Roboter
bleiben je Seite 0,26 m. Der Mensch steht also davor oder dahinter und ist
dann im Laserbild und im Foto. Ob er dabei Türen verdeckt oder als Öffnung
erscheint, ist nicht gemessen.

**Die Größe der Zone hinter einer Tür** (Türachse, Auslaufpunkt, Drehkreis
mit Reserve) wird nach der Simulation festgelegt.

## 5. Was der Entwurf noch nicht löst

1. **Türblatt offen im Zimmer:** neue Regel der Vermessung nötig (läuft von
   der ersten Kante eine gerade Fläche in den Raum, liegt der Pfosten dort,
   wo sie die Flurwand trifft, nicht an der Blattspitze). Großer Umbau in
   `ki_erkundung/`, mit Tests für 45 bis 110°. Als Zwischenlösung zu prüfen:
   Messplatz 0,5 m längs neben der Türmitte.
2. **Scheinöffnung quer über den Flur** und **schräg gesehene Türen** („Tür
   vermutet“ statt still verworfen): zwei weitere Bausteine der Vermessung.
3. **Fotos aus der Nähe:** Erkennt die KI eine Tür, von der sie nur einen
   Ausschnitt in Brusthöhe sieht? Nur mit echten Fotos zu messen.
4. **Glatter Flur:** Die Wegmessung der Etappe kann scheitern.
5. **16 Etappen je Mission** reichen für Tür plus Flurstück nur knapp.
6. **Ein Halt sperrt bis zum Neustart**, und der Neustart löscht die Karte.
7. **Die Karte und der Kreisel über 30 Minuten und mehrere Räume** sind am
   Roboter nie gemessen.
8. **Zimmer hinter Zimmern, zwei Türen in denselben Raum, Durchgänge breiter
   als 0,95 m, Glastüren und Spiegel, ein Türblatt im Flur.**
9. **Wenden und Rückweg** (3.8).

## 6. Schritte

Zuerst hier, ohne Roboter:

| Schritt | Inhalt | Zeigt |
|---|---|---|
| S1 | zwei Missionen mit Rundblick und zwei Läufe der Ablaufhilfe im selben Stacklauf, alte Welt | die Annahme, auf der alles steht |
| S2 | Vermessung im Flur als reine Rechentests: Türblatt hinter der Wand, „Flur geht weiter“, „Tür vermutet“ | Türen mit Blatt werden von vorn richtig vermessen |
| S3 | neue Welt mit 1,3 m breitem Flur (Maße vom Projektinhaber); Türbuch schreiben und lesen | der Rückweg wird nicht als Ziel angeboten |
| S4 | Halt im Flur, Regeln nach Platz | durch eine Seitentür |
| S5 | Blickpunkte; Stirntür mit offenem Blatt; glatter Flur | alle Türen des Flurs gefunden |
| S6 | Angaben zur Wohnung, Rückweg, Ende | Zimmer, Flur, Zimmer, zurück, nächstes Zimmer, Ende mit Bericht |

Am Roboter, je Auftrag eine Änderung, Kriterien und Rückfall je Auftrag:

| Auftrag | Inhalt | Bewegung |
|---|---|---|
| R0 (KI-R0, ausgeführt 29.11.; Ergebnis im Archiv) | **Flur im Stand:** Christopher stellt Amadeus an mehrere Plätze im Flur; Laser und Fotos, die KI ordnet ein, Christopher sagt, was die Nummern wirklich sind | keine, ohne Motorfreigabe |
| R1 | durch die Labortür wie KI-F12, dann im selben Lauf ein zweiter Rundblick im Flur; das Türbuch liest mit | neu nur die zweite Drehung |
| R2a | eine gerade Etappe im Flur, dann den Flur entlang bis zum Halt vor einer Seitentür; dort nur neu messen | Flurfahrt |
| R2b | durch die Seitentür, mit Ja | Durchfahrt aus dem Flur |
| R3 | Suchen im Flur (Blickpunkte), mit Ja | mehrere Standplätze |
| R4a | Rückweg aus dem Zimmer, mit Ja | Wenden und zurück |
| R4 | der ganze Ablauf mit Angaben | – |

R0 braucht nichts Neues und zeigt am echten Flur, was heute nur gerechnet
ist: was die Vermessung mit echten Türblättern anbietet und was die KI aus
Fotos aus der Nähe macht.

## 7. Entscheidungen des Projektinhabers

1. **Nahsensoren aus über das Labor hinaus:** im Flur; in Zimmern nur in der
   erklärten Zone hinter der Tür. Mit Nachtrag in MASTERPLAN §10.3 und
   Konzept §6a. Der Satz vom 29.11. („erstmal weiter abgeschalten“) fiel
   zusammen mit dem Wunsch nach Flur und Räumen; dieser Entwurf nimmt ihn
   nicht stillschweigend als Freigabe für Zimmer.
2. **Was dafür aus dem Weg kommt:** im Flur alles, was in 75 cm Höhe nicht
   zu sehen ist (Schuhregal); hinter jeder offenen Tür die Zone.
3. **Das Ja des Menschen:** in den ersten Aufträgen vor jeder neuen Tür (mit
   Ansage des Ziels); für Fahrten nach Regel (Blickpunkt, Rückweg), bis eine
   eigene Quelle dafür im Erkunder freigegeben ist. KI-F12 fuhr ohne Ja; das
   galt für diesen Auftrag und einen Raum.
4. **Missionen in Kette von selbst** und **das Gesamtende durch die
   Buchführung:** Ist das noch Ziel- und Suchwahl oder ein zweiter Aufseher
   (MASTERPLAN §10.1 Nr. 5)? Mit Nachtrag dort und in der Rollentabelle des
   Konzepts (§3).
5. **Gelockerte Regeln des Fahrwerkzeugs** (Tabelle in 3.7).
6. **Parameter des Erkunders** (Etappen je Mission, Reichweite der
   Wegmessung): eigener Auftrag im Sicherheitsbereich nach der Simulation.
7. **Die Zahlen bekommt die Buchführung, nicht die KI** (3.2).
8. **Maße des Flurs** für die Simulation (Länge, Lage der Türen, wohin die
   Blätter öffnen, Regale) und der **freigegebene Fahrbereich**.

## 8. Was die Gegenprüfung am ersten Entwurf geändert hat

- Der Satz „Die Angaben begrenzen, sie erlauben nichts; eine falsche Angabe
  kann nie etwas Gefährliches bewirken“ war falsch und ist gestrichen
  (3.2).
- Fahrten ohne Wahl der KI (Blickpunkt, Rückweg) waren nicht als Abweichung
  von „Wählt die KI nicht, fährt Amadeus nicht“ benannt; jetzt mit Quelle
  und Ja (3.1, 3.5).
- Es fehlte die Zeile „keine gültige Antwort der KI“ (3.5 a).
- Der Schutz ohne Nahsensoren galt nur dem Flur; jetzt je Phase, mit Zonen
  in Zimmern und der fälligen Entscheidung (4, 7).
- Das Türbuch entstand nur bei Erfolg; jetzt nach jeder Fahrt aus der Lage
  (3.3).
- Blickpunkte konnten durch eine nicht türbreit vermessene Tür führen
  (3.6).
- Die Fragen ließen den Flur ungeklärt und fragten nie nach der Zahl der
  Türen; jetzt sechs Fragen für Wohnungen mit Zimmern am Flur (3.2).
- Das Türblatt im Zimmer, die Scheinöffnung quer über den Flur und die
  Fotos aus der Nähe fehlten (2, 5).
- Der Standschritt R0 fehlte; R2 und R4 bündelten mehrere Änderungen (6).
- Zahlen berichtigt: Rechenwerte als solche bezeichnet, „5 von 5“ mit
  Bedingung, Auslauf im Flur nach Formel statt „Flurmitte“.

# Raum für Raum – Entwurf der Logik

**Entwurf 0.1 · 29.11.2026 · Vorschlag, nichts davon ist gebaut.** Gehört zum
[Konzept](KONZEPT.md) (Stufe KI-3). Den Stand führt nur [STATUS.md](STATUS.md).
Dieser Entwurf ist keine Software- oder Realabnahme und keine Fahrfreigabe.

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

1. **Angaben des Anwenders vor dem Start: ja, sinnvoll.** Mit einer festen
   Rolle: **Die Angaben begrenzen, sie erlauben nichts.** Durch eine Tür
   fährt Amadeus weiter nur, wenn die KI sie wählt und die Vermessung sie
   bestätigt. Die Angaben sagen, wann er aufhört zu suchen und wohin er nie
   fährt. Eine falsche Angabe kann ihn deshalb nur weniger tun lassen, nie
   etwas Gefährliches.
2. **Bögen braucht er nicht.** Gemessen: Drehen auf der Stelle braucht quer
   0,61 m (90°) bis 0,74 m (ganze Drehung); ein Bogen braucht mehr, nicht
   weniger. Was im Flur wirklich fehlt: Das Fahrwerkzeug verlangt heute
   1,5 m Platz vor jeder Tür. Den gibt es in einem 1,3 m breiten Flur nicht.
   Nötig sind Abbiegen aus der Flurmitte und Regeln, die sich nach dem Platz
   richten.
3. **Die Tür, durch die er kam, ist nie ein neues Ziel.** Als Rückweg braucht
   er sie trotzdem: Aus einem Zimmer mit nur einer Tür käme er sonst nicht
   mehr heraus.
4. **Ein Rundblick am Flureingang reicht nicht.** Türen in den Seitenwänden
   sieht der Laser nur, wenn er höchstens etwa 1,25 m davor steht. Amadeus
   muss im Flur in Schritten vorrücken und sich mehrmals umsehen. Genau
   dafür sind die Angaben wertvoll: Er weiß, wie viele Türen er noch finden
   muss, und hört weder zu früh noch nie auf.

## 2. Bestand – was heute gilt (geprüft am 29.11.2026)

Vier Prüfungen am Code und mit eigenen Messungen (Planungsfunktionen der
KI-Linie und Einzelfunktionen des Erkunders an künstlichen Laserbildern;
kein Stacklauf, kein Roboter). Künstliche Wände sind ideal; ein echter Flur
ist schlechter.

**Mehrere Türen in einem Lauf**
- Der Erkunder nimmt im selben Stacklauf eine weitere Mission an. Jede
  Mission beginnt mit einem vollen Rundblick und wartet dann auf ein
  Fahrziel (gelesen). Am Roboter und in der Simulation ist eine zweite
  Mission bisher nur ohne Rundblick gefahren (KI-F6, KI-F7).
- Die Karte bleibt nur, solange der Stack läuft. Ein Neustart beginnt mit
  leerer Karte (gelesen).
- Je Mission: höchstens 3 Fahrziele mit je 3 Punkten, 2,5 m je Strecke,
  4 m je Ziel, zusammen 16 Etappen (real 5 bis 6 m); ein Folgeziel muss in
  120 s kommen (gemessen). Die Grenzen lassen sich als Parameter beim Start
  ändern, ohne Build; das ändert Fahrgrenzen und braucht eine Entscheidung.
- Es gibt kein reines Drehen, keine Blickrichtung am Ziel, kein Rückwärts.
  Er dreht nur zu einem Punkt, der mehr als 0,35 m entfernt ist, und fährt
  danach mindestens 0,36 m (gemessen).
- **Beim Drehen prüft der Erkunder keinen Platz** (gelesen). Der Kreis der
  vorderen Ecken hat 0,36 bis 0,39 m Halbmesser.
- **Ein einziger Halt wegen Radsensor oder Kreisel sperrt in der
  Etappenfahrt alles bis zum Neustart** (gelesen, am Roboter nicht
  beobachtet; in den gelungenen Läufen kam keiner vor). Nach dem Neustart
  ist die Karte weg.

**Der enge Flur**
- Mittig im 1,3-m-Flur bleiben beim Drehen 0,26 m Luft, an einer Stelle mit
  1,0 m noch 0,11 m (gerechnet).
- Fährt er quer auf eine Wand zu, hält der Erkunder ab 0,59 bis 0,63 m
  Abstand. Die Einfahrt in den Flur mit 0,45 m Auslauf braucht 1,10 m freie
  Tiefe hinter der Türlinie (gemessen). Hängen gegenüber Jacken auf
  Laserhöhe, kann schon das scheitern.
- **Was niedriger als etwa 75 cm ist, sieht ohne Nahsensoren keine Prüfung**,
  auch nicht die Prüfung des Drehplatzes. Ein 30 cm tiefes Schuhregal neben
  der Flurmitte liegt im Drehkreis.
- Die Wegmessung einer Etappe mit dem Laser misst in einem glatten Flur
  ohne Merkmal auf 4 m voraus keinen Weg; die Etappe scheitert dann
  (gemessen an nachgebildeten Laserbildern). Ein Parameter (8 m Reichweite)
  hilft bis etwa 5,5 m Sicht.

**Das Fahrwerkzeug im Flur**
- Mit den heutigen Regeln fährt es im Flur von 1,0 bis 1,5 m Breite durch
  keine Seitentür: „zu nah an der Tür … bitte auf 1.5 bis 2.6 m
  zurückstellen“. Die Anfahrt stellt ihn 1,6 bis 2,1 m vor die Tür; das
  geht erst ab etwa 2,6 m Flurbreite. Nur eine Tür in der Stirnwand geht
  manchmal (gemessen).
- Hängen nur Abstand und Winkel der Aufstellung vom Platz ab, nehmen
  dieselben Prüfungen die gerade Durchfahrt aus der Flurmitte an (5 von 5,
  Türen 0,72 und 0,85 m). Von dort misst der Laser die Tür auf 1 cm genau.
- Seitentüren 1,5 m und 3 m weiter den Flur entlang werden nicht türbreit
  vermessen (Vermerk „zu_flach“), nur wenn ihre Mitte 0 bis etwa 1,25 m
  voraus liegt.
- Nach hinten ist der Laser 68° blind (Mast). Die Tür im Rücken wird im
  Stand nie vermessen.

**Türgedächtnis**
- Mitte und Achse der gefahrenen Tür stehen heute in keiner Datei.
- Von hinten wird die gefahrene Tür nur an 2 von 5 Standplätzen wieder als
  dieselbe erkannt, wenn ein offenes Türblatt daneben steht (zu breit und
  bis 0,49 m zu tief vermessen). Mitten zu vergleichen reicht nicht.
- In der Simulation liegt dieselbe Tür in der Karte 1 bis 7,5 cm
  auseinander. Am Roboter ist das über mehrere Räume nie gemessen.

## 3. Die Logik

### 3.1 Grundsätze

1. **Die KI wählt, die Vermessung prüft, die Schutzkette fährt.** Bleibt.
2. **Angaben begrenzen, sie erlauben nichts.**
3. **Das Gedächtnis liegt beim Roboter** (Türbuch, Raumbuch), nicht bei der
   KI. Die KI bekommt jede Frage neu.
4. **Eine Mission je Standort:** einmal umsehen, dann genau eine
   Entscheidung.
5. **Er fährt nur durch offene Türen.** Eine geschlossene Tür ist die
   Grenze. Was er nicht betreten soll, bleibt zu.
6. **Jede Unsicherheit endet im Stand mit einem genannten Grund.** Kein
   stiller Rückfall, kein Raten.

### 3.2 Angaben zur Wohnung (vor dem Start)

Fünf kurze Fragen. Als Raum zählt, was durch eine Tür getrennt ist.

| Nr. | Frage | Wozu |
|---|---|---|
| 1 | In welchem Raum steht Amadeus? | Anfang des Raumbuchs |
| 2 | Welche Räume soll er außerdem finden? (Namen) | Daraus die Zahl der Räume: Er hört auf, wenn er so viele betreten hat. Die Namen bekommt die KI als Auswahl für den Raumnamen |
| 3 | Welche davon erreicht man nicht direkt vom Flur, sondern nur durch einen anderen Raum? (meist: keine) | Je Raum die Zahl der Türen, die er dort noch finden muss. In einem Zimmer ohne weiteren Ausgang sucht er nicht |
| 4 | Stehen die Türen zu diesen Räumen ganz offen, und sind alle anderen zu (Wohnungstür, Balkon, Abstellraum, Räume, in die er nicht soll)? | Voraussetzung. Geschlossene Türen sind die Grenze |
| 5 | Gibt es eine Stufe oder Treppe nach unten, die er erreichen könnte? | Wenn ja: nur bei geschlossener Tür davor. Ohne Nahsensoren sieht er keine Stufe |

Die Antworten liegen in einer Datei auf dem Roboter, nicht im Repository.

**Wie die Angaben wirken:**
- **Obergrenze:** Er betritt höchstens so viele Räume wie angegeben und
  fährt aus einem Raum durch höchstens so viele neue Türen, wie dort laut
  Angaben abgehen. Sieht die KI mehr, fährt er nicht hin und meldet es.
- **Suchziel:** Fehlen in einem Raum noch Türen, sucht er weiter (3.6), bis
  die Grenze für diesen Raum erreicht ist. Dann meldet er, was fehlt.
- **Sackgasse:** In einem Raum ohne weiteren Ausgang wird eine Wahl der KI
  nicht gefahren. Das schützt vor Spiegelschrank, Fenster und Balkontür.
- **Ohne Angaben** fährt Amadeus wie heute durch höchstens eine Tür.

**Wenn die Angaben nicht stimmen:**

| Fall | Was Amadeus tut |
|---|---|
| mehr offene Türen als angegeben | nimmt die angegebene Zahl, meldet die übrigen, fährt nicht hin |
| weniger gefunden als angegeben | sucht bis zur Grenze, meldet dann „nicht gefunden“ mit dem Ort, an dem er gesucht hat |
| eine Tür ist doch zu | sie wird nicht angeboten; wie „weniger gefunden“ |
| zwei offene Türen führen in denselben Raum | erste Fassung: bitte eine schließen. Sonst zählt er den Raum doppelt und hört zu früh auf |

**Die Zahlen bekommt nicht die KI, sondern die Buchführung.** Eine KI, der
man sagt „hier müssen noch zwei Türen sein“, findet leicht zwei, auch wo
keine sind. Sie ordnet weiter jede Nummer einzeln ein. Ob ein Hinweis ihr
hilft oder schadet, lässt sich später an den gespeicherten Runden messen.

### 3.3 Türbuch

Eine Datei auf dem Roboter, gebunden an den laufenden Stack (nach einem
Neustart gilt sie nicht mehr, weil die Karte neu beginnt).

Je Tür: Ort beider Pfosten und der Mitte in der Karte, Achse, vermessene
Breite, die Blickrunde, aus der sie stammt, und ein Zustand:

| Zustand | Bedeutung |
|---|---|
| gesehen | vermessen, von der KI als Tür oder Durchgang eingeordnet, noch nicht gefahren |
| gefahren | hindurchgefahren, von welchem Raum in welchen, wann, mit seiner eigenen Spur durch die Tür |
| abgelehnt | mit Grund: laut KI keine Tür; vom Werkzeug nicht befahrbar; laut Angaben nicht erwartet |
| versucht | Zahl der Fahrversuche; nach zwei Fehlversuchen gilt die Tür als nicht befahrbar |

**Geschrieben** wird beim Satz „Durchfahrt abgeschlossen.“ Dann kennt das
Werkzeug die Tür von vorn gemessen, ihre Achse und die Lage am Ende.

**Wiedererkannt** wird eine gefahrene Tür nicht nur über ihre Mitte:
1. Jede Öffnung, deren Linie zwischen den Pfosten seine eigene Spur kreuzt,
   ist die Tür, durch die er kam.
2. Jede Öffnung, die im Blickwinkel zwischen den gemerkten Pfosten liegt,
   gehört zu dieser Tür (auch wenn sie mit offenem Blatt zu breit oder zu
   tief vermessen ist).
3. Erst danach der Vergleich der Mitten wie beim Wiederfinden (0,40 m).

Eine wiedererkannte gefahrene Tür bekommt **keine Nummer**. Die KI kann sie
nicht wählen. Wählt sie etwas, das beim Nachmessen doch auf eine gefahrene
Tür fällt, lehnt das Fahrwerkzeug ab.

### 3.4 Raumbuch und Zählen

Je Raum: laufende Nummer, die Tür, durch die er hineinkam, seine
Standplätze mit Blickrunden, der Name (aus den Angaben, wenn eindeutig;
sonst Vorschlag der KI aus der Liste der noch nicht gefundenen Räume), wie
viele Türen dort laut Angaben abgehen und wie viele gefunden sind.

**Gezählt werden betretene Räume, nicht Namen.** Jede erste Durchfahrt
durch eine neue Tür ist ein neuer Raum. Ein falscher Name der KI ändert die
Zählung nicht; den Namen bestätigt später der Mensch (Stufe KI-4).

### 3.5 Ablauf

Vor jedem Missionsstart prüft die KI-Linie aus dem Laserbild, ob der
Drehkreis am Standplatz frei ist. Wenn nicht: keine Mission, Meldung.

Dann je Mission:
1. Rundblick, Vermessung der Öffnungen.
2. Abgleich mit dem Türbuch: Der Rückweg und gefahrene Türen bekommen keine
   Nummer.
3. Die KI ordnet die Nummern ein, wählt eine oder keine und nennt den Raum.
4. Die Buchführung entscheidet, in dieser Reihenfolge:

| | Lage | Entscheidung |
|---|---|---|
| a | eine Grenze ist erreicht (Zahl der Räume, Zeit, Zahl der Missionen) | Ende mit Bericht |
| b | die KI nennt Gefahren | nicht fahren, Ende mit Bericht (wie seit 28.11.) |
| c | die KI wählt eine neue Tür, und hier ist laut Angaben noch ein Ausgang offen | hindurch (Fahrwerkzeug wie heute) |
| d | die KI wählt eine Tür, aber hier ist laut Angaben kein Ausgang mehr offen | nicht fahren, als „nicht erwartet“ merken, weiter mit e |
| e | hier fehlt noch ein Ausgang, und es gibt einen Blickpunkt (3.6) | zum Blickpunkt |
| f | der Raum ist erledigt, im vorigen Raum ist noch etwas offen | Rückweg (3.8) |
| g | sonst | Ende mit Bericht |

5. Nach jeder Fahrt: Ergebnis ins Türbuch und Raumbuch, dann die nächste
   Mission am neuen Standplatz.

„Umgesehen, kein neuer Ausgang“ ist ein normales Ergebnis, kein Fehler (der
Erkunder meldet es heute als gescheiterte Mission).

### 3.6 Suchen im Flur: Blickpunkte

Fehlt in einem Raum noch ein Ausgang, schlägt die Vermessung Blickpunkte
vor: Stellen in der Mitte des freien Raums, höchstens 1,0 m entfernt, in
einer Richtung mit langer freier Strecke, mit freiem Weg dorthin und freiem
Drehkreis dort. Im Flur liegen sie auf der Flurmitte.

Regeln der ersten Fassung:
- Zuerst die Richtung mit der längeren freien Strecke, bis zu ihrem Ende;
  dann die andere.
- An jedem Blickpunkt eine neue Mission mit Rundblick (ein Mechanismus für
  alles).
- Höchstens vier Blickpunkte je Raum (Vorschlag).
- Nie durch eine gefahrene Tür, nie durch eine türbreite Öffnung: Das ist
  eine Tür, kein Blickpunkt.

Der Laser sucht die Öffnungen, die KI beurteilt sie. Später, zum Sparen von
Zeit: an Zwischenpunkten nur im Stand messen (2 s) und den Rundblick nur
dort drehen, wo der Laser eine türbreite Öffnung findet.

### 3.7 Fahren im engen Flur

- **Kein Bogen.** Gerade Stücke und Drehen auf der Stelle. Das braucht am
  wenigsten Platz.
- **Halt im Flur** als zweite Form der Anfahrt: den Flur entlang bis zur
  Flurmitte vor der Tür, dort im Stand neu messen (beide Kanten liegen dann
  bei ±46° bis ±59°), dann gerade hindurch. Der Erkunder dreht beim
  Ausrichten selbst zur Tür.
- **Regeln nach Platz statt fester Zahlen:** Abstand und Winkel der
  Aufstellung, Endpunkt der Anfahrt, Auslauf hinter der Tür. Unverändert
  bleiben: Türbreite 0,65 bis 0,95 m, zwei gemessene Kanten, Türachse aus
  der Wand, 0,30 m frei neben der Linie, 0,37 m zum Drehen, Wiederfinden,
  Kostenkarte auf dem ganzen Weg.
- **Drehplatz prüfen**, sobald er an einem Punkt mehr als 10° dreht, und
  vor jedem Rundblick.
- **Auslauf hinter der Tür nach Platz:** so, dass er dort drehen kann und
  der Erkunder nicht vor der Gegenwand hält. Im engen Flur heißt das
  Flurmitte; in einem Zimmer tiefer hinein.
- **Wege an die Grenzen des Erkunders binden:** Etappen vorher zählen,
  Stücke nach einem Knick länger als 0,35 m, höchstens 3 Ziele je Mission.

Das alles liegt in `ki_erkundung/`, ohne Build. Am Erkunder und an der
Schutzkette ändert der Entwurf nichts.

### 3.8 Rückweg

Wenn ein Raum erledigt ist und im vorigen Raum noch etwas offen ist, fährt
Amadeus durch die Tür zurück, durch die er kam. Das Ziel schreibt die
Buchführung aus dem Türbuch; die KI wird dafür nicht gefragt. Gefahren wird
mit demselben Werkzeug und denselben Prüfungen.

Offen ist das Wenden: Die Tür liegt im blinden Sektor hinter ihm. Vorschlag
ohne Änderung am Erkunder: im Zimmer tiefer hineinfahren, beim Rückweg
zuerst ein kurzes Stück zur Seite, dann liegt die Tür im Blick des Lasers
und die Anfahrt arbeitet wie in KI-F12, Lauf 2 (Tür 82° seitlich). Zuerst in
der Simulation zu zeigen.

Für den ersten Schritt im Flur wird kein Rückweg gebraucht.

### 3.9 Ende und Bericht

Enden kann die Erkundung so:

| Ende | Bericht |
|---|---|
| alle angegebenen Räume betreten | „Gefunden: …“ |
| keine offene Tür mehr, aber Räume fehlen | „Gefunden: … Nicht gefunden: … Gesucht habe ich im Flur an vier Stellen.“ |
| eine Grenze erreicht (Zeit, Missionen, zwei Fehlversuche an einer Tür) | was bis dahin gefunden ist und wo er steht |
| Halt der Schutzkette, Not-Halt, Gefahr laut KI | Grund im Wortlaut; er bleibt stehen |
| nicht erwartete Öffnungen | Liste, je mit der Einordnung der KI; nicht gefahren |

Vorschlag für die Grenzen: höchstens 2 × (Räume − 1) + 2 Durchfahrten,
höchstens vier Blickpunkte je Raum, zwei Versuche je Tür, 45 Minuten.

Am Ende bleibt er stehen, wo er ist. „Zurück zum Start“ kommt später.

## 4. Schutz ohne Nahsensoren über mehrere Räume

Der Projektinhaber hat entschieden, die Nahsensoren abgeschaltet zu lassen.
Dann gilt über mehrere Räume:

- **Alles Niedrige muss aus dem Weg, auch am Rand.** Im Labor genügte ein
  freier Weg. Im Flur dreht Amadeus sich mehrmals; ein Schuhregal, das der
  Laser nicht sieht, liegt im Drehkreis. Vorschlag: Für Fahrten im Flur
  ohne Nahsensoren steht dort nichts unter 75 cm.
- **Der Mensch geht mit.** Er bleibt hinter Amadeus, sieht ihn und das Ziel
  und hat den Funk-Not-Halt in der Hand; nie in der Tür, auf die Amadeus
  zufährt.
- **Geschlossene Türen sind die Grenze** (Wohnungstür, Balkon, Treppe).
- **Die Prüfung des Drehplatzes** macht die KI-Linie selbst, weil der
  Erkunder sie nicht macht.
- **Ein Halt der Schutzkette beendet die Erkundung** an Ort und Stelle. Der
  Bericht sagt, was bis dahin gefunden ist. Weiterfahren nach einem Halt
  wäre eine Änderung am Erkunder (Sicherheitsbereich, eigener Auftrag).

## 5. Was der Entwurf noch nicht löst

- **Glatter Flur:** Die Wegmessung der Etappe kann dort scheitern. Zuerst in
  der Simulation messen; der Parameter für 8 m Reichweite ist eine
  Fahrgrenze und braucht eine Entscheidung.
- **16 Etappen je Mission** reichen für Tür plus Flurstück nur knapp.
- **Ein Halt sperrt bis zum Neustart**, und der Neustart löscht die Karte.
- **Die Karte über 30 Minuten und mehrere Räume** ist am Roboter nie
  gemessen.
- **Zwei Türen in denselben Raum** zählt die erste Fassung doppelt.
- **Durchgänge breiter als 0,95 m** fährt das Werkzeug nicht.
- **Türblatt im Flur:** Öffnet eine Tür in den Flur, versperrt das Blatt bis
  zu 0,95 m von 1,3 m.

## 6. Schritte

Zuerst hier, ohne Roboter:

| Schritt | Inhalt | Zeigt |
|---|---|---|
| S1 | zwei Missionen mit Rundblick und zwei Läufe der Ablaufhilfe im selben Stacklauf, alte Welt | die Annahme, auf der alles steht |
| S2 | neue Welt mit 1,3 m breitem Flur (Maße vom Projektinhaber); Türbuch schreiben und lesen | der Rückweg wird nicht als Ziel angeboten |
| S3 | Halt im Flur, Regeln nach Platz | durch eine Seitentür |
| S4 | Blickpunkte; glatter Flur | alle Türen des Flurs gefunden |
| S5 | Angaben zur Wohnung, Rückweg, Ende | Labor, Flur, Zimmer, zurück, nächstes Zimmer, Ende mit Bericht |

Am Roboter, je Auftrag eine Änderung:

| Auftrag | Inhalt |
|---|---|
| R1 | durch die Labortür wie KI-F12, dann im selben Lauf ein zweiter Rundblick im Flur; das Türbuch erkennt den Rückweg, die KI ordnet ein; **keine weitere Fahrt** |
| R2 | aus dem Flur durch eine Seitentür (Halt im Flur) |
| R3 | Suchen im Flur (Blickpunkte) |
| R4 | der ganze Ablauf mit Angaben und Rückweg |

## 7. Was der Projektinhaber dafür nennt oder entscheidet

- Maße des Flurs für die Simulation: Länge, wo die Türen sitzen, wohin die
  Blätter öffnen, Tiefe von Jacken- und Schuhregal.
- Ob für die Flurfahrten alles Niedrige aus dem Flur kommt.
- Die Freigabe für das Drehen und Fahren im Flur und im nächsten Raum
  (bisher: Laborraum und der Flur unmittelbar hinter der Labortür).
- Später, nach der Simulation: ob die Grenzen des Erkunders (Etappen,
  Laserreichweite) als Parameter angehoben werden.

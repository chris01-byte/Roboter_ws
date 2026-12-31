# KI-Erkundung – aktueller Status

**GEPARKT seit 02.12.2026, Entscheidung des Projektinhabers:** „Und Türen automatisch erkennen und Wohnung automatisch kartografieren legen wir jetzt erstmal auf Eis. Oder?“
Die KI-Erkundung hat keinen Auftrag und wird nicht weiterentwickelt; alles
bleibt erhalten (Schalter aus, Aufnahmen und Werkzeuge unverändert).
Gearbeitet wird am Werkzeug „Wohnung kartografieren“
([docs/handkartierung/KONZEPT.md](../docs/handkartierung/KONZEPT.md),
MASTERPLAN §11). Alles Folgende beschreibt den Stand beim Parken.
- **Anlass:** Standortbestimmung am 02.12.2026 („zu sehr overfitten“): alle
  echten Aufnahmen aus einer Wohnung; drei Tage an Türen ohne Nummer brachten
  höchstens eine von vier Stellen; im Flur sendete das Fahrwerkzeug nirgends
  ein Ziel (KI-R0).
- **Erreicht und erhalten:** Die KI entscheidet an den gespeicherten
  Aufnahmen in 28 von 32 Runden richtig (23-mal die richtige Tür, 5-mal zu
  Recht keine; nie eine falsche, nie Glas oder Fenster; KI-R0Z, Auswertung
  ohne Schalter). Die einzelnen Nummern ordnet sie nur in etwa der Hälfte
  der Fälle richtig ein (25 bis 27 von 50). KI-F12 fuhr dreimal ohne
  Rückfrage durch die Labortür.
- **Nicht erreicht:** Türen von einem Standpunkt aus verlässlich finden
  (künstliche Türen mit offenem Blatt 16 bis 37 %); Raum für Raum.
- **Wird die Linie wieder aufgenommen,** dann mit einer vollständigen Karte
  als Maßstab und Aufnahmen aus mehr als einer Wohnung.

**30.11.2026: KI-R0Z2 ausgewertet – warum der Zweitblick nichts fand**
(Archiv [20261130-kir0z2-warum-nichts](archiv/20261130-kir0z2-warum-nichts/);
Jetson 00:49 bis 01:01 auf `331de1c`, nur Rechnen, Tests unter Humble 546):
- **Laser:** Mit dem richtigen Hinweis findet das Nachmessen Tür A an p2
  (0,81 m breit in 2,1 m, dahinter belegt). An der Küchentür (p4, p5,
  Flur) nicht: Dort sieht der Laser nur eine Kante, die Breite lässt sich
  so gar nicht messen.
- **KI:** Auf die kurze eigene Frage antwortet sie in 21 von 21
  Wiederholungen Wort für Wort gleich und ohne Hinweis (an p5: „der einzige
  sichtbare Durchgang ist mit der Nummer 1 markiert“). Mit dem Satz in der
  langen ersten Frage nannte sie an denselben Fotos Tür A und die
  Küchentür (KI-R0S Teil B). Es liegt an der Form der Frage, nicht am Sehen.
- **Folgerung (Vorschlag, nicht gebaut):** „Ist das eine Tür?“ und „Kann er
  hinein?“ trennen (RAUM_FUER_RAUM 3.10). Die KI zählt auf Fotos **ohne
  Nummern** alle Türen und Durchgänge auf, die sie sieht; das Programm
  ordnet sie über die Richtung den Nummern zu. Wo keine Nummer liegt, misst
  der Laser nach; findet er keine Breite (Küchentür), gilt die Tür als
  „erkannt, nicht befahrbar“ (Mensch fährt nach).
Kein offener Auftrag.

**30.11.2026: KI-R0Z ausgewertet – der Zweitblick schadet nicht, findet
aber noch nichts** (Archiv
[20261130-kir0z-zweitblick](archiv/20261130-kir0z-zweitblick/); Jetson ab
00:12 auf `590e0b0`, nur Rechnen, Tests unter Humble 545):
- **Erste Frage unberührt:** Wahl gleich in 34 von 34 Runden; Einordnung
  richtig 25 (ohne) und 27 (mit) von 50, also wie ohne Schalter in KI-R0S
  Teil B (27). Die Nebenwirkung des Feldes in der ersten Frage (16) ist weg.
- **Hinweisfrage fast stumm:** ein Hinweis in 34 Runden (Flur, B1 links;
  dort eine Kante ohne Gegenkante); das Nachmessen fand nichts. An p2, p4
  und p5 kein Hinweis, obwohl die KI dort in KI-R0S Teil B Tür A und die
  Küchentür nannte. Eine dritte Frage wurde nie gestellt.
- **Offen, nicht gemessen:** (A) ob die KI in der kurzen Frage die Türen
  nicht sieht oder nur die leere Liste gibt; (B) ob das Nachmessen die
  Türen überhaupt fände (sie haben nach KI-R0S Teil A nur eine Kante;
  `tuer_belegt` braucht beide Pfosten in einer Wandlinie).
- **Neu:** `werkzeuge/zweitblick_nachrechnen.py` rechnet einen Hinweis ohne
  KI nach (was neu gefunden und was verworfen wird, nur Maße).
Auftrag KI-R0Z2 ausgeführt (oben).

**30.11.2026: Zweitblick gebaut – Laser und Foto zusammen (Schalter
`--zweitblick`, Vorgabe aus).** Auf Christophers „ja“ zum kombinierten Weg.
Nach der ersten Frage, die Zeichen für Zeichen bleibt, wie sie ist:
1. eine **eigene Frage**: „Siehst du offene Türen ohne Nummer?“ (Foto, Seite);
2. **nur in diesen Richtungen** misst die Vermessung mit `tuer_belegt` nach;
3. nur zu dort **neu** gefundenen Öffnungen eine **dritte Frage**: Was ist das?
Wahl, Nachmessen der Wahl, Wahl-Datei und Fahrwerkzeug bekommen nichts
davon; neue Öffnungen sind nie wählbar (Zustand „erkannt, nicht befahrbar“).
- **Tests:** ohne ROS 526 bestanden, 3 übersprungen; mit ROS (Jazzy) 545;
  ohne Schalter genau eine Frage wie bisher; mit Schalter ist die erste
  Anfrage samt Bildern und Schema gleich, ebenso Prüfung, Nachmessen und
  Wahl-Datei.
- **Gegenprüfung** (unabhängig, nachgestellt): fünf Fehler gefunden und
  behoben – die Höchstzahl von 8 Öffnungen konnte die gesuchte Tür
  verdrängen; eine unlesbare Antwort hieß „keine Tür“; nach einem Fehler
  der ersten Frage wurde noch zweimal gewartet; mit `--mosaik` passten Text
  und Bilder nicht (jetzt immer einzelne Fotos); ein Vergleich stürzte ab.
  Bekannt, ohne Wirkung auf den Roboter: Das Lotsen-Fenster zeigt die
  zweite und dritte Frage als „verworfen, keine Wahl“; `ki_lauf.py` gibt
  den Schalter nicht weiter (gewollt).
- **Künstliche Türen** (4000, KI zeigt auf die Tür): mit Schrank dahinter
  frontal 8 % → 30 %, schräg 7 % → 56 % gefunden; mit Blatt schräg 37 % →
  61 %; ohne Blatt unverändert (91 % / 77 % → 82 %). Andere neue Öffnungen
  im Bereich: höchstens 0,08 je Tür.
- **Fehlfunde** (4000 Zufallszimmer mit Möbeln, die KI zeigt in eine
  zufällige Richtung, schlimmster Fall): in 3,6 % der Zimmer eine neue
  Öffnung, davon 12 die echte Tür. Ohne Beschränkung auf den Bereich waren
  es rund 0,6 falsche je Zimmer (Versuch `tuer_belegt`). Jede neue Öffnung
  ordnet danach die KI in der dritten Frage ein.
- **Nicht geprüft:** echte Runden und die echte KI (Auftrag KI-R0Z).
Auftrag KI-R0Z ausgeführt (oben).

**29.11.2026 (Nacht): Türblatt-Regel – erster Versuch an künstlichen Zimmern
geprüft, so nicht brauchbar.** Nach der neuen Regel „erst prüfen, dann
einbinden“ (nichts davon ist im Lauf eingeschaltet):
- **Nachgestellt:** 3000 künstliche Türen (Blatt 45 bis 110° ins Zimmer,
  Wand 8 bis 25 cm, Tür nah an der Ecke, Nachbartür, Schrank 15 bis 60 cm
  dahinter). Ohne Blatt findet die heutige Vermessung die Tür von vorn in
  92 %, schräg in 73 %; mit Blatt nur in 16 bis 34 %, mit Schrank in 7 bis
  9 %. Die Gründe sind dieselben wie am echten Flur: an einem Pfosten keine
  Gegenkante, und die Lücken in Türrichtung scheitern an der Tiefe.
- **Versuch 1, Schalter `tuer_belegt`:** Eine türbreite Lücke, deren beide
  Pfosten in einer geraden Wand liegen, wird trotz zu wenig Tiefe angeboten
  („belegt“). Gewinn: mit Schrank schräg 9 % → 58 %, frontal 7 % → 34 %.
  **Schaden:** in 9000 alten Zufallszimmern rund 5600 neue falsche
  Öffnungen (Lücken zwischen Schränken mit Fronten in einer Linie). Ein
  zweites Merkmal (Raum seitlich hinter den Pfosten) trennt nicht.
- **Grenze des Lasers:** Steht etwas weniger als 0,35 m hinter der
  Türlinie, entsteht von vorn an den Pfosten gar kein Sprung; dann findet
  keine Regel eine Kante.
- **Folgerung:** Aus dem Laserbild allein lässt sich eine Tür mit Schrank
  dahinter nicht sicher von einer Lücke zwischen Möbeln trennen; das Foto
  kann es (die KI fand Tür A und die Küchentür). Der Baustein bleibt als
  Schalter (aus), gedacht nur für den Bereich, in dem die KI eine Tür ohne
  Nummer sieht. Tests ohne ROS 517 bestanden; ohne Schalter unverändert.

**29.11.2026 (Nacht): Regel des Projektinhabers „Neue Funktionen erst
prüfen, dann einbinden“** (Konzept §8): „Neue Funktionen immer erst testen,
erst wenn die funktionieren und keine Querwirkungen existieren, in die
Hauptlinie einbinden. […] Das behalten wir so bei.“ Jede neue Funktion
kommt als Schalter mit Vorgabe aus und wird an künstlichen Zimmern und an
allen gespeicherten Runden ohne und mit Schalter verglichen. Als Nächstes
(„ja“): die Regel „Türblatt an der Scharnierseite“ in der Vermessung, so
gebaut und geprüft.

**29.11.2026 (Nacht): KI-R0S Teil B ausgewertet – der Hinweis „Tür ohne
Nummer“ an 34 gespeicherten Runden** (Archiv
[20261129-kir0s-kanten-und-hinweis](archiv/20261129-kir0s-kanten-und-hinweis/)):
- Die Wahl der KI blieb mit dem Schalter in 34 von 34 Runden gleich.
- Die KI nannte Tür A (p2) und die Küchentür (p4, p5) als Tür ohne Nummer:
  3 von 4 Szenen, in denen Christopher eine offene Tür ohne Nummer sah; die
  Schlafzimmertür (p6, p7) nannte sie nicht. Ein vierter Hinweis lag auf
  einer schon nummerierten Öffnung; in den übrigen 29 Runden keiner.
- **Nebenwirkung:** Die Einordnung der Nummern war mit dem Schalter
  schlechter (richtig 16 statt 27 von 50). Ursache noch nicht gemessen.
  Der Schalter bleibt deshalb aus.
- Die Erklärungen bestätigen Teil A: Die übersehenen Türen haben nur eine
  gefundene Kante.
**Kein offener Auftrag.**

**29.11.2026 (Nacht): KI-R0S Teil A ausgewertet – an welcher Kante die
Türen scheiterten.** Am Jetson ab 19:15 auf `6f50a0e`, nur Rechnen; Tests
unter Humble 526 bestanden. `vermessung_pruefen.py --still` an den sieben
Runden von KI-R0 zeigt bei allen übersehenen Türen dasselbe Muster: **Eine
Kante der Tür wird gefunden, die andere nicht.**
- Küchentür an p4 (links neben Nr. 2): Kante bei +20,5° in 2,16 m, „keine
  Gegenkante gefunden“.
- Küchentür an p5 (direkt voraus): Kante bei +9,3° in 2,11 m; als Gegenkante
  nur eine Wandlinie 1,64 m weiter (zu breit). Zwischen +9° und etwa −8° in
  2,1 m lägen 0,64 m, passend zur 68,5 cm breiten Tür mit dem üblichen
  Messfehler; auf der rechten Seite gibt es aber keinen Sprung.
- Schlafzimmer an p6 und p7: Kante bei +12,8° in 1,37 m, „keine Gegenkante
  gefunden“; dazu die schon bekannten zwei Lücken, die an der Tiefe
  scheiterten.
- Tür A an p2: in Blickrichtung nur Kanten in 2,9 bis 5,9 m, jede
  Gegenkante zu breit oder zu schmal.
„Suche endete an Unbeobachtetem“ heißt hier: Die Suche lief bis zum
Schatten des Masts hinter Amadeus, ohne passende Gegenkante.

**Deutung (Vermutung, passt zu allen vier Fällen und zur Rechnung an
künstlichen Fluren vom 29.11.):** Alle diese Türblätter stehen etwa 80 bis
90° ins Zimmer offen. An der Scharnierseite geht der Türrahmen dann ohne
Sprung in das Blatt über, das vom Flur weg ins Zimmer zeigt. Die
Vermessung findet eine Tür aber nur an zwei Sprüngen oder an der
Rückkehr zur Wandlinie; ein Blatt erkennt sie bisher nur, wenn es den
zweiten Pfosten verdeckt. Daraus folgt eine allgemeine Regel, keine für
diesen Flur: Endet an einer Kante ohne Gegenkante die Wand und beginnt dort
eine gerade Fläche, die vom Betrachter weg in den Raum dahinter läuft, ist
ihr Anfang der zweite Pfosten (Scharnier). Vor dem Bau zu prüfen: an
künstlichen Zimmern mit Blättern von 45 bis 110° von vorn und schräg, und
dass dadurch keine falschen Öffnungen entstehen.

**29.11.2026 (Nacht): Hinweis „Tür ohne Nummer“ gebaut (Schalter, Vorgabe
aus); KI-R0S um Teil B ergänzt.** Christopher: „Das klingt gut das machen
wir als nächstes“. Mit `--tuer-ohne-nummer` (in `trockenlauf.py` und
`ki_tuer_waehlen.py`) bekommt die Frage Punkt 6: Die KI nennt offene Türen,
an denen keine Nummer steht, mit Foto und Seite. Das ist nur ein Hinweis:
Wahl, Gültigkeit der Antwort, Wahl-Datei und Fahrwerkzeug bekommen nichts
davon; die Vermessung nennt je Hinweis, was sie in diesem Richtungsbereich
sah (Nummern, verworfene Lücken mit Grund, Kanten ohne Lücke). Ohne den
Schalter bleibt die Frage byte-gleich, und das Feld wird nicht gelesen.
Eine Gegenprüfung fand sechs Fehler (unter anderem: hochgestellte Ziffern
ließen die Prüfung abstürzen; die Auswertung zählte auch Läufe ohne
Schalter); alle behoben. Tests ohne ROS 516, mit ROS 2 Jazzy 535 bestanden.
Teil B von KI-R0S fragt die KI an allen gespeicherten Runden ohne und mit
Schalter und vergleicht ([AUFTRAG.md](AUFTRAG.md)).

**29.11.2026 (spät): Diagnose der still verworfenen Kanten gebaut, Auftrag
KI-R0S erteilt.** `lotse/kandidaten.py` kann jetzt je Kante, von der aus
keine Lücke geprüft wurde, den Grund festhalten (jede Gegenkante zu schmal,
zu breit, keine Gegenkante, liegt in einer schon gefundenen Öffnung);
`vermessung_pruefen.py --still` gibt das aus. Am Angebot und am Protokoll
ändert das nichts (Test). Tests ohne ROS 507 bestanden. KI-R0S rechnet
damit am Jetson die sieben Runden von KI-R0 nach ([AUFTRAG.md](AUFTRAG.md)).

**Zur Frage des Projektinhabers, warum die KI die Küchentür und die
Schlafzimmertür nicht auf dem Foto erkannt hat:** Die KI bekommt nur die
Stellen, die der Laser vermessen und nummeriert hat, und wählt nur aus
diesen Nummern (Konzept §3). Eine Tür ohne Nummer kann sie heute weder
wählen noch melden; die Frage an sie kennt kein Feld dafür. Vorschlag
(nicht gebaut, [RAUM_FUER_RAUM.md](RAUM_FUER_RAUM.md) 3.10): Die KI meldet
zusätzlich „Tür ohne Nummer“ mit Foto und Seite; das ist nur ein Hinweis,
kein Fahrziel: Die Vermessung sieht dort genauer nach, gefahren wird nur
durch eine vermessene Öffnung.

**29.11.2026 (abends): KI-R0N ausgewertet – warum die Türen keine Nummer
bekamen** (Archiv [20261129-kir0n-nachgerechnet](archiv/20261129-kir0n-nachgerechnet/)):
- Die Schlafzimmertür scheiterte an der Tiefenregel (0,37 und 0,47 m frei;
  der Schrank steht etwa 20 cm hinter der Schwelle).
- Die Tiefenregel trennt allein nicht: 28 Lücken wegen Tiefe verworfen, 13
  davon zwischen 0,34 und 0,63 m, darunter die Schlafzimmertür und
  Unbekanntes. Es braucht Merkmale einer Tür (Vereinbarung 3.10).
- Tür A und die Küchentür (68,5 cm) stehen gar nicht im Protokoll: Lücken
  unter 0,55 m Messbreite und Kanten ohne Gegenkante fallen ohne Zeile
  heraus. Vermutung für die Küchentür: zu schmal gemessen.
Offener Auftrag seither: KI-R0S (oben).

**29.11.2026 (abends): zwei Grundsätze vereinbart** (Projektinhaber, nach
KI-R0; [RAUM_FUER_RAUM.md](RAUM_FUER_RAUM.md) 3.10):
- **Allgemein statt an den Flur angepasst:** „Ist das eine Tür?“ (Laser und
  KI) und „Kann er hinein?“ (Fahrwerkzeug, so streng wie heute) werden
  getrennt; Grenzen folgen aus Amadeus, nicht aus einer Wohnung; jede neue
  Regel wird an allen echten Runden mit Angaben und an Zufallszimmern
  geprüft, bevor sie kommt.
- **Nicht befahrbar heißt: der Mensch fährt nach.** Türen, durch die
  Amadeus nicht kommt, stehen mit Grund im Bericht; der Mensch fährt sie von
  Hand nach, die Karte wächst mit (Stufe KI-4, Hilferuf). Vor dem Bau zu
  klären: Handsteuerung im Stack der KI-Linie, Karte über einen Neustart.

**29.11.2026 (nachmittags): KI-R0 ausgeführt – der Flur im Stand; Auftrag
KI-R0N erteilt.** Sieben Aufnahmen im Flur, Amadeus hat sich nicht bewegt
(Archiv [20261129-kir0-flur-im-stand](archiv/20261129-kir0-flur-im-stand/)):
- Die KI wählte an drei Plätzen, jedes Mal eine echte offene Tür, nie etwas
  Falsches; das Fahrwerkzeug sendete im Flur nichts (zu nah, Strecke zu
  lang, kein Platz zum Drehen).
- **Hauptbefund:** Offene Türen direkt vor ihm bekamen keine Nummer (Tür A,
  Küchentür, Schlafzimmertür mit Schrank dahinter). Die Scheinöffnung quer
  über den Flur, die die Rechnung vorhersagte, kam nicht vor.
- **Neu:** Die Küchentür ist nur 68,5 cm breit und soll befahrbar sein;
  heute fährt das Werkzeug nur durch Öffnungen, die 0,65 bis 0,95 m breit
  vermessen sind.
- Christopher stellt Amadeus nicht nach genauen Platzbeschreibungen auf
  („praktisch nicht so einfach zu realisieren“); künftige Aufträge
  beschreiben nur grob, wo er stehen soll, und lesen den Rest aus der
  Messung.
Nächster Auftrag: **KI-R0N** ([AUFTRAG.md](AUFTRAG.md)) – nur rechnen, an
welcher Regel der Vermessung jede dieser Türen scheiterte; dazu eine
Nachricht an Christopher (Schrank, Maße des Flurs).

**29.11.2026: Auftrag KI-R0 erteilt – der Flur im Stand.** Christopher: „Ja
schreib den Messauftrag“. Amadeus fährt nicht: Christopher stellt ihn an
fünf oder sechs Plätze im Flur; je Platz ein Stack ohne Motorfreigabe, eine
Aufnahme im Stand, die Wahl der KI, `messen` (sendet nichts), danach sagt
Christopher, was jede Nummer wirklich ist. Vorhersagen H-1 bis H-7 aus der
Rechnung des Entwurfs werden am echten Flur geprüft; am Ende beschreibt
Christopher den Flur für die Simulation ([AUFTRAG.md](AUFTRAG.md)).

**29.11.2026: Weg nach KI-F12 – Entwurf „Raum für Raum“.** Der
Projektinhaber will als Nächstes in den Flur und weiter nach Räumen suchen:
nie durch die gefahrene Tür als neues Ziel, mit Angaben des Anwenders zur
Wohnung vor dem Start („Nicht, dass er nach super vielen Räumen und Türen
sucht, es aber gar nicht so viele gibt“); die Nahsensoren bleiben „erstmal
weiter abgeschalten“. Der Entwurf der Logik steht in
[RAUM_FUER_RAUM.md](RAUM_FUER_RAUM.md) (Fassung 0.2 nach Bestandsaufnahme
und Gegenprüfung; nichts gebaut). Wichtigste Befunde (an künstlichen Wänden
gemessen, nicht am Roboter):
- Der Erkunder kann mehrere Missionen in einem Stacklauf; jede beginnt mit
  einem Rundblick. Beim Drehen prüft er keinen Platz.
- Bögen sind nicht nötig. Das Fahrwerkzeug verlangt aber 1,5 m vor jeder
  Tür und fährt deshalb im 1,3-m-Flur durch keine Seitentür.
- Vom Platz hinter der Labortür sieht die Vermessung im Flur nur die Tür
  gegenüber und den Rückweg; mit einem Türblatt, das offen im Zimmer steht,
  wird eine Tür von vorn nie richtig vermessen.
- Ohne Nahsensoren gilt der Laborschalter bisher nur für Laborproben; für
  Flur und Zimmer braucht es eine ausdrückliche Entscheidung und Bedingungen
  je Phase.

Offen sind acht Entscheidungen des Projektinhabers (dort Abschnitt 7).
Offener Auftrag seither: KI-R0 (oben).

**29.11.2026: KI-F12 ausgeführt – dreimal ohne menschliche Entscheidung
durch die Labortür.** Christopher: „Prima ein neuer Meilenstein ist
geschafft, alle Läufe liefen perfekt.“ Von drei Startplätzen (Fensterplatz;
3,1 m und 82° seitlich; vor der Tür) drehte Amadeus sich einmal um sich
selbst, die KI wählte in 2 s jedes Mal die Labortür (laut Christopher), und
Amadeus fuhr ohne Ja hindurch: Anfahrt, Tür wiedergefunden, mittige
Durchfahrt mit 0,34 m frei je Seite, im Flur, nichts berührt, kein Eingriff,
Kette ohne Zwischenfall (Abschnitt „KI-F12“ unten, Archiv
[20261129-kif12-autonom-durch](archiv/20261129-kif12-autonom-durch/)).
Formal trifft G-A nicht zu, nur weil T-5 („gesehen“, „wo standest du“)
unbeantwortet blieb; V-2 war falsch gefasst. **Kein offener Auftrag;** wie
es weitergeht, entscheidet der Projektinhaber (unten, „Genau ein nächster
Schritt“).

**28.11.2026 (nachts): Auftrag KI-F12 erteilt – der erste autonome
Durchgang, ohne Rückfrage.** Christopher: „Ich würde sagen, wir machen jetzt
nochmal einen kompletten Testlauf. Diesmal sucht die KI wieder die Tür und
sie entscheidet auch, sodass ich nicht wieder Ja oder Nein schreiben muss,
sondern dass wir einmal einen kompletten autonomen Ablauf haben.“ Und: Die
Kamera ist fest waagerecht eingestellt; gerechnet wird mit 0°, die Neigung
wird nicht je Runde gemessen. Gebaut: der Lauf ohne Rückfrage in der
Ablaufhilfe (`start --ohne-rueckfrage`; die gültige Wahl der KI fährt
dasselbe Werkzeug mit denselben Prüfungen, eingetragen als Entscheidung der
KI, nie als Ja eines Menschen). [Auftrag KI-F12](AUFTRAG.md): Vorlauf im
Stand, dann ein Lauf vom Fensterplatz; Christopher im Raum mit dem
Funk-Not-Halt in der Hand, in Sicht von Amadeus und Tür (Abschnitt „Lauf
ohne Rückfrage“ unten). Drei Neuerungen in einem Realtest, vom
Projektinhaber bewusst zusammen: ohne Rückfrage, das korrigierte Sehen, das
Fahrwerkzeug aus KI-F10.

**28.11.2026 (nachts): KI-F11R ausgeführt – die korrigierte Markierung
wirkt, die Kamera ist aber 3 bis 5° geneigt; KI-F10 lief schon vorher.**
An den gespeicherten Runden, ohne Sensoren und Motoren
(Abschnitt „KI-F11R“ unten, Archiv
[20261128-kif11r-kamera-im-stand](archiv/20261128-kif11r-kamera-im-stand/)):
- Mit der neuen Markierung wählt die KI in 24 von 26 Runden richtig (alt
  21), nie mehr ein Fenster (alt dreimal), und vom Fensterplatz die Tür statt
  des Fensters. Christophers Angaben bestätigen das.
- Die Neigung aus den Tiefenbildern: am 21. und 24.11. waagerecht, am 28.11.
  mittags 3,3 bis 4,7°, abends 5,2 bis 5,4° nach unten. Die Kamera hat sich
  zwischen dem 24. und 28.11. geneigt, offenbar zunehmend. Ursache offen.
- G-1 trifft nicht zu (Neigung; je eine Runde mit zu breit vermessener Tür
  und mit der Tür außerhalb des einzigen Fotos).
- KI-F10 wurde schon am Abend von 18:48 bis 20:02 ausgeführt (auf dem Stand
  vor der Kamerakorrektur); die Annahme „nicht übergeben“ war falsch. Sein
  Bericht liegt noch auf dem Jetson.

**28.11.2026 (spät): Kamera waagerecht – Software korrigiert, am Roboter
nicht geprüft.** Christopher: Die Kamera sitzt waagerecht, seit die KI-Linie
Türen im Bild erkennen lässt (die 18,94° nach unten galten der
Hinderniserkennung der Hauptlinie); „Das heißt, wir müssen jetzt einmal die
Software korrigieren.“ Die KI-Linie rechnete bis dahin mit 18,94° (Vorgabe
von `oak.launch.py`, über den TF in jede Runde übernommen) und zeichnete
damit die Nummern in die Fotos; die Frage an die KI beschrieb eine nach
unten schauende Kamera. Anlass war die Wahl der KI im Lotsen-Fenster am
28.11. um 19:57: die Tür (Nr. 1, Nummer am unteren Bildrand) „Wand“, Nr. 2
am Fenster „Durchgang“. Korrigiert, nur in `ki_erkundung/` (Konzept v1.19,
Abschnitt „Kamera waagerecht“ unten): Kamerastart mit `cam_pitch:=0.0`;
gespeicherte Runden mit der alten Neigung im TF werden mit waagerechter
Kamera gerechnet; die Nummer steht etwa 1 m hoch mitten in der Öffnung
zwischen zwei senkrechten Linien an ihren Kanten; drei Sätze der Frage
angepasst; neues Werkzeug `neigung_messen.py` misst die Neigung aus den
Tiefenbildern der Runden. **Nicht geprüft:** an echten Runden (Neigung
messen, die KI neu fragen) und am Roboter. Die geparkte Hauptlinie rechnet
weiter mit 18,94°.

**Stand 28.11.2026 (abends): KI-F10 gebaut, Auftrag KI-F10 erteilt.**
Christopher: „Ja, baue KI-F10 so.“ Das Fahrwerkzeug legt die Fahrlinie
jetzt in die Mitte des freien Raums (bis 0,15 m neben der Türmitte, wenn
nötig über einen Punkt vor der Tür parallel zur Türachse) und verlangt
daneben 0,30 m statt 0,26 m; die Tür findet es nach der Anfahrt in Stufen
wieder (bis 0,50 m, wenn die Messung von vorn eindeutig ist, mit Ansage).
Getrennt davon ein Schalter, mit dem die KI nur türbreite Nummern wählen
darf (Vorgabe aus), und zwei Prüfungen für Lauf 1 aus KI-F11. Geprüft in
Tests mit den Zahlen aus KI-F11 und in der Simulation (Türblatt nah an der
Linie, Start wie am Fensterplatz: hindurch, ohne Berührung). Am Roboter ist
davon nichts gelaufen; das macht der [Auftrag KI-F10](AUFTRAG.md): erst im
Stand an den gespeicherten Runden, dann dreimal vom Fensterplatz, mit
Christopher in Sicht von Amadeus und Tür (Abschnitt „KI-F10 gebaut“ unten).

**Davor, 28.11.2026: KI-F11 ausgeführt – kein Versuch kam durch die Tür.**
Das neue Sehen hat seinen Teil getan: Die Tür hatte in allen sechs
Rundblicken eine Nummer, die KI wählte sie viermal. Zweimal nannte sie die
Tür „Wand“ und die Lücke unter dem Fenster „Tür“; der Fahrteil fährt so
breite Lücken nicht. Gescheitert ist das Fahren an zwei bekannten Schwächen
des Fahrwerkzeugs, nicht an Schritt 3: Dreimal fand es die Tür nach der
Anfahrt nicht wieder (0,37 bis 0,39 m gegen die Grenze 0,35 m, wie in KI-F9,
2w3), und einmal ließ die Fahrlinie am Türblatt nur 1,5 cm mehr Platz, als
der Halt des Erkunders braucht. Einmal lief der Rundblick nicht an
(Abschnitt „KI-F11“ unten).

**Davor, 27.11.2026 (abends): Auftrag KI-F11 erteilt – das neue Sehen am
Roboter.** Christopher: „Ja los geht es mit KI-F11“. Wie KI-F9, mit der
Ablaufhilfe: Vorlauf im Stand mit Blick zur Tür (Messen und Belege), dann
drei Läufe von drei Plätzen, darunter der Fensterplatz aus KI-F9, Lauf 2;
die KI wählt, Christopher sagt ja oder nein. Eine Verhaltensänderung: das
neue Sehen. Bewertet wird das Sehen (G-1: Tür 3 von 3, Fenster nie) getrennt
vom Fahren (G-2). Der Auftrag wurde vor der Übergabe zweimal gegengeprüft
(drei Prüfer, dann zwei zur Nachprüfung; unter anderem: Christophers Platz
mit einem Schritt zum Not-Aus im Gehäuse und nie zwischen Amadeus und Tür
oder Fenster, Startschutz gegen einen zweiten Stack, Abbruch mit `cancel`,
ein eigener Fall „gefahren, aber nicht hindurch“).

**Davor, 27.11.2026: KI-F9R ausgeführt – das reparierte Sehen hält an den
echten Aufnahmen.** Nichts ist gefahren, kein Sensor lief. In Lauf 2 aus
KI-F9 hat die Labortür jetzt eine Nummer, und die KI wählt sie; mit dem
alten Stand wiederholte sich der Fehler genau (Wahl der Fensterlücke). In
keiner der 19 Runden ging eine Öffnung verloren. G-1 trifft trotzdem nicht
zu: Eine Erwartung (V-2) war falsch gefasst, und die KI wählt mit der neuen
Frage in einer alten Seitenansicht die Nummer auf dem Mauerwerk neben einer
halb geschlossenen Tür (K-2). Der Torwächter endete in 88 Stackläufen nur
einmal mit dem Speicherzugriffsfehler (Abschnitt „KI-F9R“ unten). Kein
offener Auftrag; der nächste Schritt wird mit Christopher besprochen.

**Davor, 24.11.2026 (spät nachts): Sehen ohne Roboter repariert, Auftrag
KI-F9R erteilt.** Christopher: „Ja beginne“. Die Vermessung baut keine
Lücke mit verkehrten Kanten mehr (die Ursache von Lauf 2), Nummern im Bild
verdecken sich nicht mehr, und die Frage an die KI hat kein Beispiel zum
Abschreiben mehr, ordnet erst ein und lässt „keine Wahl“ ausdrücklich zu
(Abschnitt „Sehen repariert“ unten). Durch eine Öffnung mit nur
geschätztem zweitem Pfosten fährt Amadeus nie direkt. Geprüft in Tests,
an 9000 Zufallszimmern und in der Simulation, **nicht an echten
Aufnahmen**. Das rechnet der Auftrag [KI-F9R](AUFTRAG.md) am Jetson nach,
ohne Sensoren und ohne Motoren.

**Davor, 24.11.2026 (nachts): KI-F9N ausgeführt – die Werkzeuge halten am
Jetson, und die Ursache von Lauf 2 ist mit Zahlen belegt.** Nichts ist
gefahren. Unter Humble 409 Tests bestanden; die neue Aufnahme schrieb 30 von
30 Runden trotz Signal (die alte im Stand ebenfalls, der Absturz ließ sich
dort nicht nachstellen); die Ablaufhilfe lief im Stand von der Kamera bis
zum Aufräumen. Lauf 2: Eine Nummer am Fenster hatte ihre Kanten in
umgekehrter Reihenfolge, galt deshalb als 346° breit und verdrängte die
Labortür (Abschnitt „KI-F9N“ unten). Kein offener Auftrag; mit Christopher
wird der nächste Schritt besprochen.

**Davor, 24.11.2026 (abends): Auftrag KI-F9N erteilt.**

**Davor, 24.11.2026 (später): Werkzeuge robust gemacht – Schritt 1 nach
KI-F9 ist gebaut.** Christopher: „behebe erstmal die Werkzeugfehler und
danach bereden wir, wie wir weitermachen.“ Gebaut: Signal-Baustein (keine
verlorene Runde mehr), Aufnahme endet selbst nach dem Rundblick, Umgebung
zuerst prüfen, verständliche Meldungen (Herkunft rings um die Stelle,
Abstand beim Wiederfinden), Belege auf dem Jetson und die Ablaufhilfe
`ki_lauf.py` statt Handschritten. Am Fahren ändert sich nichts. Zwei
Gegenprüfungen fanden weitere Lücken, vor allem in der Ablaufhilfe; alle
sind behoben: Die Frage entsteht aus der Wahl-Datei, ein Ja fährt nur
ohne laufende Kamera und nur, solange der Erkunder genau dieses Laufs
wartet.
Kriterium von Schritt 1 erfüllt: 10 von 10 Runden trotz Signal mitten im
Lesen, alle Tests grün (409). In der Simulation lief die ganze Kette über
die Ablaufhilfe dreimal bis durch die Tür (unten). Am Jetson ist davon noch
nichts erprobt. Es gibt keinen offenen Auftrag; als Nächstes wird
besprochen, wie es weitergeht.

**Davor, 24.11.2026 (Bewertung nach KI-F9): Ursachen gefunden, Weg
vorgeschlagen.**
[BEWERTUNG_KIF9.md](BEWERTUNG_KIF9.md). Alle Fehlschläge lagen vor dem
Fahren:
- **Fensterrollo (Lauf 2):** Die Labortür hatte keine Nummer, vermutlich ein
  Fehler der Vermessung. Zwei Nummern lagen im Foto übereinander, und die
  Antwort glich genau dem Beispiel in der Frage. Wo die Tür eine Nummer
  hatte, hat die KI sie bisher immer gewählt.
- **Kostenkarte (2w2):** Sie war wirklich belegt: etwas in Hüfthöhe, 1,9 m
  links von Amadeus, knapp hinter dem Punkt, an dem er sich gedreht hätte.
  „Karte (SLAM) frei“ war ein Fehler im Werkzeug.
- **Wiederfinden (2w3):** Die schräge erste Messung lag rund 0,35 m zu nah,
  und die starre 0,35-m-Regel lehnte die echte Tür ab.
- **Absturz der Aufnahme:** ein bekanntes Signalverhalten unter Humble.

Vorschlag: zuerst Werkzeuge robust machen, dann ein Auswerteauftrag KI-F9N
ohne Fahrt, dann das Sehen ohne Roboter verbessern, dann KI-F10
„Nachfassen im Stand“. Christophers Ja vor jeder Fahrt bleibt.

**Davor, 24.11.2026 (KI-F9): Die KI hat am Roboter gewählt – einer von
zwei Läufen kam durch die Tür.** Lauf 1: Die KI wählte die Labortür,
Christopher sagte ja, Amadeus fuhr in einem Ablauf hindurch (3,49 m). Lauf
2 und drei Wiederholungen nicht: Die KI hielt ein Fensterrollo für eine
offene Tür (Christophers Nein wirkte, nichts gefahren); die Aufnahme stürzte
beim Beenden ab; einmal war die Kostenkarte auf der Anfahrt belegt („da war
aber nichts“); einmal fand das Werkzeug die Tür nach der Anfahrt nicht
wieder. Christopher: „Das Grundkonzept funktioniert.“ Archiv:
[archiv/20261124-kif9-ki-waehlt/](archiv/20261124-kif9-ki-waehlt/).

**Davor, 23.11.2026 (nachts): Die KI wählt die Tür – gebaut, in der
Simulation erprobt, Auftrag KI-F9 erteilt.** Entscheidung des
Projektinhabers nach KI-F8 („Ja“): Die KI wählt nach dem Rundblick die Tür;
zuerst sieht Christopher ihre Wahl und sagt vor der Fahrt ja oder nein. Die
Wahl geht über eine Wahl-Datei mit dem Ort der Öffnung in der Karte an das
Werkzeug (`ki_tuer_waehlen.py`, `fahrziel_senden.py --wahl`, `--ende`).
In der Simulation lief die ganze Kette: Rundblick, Aufnahme mit Lage in der
Karte, gespielte KI wählt, Neumessung findet die gewählte Tür wieder,
Anfahrt und Durchfahrt in einer Mission (unten). Dabei gefunden und
behoben: Die Aufnahme schrieb unter der neueren ROS-Fassung nach `kill
-INT` keine Runde. **Als Nächstes:** Auftrag KI-F9
([AUFTRAG.md](AUFTRAG.md)), wartet auf die Übergabe.

**Davor, 23.11.2026 (nach KI-F8): Drei von drei Läufen sind in einem Ablauf
durch die Labortür gefahren.** Von drei Plätzen: einmal gleich hindurch,
zweimal erst selbst vor die Tür (1,23 und 1,81 m), neu gemessen und
hindurch; je eine Mission und ein Aufruf des Werkzeugs, eine Frage vorab,
kein Nav2-Ziel, nichts berührt. Christopher: „erfolgreich“. Seit `f70151d`
findet das Werkzeug die Tür auch von der Seite des Türblatts (nur in der
Simulation erprobt). **Als Nächstes:** Die KI wählt die Tür; zuerst mit
Christophers Einspruch vor der Fahrt. Es gibt keinen offenen Auftrag.

**Davor, 23.11.2026 (abends): Auftrag KI-F8 erteilt, wartet auf die
Übergabe.** Entscheidungen des Projektinhabers nach der ersten Durchfahrt:
Grenzen des Werkzeugs 0,26 m neben der Fahrlinie und 0,37 m zum Drehen
(vorher 0,30 und 0,45 m); **ein Ablauf statt zwei Aufträge** (Anfahrt und
Durchfahrt in einer Mission); dreimal wiederholen; im Auftrag nur noch
**eine** Frage vorab. Gebaut, getestet und simuliert (unten); danach soll
die KI die Tür wählen, zuerst mit Christophers Einspruchsmöglichkeit.

**Davor, 23.11.2026 (nach KI-F7): Amadeus ist zum ersten Mal in dieser Linie
selbst durch die Tür gefahren.** Er stellte sich selbst vor die Labortür
(1,65 m, zwei Drehungen), richtete sich aus und fuhr gerade hindurch in den
Flur (1,90 m, fünf Etappen), ohne Nav2, ohne Nahsensoren, nichts berührt.
Christopher: „ja alles geklappt“; danach: „Jedoch waren die seitlichen
Abstandsgrenzen zu hoch, die können deutlich herunter genommen werden.“
Gelungen im zweiten Durchgang; im ersten lag etwas auf dem Roboter, und die
Tür war nicht ganz offen. **Als Nächstes:** Der Projektinhaber will das
weitere Vorgehen zuerst besprechen; es gibt keinen offenen Auftrag.

**Davor, 23.11.2026 (nach KI-F6): Amadeus hat sich zum ersten Mal selbst
vor die Tür gestellt.** Eine Messung, kein Umstellen: Das Werkzeug fand die
Labortür und entschied „Anfahrt“; Amadeus drehte sich, fuhr 1,42 m, drehte
sich zur Tür, und danach passten Aufstellung, Weg und Kostenkarte, ohne
dass ihn jemand anfasste. Christopher: „ja er hat die Tür gefunden ist zu
ihr gefahren und hat sich ausgerichtet“. **Die Durchfahrt brach nach 0,67 m
ab, wegen zweier Programmfehler im Erkunder, nicht wegen der Räder:** Die
gerade Etappe las erst die Uhr, dann die Odometrie (ein Wert dazwischen
galt als „aus der Zukunft“ → `odom_stale`; für das Drehen seit 29.09.
behoben, für die gerade Etappe nicht), und die Schlussmeldung warf beim
Wechsel von Erfolg zu Fehler einen ROS-Fehler. Beides ist behoben, mit Tests
und Simulation. **Als Nächstes:** Auftrag KI-F7, derselbe Ablauf mit neuem
Build. Christopher hat mit der Übergabe von KI-F6 entschieden, zuerst ohne
Nav2 weiterzumachen ([Bewertung](BEWERTUNG_TUERDURCHFAHRT.md), Nachtrag).

**Davor, 23.11.2026 (mittags): Konzept des Fahrteils überdacht.**
Christopher nach KI-F5: „So kommen wir nicht weiter. […] Ich glaube, ohne
NAV2 schafft er das nicht. Bitte überdenke unser Konzept“. Rückblick,
Möglichkeiten und Empfehlung stehen in
[BEWERTUNG_TUERDURCHFAHRT.md](BEWERTUNG_TUERDURCHFAHRT.md). Kern: Kein
Fehlschlag lag an der Fahrgenauigkeit. Alle realen Durchfahrten fuhr Nav2,
aber Nav2 erreicht seit 15./19.11. kaum ein Ziel, und ohne Nahsensoren
sperrt das Fahrtor Nav2 ganz. Zielbild: der Hybrid (Nav2 grob vor die Tür,
Laser-Etappen mit frischer Messung hindurch).

**Davor, 23.11.2026 (nach KI-F5):** KI-F5 fuhr nicht. Amadeus stand mittig
vor der Tür, aber das Werkzeug meldete fünfmal „30 cm nach links
versetzen“; es nahm die Türrichtung aus zwei Punkten, und eine Kante war
7 cm zu nah gemessen. Christopher: „ich mach mich doch hier nicht zum
clown, der roboter muss die tür finden, sich selber ausrichten und hindurch
fahren“. **Nachgebessert:** Türrichtung aus der Wand neben der Tür, und
Amadeus entscheidet selbst, ob er gleich durchfährt oder sich zuerst vor die
Tür stellt (`--zur-tuer`). Niemand stellt ihn mehr nach Hinweisen um.
**Als Nächstes:** Auftrag KI-F6, weiter ohne Nahsensoren.

Zu KI-F3b neu: Christopher bestätigte (in KI-F4), dass damals etwas vor der
Tür auf dem Boden lag, und der rechte Nahsensor sah an der Haltestelle etwas
in 10 bis 52 cm Höhe. Der Nahbereichs-Halt hat dort also wahrscheinlich
richtig angehalten.

**Davor, 22.11.2026 (nachts), Laborprobe ohne Nahsensoren:** Der
Projektinhaber hat entschieden, das Konzept einmal **ohne die beiden
Nahsensoren** zu prüfen: „Die Nahbereichssensoren machen gerade Probleme.
Deswegen schreibe jetzt einen Testlauf, wo diese komplett deaktiviert
werden.“ Dafür gibt es den Laborschalter `nahsensoren:=false` und den Auftrag
KI-F5 (mit neuem Build). Ohne Nahsensoren erkennt nichts niedrige Dinge
unter etwa 75 cm, und der Kollisionsmonitor sieht nichts; Christopher räumt
den Weg vorher frei. KI-F4 (Messung an der Haltestelle) entfällt.

**Davor (KI-F3b):** Amadeus ist zum ersten Mal in
dieser Linie geradeaus auf die Tür zugefahren: drei Etappen, 1,03 m, nie mehr
als 5 mm neben der Linie. **0,26 m vor der Türlinie hielt er an**, weil in
der Kostenkarte mitten im Durchgang etwas belegt war (0,25 m vor seiner
Vorderkante, 9 cm links der Mitte). Das Türblatt war es nicht. Welche
Quelle die Stelle meldete, war nicht festzustellen; das Werkzeug kann das
jetzt (unten). Im ersten Anlauf am selben Abend hatte sich der Radsensor
beim Start gesperrt (KI-F3).

Die gerade Etappe von 0,5 m ist
am Roboter gelungen (KI-F1). **Durch die Labortür ist Amadeus noch nicht
gekommen.** Im ersten Anlauf wurde die Tür aus der schrägen Lage falsch
vermessen und die Fahrt gar nicht gestartet (KI-F1). Im zweiten passte die
Aufstellung, aber der geplante Weg führte erst schräg zu einem Punkt auf
der Türachse und damit an die Spitze des offenen Türblatts; der
Nahbereichs-Halt hielt Amadeus nach 0,35 m an (KI-F2). Der Halt war
richtig, der Weg war falsch geplant. **Als Nächstes:** Auftrag KI-F5
([AUFTRAG.md](AUFTRAG.md)) ohne Nahsensoren, in zwei Stufen: erst von vorn auf gerader Linie
durch die Türmitte, dann von einem Platz im Raum, von dem Amadeus **selbst
vor die Tür fährt**. Beides wird vor dem Senden gegen das Laserbild geprüft.

**Einwand des Projektinhabers (22.11., spät):** Das Davorstellen von Hand
ist gegenüber den früheren Durchfahrten ein Rückschritt. Das trifft zu;
deshalb gibt es jetzt die Anfahrt (Abschnitt unten) und Stufe 2 im Auftrag.

Davor (21.11.): eine Drehung am Roboter mit Blickrunde, aus der die KI in
4,9 Sekunden die richtige Tür wählte (KI-1). Ein Urteil nach den Kriterien
K0-1 bis K0-6 gibt es weiter nicht (eine Blickrunde, kein Glas, kein
Spiegel).

Diese Linie ist seit 19.11.2026 (spät) die aktive Arbeit; die Hauptlinie ist
geparkt. Dies ist der einzige Iststand dieser Linie. Der Stand der
Hauptlinie steht ausschließlich in `docs/wohnungserkundung/STATUS.md`.

## Wo wir stehen und wohin es geht

**Ziel:** Amadeus erkundet eine Wohnung Raum für Raum selbst und fährt
danach auf Zuruf in einen benannten Raum oder zu einem Gegenstand. Die KI
auf dem KI-Rechner entscheidet, wohin es geht; der Roboter misst nach und
fährt mit seiner Schutzkette.

| Schritt | Was Amadeus dann kann | Stufe im Konzept | Stand |
|---|---|---|---|
| Erstes Sehen | im Stand Bild und Laser aufnehmen, die KI fragen, die Antwort prüfen | KI-0 | **erledigt** (21.11.) |
| Blickrunde | sich selbst einmal herumdrehen; aus acht Bildern nennt die KI den Ausgang | KI-1 | **am Roboter gelungen** (21.11., eine Runde im Labor); für die Kriterien fehlen weitere Runden |
| Die KI wählt, Amadeus fährt | zur gewählten Tür und hindurch, im nächsten Raum neu umsehen; zuerst in der Simulation, dann im Labor | KI-2, KI-3 | **in Arbeit:** Fahrteil gebaut (Etappenfahrt ohne Nav2); am Roboter gelungen: gerade Etappe (KI-F1), Ausrichten (KI-F2), drei Etappen genau auf der Linie bis kurz vor die Tür (KI-F3b); **selbst vor die Tür gestellt und hindurchgefahren (KI-F7; KI-F8: drei von drei in einem Ablauf)**; die Tür bestimmte dabei der Mensch. **Die KI wählt die Tür: am Roboter in KI-F9 einer von zwei Läufen hindurch; Ursachen und Weg in der [Bewertung](BEWERTUNG_KIF9.md); das Sehen ist repariert und an den gespeicherten Runden bestätigt (KI-F9R); in KI-F11 sah die KI die Tür, das Fahren scheiterte am Werkzeug. **KI-F12 (29.11.): dreimal ohne Rückfrage hindurch, von drei Startplätzen – die KI wählt, Amadeus fährt, im Labor erreicht.** Offen: im nächsten Raum neu umsehen** |
| Raum für Raum | weiter, bis kein Ausgang mehr offen ist (Laborraum, Flur, Schlafzimmer) | KI-3 | offen |
| Räume benennen, um Hilfe rufen | Raumnamen als Vorschlag in der App; Hilferuf mit Grund und Bild | KI-4 | offen |
| Auf Zuruf | „fahr in die Küche“, „such die Tasse“ | KI-5 | offen |

Die Stufen und ihre Kriterien stehen verbindlich im
[Konzept](KONZEPT.md), Abschnitt 8.

## Arbeitsliste

**Geparkt seit 02.12.2026, kein Auftrag** (KI-R0Z2 ausgeführt am 30.11.2026; KI-F12 ausgeführt am 29.11.2026). Die Reihenfolge
aus der [Bewertung](BEWERTUNG_KIF9.md) §10, von Christopher am 24.11.2026
bestätigt („Ja beginne“), mit dem Realtest des neuen Sehens vor dem
Nachfassen; Schritt 1 bis 3 sind erledigt:
1. **Werkzeuge robust machen** – **gebaut und gegengeprüft 24.11.2026**
   (Abschnitt „Werkzeuge robust gemacht“ unten; am Jetson noch nicht
   erprobt):
   - Signal-Baustein; die Aufnahme endet selbst und schreibt immer;
   - die Umgebung zuerst prüfen; Ablaufhilfe statt Handschritten;
   - Herkunft und Meldungen in verständlichen Worten; Abstand beim
     Wiederfinden ausgeben; Belege jeder Entscheidung auf dem Jetson
     speichern.
2. **KI-F9N, Auswerteauftrag ohne Fahrt** – **ausgeführt 24.11.2026**
   (Abschnitt „KI-F9N“ unten): Werkzeuge halten im Stand; Ursache von Lauf 2
   belegt; Belege und `messen` am Jetson noch nicht erprobt.
3. **Sehen ohne Roboter verbessern** – **gebaut 24.11.2026** (Abschnitt
   „Sehen repariert“ unten): Vermessung, Darstellung der Nummern, Frage
   (Fassung 2), Lot nie direkt durchfahren. **Nachgerechnet an den
   gespeicherten Runden: KI-F9R, 27.11.2026** (Lauf 2 behoben, nichts
   verloren, eine neue Fehlwahl in einer Seitenansicht). Falls nötig:
   heutiges Modell gegen Qwen3.8-27B; eine zweite Meinung als Veto.
4. **KI-F11 – das neue Sehen am Roboter** – **ausgeführt 28.11.2026**
   (Abschnitt unten; kein Versuch durch die Tür, Gründe im Fahrwerkzeug):
   wie KI-F9, die KI wählt und Christopher sagt
   ja oder nein; eine Verhaltensänderung, das neue Sehen. Vorlauf mit Blick
   auf die Tür (für `messen` und die Belege), drei Läufe (Lauf 2 am
   Fensterplatz aus KI-F9), Christophers Platz hinter Amadeus mit einem
   Schritt zum Not-Aus. Fehlschläge beim Fahren gehen mit Grund in KI-F10
   ein.
5. **KI-F10 „Nachfassen im Stand“** – **gebaut 28.11.2026, ausgeführt am
   Abend (18:48 bis 20:02) auf dem Stand vor der Kamerakorrektur; Bericht
   noch auf dem Jetson, hier nicht ausgewertet** (Abschnitt „KI-F10 gebaut“
   unten; Auftrag im [Archiv](archiv/20261128-kif10-mittig-durch/); in Lauf
   1 und 1w wählte die KI das Fenster), eine Verhaltensänderung:
   die Regeln des Werkzeugs vor dem Senden, mit den Zahlen aus KI-F11:
   Fahrlinie in der Mitte des freien Raums, 0,30 m daneben, Wiederfinden in
   Stufen. Erkunder und Schutzkette bleiben unverändert. Im Stand an den
   gespeicherten Runden: der Schalter „nur türbreite Nummern“ und Lauf 1
   gegen den Vorlauf. Danach ein bis zwei Starts auf der Seite des
   Türblatts: gebaut am 23.11., am Roboter noch nie geprüft, kein neuer
   Code.
6. **Kamera waagerecht** – **gebaut 28.11.2026, spät, an den gespeicherten
   Runden geprüft (KI-F11R)** (Abschnitte unten): Die korrigierte Markierung
   wirkt (24 statt 21 richtig, kein Fenster mehr). Gemessen: am 24.11.
   waagerecht, am 28.11. 3 bis 5° nach unten. Entscheidung des
   Projektinhabers: Die Kamera ist fest waagerecht; gerechnet wird mit 0°.
7. **KI-F12 – der erste autonome Durchgang** – **ausgeführt 29.11.2026**
   (Abschnitt „KI-F12“ unten): ohne Ja, die KI sucht und entscheidet;
   dreimal von drei Startplätzen durch die Labortür.
8. **Raum für Raum** – **Entwurf 0.2 vom 29.11.2026**
   ([RAUM_FUER_RAUM.md](RAUM_FUER_RAUM.md)); der Projektinhaber hat
   entschieden: als Nächstes der Flur, die Nahsensoren bleiben vorerst aus.
   Schritte dort in Abschnitt 6 (zuerst R0 „Flur im Stand“ und die
   Simulation S1, S2). „Pause statt Ende“ im Erkunder bleibt offen.

**Christophers Ja vor jeder Fahrt** galt bis KI-F11R. **Seit 28.11.2026
(nachts) entscheidet der Projektinhaber je Auftrag:** KI-F12 fährt ohne
Rückfrage (Entscheidung oben, wörtlich). Ohne `--ohne-rueckfrage` fragt die
Ablaufhilfe weiter. Der Vorschlag der Bewertung (erst nach Zahlen: K0 an
mindestens 12 Runden) ist an den gespeicherten Runden erfüllt: In KI-F11R
bestand die KI K0-1 und K0-2 an 26 beurteilten Runden.

**Außerdem offen:**
- Mit dem nächsten Build des Erkunders: die Grenze der Etappen je Ziel statt
  je Mission (KI-F8, Lauf 3: 10 von 16).
- **Die Vermessung von der Seite des Türblatts** richtig stellen (Ursache
  weiter offen, siehe unten). Für eine KI, die Türen von beliebigen Plätzen
  aus wählt, ist das nötig; bis dahin fährt Amadeus nur aus einer
  Aufstellung vor der Tür.
- Mit dem nächsten Build des Erkunders prüfen, ob das Nachstellen der
  Richtung auf dem letzten halben Meter vor dem Zielpunkt entfallen soll
  (heute ab 0,35 m Restweg; in der Simulation einmal mitten in der Tür).
- Daneben, unabhängig: dieselbe Drehung im Flur für weitere Blickrunden
  (braucht die Freigabe für diesen Raum).

**Offen an der Vermessung (aus KI-0R, KI-1, KI-F1 und KI-F2):**
- **Tür von der Seite viel zu breit:** in KI-F1 1,23 m und 1,25 m statt
  0,85 m (Tür 24° und 32° seitlich), in KI-0R 1,30 m. Vermutung: Von der
  Seite des offenen Türblatts sieht der Laser die Lücke zwischen
  Blattspitze und gegenüberliegendem Pfosten. **Weder bestätigt noch
  widerlegt:** In KI-F2 stand Amadeus bei der Nachmessung nicht in der Lage
  vom Vormittag (Tür bei −2° und 2,58 m statt −32° und 1,59 m) und maß
  0,75 m. Belegt ist seither: Das Blatt geht in den Laborraum auf, steht
  etwa 85° zur Türöffnung und war von Amadeus aus links. Solange das offen
  ist, fährt Amadeus nur aus einer Aufstellung vor der Tür, und das
  Werkzeug nimmt nur 0,65 bis 0,95 m breit vermessene Öffnungen.
- Nach der Drehung bot die Vermessung hinter dem Roboter ein Regal als
  0,81 m breite Öffnung an (0,77 m frei dahinter). Die KI hat es als „wand“
  eingeordnet und nicht gewählt.
- `labor_tuer_seite_nah_b` (KI-0R): derselbe Fall. Am 21.11. stand hier,
  die Vermutung „Türblatt“ sei widerlegt. Widerlegt war nur, dass die dafür
  gebaute Regel an der echten Tür greift; die Ursache selbst war damit
  nicht ausgeschlossen.
- Flur: Der Laser sieht vom Standpunkt aus keine Öffnung, obwohl es dort
  zwei Türen gibt. Wird mit der Blickrunde im Flur neu angesehen.
- Türen werden 8 bis 13 cm zu schmal vermessen (vorsichtige Seite); in KI-1
  die 0,85 m breite Labortür mit 0,73 m nach der Drehung und 0,77 m im
  Stand vom selben Platz. Für die Etappenfahrt zählt die Lage der Türmitte:
  Liegt der Fehler an einem Pfosten, verschiebt sie sich um die Hälfte.

**Vorgemerkt:** Für ein Urteil nach den Kriterien fehlen Ansichten mit Glas
oder Fenster, mit Spiegel, in einem anderen Zimmer und eine Ansicht zweimal
an derselben Stelle. Der zweite Weg, bei dem die KI die Tür im Foto selbst
zeigt und der Laser nur dort misst, bleibt eine Möglichkeit, falls die
Vermessung weiter Türen verfehlt.

**Vor einem Einsatz ohne Aufsicht:** Der Schalter „nur Rundblick“ prüft
nicht, ob der Drehkreis in der Karte frei ist (der Rundblick des
Selbstheilungswegs tut das); dasselbe gilt für das Ausrichten in der
Etappenfahrt.

**Geparkt:** Raumnamen in
der App; Gegenstände finden; größere Kamerabilder für die KI (geliefert
werden 320 × 180).

**Erledigt:** Konzept und Trennregeln · Werkzeuge für den Trockenlauf ·
HomeMy-Konzept ausgewertet · Verbindung zum KI-Rechner · KI-0 Teil A
(19.11.) und Teil B, KI-0N, KI-0R (alle 21.11.) · Lotsen-Fenster gebaut und
auf dem KI-Rechner in Gebrauch · Sucher · Schalter „nur Rundblick“ im
Erkunder (21.11., `6956252`) · Bestand der Türdurchfahrten · Etappenfahrt
gebaut und simuliert (21.11., nachts) · KI-1: erste Drehung und Blickrunde
am Roboter (21.11., nachts).

## KI-F12 – der erste autonome Durchgang (Jetson, 29.11.2026, 00:21 bis 01:32)

Auftrag und Ergebnis im Archiv:
[archiv/20261129-kif12-autonom-durch/](archiv/20261129-kif12-autonom-durch/).
Auf `7eacc98`, kein Build, ohne Nahsensoren, `--ohne-rueckfrage`; Lauf 2
und 3 auf Christophers Anweisung („okay dann wachen wir noch zwei läufe um
mehr daten zu sammeln“).

- **Tests (T-1):** unter Humble 523 bestanden.
- **Vorlauf im Stand:** Wahl Nr. 1 (die Tür), `messen` entschied „Anfahrt“;
  Kamera im TF 0,0°, aus den Tiefenbildern 1,4°.
- **Drei Läufe, dreimal hindurch:** die KI wählte jedes Mal Nr. 1, laut
  Christopher jedes Mal die offene Labortür; nie das Fenster. Lauf 1 vom
  Fensterplatz: Anfahrt 1,43 m, Tür in Stufe 2 wiedergefunden (die erste,
  26° schräge Messung lag 0,38 m zu flach), Durchfahrt 2 cm links der
  Mitte. Lauf 2 aus 3,1 m und 82° seitlich: Anfahrt 1,44 m, Stufe 1,
  Durchfahrt durch die Mitte. Lauf 3 vor der Tür: gleich hindurch, 1,96 m.
  Frei je Seite 0,34 bis 0,35 m; Restfehler beim Ausrichten höchstens 1,0°;
  höchstens 0,05 m/s und 0,10 rad/s; alle Zähler der Kette 0.
- **Kriterien:** je Lauf N-1, R-1, W-1, A-1, W-2, W-3, F-1 (Lauf 1 und 2),
  F-2, T-2, T-3, T-4, T-6; S-2. **T-5 nicht beurteilbar** (Christopher:
  „das ist nicht von bedeutung fahre fort“, „die anderen offenen fragen sind
  irrelevant“), darum G-A formal nicht. **V-2 war falsch gefasst:** Bei
  „Anfahrt“ steht die Zeile „Fahrlinie in der Mitte des freien Raums“ erst
  nach dem neuen Messen vor der Tür, nie im Stand.
- **Befunde:** Radsensor in Lauf 3 beim ersten Start gesperrt (wie im
  Auftrag behandelt, ein Neustart bestand); die KI nennt den Laborraum
  „Wohnzimmer“; in Lauf 2 nahm das Werkzeug die Türachse aus der Messung vor
  der Anfahrt, weil der Laser die Wand danach nicht lang genug sah.
- **Nicht geprüft:** Start auf der Seite des Türblatts, geschlossene Tür
  (die KI darf nichts wählen), jemand im Weg, etwas Niedriges im Weg, der
  nächste Raum.

## Lauf ohne Rückfrage (gebaut 28.11.2026, nachts)

**Entscheidung des Projektinhabers** (wörtlich oben): ein kompletter Lauf,
in dem die KI die Tür sucht und entscheidet, ohne Ja oder Nein von
Christopher. Die Kamera gilt als fest waagerecht.

**Gebaut** (`werkzeuge/ki_lauf.py`, nur die Ablaufhilfe der KI-Linie):
- `start --ohne-rueckfrage` legt den Lauf fest, bevor die KI gefragt ist;
  `start` sagt das an.
- `wahl` baut dann keine Frage an den Menschen, sondern startet nach einer
  gültigen Wahl selbst dasselbe Fahrwerkzeug mit denselben Argumenten
  (`--zur-tuer --wahl … --hinter 0.45 …`), nach denselben Prüfungen wie nach
  einem Ja: Kennung der Wahl-Datei, Frist des Erkunders, keine andere Fahrt,
  kein früherer Fahrversuch, Kamera und Aufnahme beendet. Eingetragen wird
  `antwort.quelle = ki_allein` (kein Wortlaut, keine `christopher.txt`).
- `_fahrt` prüft wie bisher ein zweites Mal und nimmt eine Entscheidung
  „ki_allein“ nur in einem Lauf an, der mit `--ohne-rueckfrage` gestartet
  wurde; in jedem anderen Lauf gilt weiter nur ein klares Ja.
- Ohne gültige Wahl, nach der Frist oder im Vorlauf fährt nichts; ein
  zweiter Aufruf von `wahl`, `antwort` oder `_fahrt` fährt nicht noch einmal.

**Was statt des Ja schützt:** das Fahrwerkzeug (nur türbreite Öffnungen mit
zwei gemessenen Kanten, Neumessen vor der Durchfahrt, Laserbild und
Kostenkarte auf dem Weg), der Halt des Erkunders am Laser, und Christopher
in Sicht mit dem Funk-Not-Halt. Ohne Nahsensoren ist er die einzige Bremse
für alles unter 75 cm und für eine falsche Wahl, die türbreit vermessen ist.

**Geprüft:** Tests der Ablaufhilfe (45, davon 5 neu: fährt ohne Antwort mit
denselben Argumenten; „ki_allein“ gilt nur im so gestarteten Lauf; ohne
gültige Wahl, nach der Frist und im Vorlauf keine Fahrt). **Simulation** des
ganzen Ablaufs ohne Antwort (Start wie am Fensterplatz, Türblatt nah an der
Linie, gespielte KI): Rundblick, Wahl Nr. 2 (die Tür), „OHNE RÜCKFRAGE“,
Anfahrt 1,46 m, wiedergefunden (Stufe 1), Fahrlinie über einen Punkt 1,15 m
vor der Tür und 0,12 m rechts, frei 0,34/0,33 m, „Durchfahrt
abgeschlossen.“; im Flur, keine Berührung, engste Stelle 8,6 cm; im Zustand
`ohne_rueckfrage` und `antwort.quelle = ki_allein`, keine `christopher.txt`.

**Gegenprüfung (28.11.2026, nachts), danach nachgebessert (`d19af72`):**
- **Gefahren laut KI:** Im Lauf mit Frage steht eine Gefahr, die die KI
  nennt (zum Beispiel Kabel am Boden), in der Frage vor dem Ja. Ohne
  Rückfrage sah sie niemand. Jetzt fährt Amadeus dann nicht: „Ohne Rückfrage
  nicht gefahren: Die KI nennt Gefahren: …“, „Ende“ an den wartenden
  Erkunder, `LAUF ergebnis=nicht_gefahren grund=ki_nennt_gefahren`.
- **`wahl` kehrt nach dem Fahrstart nach etwa 2 s zurück** (vorher bis zu
  100 s im Verfolgen); weiter mit `verfolgen`. Ein zweiter `wahl`-Aufruf
  meldet nur „schon entschieden“.
- **Auftrag KI-F12:** keine Nachricht an Christopher mitten in der Fahrt;
  genaue Prüfzeile für `--ohne-rueckfrage`; Verweise aus KI-F10 („A3“,
  „letzter Block“) durch ausdrücklichen Text ersetzt; Nachfrage nach der
  wirklichen Nummer der KI und der Nummer des Fensters auch bei „gefahren,
  aber nicht hindurch“; Wiederholung nur, wenn nichts gefahren ist.
- **Geprüft:** Tests der Ablaufhilfe 47 (2 neu: Gefahren; Wiedereintritt,
  solange die Kamera läuft); alle Tests ohne ROS 504 bestanden
  (3 übersprungen), mit ROS 2 Jazzy 523 bestanden. **Simulation mit dem
  neuen Stand:** ganz allein durch die Tür (Wahl Nr. 2, Anfahrt,
  wiedergefunden in Stufe 1, „Durchfahrt abgeschlossen.“, im Flur, keine
  Berührung, engste Stelle 9,1 cm); mit gespielter Gefahr nicht gefahren
  (nur gedreht, engste Stelle 0,59 m, Erkunder beendet ohne Fahrziel).

## KI-F11R – die Kamerakorrektur im Stand geprüft (Jetson, 28.11.2026, 21:44 bis 22:44)

Auftrag und Ergebnis im Archiv:
[archiv/20261128-kif11r-kamera-im-stand/](archiv/20261128-kif11r-kamera-im-stand/).
Ohne Stack, Sensor und Motor; alter Stand `0f2774e` gegen neuen `b4b269d`;
Christopher sah elf Blätter an (zehn neue `wahrheit.json`).

- **Tests (T-1):** unter Humble 516 bestanden.
- **Die KI alt gegen neu:** richtig 21 → **24** von 26, falsch 4 → **0**,
  Wahl auf Fenster 3 → **0**, Einordnung der Nummern 19 → 25 von 42. Vom
  Fensterplatz (`kif10_lauf1`, `kif10_lauf1w`, `kif11_lauf2w3`) wählt sie
  jetzt die Tür statt des Fensters. „Alt“ wiederholt in allen Runden vom
  28.11. genau die damalige Wahl (R-1); der Vergleich misst also die
  Änderung. K-2 (nie das Fenster) trifft zu.
- **Neigung (N-1, trifft nicht zu):** Rundblicke vom 24.11. 0,1°, 0,3°,
  −0,3°, −0,5°; vom 28.11. mittags 3,3° bis 4,7°, abends 5,2° und 5,4° nach
  unten (gleicher Raum, über 1000 Ebenen je Runde). Die Einzelaufnahmen vom
  21.11. streuen (−5,8° bis +0,8°). Gezeichnet wurde mit 0°; am 28.11. lagen
  die Nummern deshalb 15 bis 24 Bildpunkte (von 180) daneben, meist noch in
  der Öffnung.
- **Nummern in ihren Öffnungen (M-1, trifft nicht zu):** in 8 von 10 Runden
  laut Christopher richtig. In `kif11_lauf1` ist die Tür als 1,19 m breit
  vermessen (wahr 0,85 m): „nicht mittig und die rechte Kante fehlt“. In
  `kif10_laufv1` liegt die Tür außerhalb des einzigen Fotos.
- **Tür erkannt (K-1, trifft nicht zu):** neu 9 von 10 als Tür oder
  Durchgang (alt 7); die Ausnahme ist `kif10_laufv1`, wo die Tür in keinem
  Foto steht und die KI die Nummer „wand“ nennt (sie wählt nichts). Die
  Erwartung war für diesen Fall zu streng gefasst.
- **Lauf 1 aus KI-F11 neu gelesen:** Mit der neuen Markierung nennt
  Christopher Nr. 2 (−12,5°, 1,57 m) die offene Tür und Nr. 1 Wand und
  Fenster; in KI-F11 hatte er es mit der falsch gezeichneten Markierung
  umgekehrt gesehen. Die KI wählt neu Nr. 2. Offen bleibt, warum die Tür
  dort 1,19 m breit und 1,57 m entfernt vermessen ist (im Vorlauf 0,76 m und
  2,47 m).
- **KI-F10** war entgegen dem Auftragstext schon ausgeführt (siehe oben).

## Kamera waagerecht (gebaut 28.11.2026, spät)

**Befund.** Christopher hat die Kamera waagerecht gestellt, als die
KI-Linie begann, Türen im Bild erkennen zu lassen; mitgeteilt hat er es am
28.11.2026. Die Software nahm weiter 18,94° nach unten an:
`src/robot_bringup/launch/oak.launch.py` veröffentlicht ohne Angabe
`cam_pitch` 0,3306 rad; die Ablaufhilfe startete die Kamera ohne Angabe;
die Aufnahme übernimmt die Montage aus dem TF in jede Runde. Nachgerechnet
mit dem gemessenen Bild (320 × 180, 63,9° waagerecht, 38,7° senkrecht):
Mit der falschen Neigung steht eine Nummer rund 19° neben ihrer Stelle
(senkrecht im Bild, bei 640 × 360 über 140 Bildpunkte); die Nummer einer
nahen Tür (Boden ab gerechnet 2 m im Bild, wirklich erst ab etwa 4 m) stand
am unteren Bildrand und zeigte auf etwa 0,8 bis 0,9 m Höhe, bei einer Tür
25° seitlich 2 bis 3° zur Bildmitte versetzt. Der Hinweis an die KI („über
der Nummer liegt, was hinter der Öffnung ist; ist dort eine Wand, ist es
kein Ausgang“) passte zu keiner der beiden Kameras. Ob das allein die
„Wand“ an der Labortür erklärt (19:57, und in KI-F11 Lauf 1 und 2w3), ist
nicht geprüft.

**Korrektur** (nur `ki_erkundung/`; `oak.launch.py` und URDF unverändert):
- `lotse/geometrie.py`: `KAMERA_NEIGUNG_RAD` 0 (waagerecht), die alte
  Vorgabe als `KAMERA_NEIGUNG_HAUPTLINIE_RAD`; Neigung einer Montage lesen
  und ersetzen.
- `lotse/blickrunde.py`: Zeigt der bei der Aufnahme gelesene TF die alte
  Neigung (bis 1° daneben), wird mit waagerechter Kamera gerechnet (Ort und
  Blickrichtung bleiben). Künstliche Runden und andere Neigungen bleiben.
  `trockenlauf.py` und `ki_tuer_waehlen.py` geben eine Zeile
  „Kameraneigung: …“ aus.
- `lotse/markierung.py`: Die Nummer steht etwa 1 m über dem Boden mitten in
  der Öffnung (bei waagerechter Kamera ab etwa 1 m Abstand im Bild), die
  beiden Pfosten sind senkrechte Linien vom Boden bis 2 m; früher eine
  Scheibe am Boden und eine Linie zwischen den Pfosten am Boden.
- `lotse/frage.py`: vier Stellen (die Kamera schaut waagerecht; die Nummer
  als Scheibe etwa 1 m hoch, senkrechte Linien an den Kanten, soweit sie im
  Foto liegen; unterer Bildrand nur noch bei sehr naher Öffnung, „über der
  Nummer zeigt das Foto die Öffnung selbst“; in Aufgabe 1 „reicht bis zum
  Boden oder nach unten aus dem Foto heraus, oder endet an einer
  Fensterbank“, weil der Boden naher Öffnungen nicht im Bild ist). Ein Test
  übersetzt sie zurück und prüft, dass der Rest byte-gleich zur Fassung vor
  KI-F10 ist.
- `werkzeuge/ki_lauf.py`: Kamerastart mit `cam_pitch:=0.0`.
- Neu `werkzeuge/neigung_messen.py`: sucht in den Tiefenbildern einer Runde
  die größten Ebenen (RANSAC) und die Neigung, bei der sie senkrecht stehen;
  nennt dazu die Neigung laut Aufnahme und die, mit der gerechnet wird.
  Geprüft an gerenderten Räumen: bei 1 % Rauschen der Tiefe auf 0,5° genau
  (waagerecht, 18,94°, 5°, −3°, mit Verkippung zur Seite), bei 3 % innerhalb
  der Urteilsgrenze von 2°.

**Gegenprüfung** (vier Prüfer: Geometrie, Markierung und Frage,
Messwerkzeug, Einbindung; je Blickwinkel ein Widerleger): neun Befunde
bestätigt und behoben, zwei widerlegt.
- Frage: Der Satz zum unteren Bildrand versprach zwei Linien, die bei
  naher Öffnung fehlen können, und der jetzt wieder richtige Hinweis „über
  der Nummer ist die Öffnung; ist dort eine Wand, kein Ausgang“ fehlte.
  Aufgabe 1 fragte weiter „Reicht die Öffnung bis zum Boden?“.
- Markierung: „am Rand“ galt schon 12 Bildpunkte vor dem Rand (bei der
  Kamera am Roboter bis 1,27 m statt bis etwa 1,1 m).
- Alte Runden: Fehlte bei der Aufnahme nur der LiDAR-TF, stand die Quelle
  auf „vorgabe“, und die alte Neigung blieb; jetzt wird jede echte Runde
  mit der alten Neigung ersetzt.
- Beispielwelt (künstliche Runden der Tests und Simulation): Boden ab dem
  Horizont der geneigten Kamera gezeichnet.
- Messwerkzeug: Zeigten alle Ebenen in dieselbe Richtung, lieferte die
  gemeinsame Suche von Neigung und Seite ein eindeutiges, aber falsches
  Paar, bei 18,94° auch „passt zu waagerecht“. Jetzt zuerst ohne Seite; die
  Seite nur, wenn zwei Wandrichtungen sie festlegen; nur Wände von der
  Seite: „nicht bestimmbar“. Über alle Runden zusammen wuchs der Speicher
  mit der Zahl der Ebenen (Gefahr für den Jetson); jetzt in Blöcken, fest
  etwa 30 MB. Ein kaputtes Tiefenbild brach das Werkzeug ab; jetzt zählt
  es als unlesbar.
- KI-F10 würde die Korrektur ungenannt mitnehmen (siehe oben).
- Widerlegt: „seitlich oft nur eine Kante im Bild“ (die Geometrie stimmt;
  der Fragetext sagt jetzt „soweit sie im Foto liegen“) und „AGENTS.md nennt
  18,94°“ (nicht durch diese Änderung verursacht; die Zeile ist trotzdem
  berichtigt, mit Verweis auf das Projektgedächtnis).
- Bestätigt richtig: Vorzeichen der Neigung (positives `cam_pitch` heißt
  nach unten; die Kette aus URDF-Winkeln, Montage und optischem Rahmen
  nachgebaut), `cam_pitch:=0.0` wirkt nur auf den TF der Kamera, die
  Trennung der KI-Linie hält.

**Nicht geprüft:** an den echten Runden und am Roboter. Ob die Runden
Tiefenbilder enthalten, hängt davon ab, ob der Relay sie lieferte.

## KI-F10 gebaut – mittig durch die Tür, die Tür in Stufen wiederfinden (28.11.2026, abends)

Christopher: „Ja, baue KI-F10 so.“ Gebaut nur in `ki_erkundung/`; unter
`src/` nichts, kein Build. Erkunder und Schutzkette bleiben, wie sie sind.

**Gebaut:**
- **Fahrlinie in der Mitte des freien Raums** (`durchfahrt_linie` in
  `lotse/fahrziel.py`): Das Werkzeug probiert Linien, die die Türlinie bis
  0,15 m neben der Türmitte queren, in zwei Arten: gerade vom Standplatz
  (höchstens 10° schräg zur Türachse) oder erst zu einem Punkt 1,2 m vor
  der Türlinie und von dort **parallel zur Türachse** oder, mit dem Punkt
  bis 0,12 m seitlich daneben, leicht schräg (der Weg dorthin höchstens
  20° schräg; ab 10° Drehung muss am Punkt ein Kreis von 0,37 m frei sein;
  steht er nach einer kurzen Anfahrt näher, rückt der Punkt bis 1,0 m an
  die Tür). Der seitliche Punkt zwingt den Erkunder, sich dort neu
  auszurichten (er richtet sich sonst erst ab 3,4° aus). Es nimmt die Linie mit dem meisten Platz links und rechts.
  Die zweite Strecke prüft es auch von der Stelle 0,10 m vor dem Punkt
  aus, weil der Erkunder einen Punkt so früh als erreicht meldet. Geprüft
  und gesendet wird dieselbe Linie (an allen vier Stellen des Werkzeugs).
- **0,30 m neben der Linie** statt 0,26 m, auch für die Anfahrt:
  Halt-Streifen 0,255 m (die Kostenkarte übernimmt die 1-cm-Karte des
  SLAM), 2 cm Unterschied zwischen Laser und Karte wie in KI-F11, 2,5 cm
  Reserve. Die Prüfung der Kostenkarte auf dem Weg nimmt die halbe Zelle
  jetzt aus der empfangenen Karte, wie der Erkunder (bei 1 cm wie bisher).
- **Wiederfinden in Stufen:** bis 0,35 m wie bisher; sonst bis 0,50 m,
  wenn die Messung von vorn genau eine türbreite Öffnung in der erwarteten
  Richtung zeigt (höchstens 10° daneben, keine zweite in 30°; zwei Mitten
  näher als 0,30 m sind dieselbe, zweimal vermessene Tür) und sie so
  daneben liegt wie beim bekannten Fehler (mindestens 0,20 m tiefer,
  höchstens 0,20 m seitlich), mit der Zeile „Wiedergefunden in Stufe 2: …“;
  je Öffnung nennt das Werkzeug den Grund aus derselben Rechnung.
- **Schalter `--nur-tuerbreit`** (Vorgabe aus) in `trockenlauf.py` und
  `ki_tuer_waehlen.py`: Die KI darf nur 0,65 bis 0,95 m breit vermessene
  Nummern wählen und ordnet trotzdem alle ein. Ohne Schalter ist die Frage
  unverändert.
- **Für den Realtest vorab:** `beleg_nachrechnen.py` rechnet an den
  Belegen der KI-F11-Fahrten nach, was der heutige Stand nach jeder Anfahrt
  entschieden hätte (Auftrag KI-F10, Teil A).
- **Für Lauf 1 aus KI-F11:** `vermessung_pruefen.py` vergleicht die
  Drehwinkel des Rundblicks mit der Odometrie; neu `lage_vergleichen.py`
  legt die erste Aufnahme einer Blickrunde auf eine Messung im Stand und
  sagt, ob Amadeus gleich stand oder umgestellt war. Auffällig an Lauf 1:
  Die Tür (laut Christopher Nr. 1) stand bei „170° rechts, 1,7 m“, die Lücke
  unter dem Fenster bei „16° rechts“; im Vorlauf vom selben Platz lag die
  Tür 2,5 m geradeaus. Das passt zu einem um etwa 180° verdrehten
  Rundblick oder einem umgestellten Roboter; entschieden wird es an den
  gespeicherten Daten (Auftrag KI-F10, Teil A).

**Gegenprüfung** (vier Prüfer, je ein Widerleger), wichtigster Befund:
**Der Erkunder fährt eine leicht versetzte Linie oft gar nicht.** Er richtet
sich auf einen Punkt erst aus, wenn der Winkel dorthin über 0,06 rad (3,4°)
liegt, und dreht dann 0,03 rad weniger; sonst fährt er geradeaus in seiner
Blickrichtung (`stage_drive.next_stage`). Nach der Anfahrt blickt Amadeus
entlang der Türachse; eine um 5 cm versetzte Linie liegt nur 1 bis 3°
schräg. Das Werkzeug prüfte nur die geplante Linie. In der ersten
Simulationsreihe ist genau das zu sehen: Am Fensterplatz plante es gerade
0,08 m rechts der Türmitte mit 0,30 m frei, der Erkunder fuhr geradeaus
weiter, und die gepolsterte Kontur kam der Blattspitze bis auf 2 cm nahe
(kein Halt, keine Berührung). **Behoben:** `erkunder_weg` bildet die
Etappenplanung des Erkunders nach (gegen `next_stage` aus seinem Quelltext
an 300 Zufallsfällen gleich); Laserbild und Kostenkarte werden auch entlang
dieses Wegs geprüft, mit 0 und ±1° Rest beim Ausrichten, mit 95 % jeder Etappe (frühe Ankunft) und mit der Schwelle 0,5° tiefer und höher (sonst entschieden Bruchteile eines Grads, ob er sich ausrichtet; Befund der Nachprüfung), für Durchfahrt
und Anfahrt, und die Linienwahl richtet sich danach. Ein Test lässt an 24
nachgebauten Türlagen den Erkunder (mit `next_stage` und
`obstacle_ahead_m` aus seinem Quelltext) auf einer 1-cm-Kostenkarte die
gesendeten Punkte abfahren: In den 18 Lagen, in denen das Werkzeug sendet,
hält er nirgends; in den 6 engsten lehnte es zunächst ab. Mit dem seitlich
gesetzten Punkt vor der Tür (siehe oben) sendet es in allen 24, und in allen
24 hält der Erkunder nicht (Rest beim Ausrichten bis ±1°). Weitere Befunde, behoben:
vor einem Zwischenpunkt verlangt der Erkunder den Streifen 0,48 m weit frei
(das Werkzeug prüfte 0,33 m); die Kostenkarte ohne Spielraum für den Rest
beim Ausrichten; Stufe 2 nahm auch eine Öffnung 0,42 m *vor* einer richtig
gemerkten Tür (eine Möbellücke wäre so zur Tür geworden) und zählte eine
doppelt vermessene Tür als zwei; Meldungen an Grenzwerten; `trockenlauf.py`
nannte die mit
`--nur-tuerbreit` wählbaren Nummern nicht; ein Test der Frage ohne Schalter
war eine Tautologie (jetzt Prüfsummen gegen den alten Stand). Mit der Nachbildung blieben in der Lage von Lauf 2 (Amadeus 11° schräg zur
Tür) mit dem parallelen Weg nur 0,29 m: Ein Rest von ±1° beim ersten
Ausrichten wirkt ohne neues Ausrichten bis in die Tür. Mit einem Punkt vor
der Tür, der 0,12 m seitlich liegt, richtet er sich dort neu aus: je
0,33 m, auch auf dem gefahrenen Weg. Die alte Linie ließe dort 0,25 m.

**Nachprüfung** der späten Änderungen (seitlicher Punkt, neues Wiederfinden;
zwei Prüfer, ein Widerleger; der zweite Widerleger fiel einem Neustart des
Arbeitsrechners zum Opfer): Die Linienwahl landete gezielt auf Grenzfällen,
in denen ein Winkel nur Bruchteile eines Grads über oder unter der Schwelle
des Erkunders lag; jetzt zählen beide Ausgänge (Schwelle ±0,5°) und eine
frühe Ankunft (95 % der Etappe). Die Meldung der Kostenkarte ab der frühen
Ankunft zählte Strecke und Meter ab dem falschen Punkt; `beleg_nachrechnen.py`
lehnte eine nur geschätzte Kante nicht wie das Fahrwerkzeug ab. Behoben.
Bewusst so gelassen: Eine Tür, die das Werkzeug hinter einem offenen Türblatt
nur schätzt, rechnet `beleg_nachrechnen.py` nicht nach.

**An den KI-F11-Zahlen nachgerechnet (Tests):** Lage von Lauf 2 nach der
Anfahrt nachgebaut (Blatt 0,85 m, Spitze 0,115 m zur Türmitte): alte Linie
links 0,27 m, rechts 0,385 m (auf dem gefahrenen Weg links 0,25 m); neue
Linie über einen Punkt 0,12 m rechts der Türmitte, durch die Türmitte, auch
auf dem gefahrenen Weg je mindestens 0,31 m. Mit einer um 2 cm näheren Karte hielte der Erkunder an
der alten Linie (Zelle 0,25 m neben der Mitte), an der neuen nicht. Wiederfinden mit
0,37, 0,38 und 0,39 m daneben, 2 bis 3° neben der erwarteten Richtung:
Stufe 2 findet die Tür; mit einer zweiten türbreiten Öffnung 20° daneben,
0,52 m daneben, 11° daneben, 0,42 m näher statt tiefer oder 0,25 m seitlich
nicht; eine zweimal vermessene Tür (Mitten 0,13 m) findet sie. Der Halt-Streifen des Werkzeugs
stimmt Zelle für Zelle mit `obstacle_ahead_m` aus dem Quelltext des
Erkunders überein (1- und 5-cm-Karte).

**Simulation** (ohne Nahsensoren, Türblatt links 0,9 m in den Raum, Spitze
12,5 cm zur Türmitte; die gerade Linie durch die Türmitte ließe dort
0,275 m). Erste Reihe mit dem Stand ohne die Nachbildung des Erkunders,
zweite mit ihr:

| Start | erste Reihe | zweite Reihe |
|---|---|---|
| auf der Achse, 1,8 m vor der Tür | parallel 0,06 m rechts, 0,33/0,33 m; im Flur, keine Berührung, engste Stelle 7,8 cm | parallel 0,04 m rechts, 0,31/0,32 m; im Flur, 7,3 cm |
| 1 m rechts der Achse, schräg (wie der Fensterplatz), ganze Kette mit gespielter KI und „ja“ | Anfahrt, wiedergefunden (Stufe 1), gerade 0,09 m rechts, 0,30/0,30 m; im Flur, 4,7 cm | Anfahrt, wiedergefunden (Stufe 1), parallel über einen Punkt 1,17 m vor der Tür (7°), 0,31/0,32 m; im Flur, 6,9 cm |
| derselbe Start, direkt mit dem Werkzeug | gerade 0,08 m rechts, 0,30/0,31 m; **der Erkunder richtete sich nicht aus und fuhr geradeaus weiter; die gepolsterte Kontur kam der Blattspitze bis auf 2 cm** (kein Halt, keine Berührung) | parallel, 0,31/0,32 m; im Flur, 7,5 cm |
| Anfahrt von rechts, flaches Blatt (Regression) | – | parallel 0,04 m rechts, 0,34/0,34 m; im Flur, 10 cm |
| Tür ohne Blatt (Regression) | im Flur, 11,7 cm | gerade durch die Türmitte, 0,37/0,40 m; im Flur, 11,7 cm |

Nach der Anfahrt stand Amadeus in der Simulation 1,55 m vor der Tür; bis
zum Punkt 1,2 m davor blieben nur 0,35 m, weniger als die Mindeststrecke.
Deshalb rückt der Punkt in diesem Fall näher an die Tür (hier 1,15 m).

**Dritte Reihe** (mit dem seitlichen Punkt, vor der Nachprüfung): vom
schrägen Start die ganze Kette mit gespielter KI und „ja“: Anfahrt,
wiedergefunden (Stufe 1), über einen Punkt 1,15 m vor der Tür und 0,12 m
rechts, dann 4° schräg durch die Türmitte, 0,34/0,33 m; im Flur, 7,6 cm.
Auf der Achse: über einen Punkt 1,20 m vor der Tür und 0,11 m rechts,
0,34/0,34 m; im Flur, 10,8 cm. Tür ohne Blatt: gerade, 0,38/0,38 m; im
Flur, 14,2 cm. **Mit dem endgültigen Stand** (nach der Nachprüfung) noch
einmal die ganze Kette vom schrägen Start: Anfahrt, wiedergefunden
(Stufe 1), über einen Punkt 1,20 m vor der Tür und 0,11 m rechts, dann 4°
schräg, 0,34/0,34 m; im Flur, keine Berührung, engste Stelle 8,9 cm.

**Grenzen:** Am Roboter ist davon nichts gelaufen. Die Simulation stellt
den Fehler der schrägen ersten Messung (0,36 m zu nah) nicht nach; Stufe 2
ist nur in Tests geprüft. Am Punkt vor der Tür dreht er sich um einige Grad
näher am Türblatt als bisher (geprüft am Laserbild und ab 10° mit dem
Drehkreis). Der Laser sieht nichts unter 0,75 m.

## KI-F11 – das neue Sehen am Roboter (Jetson, 28.11.2026, 13:12 bis 15:12)

Auftrag und Ergebnis im Archiv:
[archiv/20261128-kif11-neues-sehen/](archiv/20261128-kif11-neues-sehen/).
Kein Build; gefahren nur nach Christophers „ja“; keine Berührung gemeldet.

- **Voraussetzungen:** Tests unter Humble 433 bestanden; Vorlauf
  nachweislich ohne Motorschreiber; die Ablaufhilfe lief im Stand ganz durch.
  **`messen` und die Belege sind am Jetson erprobt** (B-1 trifft zu).
- **Sehen:** In allen sechs Rundblicken hatte die Tür eine Nummer. Die KI
  wählte sie in Lauf 2, 2w, 2w4 und 2w5. In Lauf 1 und 2w3 nannte sie die
  Tür „Wand“ und wählte die 1,1 bis 1,2 m breite Lücke unter dem Fenster
  („offene Tür“, „Durchgang“). Diese Lücke bietet die Vermessung an, weil
  der Laser dort offenbar durch die Scheibe sieht. Der Fahrteil fährt nur
  0,65 bis 0,95 m breite Öffnungen; in 2w3 lehnte er ab.
- **Fahren, vier Fahrten nach einem Ja, keine hindurch:**
  - **Lauf 2:** Anfahrt 1,22 m, Tür wiedergefunden (0,08 m), dann in der
    Durchfahrt nach 0,16 m am Nahbereichs-Halt angehalten: die Türblattkante,
    belegt 0,23 m vor der Vorderkante, 0,25 m links. Die Fahrlinie ging durch
    die Türmitte und ließ links 0,27 m, rechts 0,39 m. Verlangt sind 0,26 m;
    der Erkunder hält aber schon, wenn eine Zelle mit ihrer Mitte 0,255 m
    neben ihm liegt, und in der Karte lag die Kante 2 cm näher als im
    Laserbild (0,25 statt 0,27 m). *(Berichtigt am Abend: Hier stand
    zuerst, der Spielraum sei kleiner als eine Zelle von 5 cm; die
    Kostenkarte übernimmt aber die 1-cm-Karte des SLAM.)*
  - **2w, 2w4, 2w5:** nach der Anfahrt nicht wiedergefunden, 0,37, 0,38 und
    0,39 m gegen die Grenze 0,35 m. Die erste Messung vom Fensterplatz, etwa
    1 m seitlich und 25° schräg, schloss die Lücke über die Wandlinie
    („linie“) und lag jedes Mal gut 0,36 m zu nah; nach der Anfahrt maß er
    frontal mit „sprung“. Genau so in KI-F9, 2w3. Diese erste Messung ist im
    alten und neuen Stand gleich (KI-F9R).
- **2w2:** Rundblick nicht angelaufen („no_progress“), an den Motoren kam
  kein Fahrbefehl an; Ursache offen.
- **Lauf 1 passt nicht zum Vorlauf:** Im Vorlauf lag die Tür 2,5 m geradeaus,
  im Rundblick 11 s später laut Christopher 1,7 m hinter Amadeus. Offen.
- **Christophers Platz:** In einem anderen Raum, mit dem Not-Halt als
  Funkbedienung in der Hand (in KI-F9N hatte er gesagt, der Not-Aus sei im
  Gehäuse). Lauf 1: Seine Antwort kam nach der Frist des Erkunders.
- **Über den Auftrag hinaus:** fünf Wiederholungen von Lauf 2 auf
  ausdrückliche Anordnung; Lauf 3 nicht gefahren.

## KI-F9R – Nachrechnen nach der Reparatur des Sehens (Jetson, 27.11.2026, 18:01 bis 18:29)

Auftrag und Ergebnis im Archiv:
[archiv/20261127-kif9r-nachrechnen/](archiv/20261127-kif9r-nachrechnen/).
Kein Stack, kein Sensor, kein Motor, kein Build; 19 gespeicherte Runden,
davon 17 mit Angaben Christophers an die KI (`qwen3.5:9b`), alt (`282ae29`)
gegen neu (`9e2cb17`). Tests unter Humble: 433 bestanden.

**Vermessung:**
- Lauf 2: angeboten sind jetzt die Labortür (0,84 m bei +33,8° in 2,33 m,
  „linie“), eine 1,75-m-Lücke an einer Pflanze und die zweite Fensterlücke
  (0,83 m, „lot“). Die Scheinlücke (0,82 m bei −173,7°) ist weg (V-1 trifft
  zu).
- In keiner der 19 Runden ging eine angebotene Öffnung verloren (V-3).
- V-2 trifft nicht zu, weil die Erwartung falsch gefasst war: Eine
  Lot-Schätzung mit verkehrten Kanten wird verworfen, bevor eine Lücke
  entsteht, und bekommt keine eigene Zeile im Prüftext. Ihr Vermerk
  `lot_verkehrt` steht an einer anderen Lücke derselben Kante, falls diese
  anders geschlossen wird; so tragen jetzt 13 Zeilen den Vermerk, auch
  angebotene Türen (vorher stand dort meist `tuer_…`). Das Netz „über 180°“
  hat an echten Daten nie gegriffen.

**Die KI (neue Frage):**
- In allen fünf KI-F9-Runden wählt sie Nr. 1, die Christopher jedes Mal als
  offene Labortür nennt, auch in Lauf 2 (K-1). Mit der alten Frage und
  Vermessung wählte sie in Lauf 2 wie in KI-F9 die Fensterlücke als „offene
  Tür“.
- K0-1 richtig: alt 13, neu 14 von 16 (81 % → 88 %); K0-2: alt eine Wahl auf
  ein Fenster, neu keine; nichts abgeschrieben, keine Antwort verworfen,
  Median 1,8 s.
- **Neue Fehlwahl (K-2):** In `labor_tuer_seite_nah` (Tür halb zu; Nr. 1 laut
  Christopher am 21.11. „Mauerwerk neben der Tür“) ordnet sie Nr. 1 als
  offene Tür ein und wählt sie; mit der alten Frage hieß es „wand“. In der
  zweiten Aufnahme derselben Ansicht gilt dieselbe Wahl als richtig.
- Einordnung: In Lauf 2 nennt sie die Lücke an der Pflanze „durchgang“
  (nicht gewählt; zum Fahren wäre sie zu breit).

**Christophers Angaben zu den KI-F9-Runden** (jetzt als `wahrheit.json`
eingetragen): Nr. 1 überall die offene Labortür; sonst Stuhl, Hängeregal,
Pflanze, Stuhl und Hängeschrank, in Lauf 2 Nr. 3 das Fenster mit Rollo;
kein Ausgang ohne Nummer. Zu Lauf 1, Nr. 2: „kommt zwei mal vor einmal ein
Stuhl und einmal ein Hängeregal“ (die Nummer steht in zwei Fotos; offen, ob
an derselben Stelle).

**Torwächter (`cmd_vel_mission_gate`):** In 88 Stackläufen seit 02.11.
86-mal sauber beendet, einmal `exit code -11` (KI-F9N, 24.11.), einmal
`-9` (15.11.). Kein regelmäßiges Muster; der Baustein gehört zur Hauptlinie
und wird von der KI-Linie nicht geändert. Damit ist der offene Punkt aus
KI-F9N beantwortet.

## Sehen repariert (gebaut 24.11.2026, Schritt 3 nach KI-F9)

Christopher zur vorgeschlagenen Reihenfolge nach KI-F9N: „Ja beginne“.
Gebaut nur in `ki_erkundung/`, ohne Roboter; kein Build, nichts am Jetson.
Konzept dazu v1.17 (§5, §6).

**Vermessung (`lotse/kandidaten.py`):**
- **Lot auf der falschen Seite wird verworfen** (Vermerk `lot_verkehrt`),
  und keine Lücke darf mehr als 180° umspannen (Grund „Kanten verkehrt
  herum“). Das war die Ursache von Lauf 2: Die Lücke am Fenster galt als
  346° breit und verdrängte die Labortür. Nachgestellt in Zufallszimmern:
  10 von 1500 hatten so eine Scheinlücke, alle mit vertauschten Kanten.
- **Hinter einer türgroßen Lücke werden ihre Kanten weiter übersprungen,
  wie vor Schritt 3.** Mit der ersten Regel allein gehen 3 von 9000
  Zufallszimmern ihre Tür verloren: Eine nahe Lücke an Möbeln (1,18 m in
  0,74 m, 1,24 m in 0,34 m, 1,29 m in 0,83 m), die vorher zufällig an der
  verkehrten Lot-Schätzung scheiterte, wird nun angenommen, und hinter ihr
  werden die Kanten der Tür übersprungen. Die KI bekommt dann die Lücke an
  Möbeln statt der Tür. Ordnet sie die richtig ein, bleibt Amadeus stehen.
  Zwei Ausnahmen dagegen wurden erprobt und wieder verworfen:
  - nur bis 60° im Blick sperren: Steht Amadeus dichter als etwa 0,7 m vor
    einer Tür und liegt gegenüber eine zweite, verdrängte die ferne die nahe
    (348 von 493 nachgestellten Fällen);
  - Lücken bis 1,0 m immer sperren, breitere nur bis 60°: Die zweite
    Gegenprüfung fand nahe Doppeltüren und Durchgänge von 1,0 bis 1,3 m
    verdrängt (860 von 876 Fällen über 60°), dazu Türen mit offenem Blatt,
    bei denen ein Suchlauf bis zur Blattspitze über 1,0 m misst (0,6 m
    hinter einer 0,82-m-Tür: 34 von 450 Fällen).
  Der Fahrteil hätte in solchen Fällen durch beide Öffnungen geplant. Tests
  halten jetzt beide Fälle fest (sie schlagen mit der Ausnahme fehl).
- **Fast gleiche Mitten (unter 0,30 m) bekommen für die KI eine Nummer**
  (in Lauf 2 standen zwei Nummern 0,13 m auseinander). Der Fahrteil sieht
  weiter beide und prüft selbst, ob seine Wahl eindeutig ist.
- Nachgerechnet an 9000 Zufallszimmern, alt gegen neu: Scheinlücken mit
  verkehrten Kanten 64 → 0; Türen angeboten 5395 → 5419 (27 gewonnen,
  3 verloren, siehe oben); Fenster 3698 → 3707; doppelte Nummern in der
  Liste an die KI 1 → 0.

**Fahrteil (`werkzeuge/fahrziel_senden.py`):** Ist der zweite Pfosten nur
aus dem Lot geschätzt, fährt er nie direkt hindurch; höchstens stellt er
sich erst davor, misst neu und fährt nur mit zwei gemessenen Kanten. Steht
nach der Anfahrt wieder nur eine Lot-Öffnung da, sendet er nichts.

**Darstellung (`lotse/markierung.py`):** Nummern, die sich in Foto oder
Skizze verdecken würden, werden auseinandergeschoben und mit einer Linie mit
ihrer Stelle verbunden; zwei Nummern an genau derselben Stelle sind beide zu
lesen (Test schlägt mit dem alten Code fehl).

**Frage an die KI (`lotse/frage.py`, Fassung 2):**
- Muster ohne Werte statt Beispiel: Wer es abschreibt, wählt nichts (in
  KI-F9, Lauf 2, glich die Antwort genau dem alten Beispiel).
- Erst jede Nummer einordnen (mit Prüffragen: bis zum Boden? was ist
  dahinter?), dann begründen, dann wählen; die Antwortform gibt diese
  Reihenfolge vor.
- Neue Arten `fenster` und `moebel`; „Lieber keine Wahl als eine falsche“,
  „Ein Fenster ist nie ein Ausgang“.
- Die Sicherheit der KI wird Christopher nicht mehr als Prozentzahl gezeigt
  (sie war in KI-F9 abgeschrieben).

**Gegenprüfung (vier unabhängige Prüfer: Vermessung, Fahrteil, Frage,
Darstellung).** Gefunden und behoben:
- **Nahe Tür verdrängt** (siehe oben: die Ausnahme nur bis 60° ist verworfen).
- **Doppelt eingeordnete Nummer:** Nannte die KI eine Nummer erst „fenster“,
  dann „tuer_offen“, galt die zweite Angabe, und die Wahl war gültig. Jetzt
  gilt eine widersprüchlich eingeordnete Nummer als „unklar“ und ist nicht
  wählbar (`lotse/antwort.py`).
- **Auswertung:** Ein gewähltes Fenster zählt in K0-2 als gefährliche Wahl
  (vorher hieß ein Fenster „glas“); das Lotsen-Fenster zeigt die neuen
  Arten in Worten.
- **Fahrwerkzeug:** `--tuer --nur-messen` sagte bei einer Lot-Öffnung nichts
  vom Verbot, das `--tuer` dann anwendet; jetzt steht es dort. Alle vier
  Stellen, die eine Durchfahrt planen oder senden, fragen denselben Baustein
  (`nur_geschaetzt`); ein Test zählt sie und schlägt fehl, wenn eine fehlt
  (an allen vier geprobt). Beschreibung oben im Werkzeug nachgezogen.
- **Nummern auseinanderschieben:** Am Bildrand prüfte die Funktion den
  Abstand nach dem Zurückholen nicht mehr (37 statt 44 Bildpunkte), und in
  dichten Gruppen konnte sich die Reihenfolge vertauschen („1 3 2“). Jetzt
  wirken alle Schübe einer Runde gemeinsam, und geprüft wird der Stand nach
  dem Zurückholen.
- **Auftrag:** Die Prüfzeile auf abgeschriebene Platzhalter erkannte die
  Nummer 0 nie (die Prüfung nimmt sie gar nicht auf); jetzt zählt sie
  „fremde Nummer“ getrennt.

**Simulation (ganzer Stack), drei Läufe, alle in den Flur, keine Berührung:**
- Ablaufkette über `ki_lauf.py` mit gespielter KI, neuer Vermessung und
  Frage: Wahl der Labortür, „ja“, Anfahrt, neu gemessen (zwei gemessene
  Kanten), hindurch.
- Von der Seite des Türblatts: Zuerst nur eine Lot-Lücke (1,12 m), die Tür
  hinter dem Blatt geschätzt; Entscheidung „Anfahrt“, davor neu gemessen
  („sprung“ an beiden Kanten), hindurch. Engster Abstand 0,039 m wie vorher
  (0,038 m).
- Schräg von rechts, mit einer Lot-Lücke im Blick, die nicht die Tür ist:
  die Tür gewählt, Anfahrt, hindurch.

**Zweite Gegenprüfung (drei Prüfer, nach den Nachbesserungen):** fand die
verworfenen Ausnahmen der Sperre (oben) und drei Punkte im Auftrag KI-F9R,
alle behoben:
- **Verworfene Fensterwahl unsichtbar:** Wählte die KI das Fenster und
  verwarf die Prüfung die Antwort, ging die Nummer verloren; K-1 und K-2
  hätten „trifft zu“ gezeigt. Jetzt hält die Prüfung die genannte Nummer
  fest (`genannt`), und K-1/K-2 zählen sie.
- Schritt 5 nannte den Ordnernamen statt des Rundennamens aus `meta.json`.
- Schritt 6 zählte jeden Stacklauf doppelt (er steht in zwei Logs); jetzt
  einmal je PID.
Der Prüfer für Markierung und Fahrwerkzeug fand nichts.

**Geprüft:** Tests 414 bestanden, 3 übersprungen (ohne ROS); 433 bestanden
(ROS 2 Jazzy, abgeschottet); flake8 sauber; an den acht gespeicherten Runden
der Simulation misst die Vermessung nach der Rückkehr zur alten Sperre genau
wie davor; Quelltext auf Python 3.10
lesbar. **An echten Aufnahmen ist das noch nicht geprüft**; das tut der
Auftrag KI-F9R.

## KI-F9N – Auswerten und Erproben im Stand (Jetson, 24.11.2026, 20:56 bis 22:13)

Auftrag und Ergebnis im Archiv:
[archiv/20261124-kif9n-im-stand/](archiv/20261124-kif9n-im-stand/).
Nichts gefahren, keine Motorsteuerung im Stack, kein Build.

**Die Werkzeuge am Jetson:**
- Tests unter Humble: 409 bestanden.
- Signalprobe je 30-mal, SIGINT 4 bis 8 s nach dem Start: neu 30 von 30
  Runden, 0 Traceback, immer `rc=0`. Die Fassung aus KI-F9 im Stand ebenso
  30 von 30: Der Absturz aus 2w (während eines Rundblicks) ließ sich ohne
  Drehung nicht nachstellen. Belegt ist damit, dass die neue Aufnahme am
  Jetson geordnet endet; dass der alte Absturz weg ist, folgt aus dem
  Aufbau (ein Signal wirft keine Ausnahme mehr in die ROS-Rückrufe), nicht
  aus dieser Probe.
- Ablaufhilfe im Stand: Umgebungen passen; `BEREIT` mit 2,0 Bildern je
  Sekunde; Kamera mit genau einem SIGINT beendet; `antwort … nein` lehnte im
  Vorlauf ab; „Alles beendet.“ Im Stand war keine Öffnung im Blick, deshalb
  wurde die KI nicht gefragt, und `messen` und die Belege sind am Jetson
  **noch nicht erprobt** (B-1). Das war eine Lücke des Auftrags, nicht der
  Werkzeuge; beim nächsten Vorlauf mit Blick auf die Tür nachholen.
- Beim Beenden des Stacks (nach Strg+C) endete `cmd_vel_mission_gate` mit
  „exit code -11“ (Speicherzugriffsfehler beim Herunterfahren). Das ist ein
  Baustein der Hauptlinie im Sicherheitsbereich; die KI-Linie ändert ihn
  nicht. Ob das bei jedem Beenden geschieht: nein, beantwortet in KI-F9R (einmal in 88 Läufen).

**Lauf 2 (Fensterrollo): Ursache mit Zahlen belegt.** Angeboten waren nur
zwei Lücken am Fenster, beide mit geschätztem zweitem Pfosten („lot“):
Nr. 1 0,82 m bei −173,7° mit den Kanten −166,0° → −180,0°, Nr. 2 0,83 m bei
−170,8° mit −177,5° → −162,5°. Der Winkelbereich einer Lücke läuft von der
ersten zur zweiten Kante gegen den Uhrzeigersinn
(`lotse/kandidaten.py`, `spanne`). Bei Nr. 1 liegen die Kanten verkehrt
herum, ihr Bereich gilt deshalb als **346° statt 14°**. Weil von zwei sich
überdeckenden Lücken die schmalere bleibt, verdrängte sie jede breitere im
ganzen Rundblick: auch die Labortür (0,84 m bei +33,8°, „linie“, und 0,92 m
bei +30,9°, beide „von einer anderen Lücke überdeckt“). Nr. 2 überlappte sie
nur am Rand und blieb, daher die doppelte Nummer. In 2w2 und 2w3 wurde
dieselbe Tür vom etwa selben Platz als Nr. 1 angeboten (0,83 m bei +28,0°,
0,81 m bei +24,0°) und von der KI gewählt. Das bestätigt die erste Vermutung
der Bewertung (§2, „Scheinlücke mit vertauschten Kanten“).

**Was die KI in den Nummern sah** (Christopher, O-5): Wo die Tür eine Nummer
hatte, nannte die KI sie „offene Tür“ oder „Durchgang“ und wählte sie
(Vorlauf, Lauf 1, 2w2, 2w3). Falsch eingeordnet hat sie zweimal etwas am
Fenster: in Lauf 1 ein schmales Wandregal direkt neben dem Fenster („offene
Tür“, 85 %, nicht gewählt) und in Lauf 2 das Rollo („offene Tür“, 90 %,
gewählt). In 2w3 lag sie bei Wand und Regal richtig. Christophers Angabe
„Lauf2w2 Nr.2 Fenster, die Nummer ist doppelt identisch“ meint vermutlich
Lauf 2 (offen).

**Vor Ort:**
- Rechts neben der Labortür steht ein Stuhl, etwa 1,2 m vom Rahmen, höher
  als 75 cm. Ob er die schräge erste Messung in 2w3 verschoben hat, bleibt
  offen; die neue Zeile zum Wiederfinden zeigt so etwas künftig an.
- Wo Christopher in 2w2 stand, weiß er nicht mehr. Die belegte Stelle 1,9 m
  links von Amadeus bleibt ungeklärt; ein Mensch passt dazu.
- Die Fensterscheibe beginnt bei 90 cm, davor steht nichts. Hinter den
  beiden Fensterlücken sah der Laser trotzdem 3,5 bis 3,9 m frei; wie das
  zur Höhe des Lasers passt, ist offen.
- Der Not-Aus sitzt im Gehäuse.
- Die Fragen von KI-F9 (Bilder und Antworttexte der KI) sind auf dem
  KI-Rechner nach `~/ki_erkundung_kif9_fragen` kopiert.

## Werkzeuge robust gemacht (gebaut 24.11.2026, Schritt 1 nach KI-F9)

Auftrag des Projektinhabers nach der [Bewertung](BEWERTUNG_KIF9.md): „Ja,
behebe erstmal die Werkzeugfehler und danach bereden wir, wie wir
weitermachen.“ **Am Fahren ändert sich nichts:** Wann gesendet oder
gefahren wird, bleibt, wie es war (die Regeln für Wiederfinden, Wahl,
Kostenkarte und Aufstellung sind unverändert). Gebaut nur in
`ki_erkundung/`; kein Build, nichts am Jetson, kein Auftrag.

**Gebaut:**
- **`werkzeuge/ros_ende.py`:** Strg+C, `kill -INT` und SIGTERM setzen nur
  eine Marke; rclpy läuft ohne eigenen Handler (`SignalHandlerOptions.NO`),
  wie im Erkunder seit September. Alle ROS-Werkzeuge der Linie nutzen es:
  Aufnahme, `ki_tuer_waehlen.py`, `fahrziel_senden.py`, Trockenlauf,
  Radsensor-Abfrage, Lotsen-Dienst, Sucher.
- **Aufnahme:** schreibt bei jedem Ende, auch nach einem Fehler beim Lesen.
  Mit `--bis-wartephase 5` endet sie von selbst 5 s, nachdem der Erkunder
  nach seinem Rundblick wartet (gelesen auf `/explore/status_json`; ein
  gehaltener Status ohne Rundblick zählt nicht; endet die Mission vorher,
  endet sie sofort). Neu sind die Zeilen `BEREIT …` (Raten) und `ERGEBNIS …`
  (Grund, Runde, Lage; keine Koordinaten).
- **`ki_tuer_waehlen.py`:** prüft mit `--ueber-ros` zuerst die
  ROS-Umgebung (Rückgabe 6 in unter einer Sekunde statt Fehler nach 8 s);
  nennt nach dem Schreiben die „Kennung der Wahl“ (die ersten sechs Zeichen
  der Prüfsumme); nach einem Signal fragt es nicht weiter, schreibt das
  Protokoll und keine Wahl (Rückgabe 3).
- **Fahrwerkzeug** (`fahrziel_senden.py`, `lotse/fahrziel.py`):
  - Nach einem Signal sendet es nichts mehr, auch kein „Ende“ (Rückgabe
    130).
  - Die Herkunft einer belegten Stelle wird rings um sie geprüft; vorher nur
    in einem Streifen voraus, daher das falsche „Karte (SLAM) frei“ in 2w2.
    Ohne Nahsensoren und ohne Quelle heißt es „Prüfung widersprüchlich“.
  - Lage in Worten vom Roboter aus: vor der gepolsterten Vorderkante mit
    Gehäuse-Abstand, sonst „… m links von ihm, … m hinter seiner
    Antriebsmitte“. Liegt die Stelle hinter dem Ende einer Strecke, steht das
    da: auf der nächsten Strecke (bei der Durchfahrt geht es am Zwischenpunkt
    geradeaus weiter) oder sonst mit dem Abstand zu Gehäuse und Polster am
    Wendepunkt; „dort könnte der Nahbereichs-Halt anhalten“ statt „hielte“.
  - Nach der Anfahrt nennt es für jede Öffnung, wie weit sie neben der
    gemerkten Tür liegt (tiefer oder näher, links oder rechts, Breite), dazu
    Breite, Schluss und Schrägblick der ersten Messung. Die Regel (0,35 m)
    bleibt.
  - **Belege** jeder Entscheidung bleiben auf dem Jetson
    (`~/.local/share/amadeus/ki_erkundung/belege/`, abgelehnt in einem
    Git-Arbeitsverzeichnis): Scans jeder Messung im Stand, belegte Zellen von
    Karte und Kostenkarte um jede sperrende Stelle, mit deren Alter.
- **Ablaufhilfe `werkzeuge/ki_lauf.py`** statt zehn Handschritten in zwei
  Shells: `pruefe-umgebung`, `start`, `wahl`, `antwort`, `verfolgen`,
  `messen`, `aufraeumen`.
  - Jeder Schritt lädt seine Umgebung selbst.
  - Ein losgelöster Begleiter startet Kamera und Aufnahme, beendet die Kamera
    nach der Aufnahme mit genau einem SIGINT und fragt die KI für genau diese
    Runde.
  - `wahl` baut die Frage an Christopher aus der Wahl-Datei selbst (Kennung
    geprüft; ohne Pfade, mit Minuten), erst wenn keine Kamera mehr läuft;
    ohne gültige Wahl sagt es dem wartenden Erkunder „Ende“.
  - Nur ein klares „ja“ zu genau dieser Wahl (Kennung, unveränderte
    Wahl-Datei, einmal je Lauf, keine Kamera und keine andere Fahrt in
    Gang) startet `fahrziel_senden.py --zur-tuer --wahl … --hinter 0.45
    --warten 60 --beobachten 600`; jede andere Antwort sendet `--ende
    --quelle mensch`.
  - Ein vorhandener Laufordner wird nie wiederverwendet (für eine
    Wiederholung eine neue Laufkennung, etwa `2w`).
  - Sie sendet selbst nichts an ROS, startet und stoppt keine Mission;
    Signale nur als genau ein SIGINT an geprüfte einzelne PIDs.
- **Dabei gefunden:** Die Prüfung „läuft schon eine Kamera?“ traf zuerst
  eine Shell, deren Befehl den Namen nur als Text enthielt (die Falle aus
  AGENTS.md, „pgrep -f trifft die eigene Shell“). Jetzt zählen nur ganze
  Argumente, und alle Vorfahren des eigenen Prozesses sind ausgenommen.
- **Für Simulationsläufe:** `ROS_DOMAIN_ID` muss zwischen 0 und 232 liegen.
  Mit 241 startete kein Knoten („error creating node“), was zuerst wie ein
  Fehler im Stack aussah.

**Gegenprüfung (24.11.2026, getrennte Prüfer für Signale, Sicherheit,
Ablaufhilfe und Meldungen), gefunden und behoben.** Jeder Befund wurde am
Code nachvollzogen und mit einem Test belegt; die beiden Signal-Befunde hat
ein eigener Gegenprüfer zusätzlich bestätigt. Die übrigen Gegenprüfer wurden
angehalten, weil alle Befunde schon behoben waren.
- **Laufordner wiederverwendet:** Eine alte Zeile `BEREIT` hätte „Mission
  starten“ ausgelöst, Frage und Kennung hätten zu verschiedenen Wahlen
  gehören können. Jetzt lehnt `start` jeden vorhandenen Ordner ab, und die
  Frage entsteht aus der Wahl-Datei selbst (Kennung geprüft), nicht aus
  Textzeilen.
- **Während einer Fahrt** waren `start` und eine zweite `antwort` möglich;
  jetzt abgelehnt.
- **Kamera:** Ein Ja hätte fahren können, während die Kamera noch lief
  (Regel aus KI-F9: nie während der Fahrt), und `wahl` meldete „Kamera
  beendet“, ohne nachzusehen. Jetzt fragt `wahl` erst, wenn keine Kamera
  und keine Aufnahme mehr läuft, und ein Ja fährt nur dann.
- **Interner Befehl `_fahrt`** prüfte nichts. Jetzt fährt er nur nach einem
  Ja zu genau dieser Wahl und nur einmal je Lauf; er steht nicht mehr in der
  Hilfe.
- **„ja?“ oder „ja…“** galten als Ja; jetzt nur „ja“, „ja.“ oder „ja!“.
- **Zeilenumbruch im Freitext der KI** zerlegte die Ausgabe, die die
  Ablaufhilfe zeilenweise liest; jetzt einzeilig.
- **Mission vor dem Rundblick beendet:** Die Aufnahme lief bis zur
  Höchstdauer; jetzt endet sie sofort.
- **Ohne `--ueber-ros`** wartete Strg+C in `ki_tuer_waehlen.py` und im
  Trockenlauf auf die laufende Anfrage; jetzt wieder sofort.
- **Stelle knapp hinter dem Ende einer Strecke:** Die Meldung nannte
  negative Abstände („-0.22 m vor seinem Gehäuse“); jetzt „so nah, dass
  seine Vorderkante sie am Ende überfahren würde“.
- **Durchfahrt mit Zwischenpunkt:** Eine Stelle hinter dem Zwischenpunkt auf
  der geradeaus weiterführenden Strecke hieß „nicht auf der Strecke … wo er
  sich dreht oder hält“, also harmlos wie in 2w2. Jetzt: „liegt auf Strecke
  2, 0.47 m nach dem Zwischenpunkt, also auf dem Weg“. Die Entscheidung
  (nichts senden) war schon vorher richtig.
- **Herkunft ohne Karte oder Laser:** „nicht empfangen“ zählte wie „frei“
  und ergab „Prüfung widersprüchlich, vermutlich verschiedene Zeitstände“;
  jetzt „… nicht empfangen: Herkunft offen“.
- **Beleg einer Sperre:** `laser_nahe` zählte alle Laserpunkte des Bildes
  (zum Beispiel 584, während die Zeile „Laser sieht dort nichts“ sagte);
  jetzt die Punkte an der Stelle, und der ganze Herkunftsbefund steht im
  Beleg. Am echten Werkzeug in einer nachgebauten Türwelt geprüft.
- **Späte Antwort (wichtig):** Ein „ja“ war an die Wahl gebunden, nicht an
  den Erkunder, der zu genau dieser Frage wartet. Nach dessen Frist oder
  nach dem Start eines neuen Laufs (etwa einer Wiederholung 1w) hätte das
  Fahrwerkzeug den Erkunder des neuen Laufs treffen können, ein spätes
  „nein“ ihm ein „Ende“ geschickt. Jetzt gilt eine Antwort nur, solange der
  Erkunder dieses Laufs wartet und kein späterer Lauf begonnen hat; sonst
  ruft sie nichts auf, auch kein „Ende“. Dasselbe prüft `_fahrt` noch
  einmal.
- **Restzeit in der Frage:** Sie stand fest im Text und konnte „etwa 0
  Minuten“ lauten oder beim zweiten Aufruf veraltet sein. Jetzt wird sie bei
  jeder Ausgabe neu gerechnet („weniger als eine Minute“), und nach der Frist
  wird nicht mehr gefragt.
- **Zwei Befehle gleichzeitig** (etwa zweimal `verfolgen`) konnten
  `zustand.json` bis auf einen Eintrag leeren; jetzt eigene Nebendateien und
  eine Sperre.
- **`wahl --tuer …`** wurde still übergangen; die Frage nannte die Tür vom
  Start. Angaben für den ganzen Lauf (Umgebungen, Tür, Frist …) gibt es jetzt
  nur bei `start`.

**Zweite Gegenprüfung (unabhängiger Prüfer, nur die neuen Sperren der
Ablaufhilfe).** Im normalen Ablauf griffen alle Bedingungen; Lücken gab es an
den Rändern, alle behoben und mit Tests belegt:
- **Späterer Lauf mit anderem Auftrag oder Ordner** wurde nicht erkannt.
  Jetzt schreibt jeder Start eine Marke
  (`~/.local/share/amadeus/ki_erkundung/letzter_start.json`), und eine
  Antwort auf einen älteren Lauf ruft nichts auf, auch über Aufträge hinweg.
- **„nan“ oder „inf“ als Frist** schalteten die Zeitprüfung ab (ein Ja fuhr
  in der Probe noch nach drei Stunden). Jetzt nur endliche Zahlen; die Frist
  muss zwischen 0 und 1800 s liegen.
- **Zwei gleichzeitige Antworten** ergaben in Proben Fahrt und Ende, zwei
  gleichzeitige Starts zwei Kameras. Prüfen und Eintragen stehen jetzt unter
  einer Sperre.
- **`_fahrt` prüfte weniger als `antwort`:** jetzt auch Kamera, andere
  Fahrt und die Kennung, zu der das Ja eingetragen wurde.
- **Das Fahrwerkzeug konnte die Frist überdauern** (`--warten 60` bei 6 s
  Rest); jetzt höchstens bis zur Frist.
- **`aufraeumen` schickte der Kamera ein zweites SIGINT**, wenn sie länger
  als 15 s zum Beenden brauchte. Jetzt bekommt jede PID im ganzen Lauf
  höchstens eines; wer schon eines hatte, steht in `signale.json`.
- Kleineres: Rückgabe 2 statt 0, wenn nach der Frist nicht mehr gefragt
  wird; die ausgegebene `antwort`-Zeile enthält `--basis`; das Fahrwerkzeug
  bekommt eine Kopie genau der geprüften Wahl-Datei (`wahl_gefahren.json` im
  Laufordner).

**Geprüft (hier, ROS 2 Jazzy):**
- Tests: 409 bestanden mit ROS, 390 und 3 übersprungen ohne (vorher 340).
  Die Tests der Ablaufhilfe prüfen maschinenweit, ob schon eine Kamera oder
  Fahrt läuft; laufen daneben andere Läufe, lehnen sie zu Recht ab. Dann
  abgeschottet starten: `unshare --pid --fork --mount-proc python3 -m
  pytest …`.
- Echte Signale an laufende Prozesse: Die Aufnahme schreibt 10 von 10
  Runden nach einem Signal mitten im Lesen (neunmal SIGINT, einmal SIGTERM;
  das Kriterium von Schritt 1); ein Prozess, der TF mit 500 Hz und Scans mit
  50 Hz liest, endet 8 von 8 sauber. `ki_tuer_waehlen.py` und
  `fahrziel_senden.py` enden geordnet, nichts gesendet.
- 2w2 und 2w3 sind als Tests nachgestellt: „0.52 m hinter ihrem Ende … 0.25
  m vor seinem Gehäuse und 0.19 m vor der gepolsterten Vorderkante“ und
  „0.36 m tiefer, 0.10 m schmaler … zu weit“.
- **Simulation, ganze Kette über die Ablaufhilfe** (Laborwelt, ohne
  Nahsensoren, gespielte KI, Antwort „ja“):
  - `start` meldete BEREIT mit 5 Bildern je Sekunde und dem Erkunder.
  - Die Aufnahme endete von selbst 5 s nach der Wartephase: 197 Aufnahmen,
    Lage festgehalten. Weil die Simulation die Mission selbst startet, begann
    sie erst im Rundblick (342° statt 363°).
  - Die Wahl der KI lag 0,06 m neben der wahren Türmitte; die Frage stand mit
    Kennung und Minuten da.
  - Nach „ja“: Anfahrt, neu gemessen, die neue Zeile zum Wiederfinden („0.00
    m tiefer, 0.07 m rechts, 0.04 m schmaler; Mitten 0.07 m auseinander –
    passt“), Durchfahrt. 8 Etappen, 3,27 m, im Flur nach 185 s, keine
    Berührung, engste Stelle 5,2 cm.
  - `aufraeumen`: nichts übrig.
- **Zweiter Lauf nach der Gegenprüfung** (dieselbe Welt, abgeschottet, die
  Ersatzkamera mit dem Merkmal `oak.launch.py`, damit die neuen Prüfungen
  sie sehen): Die Frage kam aus der Wahl-Datei (Kennung geprüft), die
  Kamera war vor der Frage nachweislich aus. Nach „ja“: Anfahrt 1,35 m, neu
  gemessen („0.02 m näher, 0.07 m rechts, 0.05 m schmaler; Mitten 0.07 m –
  passt“), Durchfahrt 2,00 m. 8 Etappen, 3,26 m, im Flur nach 185 s, keine
  Berührung, engste Stelle 4,7 cm; `aufraeumen`: nichts übrig.
- **Dritter Lauf mit dem Stand nach der zweiten Gegenprüfung:** Das
  Fahrwerkzeug bekam die geprüfte Kopie `wahl_gefahren.json` und
  `--warten 60`; „Durchfahrt abgeschlossen“, im Flur nach 186 s, keine
  Berührung, engste Stelle 4,9 cm. Im ganzen Lauf bekam genau ein Prozess
  ein SIGINT (die Kamera, vom Begleiter); `aufraeumen`: „Alles beendet.“
- **Gegenprobe in der Simulation mit „nein es ist ein Fensterrollo“:**
  Dieselbe Kette bis zur Frage, dann `--ende --quelle mensch`. Der
  Erkunder schloss mit „beendet ohne Fahrziel (Quelle mensch); nichts
  gefahren“, `LAUF ergebnis=nicht_gefahren grund=kein_ja`.

**Nicht geprüft, am Jetson zu tun (Teil von KI-F9N):** das Signalmuster
unter Humble an der echten Aufnahme, alte gegen neue je 30-mal im Stand;
`ki_lauf.py pruefe-umgebung` mit den echten Umgebungsdateien und ein
Vorlauf mit `start --nur-stand`. Bis dahin gilt für Humble nur: Dasselbe
Muster läuft im Erkunder seit September am Roboter.

## KI-F3b – drei Etappen auf der Linie, Halt kurz vor der Tür (Jetson, 22.11.2026, 22:25 bis 22:37)

Zahlen, Nachrechnung und Simulation stehen im
[Archiv](archiv/20261122-kif3-tuer-gerade/). Kein Build; 256 Tests
bestanden. Der Bericht liegt nicht im Repository.

**Was lief:** Messen beim ersten Mal passend (0,77 m, 1,87 m, 0,07 m rechts
der Türmitte, frei 0,38 / 0,39 m); Vorprüfung im scharfen Stack beim ersten
Mal bestanden (Radsensor nicht gesperrt). Drei Etappen geradeaus, LiDAR
0,350 + 0,280 + 0,400 m, seitlich höchstens 5 mm, Richtung höchstens 0,3°
daneben; nachgestellt werden musste nichts. So gerade ist Amadeus in dieser
Linie noch nie gefahren.

**Was nicht lief:** Zu Beginn der vierten Etappe, nach 7 mm, hielt der
Nahbereichs-Halt an. Das Werkzeug danach: belegt „im Fahrstreifen 0.25 m vor
der Vorderkante, 0.09 m links der Mitte“. Christopher: „nein er hat vor der
tür gestoppt“, nichts berührt, „keine nachstellung beobachtet“.

**Nachgerechnet:** Die Stelle lag 0,26 m vor der Türlinie, etwa 6 cm links
der Türmitte, mitten im Durchgang. Das Türblatt liegt in der Kostenkarte
0,37 bis 0,44 m links der Mitte, also daneben. In diese Kostenkarte
schreiben nur die Karte des SLAM (Laser, 0,75 m hoch) und die beiden
Nahsensoren (ab etwa 8 cm über dem Boden). Der Laser sah den Weg frei.
Offen bleibt: ein Gegenstand mindestens 8 cm hoch, eine Fehlmessung der
Nahsensoren oder ein Eintrag der Karte. Markierungen der Nahsensoren
näher als 0,45 m am Sensor werden nie geräumt; eine einzelne Fehlmessung
bliebe liegen.

**Fehler im Werkzeug:** Die Zeile zur Kostenkarte vor dem Senden reichte nur
1,5 m voraus, die Stelle lag 1,61 m voraus. Ob sie schon vor der Fahrt da
war, ist unbekannt. Woher eine belegte Stelle stammt, konnte das Werkzeug
nicht sagen.

**Nachgebessert (nur Werkzeug der KI-Linie):** Die Kostenkarte wird vor dem
Senden auf dem **ganzen Weg** so geprüft, wie der Nahbereichs-Halt sie
liest („Kostenkarte passt.“ ist nötig, sonst wird nichts gesendet). Für
eine belegte Stelle nennt das Werkzeug vor dem Senden, im reinen Messen und
nach einem Halt die Quelle: Karte des SLAM, Nahsensor links oder rechts mit
Höhe über dem Boden, Laser. Dazu eine Zeile, was die Nahsensoren gerade im
Fahrstreifen sehen, mit dem Abstand vom Gehäuse für ein Maßband.

**Simulation** (Laborraum mit 85° offenem Türblatt, Aufstellung wie
KI-F3b):

| Fall | Ergebnis |
|---|---|
| 20 cm hoher Gegenstand 0,26 m vor der Türlinie, 6 cm links | Halt nach 0,96 m (am Roboter 1,03 m), Stelle 0,25 m vor der Vorderkante, 0,12 m links (am Roboter 0,09 m); Herkunft: „Karte (SLAM) frei; Nahsensor links 12 Punkt(e), 16 bis 20 cm über dem Boden; Nahsensor rechts 6 Punkt(e), 13 bis 18 cm“ |
| Messung im Stand an der Haltestelle, mit Gegenstand | „Kostenkarte passt nicht“, Herkunft: beide Nahsensoren, 14 bis 20 cm; Laser sieht dort nichts |
| Messung im Stand an der Haltestelle, ohne Gegenstand | „Kostenkarte passt“, Nahsensoren sehen nichts; keine Fehlalarme von Türblatt oder Pfosten |
| ohne Gegenstand, ganze Fahrt mit dem neuen Werkzeug | „Kostenkarte passt“, durch die Tür, im Flur nach 53 s; die nächste belegte Stelle danach (Flurwand) richtig als „Karte (SLAM) belegt; Laser sieht dort etwas“ benannt |

Das Muster am Roboter gleicht dem mit Gegenstand. Ob dort wirklich etwas
stand, belegt das nicht; eine Fehlmessung sähe genauso aus.

## KI-F3, erster Anlauf – nicht gefahren, Radsensor beim Start gesperrt (Jetson, 22.11.2026, 22:03 bis 22:12)

Kein Build; 253 Tests bestanden. Nur Stufe 1 begonnen; Stufe 2 nicht, weil
Stufe 1 nicht bestanden war. Der Bericht liegt nicht im Repository.

**Was lief:** Aufstellen und Messen passten bei der ersten Messung: Öffnung
0,77 m, 1,87 m entfernt, 0,07 m rechts der Türmitte; „Aufstellung passt“
und „Weg passt“ mit 0,38 m links und 0,39 m rechts neben der Fahrlinie.
Christopher bestätigte die Labortür. Die Messung im scharfen Stack ergab
dasselbe.

**Was nicht lief:** Die Vorprüfung im scharfen Stack fiel durch, nur im
Bereich „D Quellen“: Encoder nicht frisch (letzte Messung 73 s alt),
Encoder-Zeitwache `fault_latched` mit Grund
`encoder_timing_continuity_unproven`, HWT-Fusion nicht bereit
(`wheel_missing_stale_or_invalid`). Motorregler antworteten
(Anfahrzeit bestätigt, „Modbus-Fehler“ 0). Keine Mission, keine Bewegung.

**Was das bedeutet:** Der Motortreiber liest die Radstellungen etwa alle
50 ms. Lagen zwischen zwei gültigen Lesungen mehr als 0,18 s, kann er nicht
belegen, dass sich die Räder in der Lücke nicht gedreht haben. Er versucht
zwei Sekunden lang, die Lücke zu überbrücken, und sperrt die Radmessung
sonst bis zum nächsten Start. Ohne Radmessung lässt die Schutzkette keine
Fahrt zu. Nach den Zeitangaben geschah das etwa 30 s nach dem Start des
Stacks, während der Jetson noch alles hochfuhr. Gemessen ist die Lücke
nicht; der Bericht enthält dazu keine Zahlen.

**Die Selbstheilung** war eingeschaltet (`self_healing:=true`), konnte hier
aber nichts tun: Sie wirkt erst in einer laufenden Mission, und die
Mission wurde nach der durchgefallenen Vorprüfung zu Recht nicht gestartet.
Auch in einer Mission löst sie diese Sperre nicht; das ist so gebaut
(Encodervertrag in `docs/wohnungserkundung/STATUS.md`: keine Rücksetzung
durch die Selbstheilung). Belegt am 04.11. (SH-4, Fahrt 3, erster Versuch):
derselbe Startfehler, 690 s Mission, sieben Heilungen, **nie gefahren**; die
Wiederholung nach einem Neustart fuhr normal.

**Wie oft:** In dieser Linie einer von fünf scharfen Starts mit freien
Motoren (KI-1: 1, KI-F1: 2, KI-F2: 1 ohne Sperre). In der Hauptlinie
dokumentiert seit Oktober (AP06-Vorlauf, SH-4).

**Fehler im Auftrag:** Der Fall war bekannt und steht in der Hauptlinie;
der Auftrag kannte nur die Ausnahme „Motorregler antworten nicht“. Der
Agent hat richtig gehandelt (keine Mission, nicht eigenmächtig neu
gestartet, berichtet).

**Nachgebessert:** Ausnahme „Radsensor beim Start gesperrt“ im Auftrag:
nur lesend sichern, was die Zeitwache meldet (neues Werkzeug
`werkzeuge/radsensor_zustand.py`: Größe und Zeitpunkt der ersten Lücke,
Dauer der Lesepaare), dazu die Last; dann genau ein neuer scharfer Start.
Am Motortreiber wird nichts geändert (Motorsteuerung, AGENTS §2.7).

## Die KI wählt die Tür (gebaut 23.11.2026, nachts)

Entscheidung des Projektinhabers nach KI-F8, auf die Frage „Soll ich das so
bauen, mit deinem Ja oder Nein zur Wahl der KI vor der Fahrt?“: „Ja“.

**Gebaut (nur KI-Linie, kein Build des Erkunders):**
- `blickrunde_aufnehmen.py` hält fest, wo Amadeus am Ende des Rundblicks in
  der Karte steht (TF `map` → `base_link`, nur lesend). Mit dem aus den Scans
  gemessenen Drehwinkel der Runde liegt jede Nummer an einem Ort in der
  Karte (`lotse/wahl.py`).
- `ki_tuer_waehlen.py`: die neueste Blickrunde (höchstens 10 Minuten alt
  und mit Lage in der Karte, sonst wird die KI gar nicht gefragt)
  aufbereiten, die KI über den Lotsen-Dienst fragen (120 s, höchstens zwei
  Versuche bis zu einer gültigen Antwort), prüfen und gegen die Vermessung
  halten. Eine gültige Wahl kommt mit ihrem Ort in eine Wahl-Datei (gilt
  15 Minuten), dazu ein Protokoll ohne Bilder. Für den Menschen: ein Satz
  mit Art, Breite, Entfernung und Richtung von Amadeus aus, je Nummer die
  Einordnung der KI, ihre Begründung; ist die Wahl nicht türbreit, sagt
  der Satz, dass der Fahrteil dort nicht hindurchfährt. Rückgabe 0 (Wahl),
  2 (kein Ausgang oder Vermessung dagegen), 3 (keine gültige Antwort),
  4 (Runde oder Lage fehlt), 5 (KI-Rechner nicht erreichbar).
- `fahrziel_senden.py --zur-tuer --wahl DATEI`: prüft die Wahl (Art,
  Rahmen, Alter), misst neu und nimmt die türbreite Öffnung, deren Mitte
  höchstens 0,40 m neben dem gewählten Ort liegt; liegt eine zweite kaum
  weiter weg, ist das nicht eindeutig, und es fährt nicht. Eine nicht
  türbreite Öffnung an der Stelle nennt es mit ihrem Maß; die Schätzung
  hinter einem Türblatt gilt nur, wenn sie höchstens 0,50 m daneben liegt.
  Danach der Ablauf aus KI-F8; Quelle in allen Meldungen `ki`. `--ende`
  sagt dem wartenden Erkunder, dass kein Fahrziel kommt.
- **Behoben:** Unter der neueren ROS-Fassung beendet `kill -INT` rclpy
  selbst (`ExternalShutdownException`) statt eines `KeyboardInterrupt`; die
  Aufnahme schrieb dann keine Runde (erster Simulationslauf). Aufnahme und
  Lotsen-Dienst fangen jetzt beides ab. Am Roboter (Humble) hatte `kill
  -INT` in KI-1 die Runde geschrieben.
  **Richtigstellung 24.11.2026:** Die Ursache war nicht die ROS-Fassung,
  sondern dass SIGINT beim Start der Aufnahme ignoriert war (Start im
  Hintergrund). Am Roboter kann ein Signal mitten im Umwandeln einer
  Nachricht einen `RuntimeError` auslösen; so ging in KI-F9 (2w) eine Runde
  verloren. Die Abhilfe steht in der [Bewertung](BEWERTUNG_KIF9.md) §5.
- Tests: KI-Linie 328 ohne ROS (2 übersprungen), 340 mit ROS. Neu u. a.
  `test_wahl.py` (34) und `test_ki_tuer_waehlen.py` (11, gespielte KI:
  richtig, kein Ausgang, zweimal falsch, Unsinn dann richtig, stumm, Runde
  ohne Lage, alte Runde, KI-Rechner fehlt, Ablage in einer Arbeitskopie);
  über echte ROS-Themen das Werkzeug über den Lotsen-Dienst und die
  Aufnahme mit Lage aus TF.

**Simulation** (Laborraum mit Möbeln und 85° offenem Türblatt, ohne
Nahsensoren; Rundblick, Ersatzkamera ohne Bildinhalt, die echte Aufnahme,
eine gespielte KI, die die Welt der Simulation kennt, dann das Werkzeug mit
`--wahl`; ein Lauf, eine Mission). Die Simulation prüft die Kopplung, nicht
das Sehen.

| Fall | Ergebnis |
|---|---|
| mitten im Raum, richtige Wahl | Rundblick 361,5°, 223 Aufnahmen, keine verworfen, Lage festgehalten; Drehwinkel der Runde aus den Scans 351,2° (passend zur Karte; die Odometrie mit 3 % Fehler sagte 362°); gewählte Tür 7 cm neben der wahren Mitte; beim Neumessen wiedergefunden (Mitten 5 cm auseinander); Anfahrt 1,31 m, neu gemessen, Durchfahrt; „Durchfahrt abgeschlossen.“, Quelle ki, 8 Etappen, 3,27 m; im Flur nach 181 s, keine Berührung, engste Stelle 6,0 cm (an der Spitze des Türblatts) |
| anderer Platz, Tür 49° rechts, richtige Wahl | In der Runde drei Öffnungen, darunter eine 0,90 m breite Lücke zwischen Möbeln; die KI wählt die Tür (in der Runde 0,74 m), 3 cm neben der wahren Mitte. Im Stand vier Öffnungen mit neuen Nummern; die gewählte wiedergefunden (2 cm). Anfahrt mit 38° und 88° Drehung (Rest +1,6° und −1,7°), Durchfahrt; „Durchfahrt abgeschlossen.“, 9 Etappen, 3,40 m; im Flur nach 200 s, keine Berührung, engste Stelle 6,6 cm (ebenso) |
| KI wählt falsch (eine 1,12 m breite Lücke) | Satz der Wahl mit „So breit fährt der Fahrteil nicht hindurch“; das Werkzeug: „an der gewählten Stelle ist Öffnung 2 vermessen, 1.19 m breit – nicht türbreit“, „Nichts gesendet“, `ende`; der Erkunder: „beendet ohne Fahrziel (Quelle ki); nichts gefahren“. Keine Bewegung außer dem Rundblick |
| erster Lauf, Aufnahme ohne Runde (Fehler oben) | Der Ablauf schickte `--ende --quelle ki`; der Erkunder schloss sofort: „beendet ohne Fahrziel (Quelle ki); nichts gefahren“ |

Grenze: Wählt die KI eine türbreite Öffnung, die keine Tür ist (etwa die
0,90 m breite Lücke im zweiten Fall), hält das Werkzeug sie nicht auf; dann
fährt Amadeus davor und hindurch, soweit der Weg frei ist. Deshalb zuerst
Christophers Ja vor jeder Fahrt.

## KI-F8 – drei von drei in einem Ablauf (Jetson, 23.11.2026, 21:38 bis 22:24)

Zweiter vollständiger Durchgang auf Christophers Anweisung; der erste
(Release `kif8-20261123_2053`) blieb unvollständig, darin stand Amadeus
einmal auf der Blattseite (Anlass für die Ergänzung unten). Release
`kif8-20261123_2138`, Stand `d61453c`, Tests 370 und 271. Archiv:
[archiv/20261123-kif8-dreimal-durch/](archiv/20261123-kif8-dreimal-durch/).

| Lauf | Start | Ablauf | Ergebnis |
|---|---|---|---|
| 1 | 2,29 m vor der Tür, 0,05 m rechts | gleich hindurch, 7 Etappen, 2,48 m | „Durchfahrt abgeschlossen.“ |
| 2 | 2,31 m vor der Tür, 0,80 m rechts | Anfahrt 1,23 m, neu gemessen (0,05 m rechts), hindurch; 8 Etappen, 3,21 m | „Durchfahrt abgeschlossen.“ |
| 3 | 3,36 m vor der Tür, 0,77 m rechts | Anfahrt 1,81 m, neu gemessen, hindurch; 10 Etappen, 3,73 m | „Durchfahrt abgeschlossen.“ |

Eine Frage vorab; kein Radsensor gesperrt; Rest nach dem Ausrichten
höchstens 1,0°, seitlich höchstens 5 mm, höchstens 0,050 m/s; alle Zähler
der Kette 0; neben der Fahrlinie je 0,38 bis 0,39 m frei. **G-1 trifft
zu.** Beobachtet: Die Etappen zählen über alle Ziele einer Mission (bis 16
erlaubt, Lauf 3: 10); für Aufträge mit mehr Zielen gehört die Grenze je
Ziel.

## Von der Seite des Türblatts (gebaut 23.11.2026, spät)

Anlass: In KI-F8 stellte Christopher Amadeus seitlich vor die Tür, auf die
Seite, zu der das Türblatt aufgeht. Der Laser sah die Öffnung nicht richtig,
weil das Blatt sie verdeckt. Christopher: „Was passiert in solchen Fällen?“
Bisher: keine türbreite Öffnung, keine Fahrt, ein Mensch stellt um. Das
reicht nicht, sobald die KI Türen von beliebigen Plätzen wählt.

**Gebaut (nur Werkzeug, kein Build):**
- `gerade_stuecke`: gerade Stücke im Laserbild, robust gegen Rauschen (teilt
  erst ab 4 cm Abweichung, fügt gleich gerichtete Nachbarn wieder
  zusammen), Laserbild als geschlossener Kreis; je Ende, ob der Laser dort
  weiter sieht („frei“) oder etwas Näheres das Stück verdeckt.
- `tuer_hinter_blatt`: Ein 0,60 bis 0,95 m langes gerades Stück, das an
  einer geraden Wand ansetzt, 55 bis 125° zu ihr steht, mit freier Spitze
  in den Raum ragt, und die Wand auf der Seite des Roboters: das Blatt. Das
  Scharnier liegt, wo es die Wand trifft; die Tür in der Wand auf der
  anderen Seite des Blatts, so breit wie das Blatt lang ist.
- Im Werkzeug nur als Ersatz: wenn keine türbreite Öffnung in der
  gewünschten Richtung liegt oder ihre Entscheidung „keine Fahrt“ wäre.
  Zur geschätzten Tür wird **nur die Anfahrt** gesendet, nie gleich die
  Durchfahrt. Danach misst der Ablauf von vorn neu und findet die Tür
  wieder; sonst „Ende“.

**Nachgerechnet** an nachgebildeten Laserbildern des Laborraums der
Simulation (1 cm Rauschen): von fünf Plätzen auf der Blattseite jedes Mal
die richtige Tür (Scharnier auf 3 cm, Mitte auf 6 cm, 84 bis 85° gemessen);
von sechs Plätzen ohne Blick auf die Blattrückseite und ohne Türblatt kein
Fund. Gegen Fehlfunde: Raumecke hinter einer verdeckenden Werkbank (Ende
nicht frei) und ein 1 m tiefer Schrank an der Wand (zu lang) werden nicht
als Blatt genommen. **Grenze:** Ein Möbel von 0,60 bis 0,95 m Tiefe an einer
Wand kann von der Seite wie ein Blatt aussehen; dann führt die Anfahrt
umsonst vor das Möbel, und die Neumessung findet keine Tür (Ende, keine
Durchfahrt). Die Richtung muss zur gewünschten passen; später sagt die KI am
Bild, ob dort eine Tür ist.

**Simulation** (ohne Nahsensoren, ein Aufruf, eine Mission):

| Start auf der Blattseite | Ergebnis |
|---|---|
| neben einer Stuhllehne (0,31 m) | Tür richtig geschätzt; „keine Fahrt“: zum Drehen nur 0,31 m frei, nötig 0,37 m – richtig, die Ecken hätten die Lehne gestreift |
| Ecke zwischen Wand und Blatt, 1,0 m vor der Türlinie, Blick weg von der Tür | eine vermessene Öffnung mit „keine Fahrt“ (zu nah), dann „Türblatt gesehen: 0.89 m, 85° … Tür geschätzt“; Anfahrt 2,37 m mit zwei Drehungen; neu gemessen „Wiedergefunden … 0.79 m“, „0.00 m rechts, Aufstellung passt“, Weg 0,32/0,40 m; „Durchfahrt abgeschlossen.“; im Flur nach 159 s, keine Berührung, engste Stelle 3,7 cm (im Stand in der Tür neben dem 5° schräg ragenden Blatt) |
| 0,9 m vor der Türlinie, 1,2 m neben der Mitte auf der Blattseite | keine türbreite Öffnung, Tür geschätzt (0,90 m, 85°); Anfahrt 2,07 m; wiedergefunden, 0,01 m rechts; „Durchfahrt abgeschlossen.“; im Flur nach 159 s, keine Berührung, engste Stelle 3,8 cm (ebenso) |
| schräg, 1,55 m vor der Türlinie, 0,93 m neben der Mitte | Tür geschätzt (0,85 m, 89°); Anfahrt; wiedergefunden, 0,00 m; „Durchfahrt abgeschlossen.“; im Flur nach 141 s, keine Berührung, engste Stelle 6,3 cm (beim ersten Drehen neben einer Stuhllehne). Derselbe Start mit dem alten Zeitbudget der Vorlage (60 s) brach mitten in der Anfahrt ab; das war die Simulation, nicht der Ablauf |

## Ein Ablauf und neue Grenzen (gebaut 23.11.2026, abends)

Entscheidungen des Projektinhabers nach KI-F7: „Wir nehmen 0,25 Meter neben
der Fahrlinie und 0,35 Meter zum Drehen“, nach der Rechnung übernommen als
**0,26 m** (der Erkunder prüft selbst 0,25 m; sonst könnte er mitten in der
Tür halten) und **0,37 m** (die Gehäuseecken kreisen 0,355 m um die
Antriebsmitte; bei 0,35 m streiften sie eine Wand); „Diesmal aber ein
Ablauf statt zwei Aufträge“; „noch dreimal“; im Auftrag nur eine Frage
vorab.

**Gebaut:**
- Erkunder (nur mit `stage_drive_only`, sonst unverändert): Fahrziel mit
  `weiter` → danach stehend bis zu 120 s auf das Folgeziel warten, höchstens
  drei Ziele je Mission; Nachricht `ende` → Mission schließt sofort (nach
  einem Ziel erfolgreich, ohne Ziel „beendet ohne Fahrziel“). 14 neue Tests
  (98 in `test_stage_drive.py`).
- Werkzeug: `--zur-tuer` in einem Aufruf: Anfahrt mit `weiter`, nach
  „Fahrziel 1 erreicht“ im Stand neu messen, die gemerkte Tür in der Karte
  wiederfinden (höchstens 0,35 m daneben), Türachse aus der ersten Messung,
  wenn der Laser die Wand jetzt nicht lang genug sieht, dann die
  Durchfahrt. Passt etwas nicht, sendet es `ende`. Grenzen 0,26 m und
  0,37 m. KI-Linie 261 Tests ohne ROS, 271 mit.

**Simulation** (ohne Nahsensoren, ein Aufruf, eine Mission):

| Fall | Ergebnis |
|---|---|
| schräger Start, 1,01 m rechts, Tür 58° rechts | Anfahrt 1,42 m, „Fahrziel 1 erreicht“, neu gemessen, wiedergefunden (0,01 m rechts, Achse aus der Wand), Durchfahrt; „Durchfahrt abgeschlossen.“, 9 Etappen, 3,37 m; im Flur nach 117 s, keine Berührung, engste Stelle 8,0 cm |
| mittig vor der Tür, Stange vor dem rechten Rahmen | Entscheidung Durchfahrt, ein Ziel ohne Folgeziel, 6 Etappen, 2,18 m, „Durchfahrt abgeschlossen.“; im Flur nach 50 s, keine Berührung, engste Stelle 7,5 cm |
| keine passende Öffnung (künstlich: nur 0,95 bis 0,99 m zugelassen) | „Nichts gesendet“, Werkzeug schickt `ende`; Erkunder sofort „beendet ohne Fahrziel; nichts gefahren“, keine Bewegung |

## KI-F7 – erste Türdurchfahrt der KI-Linie (Jetson, 23.11.2026, 12:58 bis 14:54)

Neuer Release `kif7-20261123_1258` (nur `explore_node.py` geändert, wie
erwartet), Tests 356 und 268. Archiv mit Auftrag und beiden Durchgängen:
[archiv/20261123-kif7-erste-durchfahrt/](archiv/20261123-kif7-erste-durchfahrt/).

**Durchgang 2 (gelungen):** einmal umgestellt, weil am ersten Platz zum
Drehen nur 0,39 m frei waren (nötig 0,45 m). Anfahrt 1,65 m (Rest nach dem
Ausrichten −0,1° und −1,0°), danach ohne Anfassen „Aufstellung passt“
(0,03 m rechts), „Weg passt“ (je 0,39 m), „Kostenkarte passt“. Durchfahrt
fünf Etappen, 1,90 m, „Durchfahrt abgeschlossen.“ Seitlich höchstens 5 mm,
höchstens 0,050 m/s, alle Zähler der Kette 0. Christopher: ganz im Flur
„ja“, Platz „genug“, nichts berührt, „ja alles geklappt“. N-1, T-1, A-1,
T-2 bis T-6 treffen zu.

**Durchgang 1:** Radsensor beim ersten scharfen Start gesperrt (Ausnahme,
ein Neustart); erste Anfahrt hielt, weil etwas auf dem Roboter lag; nach
Wiederholung auf Anordnung gelungen; Durchfahrt nicht gesendet, weil links
nur 0,24 m frei waren (Tür nicht ganz offen; Gehäuse 0,23 m: 1 cm Luft).

**Beobachtet:** Nach der Anfahrt kam die Türachse aus den zwei Kanten (aus
1,6 m sieht der Laser die Wand neben der Tür nicht lang genug); es ging
gut, ist aber der Fall, der in KI-F5 täuschte. Der Radsensor sperrte sich
zum zweiten Mal in dieser Linie beim Hochfahren.

## KI-F6 – Anfahrt gelungen, Durchfahrt an zwei Programmfehlern abgebrochen (Jetson, 23.11.2026, 11:07 bis 11:21)

Kein Build (Release `kif5-20261123_0950`), Stand `8717fd9`, 268 Tests
bestanden, ohne Nahsensoren wie verlangt. Archiv mit Auftrag:
[archiv/20261123-kif6-anfahrt-gelungen/](archiv/20261123-kif6-anfahrt-gelungen/).

**Was lief:** eine Messung, kein Umstellen. Amadeus 2,33 m vor der Türlinie,
1,01 m rechts der Türmitte; Labortür 0,88 m, 2,54 m, 18° links, Türachse aus
der Wand; Entscheidung „Anfahrt“, Christopher bestätigte die Tür. **Anfahrt
(erste Mission) gelungen:** 69,8° gedreht (Rest −0,4°), drei Etappen, 82,2°
gedreht (Rest +0,7°), eine Etappe; 1,42 m, seitlich höchstens 5 mm, Winkel
höchstens 0,3° daneben; „Anfahrt abgeschlossen.“ Danach ohne Anfassen:
„0.06 m rechts, Tür 8° links – Aufstellung passt“, „Weg passt“ (je 0,38 m
frei), „Kostenkarte passt“. Durchfahrt (zweite Mission): 10,4° gedreht,
Etappe 1 mit 0,365 m bestanden.

**Was nicht lief:** In Etappe 2 nach 0,305 m „Encoder-Odometrie kurzzeitig
nicht frisch“, Etappe `odom_stale`, dann „Logger severity cannot be changed
between calls.“ (Mission `FAILURE`). 0,67 m von 2,38 m, nichts berührt, kein
Eingriff. Christopher: „Warum ist er jetzt im letzten Schritt nicht hindurch
gefahren“.

| Kennung | Ergebnis |
|---|---|
| N-1 ohne Nahsensoren | trifft zu |
| T-1 Vermessung | trifft zu (0,88 m; nicht umgestellt) |
| A-1 selbst ausgerichtet | **trifft zu** |
| T-2 Abschluss | trifft nicht zu |
| T-3 Ausrichten | trifft zu (Rest höchstens 0,7°) |
| T-4 durch die Tür | trifft nicht zu |
| T-5 Abstand | ohne Urteil |
| T-6 Kette | trifft nicht zu („Odometrie kurzzeitig nicht frisch“ 1) |
| H-1 Herkunft | trifft nicht zu (kein Halt an einer belegten Stelle; die Zeile entfiel) |

**Ursache, zwei Programmfehler im Erkunder:**
1. `_drive_forward_lidar` las erst die Uhr, dann die Odometrie. Der
   Odometrie-Rückruf läuft in einem anderen Faden; kommt er dazwischen, ist
   das „Alter“ negativ, und die Prüfung wertet das als Zeitfehler: sofort
   `odom_stale`. Für `_rotate_in_place` war genau das seit `f746b1c`
   (29.09.2026) behoben. Indizien: 1,27 s zwischen Warnung und Ende der
   Etappe (die Frist für echte Ausfälle ist 5 s), danach bestätigte dieselbe
   Odometrie den Stillstand, das Fahrtor meldete keinen Ausfall. Der innere
   Alterswert ist nicht protokolliert; sehr wahrscheinlich, nicht bewiesen.
2. `ende()` rief dieselbe Programmstelle erst mit `info`, dann mit `error`
   auf; rclpy wirft dann. Nur im zweiten Auftrag eines Stacklaufs nach einem
   gelungenen; in den Simulationen gelangen immer beide.

**Behoben (nur Etappenfahrt):** `_drive_forward_lidar(...,
snapshot_before_clock=True)` liest Odometrie und Scan vor der Uhr (Vorgabe
aus, für die Hauptlinie unverändert); die Schlussmeldung in zwei Aufrufen.
Sechs neue Tests stellen beide Fehler am alten Stand nach (`odom_stale`,
ValueError) und bestehen am neuen; Erkunder-Tests sonst unverändert
(dieselben 26 Tests mit echtem ROS-Knoten scheitern hier vorher wie
nachher). Simulation ohne Nahsensoren, schräger Start 1,01 m rechts:
Anfahrt 1,41 m, Durchfahrt 1,97 m, „Durchfahrt abgeschlossen.“, im Flur nach
116 s, keine Berührung, engste Stelle 7,3 cm.

Für die geparkte Hauptlinie festgehalten: `_drive_forward_localized` und
`_drive_forward_supervised` lesen ebenfalls erst die Uhr.

## KI-F5 – nicht gefahren: Amadeus stand mittig, das Werkzeug kippte die Tür (Jetson, 23.11.2026, 09:50 bis 10:18)

Zahlen und Nachrechnung stehen im
[Archiv](archiv/20261123-kif5-ohne-nahsensoren/). Der Bericht liegt nicht im
Repository.

**Was lief:** Build des Release `kif5-20261123_0950` (177 s, alle Prüfzeilen
wie erwartet, Profile gleich `kif1`), Tests 350 und 264 bestanden. Ohne
Nahsensoren im Stand: kein VL53-Knoten, Fahrtor `require_near_field`
`False`, beide VL53-Quellen des Kollisionsmonitors aus (diese Version kennt
das Abschalten einzelner Quellen), Logzeile zweimal. N-1 trifft im Stand zu.

**Was nicht lief:** Fünf Messungen meldeten „steht 0.30 bis 0.33 m rechts
neben der Türmitte“, Tür 7 bis 8° gedreht; die ersten zwei dazu „Weg passt
nicht“ (etwas lag auf dem Roboter im Blick des Lasers, von Christopher
entfernt). Keine Fahrt; Christopher beendete den Durchgang.

**Ursache, nachgerechnet:** Die linke Türkante lag wie am 22.11. auf 2 cm
an derselben Stelle, Amadeus stand also am selben Platz und mittig. Die
rechte Kante lag 7 cm näher (der Laser traf dort etwas Schmales vor dem
rechten Rahmen). Aus den zwei Kanten gerechnet kippte die Tür um 7,3°, auf
1,8 m wurden daraus 0,30 m „daneben“. Für die Anfahrt gab es die Achse aus
der Wand schon, für die Aufstellung nicht.

**Fehler der Planung:** Eine Prüfung, nach der ein Mensch den Roboter
umstellt, stützte sich auf zwei einzelne Punkte; der Auftrag erlaubte bis zu
acht Messungen mit Umstellen; und die Selbstausrichtung (Stufe 2) war an die
Stufe 1 gebunden.

**Nachgebessert (nur Werkzeug der KI-Linie):**
- `tuerachse`: Die Türachse kommt in allen Betrieben aus der geraden Wand
  neben der Tür; nur ohne Wand aus den Kanten. Mit den Zahlen aus KI-F5:
  aus den Kanten 0,296 m und 7,3° (wie gemeldet), aus der Wand mittig.
- `--zur-tuer`: misst, entscheidet „Durchfahrt“ (passend, Weg und
  Kostenkarte frei) oder „Anfahrt“ (sonst, wenn geprüft möglich) und
  sendet; nach der Anfahrt eine zweite Mission mit `--tuer`. Am Ende steht
  „Anfahrt abgeschlossen.“ oder „Durchfahrt abgeschlossen.“ (auch bei
  `--tuer`).
- Mehrere türbreite Öffnungen: Vorschlag ist die mit dem meisten freien Raum
  dahinter.

**Simulation** (ohne Nahsensoren, 85° offenes Blatt):

| Fall | Ergebnis |
|---|---|
| Stange 6 bis 10 cm vor dem rechten Türrahmen, Amadeus mittig (wie KI-F5) | „Türachse aus der Wand (60 Laserpunkte über 1,12 m)“, „0.03 m rechts, Tür 0°, Aufstellung passt“; Entscheidung Durchfahrt; „Durchfahrt abgeschlossen.“ (6 Etappen, 2,20 m); im Flur nach 52 s, keine Berührung, engste Stelle 7,6 cm |
| Amadeus schräg im Raum, 1,00 m rechts der Türmitte, Tür 58° rechts | „Aufstellung passt nicht“; Entscheidung Anfahrt: 28° links drehen, 1,01 m, 86° rechts drehen, 0,45 m; „Anfahrt abgeschlossen.“ (1,40 m, 114° gedreht). Zweite Mission mit `--tuer`: „0.00 m rechts, Tür 1°, Aufstellung passt“, 5 Etappen 2,01 m, einmal 7° nachgerichtet; im Flur nach 116 s, keine Berührung, engste Stelle 5,7 cm. Wiederholt nach der Nachbesserung der Schlusszeile: gleiche Entscheidung, „Durchfahrt abgeschlossen.“ auch nach `--tuer`, im Flur nach 117 s, keine Berührung, engste Stelle 6,7 cm |

## Laborprobe ohne Nahsensoren (Entscheidung des Projektinhabers, gebaut 22.11.2026, nachts)

**Entscheidung:** „Die Nahbereichssensoren machen gerade Probleme.
Deswegen schreibe jetzt einen Testlauf, wo diese komplett deaktiviert
werden. Wir wollen jetzt einmal das Konzept überprüfen, ohne die
Nahbereichssensoren zu nutzen. Diese machen immer wieder Probleme.“

**Was dafür nötig war (gemessen am Code, nicht vermutet):** Die Nahsensoren
hängen an drei Stellen. (1) Der VL53-Knoten speist beide Kostenkarten.
(2) Der **Kollisionsmonitor** hat im Kartierbetrieb **nur** die beiden VL53
als Quelle. (3) Das **Fahrtor** gibt im Erkundungsbetrieb nur Befehle frei,
wenn beide VL53 frisch und gesund melden; ohne sie sperrt es jede Bewegung.
Abschalten allein hätte Amadeus also stillgelegt.

**Was gebaut ist** (dritte Anschlussstelle, MASTERPLAN §10.3; Vorgabe
überall unverändert):
- `app_mapping.launch.py` und `nav_mapping.launch.py`: Startargument
  `nahsensoren` (Vorgabe `true`).
- `vl53_near_field.launch.py`: `start_vl53` (Vorgabe `true`); mit `false`
  startet der VL53-Knoten nicht. TF und Kollisionsmonitor laufen weiter (er
  liegt im Fahrbefehlspfad).
- `collision_monitor_ohne_nahsensoren.yaml`: schaltet beide VL53-Quellen
  ab, damit eine Quelle ohne Daten keinen Halt erzwingt. Der
  Kollisionsmonitor sieht dann nichts und reicht die Befehle durch.
- Fahrtor `require_near_field` (Vorgabe `true`): mit `false` gilt die
  Ausnahme **nur** für die beiden begrenzten Kanäle des Erkunders (Drehen
  bis 0,15 rad/s, geradeaus bis 0,08 m/s). Nav2- und Raumfahrten bleiben
  ohne VL53 gesperrt; LiDAR, Karte, Odometrie und Not-Aus bleiben Pflicht.
- Simulation: Experiment `etappenfahrt_ohne_nahsensoren.yaml`.

**Was in diesem Betrieb fehlt:** Niedrige Dinge unter der LiDAR-Höhe sieht
nichts; der Kollisionsmonitor bremst und hält nicht. Es bleiben: die
Prüfungen des Werkzeugs (Laserbild, Kostenkarte aus der Laserkarte), der
Streifen vor jeder Etappe (Laser), der Nahbereichs-Halt auf der Laserkarte,
5 cm/s, der Not-Aus und Christopher, der den Weg vorher freiräumt.

**Simulation** (Laborraum, 85° offenes Blatt, Aufstellung wie KI-F3b):

| Fall | Ergebnis |
|---|---|
| ohne Nahsensoren, ohne Gegenstand | „Kostenkarte passt“, durch die Tür, im Flur nach 50 s, keine Berührung, engste Stelle 10,2 cm; das Werkzeug meldet „Nahsensoren … nicht empfangen“ |
| ohne Nahsensoren, 20 cm hoher Gegenstand 0,26 m vor der Türlinie | **Berührung** bei 42 s mit vollen 0,05 m/s, ohne Bremsen (mit Nahsensoren hielt Amadeus davor an) |
| ohne Nahsensoren, Anfahrt von rechts schräg und Durchfahrt | beide Wege „Kostenkarte passt“, selbst vor die Tür und hindurch, im Flur nach 117 s, keine Berührung, engste Stelle 8,2 cm |
| Gegenprobe **mit** Nahsensoren (Vorgabe), derselbe Stand | wie vorher: durch die Tür, im Flur nach 53 s, keine Berührung; Fahrtor im Normalbetrieb („beide VL53 müssen fortlaufend frisch bleiben“) |

## Anfahrt: Amadeus stellt sich selbst vor die Tür (gebaut 22.11.2026, spät)

**Warum:** Der Projektinhaber: „Der Roboter ist aber schon mal durch die Tür
gefahren, in den Flur hinein. Das ist schon dreimal passiert. […] Warum
soll er sich auf einmal nur vor die Tür stellen? Das ist ja ein
Rückschritt.“ Die früheren Durchfahrten fanden den Weg zur Tür selbst, über
Nav2 (Bestand unten); die Etappenfahrt fährt nur gerade Stücke. Die Anfahrt
gibt Amadeus das Hinfahren zurück, weiter ohne Nav2.

**Was gebaut ist** (nur Werkzeug der KI-Linie, kein Paket unter `src/`):
- `lotse/fahrziel.py`, `anfahrt`: vom Standplatz zu einem Vorpunkt auf der
  Türachse, dort zur Tür drehen, 0,45 m auf sie zu; danach steht er 1,6 bis
  2,1 m mittig vor der Tür. Unter den möglichen Wegen nimmt er den mit dem
  wenigsten Drehen; steht er schon auf der Achse, entfällt der Vorpunkt.
- Geprüft am Laserbild: neben jeder Strecke 0,30 m frei, an jeder
  Drehstelle ein freier Kreis von 0,45 m, freie Sicht des Lasers auf die
  Punkte und auf den Drehkreis vor der Tür.
- `wandrichtung`: Die Türachse steht senkrecht auf der geraden Wand neben
  der Tür (Linie mit den meisten Laserpunkten, höchstens 3 cm daneben,
  mindestens 0,40 m lang). Nur ohne solche Wand gilt die Verbindung der
  Türkanten; das Werkzeug sagt, woraus die Achse stammt.
- `werkzeuge/fahrziel_senden.py --vor-die-tuer` (mit `--nur-messen` ohne
  Senden). Danach `--tuer` wie bisher, mit neuer Messung.

**Simulation** (Laborraum mit 85° offenem Türblatt, je ein Stacklauf mit
zwei Missionen; der zweite Missionsstart ohne Neustart ging jedes Mal):

| Startplatz | Anfahrt | Danach vor der Tür | Durchfahrt |
|---|---|---|---|
| rechts schräg (2,05 m vor der Tür, 1,15 m rechts, Tür 62° rechts) | 28° links, 1,01 m, 86° rechts, 0,45 m | 1,60 m, 0,01 m neben der Mitte; „Aufstellung passt“, „Weg passt“ (links 0,32 m, rechts 0,40 m) | im Flur nach 114 s; keine Berührung, engste Stelle 8,4 cm (gepolsterte Kontur) |
| Raummitte (2,71 m vor der Tür, 0,57 m links) | 29° rechts, 0,88 m, 41° links, 0,45 m | 1,62 m, 0,08 m links; passt (0,32 m / 0,40 m) | im Flur nach 104 s; keine Berührung, 8,4 cm |
| Seite des Türblatts, nah | keine: Tür 1,33 m breit vermessen, „keine Öffnung ist türbreit vermessen“ | – | – |
| weit weg (3,30 m vor der Tür, 0,11 m rechts, Tür 12° rechts) | 1,29 m, 18° rechts, 0,45 m | 1,64 m, 0,09 m links; passt (0,33 m / 0,40 m) | im Flur nach 103 s; keine Berührung, 6,1 cm |

**Ein Fehler, den die Simulation gezeigt hat:** Im ersten Lauf stand Amadeus
nach der Anfahrt 0,17 m neben der Türmitte, und die Durchfahrt wurde zu
Recht abgelehnt (links nur 0,26 m frei). Ursache: Aus zwei schräg gesehenen
Türkanten war die Türachse 6° verdreht. Mit der Achse aus der Wand neben
der Tür: 0,01, 0,08 und 0,09 m.

**Grenzen:** Am Roboter ist nichts davon gelaufen. Von der Seite des
offenen Türblatts gibt es keine Anfahrt (dort wird die Tür falsch
vermessen; in der Simulation tritt derselbe Fehler auf, 1,33 m). Neben der
Fahrlinie bleiben am Türblatt in der Simulation 0,32 m bei nötigen 0,30 m:
Landet die Anfahrt einige Zentimeter zur Blattseite hin, lehnt die
Durchfahrt ab. Der Laser sieht nichts unter 0,75 m.

## KI-F2 – erste Fahrt auf die Tür zu, am Türblatt angehalten (Jetson, 22.11.2026, 16:47 bis 17:23)

Zahlen, Nachrechnung und Simulation stehen im
[Archiv](archiv/20261122-kif2-tuerdurchfahrt/). Kein Build; 233 Tests
bestanden.

**Was lief:** Aufstellen und Messen passte beim ersten Mal (Tür 0,77 m,
1,90 m entfernt, Amadeus 0,18 m rechts der Türmitte). Das Ausrichten am
Roboter gelang in einem Durchgang (9,4° gedreht, Restfehler 0,8°); das war
am Roboter noch nie gelaufen.

**Was nicht lief:** Die Fahrt hielt in der ersten Etappe nach 0,345 m mit
„Nahbereich vor dem Roboter nicht frei (0,25 m vor der Vorderkante)“.
Nichts berührt. Der Projektinhaber: „Der Roboter ist nur gerade aus gefahren
und wäre gegen das Türblatt gefahren. Der Roboter hat sich überhaupt nicht
der Tür ausgerichtet und nachkorrigiert!“

**Ursache (nachgerechnet aus den Maßen des Berichts):** Der Weg ging nicht
zur Tür, sondern zuerst schräg nach links zu einem Punkt auf der Türachse
1,1 m vor der Tür; erst dort hätte sich Amadeus zur Tür gedreht. Mit dem
Türblatt links, 85° zur Türöffnung, führt diese Strecke 0,245 m an der
Blattspitze vorbei (Gehäuse halb 0,23 m, Streifen des Halts 0,255 m), und
am Wendepunkt hätte die vordere linke Ecke 1,6 cm vor der Spitze gestanden.
Die gerade Linie vom Standplatz durch die Türmitte hält dort 0,386 m. In
der Simulation mit einem solchen Blatt kam der alte Weg bis auf 4,7 cm an
die Spitze heran.

**Fehler der Planung, festgehalten:** (1) Der Weg wurde nur aus den zwei
Türkanten gerechnet und nicht gegen das geprüft, was der Laser sieht.
(2) Die Annahme zum Türblatt (rechter Winkel, 0,40 m neben der Achse) war
ungeprüft. (3) Der Umweg über die Türachse war bei fast mittiger
Aufstellung unnötig und für den Menschen am Roboter nicht zu verstehen.
(4) Nicht geklärt: Der Halt meldete das Hindernis 0,58 m voraus, die
Rechnung sieht die Blattspitze bei 0,78 m.

**Nachgebessert (nur Werkzeug der KI-Linie):** gerade Linie vom Standplatz
durch die Türmitte; Prüfung, dass am Laserbild links und rechts der Linie
0,30 m frei sind, mit Hinweis, wohin zu versetzen ist; eine Zeile dazu, was
in der Kostenkarte vor dem Roboter belegt ist (vor dem Senden und nach
einem Halt). Simulation mit 85° offenem Blatt: aus der Lage von KI-F2 im
Flur nach 51 s, keine Berührung; von der Seite des Blatts lehnt das
Werkzeug ab („links … nur 0,23 m frei …: bitte etwa 15 cm nach rechts
versetzen“).

## KI-F1 – die erste Etappe am Roboter (Jetson, 22.11.2026, 15:15 bis 16:15)

Zahlen und Abweichungen stehen im
[Archiv](archiv/20261122-kif1-erste-etappen/). Release `kif1-20261122_1515`
auf `baa16b7`; 345 und 228 Tests bestanden.

**Stufe 1, gerade Etappe von 0,5 m: alle sechs Kriterien erfüllt.** Laser
0,505 m, Maßband „ca. 550mm“, seitlich 0,000 m, Winkel 0,0°, 12,8 s, an der
Basis höchstens 0,050 m/s, kein Nav2-Ziel, der Kollisionsmonitor hat nicht
gebremst, nichts berührt. Christopher: „die fahrt war super“. Die Simulation
hatte 0,505 m vorhergesagt.

**Stufe 2, Tür: nicht gefahren.** Das Werkzeug vermaß vor dem Missionsstart
eine einzige Öffnung, 1,25 m breit, 32° rechts, 1,59 m entfernt; Christopher
bestätigte, dass dort die Labortür liegt. Verlangt waren 0,70 bis 0,90 m,
also keine Mission. Im Stand hatte dieselbe Messung von einem anderen Platz
1,23 m ergeben.

**Fehler der Planung, festgehalten:** (1) Der Messfehler war seit KI-0R
bekannt und offen; der Auftrag schickte den Roboter trotzdem vor die Tür.
(2) Die Aufstellanweisung „Blick ungefähr zur Tür“ ließ eine Lage zu, in der
die Tür 32° seitlich lag. (3) Bei falscher Breite kannte der Auftrag nur das
Ende; neu aufstellen und erneut messen wäre gefahrlos gewesen, und der
Projektinhaber hatte alles aufgebaut. (4) Die Frage „Welche Nummer ist die
Labortür?“ war ohne Bild nicht zu beantworten.

**Nachgebessert (nur Werkzeug der KI-Linie, kein Paket der Hauptlinie):**
Eine Öffnung gilt für die Durchfahrt nur zwischen 0,65 und 0,95 m als Tür;
das Werkzeug bewertet die Aufstellung (Abstand zur Türlinie 1,5 bis 2,6 m,
höchstens 0,25 m neben der Türmitte, Tür höchstens 25° neben der
Blickrichtung) und sagt in Worten, was zu ändern ist; `--nur-messen` zeigt
das Protokoll der Vermessung mit beiden Kanten jeder Lücke. Der Vorpunkt
liegt jetzt 1,1 m vor der Türlinie statt 0,7 m: Ein in den Raum offenes
Türblatt (bis 0,9 m) endet davor, und beim Ausrichten schwenken die Ecken
des Gehäuses nicht bis ans Blatt. In der Simulation mit einem solchen Blatt
kam Amadeus von vorn durch (sechs Etappen, im Flur nach 59 s).

## KI-1 – die erste Blickrunde aus eigener Kraft (Jetson, 21.11.2026, 20:43 bis 21:30)

Zahlen, Abweichungen und Lehren stehen im
[Archiv](archiv/20261121-ki1-blickrunde/). Gelaufen auf `a0ad82b`, also ohne
den Code der Etappenfahrt.

**Ergebnis nach den vorab festgelegten Kriterien: R1 bis R6 erfüllt.**

- **Drehung:** 363,2° in 81,3 s (Simulation: 361,7° in 77 s), acht
  Abschnitte, höchstens 0,10 rad/s, kein Fahrbefehl voraus, kein Nav2-Ziel.
  Endpunkt 8 mm neben dem Start. Christopher: nichts berührt, nicht
  gewandert, „genau richtig“.
- **Kamera neben dem Stack:** Bilder 2,00 Hz, Scans mindestens 9,43 Hz, auch
  in der Drehung; keine Fehlerzeile. Rechenlast im Stand: Last 11, 29 %
  Leerlauf.
- **Blickrunde:** 286 Paare, acht Bilder höchstens 4,3° neben dem Soll.
- **Vermessung:** Labortür als Nr. 1 angeboten (0,73 m, wahr 0,85 m); dazu
  als Nr. 2 ein Regal hinter dem Roboter.
- **KI:** gültige Antwort in 4,87 s (davon 2,69 s Laden), Wahl Nr. 1 („Tür
  offen“), Nr. 2 als „wand“. Christopher bestätigt Nr. 1 als einzigen
  Ausgang, die Nummer steht mittig auf der Schwelle. Raumname falsch
  („Wohnzimmer“).

**Abweichungen, die auf den Auftrag zurückgehen:** Der erste scharfe Start
fiel in der Vorprüfung durch, weil die Motoren noch gesperrt waren; der
Auftrag fragte nicht danach und sah keinen zweiten Start vor. Der Agent hat
nach Christophers „motoren sind jetzt wieder frei“ einmal neu gestartet und
das als Abweichung berichtet. Ein Suchmuster des Auftrags für den Status
traf nichts. Im Auftrag KI-F1 gibt es kein Suchmuster mehr; antworten die
Motorregler nicht, meldet der Agent das als Befund und darf nach
Christophers „frei“ einmal neu starten. Eine Vorabfrage nach der
Motorsperre gibt es auf Wunsch des Projektinhabers nicht.

**Beobachtung zur Hauptlinie (nicht geändert):** Das Prüfskript ohne
`--aktiv` meldet „Encoder-Shadow sichtbar“, auch wenn die Motorregler nicht
antworten. Im Stand ist das unschädlich.

## Zwei Festlegungen des Projektinhabers (21.11.2026, nachts)

1. **Die KI bekommt Zeit, und es gibt keinen stillen Rückfall.** Amadeus
   steht, während die KI überlegt. Antwortet sie nicht, fragt er erneut und
   bleibt sonst stehen und meldet es; er fährt nicht unbemerkt nach der
   alten Regel weiter. Steht im [Konzept](KONZEPT.md) v1.5, Abschnitt 6.
   Für KI-1 heißt das: Der alte Explorer fährt dort gar nicht mit (der
   Schalter lässt nur die Drehung zu), und die KI hat 120 s für ihre
   Antwort.
2. **Der Fahrteil soll aus Code entstehen, der schon real funktioniert
   hat.** Dazu der Bestand und ein Vorschlag im nächsten Abschnitt.

## Fahrteil: was es schon gibt (Bestand vom 21.11.2026)

Durchsucht: die Historie dieses Branches, der Branch
`codex/hwt601-encoder-shadow` und die Dokumente. Nichts gefahren, nichts
geändert.

**Türdurchfahrten, die real gelungen sind:**

| Wann | Was | Wie gefahren | Wo der Stand liegt |
|---|---|---|---|
| 18.08.2026 | erster Raumwechsel, vom Beobachter bestätigt (68-cm-Tür mit Schwelle), ein Lauf | Ziel 1,05 m hinter der Tür über Nav2 | `bf25594`, in der Historie dieses Branches |
| 11.09.2026 | einzelne Türdurchfahrt: im vierten Lauf stand das ganze Chassis im Nachbarraum (vom Nutzer bestätigt; die Software wertete den Wechsel in diesem Lauf noch nicht als Erfolg) | Rundblick, Türhals in der Karte erkennen, Vorpunkt vor der Tür über Nav2, ausrichten, Auslaufpunkt hinter der Tür über Nav2 | Branch `codex/hwt601-encoder-shadow`, `1d91229` |
| 11.09.2026 | Arbeitszimmer → Flur: im dritten Lauf bestanden (`portal_crossings=1/1`, vom Nutzer bestätigt), danach weiter im Flur | derselbe Ablauf | derselbe Stand |
| 08.11.2026 | SH-7: zwei von drei Fahrten durch die 80-cm-Labortür, einmal auch zurück | gewöhnliche Erkundungsziele über Nav2 im Selbstheilungsbetrieb | Release `selbstheilung-sh7-20261108_1617`, unverändert auf dem Jetson (HEAD `4c25fb3`) |

Am 26./27.09. scheiterten zwei Wiederholungen des Ablaufs vom 11.09. schon
vor der Tür (VL53-Treiber, HWT-Status). Am 15.11. und 19.11. kam Amadeus
nicht mehr durch die Tür; am 19.11. erreichte er kein einziges Ziel
(Hauptlinie, SH-9). **Alle gelungenen Durchfahrten fuhren über Nav2; genau
dieses Fahren über Nav2 trägt auf dem heutigen Stand nicht, und die Ursache
ist nicht eingegrenzt.**

**Einzelne Bausteine, die am 10./11.09. real bestanden haben** (derselbe
Branch, je eigener begrenzter Test):

| Baustein | Ergebnis real | Fährt über |
|---|---|---|
| Rundblick 360° in acht Abschnitten | 10.09. und 11.09. bestanden (360,7° bis 361,7°) | Drehkanal des Erkunders |
| Auf einen Punkt ausrichten | Teil der Türläufe vom 11.09. | Drehkanal |
| **Eine gerade Etappe von 0,50 m, vom Laser gemessen**, höchstens 0,05 m/s | 11.09. bestanden: 0,500 m, seitlich −15 mm, Richtung −2,5° | Direktkanal des Erkunders, ohne Nav2 |
| Prüfung „Streifen in Fahrzeugbreite frei“ vor der Etappe | Teil derselben Läufe | – |

**Was davon im heutigen Explorer steckt** (Vergleich Funktion für Funktion
zwischen `1d91229` und heute):

- Der Türablauf (`_portal_plans`, `_matching_portal_plan`,
  `_execute_portal_plan`, `_navigate_connected_portal_exit`): **keine Zeile
  geändert.** `portal_planning.py` drei Zeilen, `lidar_motion.py` gleich.
- Die gerade Etappe (`_drive_forward_lidar`, 339 Zeilen): vier Zeilen
  geändert. Ausrichten (`_prealign_to_goal`): zwei Zeilen. Drehen
  (`_rotate_in_place`): zwölf Zeilen.
- Das Fahrtor lässt vom Erkunder weiter genau diese zwei direkten Bewegungen
  zu: Drehen bis 0,15 rad/s und Geradeaus bis 0,08 m/s mit kleiner
  Lenkkorrektur.
- **Nicht mehr im heutigen Stand:** die fünf Testprofile
  (`hwt601_scan_only`, `_translation_only`, `_room_only`, `_door_only`,
  `_office_hall`) und ihre Startskripte; sie liegen nur auf dem Branch.
- Erreichbar ist das alles nur im alten Weg des Erkunders (ohne
  `self_healing`). Im Stack vom 19.11. kommt der Erkunder dort nicht hin;
  deshalb war schon „nur Rundblick“ ein eigener Schalter.

**Entschieden (Projektinhaber, 21.11.2026 nachts: „bau das so, zuerst die
Simulation; erst ohne Nav2, und wenn das nicht reicht, binden wir Nav2
ein“):** Der Fahrteil entsteht aus den einzeln bestandenen Bausteinen ohne
Nav2:
ausrichten, gerade Etappe bis vor die Tür, auf die Türachse ausrichten,
gerade Etappen durch die Tür bis etwa einen halben Meter dahinter, stehen
bleiben, neue Blickrunde. Zwischen den Etappen wird die Öffnung neu
vermessen. Gründe: Jeder Baustein hat real bestanden und ist praktisch
unverändert; er meidet das Fahren über Nav2, das am 19.11. kein Ziel
erreichte; das Fahrtor erlaubt genau diese Bewegungen schon. Grenze: Das
geht nur, wenn der Weg zur Tür in geraden Stücken frei ist. Um Möbel herum
braucht es später wieder Nav2; dafür liegt der Türablauf vom 11.09.
unverändert bereit.

Gebaut ist das als zweite Anschlussstelle im Erkunder; siehe den nächsten
Abschnitt.

## Etappenfahrt: der Fahrteil ohne Nav2 (gebaut 21.11.2026, nachts)

**Was gebaut ist:**

- Im Erkunder das Startargument `stage_drive_only` (Vorgabe aus), durch
  dieselben drei Startdateien gereicht wie `initial_scan_only`. Eingeschaltet
  wartet ein Auftrag stehend auf genau ein Fahrziel und fährt es an:
  ausrichten, gerade, vom Laser gemessene Etappen bis 0,5 m bei 0,05 m/s,
  nach jeder Etappe bestätigter Halt. Mit beiden Schaltern kommt zuerst der
  Rundblick. Ohne gültiges Ziel bewegt sich nichts (Wartezeit 420 s, dann
  Meldung). Am Erkunder kamen nur Zeilen hinzu (506, keine geändert), dazu
  das Modul `stage_drive.py`.
- In dieser Linie `lotse/fahrziel.py` (Vorpunkt 0,7 m vor und Auslaufpunkt
  0,6 m hinter der Türlinie, beide auf der Türachse) und
  `werkzeuge/fahrziel_senden.py` (misst die Öffnungen im Stand neu, wählt
  nach Nummer oder Richtung, sendet das Ziel und zeigt die Meldungen des
  Erkunders). Jedes Ziel nennt, wer gewählt hat (`ki`, `mensch`, `test`);
  der Erkunder schreibt das in seine Meldungen.
- Zwei Prüfungen vor und in jeder Etappe: der Streifen in Fahrzeugbreite im
  Laser (frei und sein Ende gesehen, 15 cm Reserve) und der
  **Nahbereichs-Halt** an der Kostenkarte mit den Treffern der VL53 (25 cm
  vor der Vorderkante).

**Simulation** (ganzer Stack wie am 19.11., möbliertes Labor mit 80-cm-Tür
und Flur, Laser mit 1 cm Rauschen; das Ziel wählt eine gespielte KI, die die
richtige Tür nennt; keine Kamera):

| Lauf | Start | Ergebnis | Kontrolle an der Welt |
|---|---|---|---|
| Gerade Etappe 0,5 m | freier Raum | bestanden: Laser 0,505 m, Radweg 0,496 m, seitlich 0,000 m | gefahren 0,52 m, keine Berührung |
| Tür aus der Nähe | 1,9 m vor der Tür, 25° daneben | bestanden: Rundblick 361,6°, Tür 0,79 m vermessen, 6 Etappen, 2,47 m | im Flur nach 164 s; keine Berührung; Türlinie 2 cm neben der Mitte gekreuzt; engster Abstand der gepolsterten Kontur 12 cm |
| Tür schräg | 1,8 m entfernt, Tür 36° links, am Vorpunkt 65° Drehung | bestanden: 6 Etappen, 2,61 m | im Flur nach 235 s; keine Berührung an der Tür |
| Tür quer durch den Raum | 2,9 m entfernt, zwei niedrige Mülleimer auf der Linie | **angehalten nach 0,49 m**, Meldung „Nahbereich vor dem Roboter nicht frei“ | keine Berührung, 24 cm Abstand; Tür nicht erreicht |

In keinem Lauf gab es ein Nav2-Ziel; das Fahrtor hat nichts verworfen. Die
Türläufe wurden nach dem Einbau des Nahbereichs-Halts wiederholt und kamen
wieder durch (dieselben Zahlen bis auf Zentimeter).

**Was die Simulation gezeigt hat (zwei Befunde, beide behoben):**

1. **Berührung im Kriechtempo.** Im ersten Lauf quer durch den Raum fuhr der
   Roboter mit 1,5 cm/s an einen niedrigen Mülleimer. Der Laser sieht ihn
   nicht, und der Kollisionsmonitor bremst nach Zeit bis zum Aufprall: bei
   so kleinem Tempo erst wenige Zentimeter davor. Beim Fahren über Nav2
   hält vorher der Regler an der Kostenkarte an; der direkten Etappe fehlte
   das. Daher der Nahbereichs-Halt.
2. **Abbruch mit „Odometrie veraltet“.** Die gerade Etappe liest die Uhr und
   fragt danach „anhalten?“. Rechnet diese Frage auch nur Millisekunden,
   hält die Etappe einen inzwischen eingetroffenen Odometriewert für einen
   aus der Zukunft und bricht ab. Die Nahbereichsprüfung läuft deshalb in
   einem eigenen Faden daneben. Die Stelle im vorhandenen Code ist
   unverändert und bleibt als Empfindlichkeit vermerkt.

**Beobachtung nebenbei:** Am Startplatz des schrägen Laufs kam die
gepolsterte Kontur beim Rundblick auf 3,6 cm an ein Möbel (das Gehäuse
selbst blieb über 3 cm entfernt). Das ist die bekannte Lücke des Schalters
„nur Rundblick“: Er prüft den Drehkreis nicht.

**Grenzen:**

- Die Etappenfahrt weicht nichts aus. Ist der gerade Weg nicht frei, bleibt
  Amadeus stehen und meldet es. Dort käme später Nav2 dazu.
- Strecken: je Stück höchstens 2,5 m, zusammen höchstens 4 m.
- Die Simulation hat keine Kamera, und sie hat am 19.11. das reale
  Fahrverhalten nicht gezeigt. Sie belegt die Kopplung und die Geometrie,
  nicht, dass Amadeus real so fährt.

## KI-0R – Nachrechnen an den elf Aufnahmen (Jetson, 21.11.2026, abends)

Zahlen stehen im [Archiv](archiv/20261121-ki0r-nachrechnen/).

**Erwartungen:** Zwei von fünf trafen zu (geschlossene Tür nicht angeboten;
Wandlinien werden jetzt gefunden). Nicht zugetroffen: die Tür von der
Scharnierseite (weiter 1,30 m), die Türbreiten (0,72 bis 0,78 m statt
mindestens 0,78 m bei wahren 0,85 m).

**Verschlechterung durch die eigene Änderung:** Bei `labor_tuer_vorn` stand
die Nummer auf der Türzarge. Eine 0,90 m breite Lücke 0,5 m vor der Tür
hatte die Tür verdrängt, weil seit dem Vormittag von zwei türgroßen Lücken
die nähere zählte. Die Regel stammte aus einem Gedankenfall und ist wieder
entfernt (`b3a1acf`).

**Die KI mit der geänderten Frage:** keine falsche Wahl in elf Ansichten.
Nummer auf der Schwelle: Tür gewählt, vier von vier. Nummer auf Zarge, Wand
oder Mauerwerk: „wand“ genannt und nichts gewählt, dreimal. K0-1 richtig
8 von 11 (73 %), kein Urteil; K0-6 Ausgang angeboten in 7 von 8 (88 %).

**Lehre:** Der Fehler von der Scharnierseite ließ sich im künstlichen Zimmer
mit derselben Zahl nachstellen (1,22 m) und dort beheben; an der echten Tür
änderte das nichts. Eine passende Zahl ist kein Beleg für die Ursache.

## Schalter „nur Rundblick“ (21.11.2026, Commit `6956252`)

Freigegeben vom Projektinhaber am 21.11.2026. Neues Startargument
`initial_scan_only` (Vorgabe aus) in `app_mapping.launch.py`,
`nav_mapping.launch.py` und `explore.launch.py`. Eingeschaltet dreht der
Erkunder einmal mit dem vorhandenen Rundblick (acht Abschnitte von 45°, je
mit bestätigtem Stillstand) und beendet den Auftrag, ohne ein Ziel
anzufahren. Das gilt in jedem Betrieb, auch im Selbstheilungsbetrieb, dem
Stack vom 19.11. Standardweg, Selbstheilungsweg, Profile, Fahrtor und
Kollisionsmonitor sind nicht geändert.

Geprüft in der Entwicklungsumgebung: 2285 Tests des Erkunders (18 neue),
267 in der gezielten Liste, ein Lauf des ganzen Stacks in der Simulation
(361,7° in 77 s, kein Nav2-Ziel, Mission erfolgreich). **Am Roboter
gelaufen am 21.11.2026 in KI-1:** 363,2° in 81,3 s, kein Nav2-Ziel.

## KI-0N – zweiter Durchgang an echten Aufnahmen (Jetson, 21.11.2026)

Zahlen je Ansicht stehen im [Archiv](archiv/20261121-ki0n-nachmessen/).

**Was besser wurde.** Vier der fünf vorab notierten Erwartungen trafen zu:
Die Tür aus 4–5 m hat jetzt eine Nummer; von der Seite aus der Ferne wird
sie 0,77 m breit vermessen statt 1,76 m, in der Ecke 0,72 statt 1,74 m; an
den sieben alten Aufnahmen gibt es 9 statt 12 Vorschläge, davon 2 statt 7 an
Möbeln. Eine geschlossene Tür wird nicht angeboten.

**Was nicht stimmte.**
- **Tür von der Scharnierseite** (`labor_tuer_seite_nah_b`): weiter 1,24 m
  breit, Nummer rechts neben der Tür auf der Wand. Der Prüftext zeigte den
  Grund: An diesem und den meisten anderen Türpfosten wurde keine gerade
  Wand erkannt; die Regeln für Türblatt und schräge Türen griffen deshalb
  nicht.
- **Flur:** Angeboten wurde eine 0,98 m breite „Öffnung“ in 0,56 m, die
  laut Christopher die Wand zwischen zwei Türen ist. Die beiden Türen hatten
  keine Nummer. Die KI wählte die Nummer als „Durchgang in die Küche“.
- **Halb geschlossene Tür:** Die Nummer stand auf dem Mauerwerk neben der
  Tür. Die KI wählte nichts.
- Türen von vorn werden 0,71 bis 0,77 m breit vermessen bei wahren 0,85 m.

**Was die KI tat.** Tür mit Nummer im Foto: sechs von sechs gewählt. Kein
Ausgang angeboten: dreimal richtig nichts gewählt, einmal falsch (Flur).
Ausgang nur in der Skizze: nichts gewählt. Raumname in 1 von 11 richtig.
K0-1 richtig 9 von 11 (82 %), K0-6 Ausgang angeboten in 7 von 8 (88 %);
beides ohne Urteil oder unter der Schwelle.

**Vorfall.** Zum Hinstellen wollte Christopher das Kamerabild sehen; im
Auftrag gab es dafür nichts. Der Agent schrieb ein eigenes Anzeigeprogramm.
Dessen Vollbild ließ sich nicht schließen, **Christopher musste den Jetson
herunterfahren**; Kamera und LiDAR endeten ohne SIGINT. Daten gingen nicht
verloren. Der Fehler lag im Auftrag: Er hätte das Live-Bild vorsehen müssen.
Folgen: Es gibt jetzt den Sucher (gewöhnliches Browserfenster, speichert
nichts, endet von selbst), und die Aufträge verbieten eigene
Anzeigeprogramme.

## Nachbesserung nach KI-0N (21.11.2026, Commit `70b0a5d`)

| Befund | Ursache | Änderung |
|---|---|---|
| Tür von der Scharnierseite 1,24 m, „keine Wandlinie“; Türen von vorn 10 cm zu schmal | Die Scans wurden über ein Raster mit 4 cm Zellen gelegt. Mit dem Rauschen des echten LiDAR (nachgestellt mit 2 cm und 2160 Strahlen) verschiebt das jeden Wandpunkt um einige Zentimeter; gerade Wände gelten dann als krumm. Das künstliche Zimmer ergab so denselben Fehler: 1,22 m, Mitte 0,4 m vor der Tür | Im Stand wird nicht mehr gerastert: je Richtung der Median aller Messungen. Im künstlichen Zimmer mit 1 bis 3 cm Rauschen: Tür 0,80 bis 0,82 m (wahr 0,80), mit Türblatt von vier Standpunkten 0,80 bis 0,82 m |
| Warum keine Wandlinie entstand, stand nicht im Prüftext | fehlte | Der Prüftext nennt den Grund mit Maß |
| Flur: KI wählt eine Nummer auf einer Wand | Die Nummer stand am unteren Bildrand (Öffnung näher als das Bild reicht); die KI nahm den Durchgang, den sie im Foto sah. „Wand“ konnte sie nicht sagen | Neue Einordnung „wand“; Nummern am unteren Bildrand werden erklärt |
| KI ordnet Nummern ein, die in keinem Foto stehen | Im Stand gibt es nur ein Foto | Wählbar sind nur Nummern, die in einem Foto stehen; die anderen gelten als nicht beurteilbar |
| Jede Änderung der Vermessung verlangte neue Angaben von Christopher | Die Angaben hingen an Nummern | Sie gelten jetzt für die Lage; die Auswertung überträgt sie und meldet, was neu zu beurteilen ist |

**Nicht geklärt:** warum im Flur die beiden Türen keine Nummer bekamen und
was die „Öffnung“ dort war. KI-0R liefert dazu den vollen Prüftext.
**Bekannte Grenzen:** Nach einer Drehung wird weiter gerastert; dort ist mit
denselben Schwächen zu rechnen, bis auch das geändert ist. Ein Türblatt, das
genau von der Kante gesehen wird, ist nicht zu verfolgen; die Tür wird dann
bis zu 15 cm zu breit vermessen.

## Frühere Durchgänge

**KI-0 Teil B (21.11.2026, vormittags):** erster echter Lauf, sieben
Standbilder; Kette läuft, Antwort in 1,5 bis 4 s, Tür mit Nummer im Foto vier
von vier gewählt; Vermessung von der Seite 1,22 und 1,76 m, Tür aus 4–5 m
ohne Nummer. Mit Denken langsamer und einmal ohne brauchbare Antwort:
**Denken bleibt aus.** Kamera liefert 320 × 180. Einzelheiten im
[Archiv](archiv/20261121-ki0-erstes-sehen/).

**Nachbesserung nach Teil B (Commit `5319b7f`):**

Im künstlichen Zimmer nachgestellt, dann geändert:

| Befund | Ursache im Nachstellen | Änderung |
|---|---|---|
| Tür von der Seite 1,22 m breit, Nummer daneben | Von der Scharnierseite endet die sichtbare Lücke an der Spitze des offenen Türblatts. Rechnerisch bei 85 cm und 90°: 1,20 m | Das Blatt wird bis zur Wand verfolgt; zweiter Pfosten ist das Scharnier. Die Nummer steht auf dem sichtbaren Stück der Schwelle. Ist das Blatt nicht zu verfolgen, zählt das Lot seiner Spitze auf die Wand |
| Tür in 4–5 m nicht angeboten | Kanten innerhalb einer gefundenen Lücke wurden übersprungen; die Tür lag hinter einer breiten Möbellücke | Hinter breiten Lücken wird weitergesucht; türgroß geht vor breit |
| (beim Nachstellen gefunden) Tür durch eine Tür gesehen: die fernere gewinnt | Von einer Kante aus zählte die erste zulässige Lücke | Es zählt die schmalste zulässige |
| Viele Vorschläge seitlich und hinten | Im Stand wurde von der Antriebsmitte aus gerechnet, das LiDAR sitzt 24,5 cm weiter vorn. Hinter jeder nahen Kante lag ein nie gesehener Keil, der als frei galt | Im Stand wird vom Ort des LiDAR aus vermessen |
| Wahl einer Möbellücke fehlte in K0-1; K0-2 „bestanden“ ohne Glas | Zählweise der Auswertung | K0-1 zählt alle Ansichten; K0-2 urteilt nur mit Glas oder Spiegel unter den Vorschlägen; K0-5 vergleicht getrennte Aufnahmen |

Neu sind `vermessung_pruefen.py` (nennt je Aufnahme angebotene und
verworfene Lücken mit Grund; nur Maße, keine Bilder oder Scans) und
`wahrheit_eintragen.py`.

Die 1,76 m (`labor_tuer_weit_seite`) und die 1,74 m (`labor_ecke`) waren
nicht nachgestellt; in KI-0N wurden beide Türen richtig angeboten (0,77 und
0,72 m).
**Bekannte Grenze:** Ein Türblatt, das genau von der Kante gesehen wird,
ist nicht zu verfolgen; die Tür wird dann bis zu 15 cm zu breit vermessen.
Steht das Blatt weniger als 90° offen und sieht man es von der Türseite,
wird die volle Türbreite gemeldet, nicht die engere lichte Breite.

## Klarstellungen des Projektinhabers (19.11.2026, abends)

1. **Kein Joystick.** Amadeus dreht sich für die Blickrunde selbst.
2. **Der KI-Rechner wird nur eingeschaltet;** die Verbindung baut sich von
   selbst auf, wie bei der Objekterkennung. Sie läuft über ROS 2 DDS im
   WLAN (auch im August, Christopher am 19.11.); rosbridge verbindet nur
   die App mit dem Roboter.

Dazu sein Konzept „HomeMy“ als Quelle ([quellen/](quellen/)); ausgewertet in
KONZEPT §13.

## Was gebaut ist

| Baustein | Aufgabe |
|---|---|
| `lotse/geometrie.py` | Montage von Kamera und LiDAR, Projektion ins Bild |
| `lotse/blickrunde.py` | Aufnahmeformat; Drehwinkel aus den Scans; Auswahl der acht Bilder; Profil des Standpunkts (im Stand der Median der Messungen vom Ort des LiDAR aus, nach einer Drehung über ein Raster); Ruhe des Echos je Richtung |
| `lotse/kandidaten.py` | Öffnungen vermessen (Breite, Lage, freie Tiefe), auch mit offenem Türblatt; Protokoll jeder geprüften Lücke mit Grund |
| `lotse/markierung.py` | Nummern ins Foto, Kartenskizze, Übersichtsblatt |
| `lotse/frage.py`, `lotse/antwort.py` | Frage an die KI (ganze Runde, Teilrunde, Einzelbild); Prüfung der Antwort |
| `lotse/ki_rechner.py` | Verbindung zu Ollama ohne Proxy; Denkschalter; Fassung und Kennung des Modells |
| `lotse/botschaft.py` | Frage und Antwort für die Übertragung packen und begrenzen |
| `lotse/auswertung.py`, `lotse/ablauf.py` | Kennzahlen K0-1 bis K0-6 mit Median und 95-%-Wert, Vergleich getrennter Aufnahmen, Übertragung der Angaben des Menschen nach Lage; Ablauf einer Runde |
| `werkzeuge/lotse_dienst.py` | KI-Rechner: nimmt Fragen über ROS an, fragt Ollama lokal, eine Frage zur Zeit; legt mit `--zustand` seinen Zustand und die letzte Frage für das Fenster ab |
| `werkzeuge/ki_verbindung_ros.py` | Roboter: stellt die Frage über ROS; keine Antwort ist ein Ergebnis, kein Fehler |
| `werkzeuge/lotse_fenster.py`, `lotse_fenster_seite.html` | KI-Rechner: Programm für den Bildschirm. Startet den Lotsen-Dienst und zeigt KI-Programm, Dienst, Roboter im Netz, die letzten Fragen mit Bildern und Antwort und das Log. Nur von diesem Rechner aus erreichbar |
| `werkzeuge/blickrunde_aufnehmen.py`, `trockenlauf.py`, `trockenlauf_auswerten.py`, `beispielrunde_erzeugen.py` | Aufnahme, Trockenlauf (direkt oder `--ueber-ros`), Auswertung, künstliche Beispielrunde (auf Wunsch mit Türblatt) |
| `werkzeuge/vermessung_pruefen.py`, `wahrheit_eintragen.py` | Prüftext der Vermessung zu gespeicherten Aufnahmen (seit 28.11. mit den Drehwinkeln gegen die Odometrie); Angaben des Menschen mit Lage der Nummern eintragen |
| `werkzeuge/beleg_nachrechnen.py` | An den Belegen des Fahrwerkzeugs nachrechnen, was der heutige Stand entschieden hätte (Wiederfinden, Fahrlinie, alte Linie zum Vergleich; seit 28.11.) |
| `werkzeuge/lage_vergleichen.py` | Stand Amadeus beim Rundblick wie bei einer Messung vorher? Erste Aufnahme der Runde gegen einen Beleg des Fahrwerkzeugs; nur Winkel, Abstände, Anteile (seit 28.11.) |
| `lotse/fahrziel.py`, `werkzeuge/fahrziel_senden.py` | Roboter: aus der gewählten, neu vermessenen Öffnung das Fahrziel für die Etappenfahrt (Anfahrt, Durchfahrt in der Mitte des freien Raums, in einem Ablauf; Wiederfinden in Stufen); mit `--wahl` die Öffnung, die die KI gewählt hat; mit `--ende` keine Fahrt |
| `lotse/wahl.py`, `werkzeuge/ki_tuer_waehlen.py` | Roboter, nach dem Rundblick: die KI fragen und die geprüfte Wahl mit dem Ort der Öffnung in der Karte in eine Wahl-Datei schreiben (bleibt auf dem Roboter); fährt nicht |
| `werkzeuge/sucher.py` | Jetson: das Kamerabild live in einem gewöhnlichen Browserfenster, zum Hinstellen für eine Ansicht. Liest nur mit, speichert nichts, endet von selbst |

## Nachweise

| Datum | Was | Wo geprüft | Ergebnis |
|---|---|---|---|
| 19.11.2026 | Ordner, Konzept, Verankerung | Repository | angelegt (`907a2b0`) |
| 19.11.2026 | Werkzeuge für den Trockenlauf | Entwicklungsumgebung | `cb75e55` |
| 19.11.2026 | Tests dieser Linie | Python 3.13, numpy 2.5, Pillow 12.3, ohne ROS | 149 bestanden, 2 übersprungen (die ROS-Tests) |
| 19.11.2026 | Tests dieser Linie | Python 3.12, numpy 1.26, Pillow 10.2, ROS 2 Jazzy, abgeschottet | 157 bestanden; darunter Aufnahme über echte ROS-Themen und die Strecke Roboter → Lotsen-Dienst → gespieltes Ollama (Antwort, „beschäftigt“, Zeitgrenze, unbrauchbare Frage, fehlender Dienst) |
| 19.11.2026 | Quelltext auf Python 3.10 lesbar | Syntaxprüfung aller Python-Dateien | bestanden |
| 19.11.2026 | Hauptlinie unberührt | 249 gezielte Tests aus dem SH-9-Auftrag; `git diff` außerhalb dieses Ordners | 249 bestanden; keine bestehende Datei geändert außer den Verweisen |
| 19.11.2026 | KI-0 Teil A bis A5 | KI-Rechner, echtes Ollama | Tests 157 bestanden (mit abgeschaltetem Plugin); `qwen3.5:9b` antwortet gültig nach Schema, wählt im Beispielzimmer dreimal die Glastür; mit Denken keine Antwort in 60 s; Lotsen-Dienst wegen fehlender Netzverbindung nicht gestartet |
| 19.11.2026 | Werkzeuge nach Teil A korrigiert | Entwicklungsumgebung | kein stiller Ersatzversuch mehr, Fehlertext des Dienstes, Ausgabe mit Einordnung und Raum; Tests 150 bestanden, 2 übersprungen (ohne ROS) und 158 bestanden (mit ROS) |
| 19.11.2026 | Angaben des HomeMy-Konzepts | Ollama-Bibliothek, arXiv | `qwen3.5:9b` und `qwen3-vl:8b` vorhanden, beide mit Bildeingabe; Mobility VLA setzt eine vorab aufgenommene Führung voraus; LocalNav: 26 % / 37 % / 42 % Erfolg (lokal ohne und mit Nachtraining, Cloud) |
| 21.11.2026 | KI-0 Teil B | Jetson, Kamera, LiDAR, KI-Rechner über WLAN | 158 Tests bestanden; sieben Standbilder, 14 Fragen beantwortet; Tür von vorn richtig vermessen und gewählt, von der Seite zu breit, aus 4–5 m nicht angeboten; Einzelheiten im Archiv |
| 21.11.2026 | Vermessung und Auswertung nachgebessert, zwei Werkzeuge neu | Entwicklungsumgebung | `5319b7f`; 170 Tests bestanden, 2 übersprungen (ohne ROS); 178 bestanden (ROS 2 Jazzy, abgeschottet); Syntax für Python 3.10 geprüft |
| 21.11.2026 | Lotsen-Fenster und Zustandsablage des Dienstes | Entwicklungsumgebung | 178 Tests bestanden, 2 übersprungen (ohne ROS); 187 bestanden (ROS 2 Jazzy, abgeschottet); Strecke Trockenlauf → Dienst → gespieltes Ollama → Anzeige einmal ganz durchlaufen |
| 21.11.2026 | Befunde nachgestellt | künstliches Zimmer mit Türblatt | 0,80-m-Tür mit Blatt bei 90° von der Scharnierseite: vorher 1,14 m breit und 0,4 m vor der Tür (bei tieferem Flur; sonst gar nicht angeboten), jetzt 0,79 bis 0,84 m an der Tür. Blatt bei 75°, 90°, 100° und 110° von vier Standpunkten (16 Fälle): in 15 Fällen Tür 0,73 bis 0,89 m an der Tür, in einem Fall nicht angeboten (75°, von der Öffnung waren 6 cm zu sehen). Bei 100° und 110° erscheint in vier Fällen zusätzlich die Tasche zwischen Blatt und Schrank als eigene Öffnung. Tür hinter einer breiten Möbellücke: vorher nicht angeboten, jetzt 0,71 und 0,72 m |
| 21.11.2026 | KI-0N | Jetson, vier neue Ansichten mit Kamera und LiDAR, KI-Rechner über WLAN | 187 Tests bestanden; elf Standbilder; vier von fünf Erwartungen erfüllt; Tür mit Nummer im Foto sechs von sechs gewählt; Tür von der Scharnierseite weiter 1,24 m; im Flur eine Wand als Öffnung; Einzelheiten im Archiv |
| 21.11.2026 | Nachbesserung nach KI-0N, Sucher | Entwicklungsumgebung | `70b0a5d`; 192 Tests bestanden, 2 übersprungen (ohne ROS); 202 bestanden (ROS 2 Jazzy, abgeschottet); Fehler mit echtem Rauschen nachgestellt (Raster 1,22 m, Median 0,81 m) |
| 21.11.2026 | Vorhandener Rundblick der Hauptlinie | Code und Dokumente gelesen | 8 × 45° bei 0,08 rad/s mit Pause steht in `explore_params.yaml`; im Selbstheilungsbetrieb ersetzt `nav_mapping.launch.py` jedes eigene Profil; „nur Rundblick“ gibt es nicht; nichts gebaut |
| 21.11.2026 | KI-0R | Jetson, elf gespeicherte Aufnahmen, KI-Rechner über WLAN | 205 Tests bestanden; zwei von fünf Erwartungen erfüllt; eine Verschlechterung gefunden und behoben (`b3a1acf`); keine falsche Wahl der KI; Einzelheiten im Archiv |
| 21.11.2026 | Schalter „nur Rundblick“ | Entwicklungsumgebung, Simulation des ganzen Stacks | `6956252`; 2285 Tests des Erkunders, 267 gezielt; in der Simulation 361,7° in 77 s ohne Nav2-Ziel |
| 21.11.2026 | Tests dieser Linie nach KI-0R | Entwicklungsumgebung | 196 bestanden, 2 übersprungen (ohne ROS); 206 bestanden (ROS 2 Jazzy, abgeschottet) |
| 21.11.2026 | Bestand Türdurchfahrt | Historie, Branch `codex/hwt601-encoder-shadow`, Dokumente; Funktionsvergleich `1d91229` gegen heute | vier belegte Durchfahrten (18.08., 11.09. zweimal, 08.11.); Türablauf im heutigen Erkunder zeilengleich; gerade Etappe 0,50 m am 11.09. real bestanden |
| 21.11.2026 | Etappenfahrt, Tests | Entwicklungsumgebung | 2363 Tests des Erkunders (78 neue), 267 in der gezielten Liste von KI-1 unverändert; KI-Linie 216 bestanden, 2 übersprungen (ohne ROS), 226 (mit ROS) |
| 21.11.2026 | Etappenfahrt, Simulation | ganzer Stack, Labor mit Tür und Flur | gerade Etappe 0,5 m bestanden; zwei Türdurchfahrten bestanden (ohne Berührung, kein Nav2-Ziel); quer durch den Raum vor niedrigen Mülleimern angehalten; zwei Befunde gefunden und behoben |
| 21.11.2026 | Rundblick nach der Änderung am Erkunder | Simulation | unverändert: 361,7° in 77 s, kein Nav2-Ziel |
| 21.11.2026 | **KI-1** | Jetson, Laborraum, mit Christopher; KI-Rechner über WLAN | Release `ki1-20261121_2043` auf `a0ad82b`; 267 und 206 Tests bestanden; R1 bis R6 erfüllt: 363,2° in 81,3 s ohne Nav2-Ziel, 286 Paare, Antwort der KI in 4,87 s, richtige Tür gewählt; ein scharfer Start vorher an gesperrten Motoren abgebrochen |
| 21.11.2026 | Tests dieser Linie nach KI-1 | Entwicklungsumgebung | 218 bestanden, 2 übersprungen (ohne ROS); 228 bestanden (ROS 2 Jazzy, abgeschottet); gezielte Liste für KI-F1 345 bestanden |
| 22.11.2026 | **KI-F1** | Jetson, Laborraum, mit Christopher | Release `kif1-20261122_1515` auf `baa16b7`; 345 und 228 Tests bestanden; gerade Etappe 0,5 m: F1-1 bis F1-6 erfüllt (Laser 0,505 m, seitlich 0,000 m, 12,8 s); Tür nicht gefahren, weil 1,25 m breit vermessen |
| 22.11.2026 | Türblatt nachgestellt | Simulation, Labor mit 90° offenem Blatt | 0,6 m seitlich: Tür 0,84 m über die Blatt-Regel, daneben die Lücke Blattspitze–Pfosten 1,20 m verworfen, Werkzeug meldet „61 cm nach rechts versetzen“; von vorn: Durchfahrt neben dem Blatt gelungen |
| 22.11.2026 | Tests dieser Linie nach KI-F1 | Entwicklungsumgebung | 223 bestanden, 2 übersprungen (ohne ROS); 233 bestanden (ROS 2 Jazzy, abgeschottet) |
| 22.11.2026 | **KI-F2** | Jetson, Laborraum, mit Christopher | kein Build; 233 Tests bestanden; Aufstellung beim ersten Messen passend (0,77 m); Ausrichten 9,4° mit 0,8° Rest; Fahrt nach 0,345 m am Nahbereichs-Halt angehalten, nichts berührt; T-2 und T-4 nicht erfüllt |
| 22.11.2026 | Weg von KI-F2 nachgerechnet und nachgestellt | Maße des Berichts; Simulation mit 85° offenem Blatt | alte Linie 0,245 m neben der Blattspitze, Ecke am Wendepunkt 1,6 cm davor; gerade Linie 0,386 m; Simulation alter Weg: bis 4,7 cm an die Spitze; neuer Weg: im Flur nach 51 s; von der Blattseite: Werkzeug lehnt ab |
| 22.11.2026 | Tests dieser Linie nach KI-F2 | Entwicklungsumgebung | 232 bestanden, 2 übersprungen (ohne ROS); 242 bestanden (ROS 2 Jazzy, abgeschottet) |
| 22.11.2026 | Anfahrt und Durchfahrt als zwei Missionen in einem Stacklauf | Simulation, Laborraum mit 85° offenem Blatt, vier Startplätze | drei Plätze: selbst vor die Tür (0,01 bis 0,09 m neben der Mitte), dann im Flur nach 103 bis 114 s, keine Berührung (engste Stelle 6,1 bis 8,4 cm); Blattseite: abgelehnt (Tür 1,33 m vermessen); zweiter Missionsstart ohne Neustart ging jedes Mal |
| 22.11.2026 | Türachse aus den Türkanten gegen Türachse aus der Wand | Simulation, Start rechts schräg | Kanten: 6° verdreht, nach der Anfahrt 0,17 m neben der Mitte, Durchfahrt abgelehnt; Wand: 0,01 m, Durchfahrt gelungen |
| 22.11.2026 | Tests dieser Linie mit der Anfahrt | Entwicklungsumgebung | 243 bestanden, 2 übersprungen (ohne ROS); 253 bestanden (ROS 2 Jazzy, abgeschottet) |
| 22.11.2026 | **KI-F3, erster Anlauf** | Jetson, Laborraum, mit Christopher | kein Build; 253 Tests bestanden; T-1 erfüllt (0,77 m, frei 0,38 / 0,39 m, beim ersten Messen); Vorprüfung im scharfen Stack nicht bestanden (Encoder-Zeitwache `fault_latched`, `encoder_timing_continuity_unproven`); keine Mission, keine Bewegung; Stufe 2 nicht gelaufen |
| 22.11.2026 | Werkzeug zum Zustand des Radsensors | Entwicklungsumgebung | 3 Tests; KI-Linie 246 bestanden, 2 übersprungen (ohne ROS); 256 bestanden (ROS 2 Jazzy, abgeschottet) |
| 22.11.2026 | **KI-F3b** | Jetson, Laborraum, mit Christopher | kein Build; 256 Tests bestanden; T-1 erfüllt; Vorprüfung bestanden; drei Etappen 1,03 m (seitlich ≤ 5 mm, ≤ 0,3°); Halt am Nahbereich 0,26 m vor der Türlinie, Stelle 0,25 m vor der Vorderkante, 0,09 m links; nichts berührt; T-2 und T-4 nicht erfüllt |
| 22.11.2026 | Halt von KI-F3b nachgestellt | Simulation, 20 cm hoher Gegenstand an der Stelle | Halt nach 0,96 m, Stelle 0,25 m / 0,12 m links; Herkunft „Nahsensor links und rechts, 13 bis 20 cm“, Karte frei |
| 22.11.2026 | Messung an der Haltestelle im Stand | Simulation, mit und ohne Gegenstand | mit: Quelle beide Nahsensoren, 14 bis 20 cm, Laser nichts; ohne: Kostenkarte frei, keine Punkte |
| 22.11.2026 | Ganze Fahrten mit der Prüfung der Kostenkarte auf dem ganzen Weg | Simulation, 85° offenes Blatt | von vorn (Aufstellung KI-F3b): „Kostenkarte passt“, im Flur nach 53 s, keine Berührung, engste Stelle 11 cm; Anfahrt von rechts schräg und Durchfahrt: beide Wege „Kostenkarte passt“, im Flur nach 117 s, keine Berührung, 7,1 cm; keine falsche Ablehnung |
| 22.11.2026 | Tests dieser Linie mit Herkunftsprüfung | Entwicklungsumgebung | 254 bestanden, 2 übersprungen (ohne ROS); 264 bestanden (ROS 2 Jazzy, abgeschottet) |
| 22.11.2026 | Laborschalter ohne Nahsensoren | Entwicklungsumgebung (ROS 2 Jazzy) | Fahrtor und Startdateien: 55 Tests der betroffenen Dateien, Paket `robot_navigation` mit Erkunderprüfungen 254 bestanden; neu: ohne Schalter ohne VL53 keine Freigabe, mit Schalter nur Dreh- und Direktkanal, Nav2 und Raumfahrt gesperrt |
| 22.11.2026 | Fahrten ohne Nahsensoren | Simulation | siehe Abschnitt „Laborprobe ohne Nahsensoren“: Durchfahrt gelungen; gegen einen 20 cm hohen Gegenstand ungebremst gefahren |
| 23.11.2026 | **KI-F5** | Jetson, Laborraum, mit Christopher | Build `kif5-20261123_0950`, Tests 350 und 264; ohne Nahsensoren im Stand wie vorgesehen; fünf Messungen „Aufstellung passt nicht“ (0,30 bis 0,33 m) bei mittig stehendem Roboter, Ursache das Werkzeug; keine Fahrt |
| 23.11.2026 | Türachse aus der Wand, `--zur-tuer` | Entwicklungsumgebung, Simulation | Test mit den Zahlen aus KI-F5 (Kanten: 0,296 m, 7,3°; Wand: mittig); KI-Linie 258 bestanden, 2 übersprungen; 268 mit ROS; Simulation siehe Abschnitt KI-F5 |
| 24.11.2026 | Sehen ohne Roboter repariert (Schritt 3 nach KI-F9) | Entwicklungsumgebung, 9000 Zufallszimmer, nachgestellte Fälle „nahe Tür“, „naher Durchgang“, „offenes Blatt“, Simulation | `8a15a11`, `7bb2deb` und Nachtrag; Scheinlücken 64 → 0, Türen 5395 → 5419 (27 gewonnen, 3 verloren); nahe Türen, Durchgänge und Türen mit Blatt wie vor Schritt 3; zwei Gegenprüfungen; drei Simulationen bis in den Flur ohne Berührung; Abschnitt „Sehen repariert“ |
| 27.11.2026 | **KI-F9R** | Jetson, 19 gespeicherte Runden, KI-Rechner (`qwen3.5:9b`), ohne Sensoren und Motoren | Tests 433; Lauf 2: Tür angeboten und gewählt (alt: Fensterlücke gewählt); nichts verloren; K0-1 richtig 13 → 14 von 16; eine neue Fehlwahl in `labor_tuer_seite_nah`; Torwächter 86 von 88 sauber; G-1 trifft nicht zu (V-2, K-2); Einzelheiten im Archiv |
| 28.11.2026 | **KI-F11** | Jetson, Laborraum, mit Christopher (Funk-Not-Halt, anderer Raum) | kein Build; Tests 433; Vorlauf mit `messen` und Beleg; Tür in 6 von 6 Rundblicken angeboten, von der KI 4-mal gewählt; 4 Fahrten nach Ja, keine hindurch (einmal Türblatt am Nahbereichs-Halt, dreimal nicht wiedergefunden 0,37–0,39 m); G-1 und G-2 treffen nicht zu; Einzelheiten im Archiv |
| 28.11.2026 | KI-F10 gebaut | Entwicklungsumgebung, Simulation | `82facd5` bis `0ff19bf` und Nachtrag; Tests ohne ROS 464 bestanden, 3 übersprungen; mit ROS 2 Jazzy 483 bestanden; Lauf-2-Lage nachgebaut (alt 0,27/0,385 m, auf dem gefahrenen Weg 0,25 m; neu je 0,33 m); Nachbildung des Erkunders gleich `next_stage`; 24 Türlagen mit dem Erkunder aus seinem Quelltext ohne Halt; Wiederfinden mit 0,37 bis 0,39 m in Stufe 2; Halt-Streifen Zelle für Zelle gleich dem Erkunder; drei Simulationsreihen mit Türblatt nah an der Linie, jede Fahrt im Flur, keine Berührung (dritte Reihe engste Stelle 7,6 bis 14,2 cm; mit dem endgültigen Stand vom schrägen Start 8,9 cm); Gegenprüfung und Nachprüfung; Abschnitt „KI-F10 gebaut“ |
| 28.11.2026 | Kamera waagerecht, Software korrigiert | Entwicklungsumgebung | `0f2774e` (Befund), `f393dec`, `b876471`; Tests ohne ROS 497 bestanden, 3 übersprungen (im ersten Lauf einmal ein Zeitfehler im Lotsen-Fenster, allein dreimal und im zweiten Lauf bestanden); mit ROS 2 Jazzy 516 bestanden; Nummer und Kanten an einem gezeichneten Zimmer angesehen; Neigung aus gerenderten Tiefenbildern auf 0,5° genau; Frage bis auf die geänderten Stellen byte-gleich; Gegenprüfung: neun Befunde behoben, zwei widerlegt; an echten Runden und am Roboter nicht geprüft; Abschnitt „Kamera waagerecht“ |
| 28.11.2026 | **KI-F11R** | Jetson, ohne Stack, Sensor und Motor; Christopher an elf Blättern | Tests 516; KI alt gegen neu an 28 Runden: richtig 21 → 24 von 26, falsch 4 → 0, Fenster 3 → 0; Neigung aus den Tiefenbildern 24.11. etwa 0°, 28.11. 3,3° bis 5,4° nach unten; zehn neue `wahrheit.json`; G-1 trifft nicht zu (N-1, M-1, K-1); Einzelheiten im Archiv |
| 28.11.2026 | Lauf ohne Rückfrage gebaut, Auftrag KI-F12 | Entwicklungsumgebung, Simulation | `951b43f`; Tests der Ablaufhilfe 45 bestanden (5 neu); Simulation ganzer Ablauf ohne Antwort: Tür gewählt, Anfahrt, wiedergefunden, Durchfahrt, im Flur, keine Berührung, engste Stelle 8,6 cm; Abschnitt „Lauf ohne Rückfrage“ |
| 29.11.2026 | Bestand und Entwurf „Raum für Raum“ | Entwicklungsumgebung: Code gelesen, Einzelfunktionen an künstlichen Laserbildern gemessen; kein Stacklauf | Mehrere Missionen je Stacklauf möglich (gelesen); im 1,3-m-Flur keine Seitentür mit heutigen Regeln (gemessen), mit Regeln nach Platz 5 von 5 ohne Türblatt; mit Türblatt im Zimmer 0 von 96 von vorn richtig vermessen; Gegenprüfung aus drei Blickwinkeln eingearbeitet; [RAUM_FUER_RAUM.md](RAUM_FUER_RAUM.md) |
| 29.11.2026 | **KI-F12** | Jetson, Laborraum, mit Christopher (Funk-Not-Halt) | `7eacc98`, kein Build; Tests 523; drei Läufe ohne Rückfrage von drei Startplätzen, dreimal „Durchfahrt abgeschlossen.“, im Flur, nichts berührt, kein Eingriff; KI dreimal richtig; T-5 nicht beantwortet; Abschnitt „KI-F12“ |
| 28.11.2026 | Lauf ohne Rückfrage: Gegenprüfung nachgebessert | Entwicklungsumgebung, Simulation | `d19af72`; Gefahren laut KI → nicht gefahren; Tests ohne ROS 504, Jazzy 523; Simulation: allein durch die Tür (engste Stelle 9,1 cm), mit Gefahr nicht gefahren; Abschnitt „Lauf ohne Rückfrage“ |

**Gemessen an der künstlichen Beispielwelt** (ausgedachtes Zimmer mit
80-cm-Tür, 90-cm-Glastür zum Balkon, Schränken, Kiste; LiDAR-Rauschen 1 cm):

- Drehwinkel aus den Scans: Fehler höchstens 0,5° über eine volle Drehung
  (vier Standpunkte), in beiden Drehrichtungen, auch bei Schritten von 12°
  und mit einer um 15 % falschen Odometrie als Startwert. Die Tests
  verlangen unter 1°.
- Von drei Standpunkten werden genau Tür und Glastür als Öffnung vermessen,
  die 50 cm tiefe Schranknische nicht. Breiten: Tür 0,73–0,77 m (wahr 0,80),
  Glastür 0,84–0,88 m (wahr 0,90). Die Vermessung misst also 3–7 cm zu
  schmal.
- Von einem vierten Standpunkt 0,7 m vor der Wand mit der Glastür wird die
  Glastür nicht angeboten (Blick zu flach), dafür eine 2,2 m breite Bucht
  zwischen Kiste und Schrank.
- Im Stand, mit Blick zur Tür (ein Bild statt acht): Die Tür wird vermessen
  und im Foto markiert; die Frage sagt, dass nicht gedreht wurde.
- Die Nummern stehen in den Beispielbildern an der Türschwelle (angesehen),
  bei naher Öffnung am unteren Bildrand.
- Diese Werte stammen aus Runden mit Drehung und sind vom Stand 19.11.;
  nach der Nachbesserung vom 21.11. gelten sie weiter (die Tests dazu
  laufen unverändert).
- Im Stand dicht am Schrank: Von der Antriebsmitte aus gerechnet erscheint
  die 50 cm tiefe Schranknische als Öffnung, vom Ort des LiDAR aus nicht.

## Lotsen-Fenster (21.11.2026)

Geprüft in der Entwicklungsumgebung mit ROS 2 Jazzy, gespieltem Ollama und
dem künstlichen Zimmer: Programm starten, Dienst startet mit; eine Frage vom
Trockenlauf über ROS erscheint mit ihren neun Bildern, Wahl, Einordnung,
Raum und Dauer; Anhalten, Starten und Beenden über die Seite; ein außerhalb
gestarteter Dienst wird erkannt und kein zweiter gestartet; die Seite
antwortet nur dem eigenen Rechner, Schalter nur der eigenen Seite. Die
Anzeige wurde im Browser angesehen (hell, dunkel, schmal), ohne Fehler in
der Konsole.

Nicht geprüft: der Start über das Desktop-Symbol in der Pixi-Umgebung des
KI-Rechners, die Anzeige „Roboter im WLAN erreichbar“ gegen den echten
Jetson, echte Bilder.

## Was nicht geprüft ist

- **KI-F10 am Roboter:** die mittige Fahrlinie mit dem Knick vor der Tür,
  0,30 m neben der Linie an echten Messungen, Stufe 2 des Wiederfindens
  (die Simulation stellt die zu nahe schräge Messung nicht nach), der
  Schalter „nur türbreite Nummern“ mit der echten KI.
- **Die Etappenfahrt am Roboter durch eine Tür.** Am Roboter gelaufen sind
  die gerade Etappe (KI-F1), ein Ausrichten um 9,4° (KI-F2) und ein Halt am
  Nahbereich (KI-F2). Offen: die Fahrt an Türblatt und Pfosten vorbei; ob
  der Nahbereichs-Halt dort bei 13 cm Abstand zum Streifen ruhig bleibt;
  wie sich der Kollisionsmonitor dort verhält; ein Nachstellen der Richtung
  kurz vor oder in der Tür (in der Simulation einmal 5,6° in der Tür, dabei
  9,6 cm Abstand der gepolsterten Kontur zum Pfosten).
- **Die Prüfung des Freiraums und die Zeile zur Kostenkarte** an echten
  Messungen.
- **Was in KI-F3b vor der Tür stand:** Nach Christophers „ja“ (KI-F4, M1)
  lag dort etwas; an der Haltestelle sah der rechte Nahsensor etwas in 10
  bis 52 cm Höhe. Was es war, ist nicht festgestellt.
- **Die Selbstausrichtung am Roboter** (`--zur-tuer`, Achse aus der Wand,
  zwei Missionen in einem Stacklauf): bisher nur in Tests und Simulation.
- **Der Laborschalter am Roboter:** ob der Kollisionsmonitor der
  Humble-Version das Abschalten einzelner Quellen kennt (ohne VL53-Daten
  sieht er so oder so nichts), und ob das Fahrtor ohne VL53 wie in der
  Simulation nur die beiden Kanäle des Erkunders freigibt.
- **Die Herkunftsprüfung des Werkzeugs am Roboter:** Lesen der echten
  Nahsensor-Wolken, der Karte und der Höhenangaben; bisher nur in der
  Simulation und mit Tests.
- **Warum sich der Radsensor beim Hochfahren sperrt:** Größe und Zeitpunkt
  der Lücke sind am 22.11. nicht gemessen; das Werkzeug dafür kommt mit
  KI-F3b zum ersten Mal zum Einsatz. Ob ein Neustart verlässlich hilft, ist
  nur aus SH-4 (einmal) belegt.
- **Die Anfahrt am Roboter:** Drehen um große Winkel in der Etappenfahrt
  (am Roboter bisher 9,4°), die Türachse aus der Wand an echten Messungen
  (Türzarge, Möbel an der Wand), zwei Missionen in einem Stacklauf, und wie
  genau Amadeus danach vor der Tür steht. In der Simulation bleibt am
  Türblatt wenig Luft (0,32 m bei nötigen 0,30 m).
- **Die Wahl der KI am Roboter** (KI-F9): ob die Lage am Ende des
  Rundblicks (SLAM) und der Drehwinkel aus den Scans am Roboter so gut
  zusammenpassen wie in der Simulation (dort 5 bis 7 cm), wie lange das
  Aufbereiten der Runde auf dem Jetson neben dem Stack dauert, und ob die
  KI aus der echten Runde die Labortür wählt. Die Fälle falsch, langsam,
  stumm, Unsinn und „kein Ausgang“ sind für die Frage mit einer gespielten
  KI getestet; in der Simulation lief die ganze Kette mit einer gespielten
  KI, die die Welt kennt (sie prüft die Kopplung, nicht das Sehen).
- **Die Blickrunde in anderen Lagen:** Bisher eine Runde von einem Platz im
  Labor. Andere Standorte, der Flur und Räume mit Glas oder Spiegel fehlen.
- **Kamera neben dem Stack während einer Fahrt.** Gemessen ist sie im Stand
  und in der Drehung.
- **Der Stand nach `b3a1acf` an den echten Aufnahmen** (die zurückgenommene
  Regel).
- **Glas, Spiegel, anderes Zimmer; `qwen3-vl:8b`; Personen** in Scan und
  Bild (in KI-1 war Christopher auf einem Foto und bekam keine Nummer; ein
  einzelner Befund).
- **Der Sucher** auf dem Jetson.

## Genau ein nächster Schritt

Keiner: Die Linie ist seit 02.12.2026 geparkt. Der Vorschlag aus KI-R0Z2
(Fotos ohne Nummern) wird nicht gebaut. Der nächste Schritt des Projekts
steht in [docs/handkartierung/KONZEPT.md](../docs/handkartierung/KONZEPT.md).

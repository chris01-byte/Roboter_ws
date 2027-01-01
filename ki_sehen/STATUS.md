# ki_sehen – Stand

Einziger Stand dieser Linie. Konzept: [KONZEPT.md](KONZEPT.md) (Entwurf 0.2).
Seit 24.12.2026 führt sie die Session „OAK – Gegenstände finden und anfahren“
auf `claude/oak-gegenstaende`; `claude/ki-sehen-s2` ist abgelöst.

## Nächster Schritt

**Die erste Suche mit Fahrt (S-3) ist startbereit,** gefahren ist noch nichts:

1. Christopher gibt zuerst dem Agenten am KI-Rechner [AUFTRAG_S3.md](AUFTRAG_S3.md).
2. Danach gibt er dem Agenten am Jetson den Auftrag K-6z. Maßgeblich ist die Fassung in
   `docs/handkartierung/AUFTRAG.md` auf `claude/blissful-pasteur-s1eivj` (eingetragen am
   01.01.2027, `da52d932`, gleich wie [AUFTRAG_S3_JETSON.md](AUFTRAG_S3_JETSON.md)). Die Sperre ist
   zu. Wer den Text oder die Werkzeuge darin ändert, muss es dort nachtragen lassen.
3. Die Fahrt gibt er vor Ort frei.

Später, mit Christophers Ja: Neigung und Rollwinkel als eigener Sensor-Schritt in
`oak.launch.py`, die Zeile `i_board_socket_id` in den beiden Kameraprofilen der Fahrsoftware,
und der Dienst `amadeus-ki` auf llmdet samt Netzwerkprofil. Für die erste Suche ist nichts davon
nötig, die Kamera startet mit eigenem Profil.

## 01.01.2027: Erste Suche mit Fahrt vorbereitet

Christopher hat den Auftrag dafür freigegeben zum Vorbereiten (E-S13). Plan: zweimal die Runde
Küche, Wohnzimmer, Labor wie in K-7. In Küche und Wohnzimmer steht je eine Tasse, im Labor keine.
Gemessen wird, ob er sie im richtigen Raum findet, ob er nichts erfindet, ob dieselbe Tasse beim
zweiten Besuch an derselben Stelle liegt (Grenze 25 cm), und ob er mit der Kamera so fährt wie
ohne. Vorher prüft er im Stand ohne Antrieb, ob die ganze Kette geht.

- **An der Fahrsoftware ändert sich nichts.** Ihre Prüfung meldet mit Antrieb jeden unbekannten
  Knoten als Grund für „NICHT BEREIT“, also auch Kamera und Sucher. Ein eigenes Werkzeug nimmt
  genau deren Namen heraus; jeder andere Grund bleibt stehen.
- **Bilder auf Abruf** (`bilder_auf_abruf.py`, neu auf dem Jetson): Der Sucher holt sich ein
  Bildpaar nach dem anderen, statt dass die Kamera dauernd sendet. Das WLAN zu Hause schaffte an
  einem Abend nur 1,2 Mbit/s, die Kamera schickt gut 4.
- **Neu am Sucher:** Er meldet, in welchem Raum Amadeus steht, wie viele Bilder er ausgewertet hat
  und ob er etwas erkannt hat, ohne den Ort zu kennen. Zu jedem Fund legt er einen Bildausschnitt auf
  dem KI-Rechner ab; ansehen darf ihn nur Christopher.
- **Zwei Skripte für den Jetson** (`s3_suche.sh`, `kamera_jetson.sh`) ersetzen die langen Blöcke
  aus K-7. Ohne datierte Freigabe startet mit Antrieb nichts.

**Geprüft, alles in der Cloud, am Roboter noch nichts:**

| Probe | Ergebnis |
|---|---|
| Echter Fahrkern (Schalter wie K-7) in der Simulation mit dem echten Sucher, nur Kamera und Modell nachgestellt; fünf Läufe | 12 von 12 Fahrten angekommen; an jedem Ziel die Tasse gefunden, richtiger Raum, 0 bis 11 cm neben der Wahrheit; an 5 von 5 Plätzen ohne Tasse keine |
| Davon ein Lauf mit dem endgültigen Stand, mit einer Person, die vor ihm hergeht | 2 von 2, 4 und 6 cm daneben, 5 s nach der Ankunft |
| Zweiter Besuch von einem anderen Platz, Standort absichtlich falsch | derselbe Fund, 5 cm daneben |
| WLAN mit 1 Mbit/s | erster Fund nach 6 s, 20 Bildpaare in 40 s; mit dem bisherigen Strom 9 s und 5 |
| Ab 2 Mbit/s | beide Wege gleich gut |
| Abläufe des Auftrags mit Absturz, hängendem Start, fehlender Kamera | das Skript meldet sie und räumt auf |

Die Simulation läuft unter Jazzy, am Roboter ist es Humble. Ihre eigene Wertung war „nicht
bestanden“, weil Vorbedingungen des Simulators fehlten (`kette_wie_soll`; im letzten Lauf auch ein
Versetzen von Hand, das er nicht ausführen konnte). Gewertet sind hier nur Ankunft und Fund. Ob er
die Tasse nach einem Versetzen wiederfindet, ist damit nicht geprüft.

**Zwei Prüfer haben Auftrag und Software unabhängig gegengelesen,** zusammen 37 Punkte, fast alle
eingearbeitet. Die wichtigsten:

- **Steht beim Start etwas Neues vor Amadeus, erkennt er seinen Platz nicht.** Alle vier Starts mit
  der Tasse auf Stuhl oder Karton vor ihm (S-3a) waren „nicht eindeutig“, ohne Aufbau klappte es
  (K-7). Jetzt startet er zuerst, und die Tasse kommt danach.
- Der Stuhl, auf dem die Tasse stand, wäre im Fahrweg geblieben. Der Laser sieht ihn nicht.
- Stürzt die Fahrsoftware ab, drehen die Räder weiter. Das Skript meldet es jetzt sofort, und der
  Agent verlangt den Funk-Not-Halt, nicht den NOT-AUS der App.
- Eine erkannte Tasse ohne gültige Tiefe verschwand spurlos; jetzt steht es dabei.
- Eine Tasse hinten auf der Arbeitsplatte landete im Raum hinter der Wand. Jetzt zählt zuerst der
  Raum, in dem Amadeus steht.

**Offen:** Wie lange die echte Kamera nach dem Anhalten bis zum ersten Bild braucht (in S-3a 4,4 s),
wie genau der Ort auf der echten Karte ist, und ob die Kamera in der Fahrt die Radsensoren stört.

## 31.12.2026 (nachts): S-3b gebaut – der Sucher merkt sich, in welchem Raum die Tasse steht

Regeln: [KONZEPT 17](KONZEPT.md). Bedienung: README, „Funde auf der Karte“.

- **Fundbuch** (`semantic_perception/fundbuch.py`): Gegenstand, Ort auf der Karte, Raum,
  Zeit. Es zählt nur, was er im Stand sieht, während die Fahrsoftware ihren Standort als
  sicher meldet. Es bleibt auf dem KI-Rechner und übersteht einen Neustart.
- **Die Kamera schweigt in der Fahrt** von selbst: Der Sucher hört nur zu, wenn Amadeus
  steht und weiß, wo er ist.
- **Werkzeug** `funde.py`: „Tasse: Labor, 0,8 m hoch, zuletzt gesehen vor 1 Sekunde“. Es
  nennt nie Orte auf der Karte, die Ausgabe darf in einen Bericht.
- Alles hängt am Schalter `find_log`, Vorgabe aus. An der Fahrsoftware ist nichts geändert.

**In der Nachstellung geprüft** (`probe/welt.py`: zwei Räume, Standort und TF wie von der
Fahrsoftware; echter Knoten, echtes ROS, Modell ersetzt):

| Fall | Ergebnis |
|---|---|
| Dieselbe Tasse von drei Plätzen, Standort absichtlich um 6 cm und 1,5 bis 2° falsch | ein Fund, Orte höchstens 12 cm auseinander, richtiger Raum |
| Standort genau | 1 cm neben dem wahren Ort |
| Zweite Tasse, 30 cm daneben | eigener Fund |
| Suche läuft schon in der Fahrt | in der Fahrt hört niemand der Kamera zu, Fund 4 s nach dem Anhalten |
| Standort nicht sicher, Amadeus bewegt sich, falsche Karte | kein Eintrag, Grund wird genannt |
| Neustart | der Fund ist noch da |

**Nebenbei gefunden und behoben:** Seit der Änderung vom 27.12. bekam der Sucher von einer
Kamera, die ihre Kenndaten ohne Bestätigung schickt, keine Kenndaten mehr. Am Roboter fiel
es nicht auf, der Treiber dort schickt sie mit.

**Offen:**

- Nichts davon lief am Roboter. Wie genau der Ort auf der echten Karte ist, muss gemessen
  werden; Grenze im Vergleich 25 cm.
- **Anzeige in der App:** Die Dateien des Reiters „Karte“ gehören bis zum Ende von P-2 der
  Session KI-Integration, und die App darf das neue Thema noch nicht lesen (Liste in der
  eingefrorenen Fahrsoftware). Beides braucht erst P-2 und dann Christophers Ja.
- Was weggeräumt wurde, bleibt im Fundbuch, nur mit seinem Alter. `funde.py --suche` sieht
  frisch nach.

## 31.12.2026: S-3a ist bestanden – im Stand findet er die Tasse neben der Fahrsoftware

**Ergebnis am Jetson** (Teil 3, Stand K-6x, ohne Antrieb, 23:24 bis 00:05 Uhr):

| Bedingung | Ergebnis |
|---|---|
| Fünf Minuten suchen, mindestens 20 Funde je Minute, keine Lücke über 10 s | **erfüllt**: 292 Funde, 58 je Minute, längste Lücke 5,2 s |
| Immer dieselbe Stelle, neun von zehn Funden höchstens 6 cm auseinander | **erfüllt**: 1,30 m, Streuung 2 mm |
| Fahrsoftware hält ihre Fristen ein, unter 85 °C | **erfüllt**: 56 °C, 0,2 Kerne mehr als in Teil 2 |

Im Protokoll nachgerechnet: Sicherheit 0,66 bis 0,72 (Schwelle 0,34). Die 5,2 s vergingen
**am Anfang**, von der ersten Frage bis zum ersten Fund; danach höchstens 3 s. In der
Suche mit Fahrt (S-3) fällt diese Zeit an jedem Halt an. Woran sie liegt, ist offen.

Damit ist S-3a fertig: Die Kamera darf beim Fahren still mitlaufen, und im Stand darf er
neben der Fahrsoftware suchen.

**Grenzen dieser Messung:**

- **Das WLAN war diesmal schnell** (18 bis 23 Mbit/s). Zwanzig Minuten vorher waren es 1,2
  bis 5,5. Der Sucher musste nie weghören; dass er ein langsames WLAN aushält, ist nur
  nachgestellt. Er braucht etwa 4,6 Mbit/s, darunter findet er seltener.
- Die Tasse stand auf 1,30 m, ohne Maßband. Weiter weg gilt S-2.

**Außerdem:**

- **Netzprofil des Jetson: Vermutung aus Teil 2 widerlegt.** Ohne Kamera schickt die
  Fahrsoftware nur 0,1 Mbit/s in 18 Paketen je Sekunde, keine Stöße.
- **Wiederfinden:** Beide Starts „NICHT BEREIT“, Abstand zum zweitbesten Platz 1,06 bis 1,07
  (nötig 1,15), Wandtreffer 0,83 bis 0,84 (nötig 0,85), schlechter als in Teil 2. Mit der
  Kamera hat das nichts zu tun, aber S-3b und K-7 brauchen einen sicheren Standort. In K-7
  darf er sich dafür umsehen, ohne Antrieb nicht.
- **Not-Halt:** Beim ersten Start war er gedrückt, die Radsensoren schwiegen. Das Skript
  schnitt den Grund ab. Behoben: Es zeigt jetzt jeden Grund auf einer eigenen Zeile und
  fragt nach dem Not-Halt.

## 27.12.2026 (spät nachts): S-3a, Teil 2 – kein Bild geht mehr verloren, aber das WLAN ist zu langsam

**Ergebnis am Jetson** (Stand K-6x, ohne Antrieb, Bericht des lokalen Agenten):

| Frage | Ergebnis |
|---|---|
| Gehen neben der Fahrsoftware noch Bilder auf dem Jetson verloren? | **nein**, 0 verworfene Pakete in zehn Minuten; alle Fristen eingehalten, 56 °C |
| Findet der Sucher die Tasse? | **nicht zuverlässig**: gleich nach dem Start dreimal (1,54 bis 1,55 m), eine Minute später gar nicht |
| Warum nicht? | Die Tiefe kam bis zu 5,7 s zu spät. Der Sucher suchte nur in den letzten 2 s nach einem passenden Farbbild |

**Ursache, im Quelltext gelesen und nachgestellt:** Der Kameratreiber verschickt jedes
Bild in dem Faden, der die Kamera ausliest (`depthai-core` 2.31.1, `DataOutputQueue`).
Dauert das übers WLAN länger als der Bildabstand, stauen sich davor bis zu etwa 28
Bilder. `i_max_q_size` hilft dagegen nicht, diese Warteschlange liest hier niemand. Im
Bericht flossen 5,9 Mbit/s; 5 Tiefenbilder zu geschätzt 160 kB und 5 Farbbilder je
Sekunde bräuchten 8. Nachgestellt mit zwei getrennten Rechnern und einer Leitung mit 5,5 Mbit/s:
Farbe pünktlich, Tiefe nach 25 s 10 s zu spät, kein Fund mehr. Genau das Bild aus dem
Bericht.

**Behoben, alles in dieser Linie:**

- **Sucher** (`semantic_perception/zuhoeren.py`): Er hört nur zu, solange jemand nach
  etwas fragt. Kommen die Bilder mehr als 2 s später als am Anfang, hört er 2 s weg. Ohne
  Zuhörer verschickt der Treiber nichts, der Stau ist sofort leer. Die Uhren der Rechner
  dürfen verschieden gehen.
- Er hebt Farbbilder 10 s lang auf, bis die Tiefe da ist, wertet jedes Bild nur einmal
  aus und **fordert verlorene Pakete nach**. Vorher verdarb ein fehlendes Stück das ganze
  Bild.
- **Kameraprofil:** 2 statt 5 Tiefenbilder je Sekunde. Weniger können die Kameras laut
  Hersteller kaum (1,6 bis 2 je Sekunde).
- `ort_pruefen.py --dauer 300` zählt die Funde selbst. `bilder_zaehlen.py` ist entfernt:
  Es sah den Verzug nicht, der Einwand des Agenten war richtig.
- `last_messen.py` zeigt jetzt auch, wie viel über WLAN und Kabel geht.
- Alle neuen Schalter des Knotens stehen in der Vorgabe auf aus; der Dienst `amadeus-ki`
  verhält sich wie bisher.

| Nachgestellte Leitung | Funde je Minute vorher | jetzt |
|---|---|---|
| 5,5 Mbit/s | 0 | 60 |
| 5,5 Mbit/s, 0,5 % der Pakete verloren | – | 60 |
| 6 Mbit/s, 34 weitere Teilnehmer wie die Fahrsoftware | – | 39 |
| 6 Mbit/s, 1,5 % der Pakete verloren | 0 (schon mit dem neuen Zuhören) | 61 |
| 2 Mbit/s | 0 | 36 |
| 1 Mbit/s | – | 13, das genügt nicht |
| 15 s ganz weg | – | 3 s danach wieder da |

**Nicht geprüft:** echte Kamera mit 2 Tiefenbildern je Sekunde, echtes WLAN, echtes
Modell. Die Leitung war nachgestellt, der Knoten, DDS und die Werkzeuge waren echt.

**Außerdem:**

- **Standort:** Diesmal war auch die Mitte des Labors knapp nicht eindeutig (1,13 bis
  1,14, nötig 1,15; davor 1,205). Der Grund stand schon vor dem Start der Kamera da.
  Vermutung, nicht geprüft: Der Laser misst auf 70 cm Höhe und sah Stuhl oder Karton
  unter der Tasse. Für S-3b und K-7 zählt das, für Teil 3 nicht.
- **Offen, Netzprofil des Jetson:** Nennt es feste Gegenstellen und viele
  Teilnehmernummern, schickt jeder der rund 35 Teilnehmer alle 8 s je 120 kleine Pakete
  zur gegenseitigen Suche, in der Probe zusammen 1,6 MB. Das stört kurz. Teil 3 misst
  mit; ändern nur mit Christophers Ja, weil es auch die Fahrsoftware betrifft.

## 27.12.2026 (nachts): S-3a gemessen – Platz ist genug, aber die Bildweitergabe fiel aus

**Ergebnis am Jetson** (Stand K-6x, ohne Antrieb, Bericht des lokalen Agenten):

| Frage | Ergebnis |
|---|---|
| Darf die Kamera beim Fahren anbleiben, wenn sie nichts sendet? | **ja**: 0,01 Kerne mehr (erlaubt 0,5), alle Fristen eingehalten, 56 °C. Endgültig zeigt es erst eine Fahrt |
| Darf sie senden, während er steht und sucht? | **so noch nicht**: Rechenzeit und Fristen passen, aber die Bildweitergabe fiel bei 7 von 7 Starts aus |
| Stimmt der Maßstab 0,965? | **ja**: 5,9, 3,9 und 5,9 cm zu weit auf 2,81 m, Grenze 10 cm |

**Ursache des Ausfalls, in der Cloud nachgestellt:** `semantic_stream_relay` holt sich
die rohen Bilder über das Netz des Jetson. Ein Farbbild hat 691 kB, der Empfangspuffer
212 kB (`net.core.rmem_max`). Kommt der Empfänger nicht sofort dran, läuft er über, und
ein einziges verlorenes Paket verdirbt das ganze Bild.

| Weg | Puffer | neben 30 Teilnehmern | verworfene Pakete |
|---|---|---|---|
| Weitergabe (bisher) | 212 kB | 0,0 Paare je s | 2789 in 20 s |
| Weitergabe (bisher) | 4 MB | 2,0 je s, wie vorgesehen | 0 |
| **direkt vom Treiber (neu)** | 212 kB | **5,0 je s**, wie vorgesehen | **0** |

**Neuer Weg:** Der Kameratreiber verkleinert die Bilder selbst, mit
`compressed_image_transport`, das ihm beiliegt, und schickt sie direkt zum KI-Rechner,
nur wenn dort jemand zuhört. Farbe als JPEG (Güte 80 wie in S-1), Tiefe als 16-Bit-PNG.
Auf dem Jetson wird nichts gebaut oder installiert; nötig ist nur das Profil
[kamera/oak_sehen.yaml](kamera/oak_sehen.yaml). Am Knoten ist nichts geändert, seine
Parameterdatei nennt die neuen Themen. Der alte Weg besteht weiter (`amadeus-ki`,
`ki_erkundung/`); neben der Fahrsoftware hat er dasselbe Problem.

**Geprüft:** Profil mit dem echten Baustein in der Version des Jetson (2.5.5) und dem
nachgebauten Sendeteil des Treibers: Einstellungen wirken, Tiefe bitgenau, gesendet wird
nur bei Zuhörern. Auftrag im Wortlaut mit kleinem Puffer und Last: 4,9 Paare je s, Tasse
dreimal bei 2,19 m (wahr 2,20). 220 Tests in `ki_sehen/tests`. **Nicht geprüft:** echte
Kamera, WLAN mit rund 14 Mbit/s, die Fahrsoftware selbst.

**Außerdem gemeldet:**

- **Kreisel:** Einmal, 47 s nach Phase D, verband sich `hwt601_shadow_reader` neu
  (`raw_reconnected`). Das Fahrtor hielt an und gab nach 2 s wieder frei. Ursache
  unbekannt; Teil 2 zählt mit.
- **Standort:** In der Küche fand sich Amadeus bei vier Starts nie eindeutig (Abstand
  zum zweitbesten Platz 1,08 bis 1,11, nötig 1,15), in der Mitte des Labors sofort. Für
  die Suche: im Labor starten.
- **Ein Raumauftrag ohne Antrieb** endete nicht nach Sekunden, wie von mir
  angenommen, sondern lief bis zum Abbruch weiter. Für die Messung war das gut.
- **Fehler im Auftrag:** Die Kamera startet aus dem Release `we1-10e1858074e7-r1`, nicht
  aus `~/roboter_ws`, und über SSH fehlen die Netzangaben. In Teil 2 berichtigt; das
  Skript lehnt jetzt ab, wenn sie fehlen.

## 27.12.2026 (spät): S-3a freigegeben und auf den Stand am Roboter umgestellt

- **Entscheidung E-S12:** S-3a kommt vor K-7. Der Entwurf war auf K-7 geschrieben;
  jetzt gilt K-6x (`k6x.env`, Commit `45d8e82`). Alle benutzten Werkzeuge und Schalter
  gibt es dort, geprüft an genau diesem Commit.
- **Gefunden beim Nachlesen:** Mit `--weiterfahren` beendet der Missionsdienst einen
  Raumauftrag, sobald die Räder trotz Befehl stehen. Einmal antippen hätte für eine
  Messung über 90 s nicht gereicht. Darum schickt jetzt `werkzeuge/s3a_fahrsoftware.sh`
  laufend Raumaufträge; Christopher muss nichts antippen.
- **Sicherung:** Das Skript kennt kein `--antrieb`. Raumaufträge gehen nur mit
  `raumauftrag.py --ohne-antrieb` hinaus, und nur nach „BEREIT (ohne Antrieb)“; das
  Werkzeug lehnt ab, sobald ein Antrieb läuft oder jemand `/cmd_vel` empfängt.
- **Geprüft:** das Skript gegen einen nachgebauten Jetson-Ordner (starten, messen,
  Raumaufträge, beenden; ohne „BEREIT“ kein Auftrag). **Nicht geprüft:** wie lange ein
  Raumauftrag ohne Antrieb im Stand K-6x wirklich rechnet. Der Bericht nennt Anzahl und
  Dauer; der Vergleich von C mit B gilt auch, wenn sie kurz sind.

## 27.12.2026 (abends): S-2 ist bestanden (E-S11), S-3a vorbereitet

- **Entscheidung** (Christopher): „S-2 ist bestanden“, auf die Frage, ob S-2 mit der
  umgerechneten Entfernung als bestanden gelten soll. S-2n entfällt; der Maßstab wird
  in S-3a an einer Tasse nachgemessen.
- **Maßstab eingetragen:** `depth_scale: 0.000965` in
  `semantic_perception_s2_params.yaml`, ein Wert dieser Kamera.
- **Warum S-3a:** Laut Handkartierung lag die Last beim Fahren meist bei 13 bis 18 auf
  sechs Kernen, und das Fahrtor hält an, wenn eine Radmessung mehr als 0,18 s
  ausbleibt. Der Versuch misst vier Phasen von je 90 s. Ein Raumauftrag ohne Antrieb
  lässt die Software dabei rechnen wie in der Fahrt, ohne dass sich etwas bewegt (so
  schon in K-6b2 am 09.12.2026).
- **Im Quelltext des Treibers nachgesehen:** Hört niemand zu, veröffentlicht die OAK
  keine Bilder. Eine stille Kamera kostet also vermutlich wenig; gemessen ist es nicht.
- **Neu:** `werkzeuge/last_messen.py` (Kerne, Programme, Temperatur, längste Lücke je
  Meldung gegen die Fristen der Fahrsoftware; eine Datei, nur lesend) und
  `ort_pruefen.py --einmal MASS` (eine Tasse ohne Seite).
- **Geprüft:** beide Werkzeuge mit echtem ROS, dabei absichtliche Lücken von 0,4 s
  gefunden. **Nicht geprüft:** der Auftrag im Ganzen. Die Fahrsoftware läuft in dieser
  Umgebung nicht; ihre Befehle stammen wörtlich aus K-7.

## 27.12.2026 (nachmittags): S-2 gemessen – B3 knapp nicht erfüllt, Ursache bekannt

**Ergebnis am Roboter** (nur Kamera, kein Antrieb): 9 von 12 Tassen in der Grenze.
Bis 2,5 m passt es, bei 3 m sind es 10,5 bis 10,9 cm statt höchstens 10. Der
Sucher fand die Tasse an allen zwölf Stellen, je fünf gültige Erkennungen. Die neue
Kamera-Einstellung stimmt: Der Boden liegt laut Kamera 1,388 m tief, mit der alten
waren es 1,06 m (Maßband 1,34 m).

**Die Kamera misst 3,6 % zu weit.** Das sagen zwei unabhängige Messungen: ihre
Höhe über dem Boden und die Entfernung der Tassen. Rechnet man alle Tiefen mit dem
Maßstab aus der Höhe um (1,34 / 1,388 = 0,965, vor den Tassen gemessen), liegen
**12 von 12 in der Grenze, größte Abweichung 3,1 cm**. Das ist nachgerechnet, nicht
neu gemessen. Der Maßstab ist ein Wert je Kamera, kein Wert dieser Wohnung;
`neigung_messen.py` nennt ihn jetzt, der Sucher nimmt ihn als `depth_scale`.

**Offen: 1° in der Neigung.** Der Boden sagte vor den Tassen 18,0°. Aus der Höhe
der Tasse im Farbbild und dem Maßband folgen an allen vier Plätzen übereinstimmend
16,9° (16,3 bis 17,5°, je nach Höhe der Tasse), ganz ohne Tiefe. Darum schien die
Tasse mit dem Abstand zu sinken.

**Berichtigt am selben Tag nach Christophers Einwand:** Er hat die Kamera mit der
Wasserwaage des iPhones auf 19° gestellt und fixiert. 19, 18 und 17° liegen
innerhalb dessen, was die drei Messungen hergeben: Die Wasserwaage zeigt ganze Grad
und misst am Gehäuse, nicht an der Linse. Und die Bodenmessung ist an dieser Kamera
unsicherer als zuerst angenommen: Ist die Tiefe über das Bild nur um 1 bis 3 %
verzogen, kommt ein Unterschied von 1,1° in 3 bis 22 % der erfundenen Zimmer vor.
Eine verstellte Kamera oder ein Versatz zwischen Farb- und Tiefenbild ist damit
nicht belegt. Zum Hinfahren macht 1° etwa 1 cm aus, in der Höhe 1,7 cm je Meter;
beim Greifen misst später die Armkamera aus der Nähe.

**Höhen** (Maßband, Christopher): Laser 70,5 cm, das bestätigt die 0,705 m vom
10.11.2026. Beim gemessenen Tisch trifft er den Rahmen unter der Platte, 1,6 cm
hinter der Kante. Das gilt nur für Tische mit so einem Rahmen (KONZEPT 7).

**Nebenbei gemeldet:** `amadeus-ki` stürzt seit mindestens dem 20.12.2026 in einer
Schleife ab, vermutlich wegen des Netzwerkprofils für die Kabelkarte. Heute
braucht ihn niemand; er wird beim Umstellen auf llmdet mit gerichtet.

**Geprüft:** S-2n im Wortlaut mit nachgestelltem Jetson, dessen Kamera 3,6 % zu weit
misst und 16,9° geneigt ist: gemessen 16,88° und Maßstab 0,967, danach 6 von 6 Tassen
in der Grenze, höchstens 1,5 cm daneben (Modell dabei ersetzt). 200 Tests in
`ki_sehen/tests`. An Knoten und Fahrsoftware ist nichts geändert.

## 27.12.2026: Erster Anlauf von S-2 – Tiefe und Farbe kamen aus verschiedener Sicht

**Befund am Roboter** (Bericht des lokalen Agenten, nur Kamera, kein Antrieb):
Dreimal „Kein Boden erkannt“. Die größte Ebene lag 1,06 m unter der Kamera, das
Maßband sagt 1,34 m. Der Agent hielt an und fand die Spur: Das Tiefenbild trägt
den Rahmen `oak_right_camera_optical_frame` (f = 392), die Kenndaten der
Bildweitergabe gehören zu `oak_rgb_camera_optical_frame` (f = 513).

**Ursache, im Quelltext des Treibers 2.12.2 belegt:** `stereo.i_board_socket_id`
bestimmt, aus wessen Sicht die OAK die Tiefe rechnet: 0 Farbkamera, 2 rechte
Seitenkamera. Ohne die Zeile gilt 0. Unsere beiden Kameraprofile haben die 2 seit
Juli 2026 aus der Vorlage `pcl.yaml` des Treibers, obwohl der Kommentar daneben
„deckungsgleich zu RGB“ sagt. Nachgerechnet kommen mit der falschen Brennweite
1,07 m heraus, mit der richtigen 1,37 m.

**Was es angerichtet hätte:** Der Sucher liest die Tiefe an der Stelle, an der er
die Tasse im Farbbild sieht. In der Rechnung wären nur 3 von 12 Tassen in der
Grenze gewesen, auf 3 m bis 2 m daneben.

**Geändert, nur in dieser Linie:**

- Auftrag S-2: Die Kamera bekommt ein eigenes Profil neben dem Log, eine Kopie mit
  genau einer anderen Zeile (0 statt 2).
- `neigung_messen.py` und der Knoten brechen ab, wenn Tiefe und Kenndaten aus
  verschiedener Sicht kommen.
- Der Boden wird an seiner Höhe erkannt (Maßband ±10 cm) und daran, dass nichts
  darunter liegt. Die alte Regel „mindestens die Hälfte der Punkte“ war für
  möblierte Räume zu streng; der Agent maß 42 %.
- Der Rollwinkel (am Roboter grob 2°) wird mit `cam_roll` ausgeglichen.
- Bei Lücken im WLAN wartet die Messseite bis 30 s statt 15.

**Geprüft:** 199 Tests in `ki_sehen/tests`, 51 des Knotens mit echtem ROS. In 720
erfundenen Zimmern liegen Neigung und Rollwinkel höchstens 0,9° daneben. Der
Auftrag im Wortlaut mit nachgestelltem Jetson: Mit dem alten Profil bricht das
Werkzeug ab, mit dem neuen misst es 18,19° (wahr 18,20°) und 1,99° Rollen (wahr
2,00°); alle 12 Tassen liegen höchstens 1,7 cm daneben, obwohl die Hälfte der
Bilder verloren ging (0,75 je Sekunde, Pausen bis 5 s).

**Nicht geprüft:** die neue Einstellung an der echten Kamera. Der Beweis ist
einfach: Liegt der Boden dann etwa 1,34 m unter der Kamera, stimmt sie.

**Wen es noch betrifft:** RTAB-Map (`slam.launch.py`) legt dieselbe Tiefe auf das
Farbbild, die alten Kamera-Karten sind also mit verschobener Tiefe entstanden; wie
viel das ausmacht, ist nicht gemessen. Nicht betroffen: K-7 und die Raumfahrt (sie
starten die OAK nicht) und die Punktwolke `/oak/points` (sie nimmt die passenden
Kenndaten). An der Fahrsoftware ist nichts geändert.

## 26.12.2026 (abends): P-1 ist gemessen, Planer und Sucher passen zusammen

Christopher hat den Bericht zu P-1 hier hochgeladen; ausgewertet wird er in der
Linie `ki_auftraege/`. Für diese Linie zählt daraus nur der Speicher (B5): Das
empfohlene Modell `qwen3.5:9b` belegt 5,6 GB auf der Karte (bisher mit 7,6 GB
angesetzt). Mit dem Sucher llmdet base (2,44 GB, S-1) sind das rund 8 GB,
erlaubt sind 20 GB. Gleichzeitig gelaufen sind beide noch nicht.

## 26.12.2026: S-2 bleibt bei der Umgebung aus S-1

- **Auf Jetson und KI-Rechner ist alles noch da** (Christopher): „Die lokalen
  Dateien sind alle noch vorhanden“. Am selben Vormittag war S-2 auf leere
  Rechner umgeschrieben worden; das war ein Missverständnis und ist
  zurückgenommen. S-2 installiert nichts.
- **Auf Vorrat geblieben:** [umgebung/EINRICHTEN.md](umgebung/EINRICHTEN.md),
  falls einer der Rechner einmal neu aufgesetzt werden muss. Alle Fassungen sind
  festgelegt, `torch` 2.13.0 und `transformers` 5.27.1 wie in S-1. Bisher stand
  das nirgends: `transformers` war in S-1 von Hand dazugekommen. Geprobt mit zwei
  nachgestellten leeren Rechnern, alle Befehle im Wortlaut; nicht geprüft mit
  Grafikkarte, echter Kamera, WLAN und Ubuntu 22.04.
- **Dabei gefunden:** `robot_bringup` lässt sich auf einem leeren Rechner mit
  `--packages-select` nicht bauen, weil colcon dann alle übrigen Pakete des
  Roboters verlangt; mit `--base-paths` geht es.
- Am Code von S-2 und am Roboter ist nichts geändert.

## 26.12.2026: Drei offene Aufträge abgeglichen, Plan für beide Roboter

- **K-7** ist seit dem 25.12. auf dem Jetson beauftragt, **P-1** auf dem
  KI-Rechner. Der Auftrag S-2 nennt jetzt beide.
- **Plan für beide Roboter:** Nach S-2 und P-1 bekommt der gemeinsame Teil ein
  eigenes Repository (KONZEPT 14). Bis dahin bleibt alles hier.
- Die Hauptlinie (`abe7c8e8`) ist in diesen Zweig geholt, nur Unterlagen.
- Am Code und am Roboter ist nichts geändert. Ein Bericht zu S-2 liegt noch
  nicht vor.

## 24.12.2026 (spät): S-2 freigegeben und mit echtem ROS durchgespielt

S-2 lief bis dahin nie mit echtem ROS. Darum wurde der Auftrag vor dem Termin
Schritt für Schritt abgearbeitet, mit derselben ROS-Fassung wie auf dem
KI-Rechner (RoboStack Humble, Python 3.12). Echt waren Bau, Tests,
Bildweitergabe, Knoten, Werkzeuge und die Messseite in einem Handy-Browser.
Nachgestellt waren Kamera und Szene (`probe/`).

**Ergebnis:**

- Neigung: 20,56° gemessen, 20,60° wahr, bei eingetragenen 18,94°.
- Ort: 12 von 12 Tassen in der Grenze, größte Abweichung 2,0 cm, Amadeus dabei
  6° bis 12° schräg. Dafür war das Modell ersetzt, weil es ohne Grafikkarte bis
  zu einer Minute je Bild braucht.
- Einmal mit dem echten llmdet base durch die ganze Kette: 1,49 m gemessen,
  1,50 m wahr.

**Gefunden und behoben:**

1. Der Sucher ließ sich nicht beenden: `ros2 run` gibt `kill -INT` nicht weiter.
   Er wäre unbemerkt weitergelaufen und hätte die Grafikkarte belegt. Jetzt
   startet der Auftrag das Programm direkt.
2. Der Bau scheiterte mit „Could NOT find Python“, sobald auf dem Rechner noch
   andere Python-Fassungen liegen. Der Auftrag nennt jetzt die richtige.
3. Die Statuszeile der Kamera wurde abgeschnitten (`--full-length` fehlte).
4. Die Werkzeuge mit ROS endeten bei Strg+C mit einer Fehlermeldung
   (`sehen/ros.py`).
5. Auf dem Handy stand der lange Bericht zwischen Live-Bild und Messknopf. Jetzt
   steht er ganz unten.

**Geprüft:** alle 182 Tests in `ki_sehen/tests`, die 26 des Knotens auch mit
echtem ROS.

**Nicht geprüft:** echte Kamera, echte Grafikkarte, WLAN. Am Roboter ist nichts
geändert.

## 24.12.2026: Auch für HomeMY, Aufteilung geklärt, Auswertung S-2 berichtigt

- **Zwei Roboter (E-S10):** Finden und Anfahren soll auch für HomeMY gelten.
  Was gemeinsam ist und was je Roboter eigen bleibt: KONZEPT 14.
- **Aufteilung:** mit der Session „KI-Integration“ abgesprochen, samt
  Schnittstelle „suche“: KONZEPT 15. Dort liegt nichts Angefangenes. Ob der
  Agent am KI-Rechner Teile von S-2 begonnen hat, ist nicht bekannt.
- **Fehler in der Auswertung von S-2 behoben** (`sehen/ort.py`), bevor der
  Test läuft. Der Bericht hätte bei falsch angegebener Neigung „Lage der
  Gehäusefront“ genannt und bei falschem Maßstab der Tiefe „falsche Neigung“.
  Nachgerechnet: Eine falsche Neigung verschiebt eine Tasse auf Tischhöhe
  waagerecht nur um etwa 1 cm je Grad, überall gleich; ihre Höhe ändert sich
  dagegen mit dem Abstand (1,7 cm je Grad und Meter). Der Bericht nennt jetzt
  die Höhe je Standplatz und ab etwa 1,7° die Neigung als Ursache, mit
  ungefährer Größe und Richtung. Die Grenzen von B3 sind unverändert.
- **Folge:** B3 allein belegt die Neigung nicht. Sogar 5° Fehler nach einer
  Seite hielten in der Rechnung alle Grenzen ein. Für das Hinfahren ist das
  unkritisch, für die Höhe eines Gegenstands nicht.
- **Auftrag S-2:** holt jetzt diesen Zweig und fragt zusätzlich nach drei
  Höhen (Tischplatte oben und unten, Laser). Neu gebaut werden muss nichts,
  die beiden Pakete sind gleich wie auf `claude/ki-sehen-s2`.
- **Geprüft:** alle 178 Tests in `ki_sehen/tests`, darunter drei neue zur
  Neigung, und die 26 Tests der S-2-Teile des Knotens (ROS nachgebaut);
  dazu eine Rechnung mit einer nachgestellten Tasse im Bild 640 × 360: Bei
  richtiger Neigung und fehlerfreier Tiefe liegt der Ort auf 1,5 bis 3 m
  unter 0,5 cm daneben, die Grenzen von B3 sind also erreichbar.
- **Nicht geprüft:** weiter kein Lauf mit echtem ROS, echter Kamera oder
  Grafikkarte. Am Roboter ist nichts geändert.

## 21.12.2026: S-2 gebaut – Sucher im Knoten, Neigung, Ort gegen Maßband

Auftrag des Projektinhabers im Gespräch: „S-2 bauen“. Branch
`claude/ki-sehen-s2`, auf `041295f`.

**Knoten `semantic_perception`:**

- Neues Backend `grounding`: llmdet base über `transformers`, ein Lauf je
  Bild für alle 14 Suchwörter, Schwelle 0,34, genau wie in S-1 gemessen.
  Die Anbindung gibt auf einem echten Bild dieselben Treffer wie das
  Vergleichswerkzeug aus S-1 (geprüft mit llmdet tiny, ohne Grafikkarte).
- Wortgruppen je Klasse (`Tasse` = `cup|mug`, `Dose` = `can|tin can`).
- Tiefe über die Fläche: 25-%-Perzentil im inneren Teil des Rahmens statt
  des Mittelpunkts (`depth_mode: flaeche`). Die Vorgabe bleibt `mitte`.
- Eigene Parameterdatei `semantic_perception_s2_params.yaml` für eine zweite
  Instanz `ki_sehen_sucher`: Dienst `/ki_sehen/get_object_pose`, Ort in
  `base_link`, kein Katalog, Speicher ohne Verfall. Die Pose trägt die Zeit
  der Erkennung; den Raum gibt es erst mit Karte (S-3).
- Die Datei des Dienstes `amadeus-ki` ist unverändert.

**Werkzeuge:** `neigung_messen.py` (Boden im Tiefenbild: Neigung,
Rollwinkel, Kamerahöhe; nennt das Startargument `cam_pitch:=…`) und
`ort_pruefen.py` mit Seite (4 Standplätze von etwa 1,5 bis 3 m, je 3
Tassen, Median aus mindestens 3 frischen Erkennungen je Tasse, Bericht mit
Hinweisen auf Neigung, Versatz und Bildwinkel).

Nachgebessert am selben Tag auf Christophers Einwand („wie soll ich aufs
Grad genau ausrichten? das ist leider ziemlich unrealistisch“): Die erste
Fassung verlangte, Amadeus genau zur Mittellinie auszurichten (1° schief
sind 5 cm auf 3 m). Jetzt zählt je Standplatz nur ein Maß auf dem Boden und
drei Marken an der Tischkante im Abstand von 30 cm; Schrägstand und Richtung
schätzt das Werkzeug aus den Tassen. Nicht mehr prüfbar ist damit ein fester
seitlicher Drehfehler der Kamera.

**Geprüft:** 175 Tests in `ki_sehen/tests` (Python 3.11 und 3.13, auch wie
auf dem KI-Rechner), 26 Tests der S-2-Teile des Knotens (ROS nachgebaut),
alle Tests des Pakets bis auf den schon vorher fehlenden `cv_bridge` hier.
Die Neigung trifft auf erfundenen Tiefenbildern 4°, 19° und 25° auf 0,1°
genau, auch mit Wand im Bild. Bei der Ortsprüfung kostet Schrägstand bis 15°
nichts, ein Entfernungsfehler bleibt voll sichtbar. Die Seite lief in
Chromium mit nachgestelltem Sucher (Maß eintippen, drei Marken, nächster
Standplatz).

**Nicht geprüft:** kein Lauf mit echtem ROS, echter Kamera oder Grafikkarte;
die Knotentests mit echtem ROS führt der Agent nach dem Bau aus (Schritt 1
in AUFTRAG_S2.md).

## 21.12.2026: S-1 abgeschlossen – llmdet base wird der Sucher

Der lokale Agent hat auf `86c393e` mit dem Werkzeug selbst ausgewertet, ohne
Modelllauf (Bericht auf dem KI-Rechner, `~/amadeus_bilder/s1_grau_glas_86c393e.log`).
Die Zahlen aus seinem Skript sind damit bestätigt.

| Regeln | llmdet base | gdino tiny | yoloe-26l | Ergebnis des Werkzeugs |
|---|---|---|---|---|
| `--grau Glas` (gilt, E-S9) | Schwelle 0,34: nah 66/69 (96 %), fern 76/82 (93 %), B2 1 von 65, 0,190 s, 2,44 GB | nah 96 %, fern 88 % | nah 94 %, fern 85 % | llmdet base erfüllt allein alle Kriterien |
| `--eine-klasse-je-ort` | nah 0 %, fern 0 % (Schwelle 0,80) | nah 39 %, fern 4 % | nah 0 %, fern 0 % | kein Modell |
| beide Regeln | nah 94 %, fern 88 % | nah 96 %, fern 88 % | nah 94 %, fern 85 % | kein Modell (B1 fern) |

**Was daraus folgt:**

- **Sucher:** llmdet base allein, ohne eigenen Prüfer. 0,19 s je Bild
  reichen für die Weitergabe mit 2 Bildern je Sekunde. Grafikspeicher mit
  Planer etwa 10 GB.
- **Die Modelle halten Glas und Tasse nicht auseinander,** auch wenn man sie
  zwingt, sich je Ort für eine Klasse zu entscheiden. Mit dieser Regel wird
  es eher schlechter (bei llmdet fern 88 statt 93 %), sie wird nicht
  verwendet. Im Betrieb wird Amadeus also gelegentlich ein Glas als Tasse
  melden; Christopher bestätigt jeden Fund mit Bild in der App (E-S4, E-S9).
- **Die Schwelle 0,34 gilt nur für diese Wortliste** (cup, mug, bottle,
  drinking glass, bowl, remote control, apple, knife, fork, plate, lamp,
  spoon, can, tin can). Der Knoten `semantic_perception` arbeitet heute mit
  fünf Suchwörtern; in S-2 übernimmt er die 14.
- Grenzen der Messung: ein Bildsatz aus einer Wohnung, ein Tisch, 184 Fotos.
  Neue Räume oder Gegenstände brauchen einen eigenen Bildsatz.

## 21.12.2026: Entscheidung E-S9 – Glas ist kein Fehler

Christopher am 21.12.2026: „Glas ist kein Fehler“. Ein als Tasse erkanntes
Glas zählt in S-1 weder als Fund noch als Fehler (`--grau Glas`). Begründung
im Gespräch: Jeder Fund wird mit Bild in der App bestätigt (E-S4); fährt
Amadeus zu einem Glas, lehnt Christopher ab. Mit dieser Regel erfüllte im
Skript des Agenten llmdet base allein alle Kriterien (Abschnitt unten). Die
Befehle in README und AUFTRAG enthalten jetzt `--grau Glas`.

## 21.12.2026: Nachprüfung der Beschriftung – die Modelle halten Gläser für Tassen

Christopher hat die genannten Fotos nachgeprüft: Die 6 Fotos mit Rahmen
„Glas“ zeigen Wassergläser und sind richtig beschriftet, eines zeigt einen
Kochtopf, die übrigen eine Küche ohne Tassen und Gläser. Ein paar Rahmen hat
er ergänzt: 151 statt 148 Tassen (nah 69, fern 82).

**Streng gezählt** (jeder Tassen-Treffer außerhalb eines Tassen-Rahmens ist
falsch) ändert sich fast nichts: Kein Modell erfüllt B1.

**Der Grund sind die Gläser.** Der lokale Agent hat zusätzlich mit einem
eigenen Skript ausgewertet, in dem Tassen-Treffer auf einem Glas-Rahmen
weder als Fund noch als Fehler zählen (95 solche Treffer in 7 Läufen, 13
Fotos). Dann:

| Modell | Schwelle | nah | fern | B2 | Zeit je Bild |
|---|---|---|---|---|---|
| llmdet base allein | 0,34 | 66/69 (96 %) | 76/82 (93 %) | 1 von 65 | 0,190 s |
| gdino tiny allein | 0,39 | 66/69 (96 %) | 72/82 (88 %) | 1 von 65 | 0,151 s |
| yoloe-26l + gdino tiny | 0,05 / 0,05 | 65/69 (94 %) | 71/82 (87 %) | 1 von 65 | 0,111 s |
| yoloe-26l allein | 0,12 | 65/69 (94 %) | 70/82 (85 %) | 1 von 65 | 0,009 s |
| yoloworld s allein (heute) | 0,29 | 61/69 (88 %) | 47/82 (57 %) | 0 von 65 | 0,004 s |

llmdet base erfüllt so allein B1, B2, B4 und B5, auch die Zeitgrenze des
Suchers (0,5 s). Das Ergebnis des Werkzeugs nannte ihn trotzdem nicht, weil
es nur Sucher und Paare ansah; behoben. Streng gezählt fand llmdet nichts:
Seine Glas-Treffer liegen bei 0,8 und mehr.

**Daraus folgt:** Die Modelle finden die Tassen, auch auf 3,5 m. Was streng
scheitert, ist die Unterscheidung von Tasse und Glas. Ob das ein Fehler ist,
ist eine Entscheidung (E-S9, KONZEPT 10).

**Gebaut:**

- `vergleichen.py --grau KLASSE`: Tassen-Treffer auf Rahmen dieser Klasse
  zählen weder als Fund noch als Fehler. Ersetzt das eigene Skript des
  Agenten.
- `vergleichen.py --eine-klasse-je-ort`: Je Ort zählt nur der stärkste
  Treffer, gleich welcher Klasse. Meldet ein Modell an einem Glas
  „drinking glass“ stärker als „cup“, zählt dort keine Tasse. Das prüft, ob
  die Modelle Glas und Tasse auseinanderhalten können, wenn man sie lässt.
- Der Bericht nennt die angewandten Regeln. Das Ergebnis nennt einen Prüfer,
  der allein alle Kriterien und die Zeitgrenze des Suchers erfüllt.
- Beide Regeln wirken nur auf die Zählung; die gespeicherten Läufe bleiben
  roh, eine neue Auswertung dauert Sekunden.

**Am Rand:** B2 zählt nur Fotos ohne Tasse. Falsche Treffer in Fotos mit
Tasse (etwa ein Glas daneben) stehen im Bericht als „dazu … falsche
Treffer“; bei llmdet base mit Glas als Grauklasse ist es einer.

## 21.12.2026: Erster Lauf S-1 auf dem KI-Rechner

Der lokale Agent hat auf dem KI-Rechner (RTX 3090) mit Christophers Fotos
verglichen. Fotos, Beschriftung, Läufe und Ergebnisdatei liegen nur dort
unter `~/amadeus_bilder/`; hier stehen nur Zahlen.

**Bildsatz:** 184 Fotos der Mastkamera, 640 × 360, alle beschriftet. 119 mit
Tasse (je Platz 1 m bis 3,5 m 19 bis 21 Fotos), 65 ohne; 148 Rahmen um
Tassen (nah 68, fern 80). Die Wortliste wurde auf 14 Suchwörter erweitert
(dazu apple, knife, fork, plate, lamp, spoon, can, tin can).

| Modell | Schwelle für B2 | nah | fern | bei 0,35: nah / fern / Fotos ohne Tasse mit Treffer | Zeit je Bild | Speicher |
|---|---|---|---|---|---|---|
| yoloworld s (heute) | 0,91 | 4/68 | 0/80 | 88 % / 50 % / 6 von 65 | 0,004 s | 0,73 GB |
| yoloworld l | 0,89 | 35/68 | 10/80 | 97 % / 66 % / 10 von 65 | 0,009 s | 0,91 GB |
| yoloe-26s | 0,92 | 0/68 | 0/80 | 66 % / 44 % / 7 von 65 | 0,005 s | 0,32 GB |
| yoloe-26l | 0,94 | 0/68 | 0/80 | 94 % / 82 % / 6 von 65 | 0,009 s | 0,30 GB |
| gdino tiny (Prüfer) | 0,62 | 27/68 | 3/80 | – | 0,151 s | 2,35 GB |
| gdino base (Prüfer) | 0,40 | 50/68 | 19/80 | – | 0,198 s | 2,44 GB |
| llmdet base (Prüfer) | 0,80 | 0/68 | 0/80 | – | 0,190 s | 2,44 GB |

Bestes Paar: yoloe-26l + gdino base (Schwellen 0,60 und 0,40): nah 49/68
(72 %), fern 19/80 (24 %), 0 von 65 Fotos ohne Tasse mit Treffer, im Schnitt
0,127 s je Bild, 10,3 GB mit Planer. Kein Sucher und kein Paar erfüllt B1.
B2, B4 und B5 sind erfüllt.

**Befunde:**

- **B2 ist das Nadelöhr, nicht die Modelle.** Bei der Schwelle von heute
  (0,35) findet yoloe-26l 94 % nah und 82 % fern. 6 von 65 Fotos ohne Tasse
  haben dann einen Treffer. Damit höchstens eines übrig bleibt, muss die
  Schwelle auf 0,94; dann findet es nichts mehr. Alle Modelle brauchen
  Schwellen um 0,9. Es gibt also wenige Fotos ohne eingezeichnete Tasse, in
  denen alle Modelle sehr sicher eine Tasse sehen.
- **Verdacht: Beschriftungsfehler.** Auf der Beschriftungsseite blieb die
  zuletzt gewählte Art stehen; neue Rahmen bekamen unbemerkt einen falschen
  Namen (34 Fotos wurden nachkorrigiert). Eine als „Schüssel“ eingezeichnete
  Tasse zählt als Foto ohne Tasse, und jeder richtige Treffer darauf als
  falsch. Behoben: Jedes Foto beginnt wieder mit „Tasse“. Neu:
  `--nachpruefen N` nennt die verdächtigen Fotos, die Seite springt mit „Zu
  Foto“ dorthin.
- **Fern ist schwer.** Auf 3 und 3,5 m findet selbst das beste Paar 7 von 23
  und 1 von 29 Tassen. Ob das an der Bildgröße liegt, zeigt sich erst nach
  der Bereinigung.
- **llmdet base findet allein nichts.** Ob Modell oder Anbindung, ist
  offen; erst nach der Bereinigung ansehen.
- Zeit und Speicher sind kein Problem: Alle Sucher unter 0,01 s, alle Prüfer
  unter 0,2 s je Bild, jedes Paar mit Planer unter 11 GB.

**Am Rand:** In der Server-Umgebung fehlte `pip`; der Agent hat es mit
`ensurepip` nachgerüstet und `transformers` 5.27.1 installiert (numpy und
torch unverändert). Das Netzwerkprofil des Servers nennt die Kabelkarte
`enp4s0`, der KI-Rechner hängt im WLAN (`wlo1`); der Dienst `amadeus-ki`
stand auf „activating“ und ist nicht angefasst. Offen, vor S-2 zu klären.

## 20.12.2026: Zweiter Befund vom KI-Rechner behoben (torch nur einmal ladbar)

Nach `1a0457d` meldete der lokale Agent auf dem KI-Rechner: 1 von 115 Tests
bricht ab (`test_modelle.Ultralytics.test_yoloworld_wie_im_knoten`,
`SystemError: … bad call flags` beim `import torch`). Einzeln lief der Test
durch. Seine Erklärung stimmte und ist hier nachgestellt:

- `torch` lässt sich in einem Prozess nur einmal laden. Ein Test
  (`Transformers.test_bibliothek_fehlt`) lud das echte `torch`, während die
  Modulliste mit `mock.patch.dict` ausgetauscht war. Beim Zurücksetzen fiel
  `torch` wieder heraus, und jedes weitere Laden scheiterte. Hier meldete
  torch 2.16 das als ImportError, den der Code abfing; torch 2.13 mit CUDA
  auf dem KI-Rechner meldet SystemError.
- Behoben im Code: Die Mess- und Wartefunktionen laden `torch` nie selbst,
  sie fragen nur ein schon geladenes (`sys.modules`).
- Behoben in den Tests: `module_ersetzen` in `tests/hilfe.py` tauscht nur
  die genannten Module und lässt alles andere geladen. Ein Test verbietet
  `mock.patch.dict` auf der Modulliste; `test_hilfe.py` prüft die Hilfe mit
  einem Paket, das sich nur einmal laden lässt.
- Neuer CI-Schritt „wie auf dem KI-Rechner“ mit nachgestelltem torch
  (`tests/umgebungen/ki_rechner`): Grafikkarte da, zweites Laden SystemError.

**Geprüft:** 121 Tests grün ohne Grafikkarte, mit nachgestellter Grafikkarte,
mit torch nur einmal ladbar, mit langsam ladendem torch, mit echtem torch
2.16 (CPU), mit Python 3.11, 3.12 und 3.13.

## 20.12.2026: Befund vom KI-Rechner behoben (Tests mit Grafikkarte)

Der lokale Agent hat Schritt 1 des Auftrags ausgeführt und wie vorgesehen
angehalten: Auf dem KI-Rechner (RTX 3090) schlugen 2 von 110 Tests fehl, im
ersten Lauf 3. Hier mit nachgestellter Grafikkarte genauso nachgestellt.

- `test_ein_bild_darf_scheitern` und `test_paar_rettet_einen_sucher_der_erfindet`:
  Mit Grafikkarte maß `vergleichen.py` auch bei der Attrappe Grafikspeicher
  (0 MiB), und B5 galt als gemessen. Das war ein Fehler im Werkzeug, nicht
  nur im Test: Ein Modell ohne Grafikkarte hätte den Speicher eines anderen
  Modells im selben Prozess bekommen können. Jetzt misst es Speicher nur bei
  Modellen auf der Grafikkarte (`nutzt_grafikkarte`).
- `test_zeit_wird_gemessen` (nur im ersten Lauf): Die Zeitmessung lud `torch`
  beim ersten Bild selbst. Das erste Laden dauert auf dem KI-Rechner
  Sekunden und landete in der Zeit. Jetzt fragt sie nur ein schon geladenes
  `torch` und wartet nur bei Modellen auf der Grafikkarte.
- Die Fototests warten nicht mehr auf ein einzelnes, zeitlich gestelltes
  Bild, sondern auf eine laufend sendende Kamera-Attrappe. Unter Last hier
  nie fehlgeschlagen, aber auf einem langsamen Rechner möglich.
- Neue Tests mit nachgestellter Grafikkarte, damit der Fall auch ohne
  RTX 3090 geprüft wird. `AUFTRAG.md`: Passwort für den Jetson tippt
  Christopher selbst; kein `scp` nötig; nach Schritt 1 folgt Schritt 2.

**Geprüft:** 115 Tests grün ohne Grafikkarte, mit nachgestellter Grafikkarte
und mit einem absichtlich langsam ladenden `torch`.

## 20.12.2026: Aufnahmeseite mit Live-Bild und Auftrag für den lokalen Agenten

Christopher bat am 20.12.2026 um einen Ablauf, bei dem er „immer nur klicken
und bestätigen“ muss, mit einem Sichtfenster der Kamera während der ganzen
Zeit.

**Gebaut:**

- `aufnehmen.py` startet jetzt ohne weitere Angabe eine Seite (Port 8771):
  Live-Bild aus der Bildweitergabe mit Raster und Rahmen, Fotoplan
  (1 bis 3,5 m je 20 Fotos, 60 ohne Tasse), Hinweis fürs nächste Foto,
  großer Knopf mit Selbstauslöser, „Letztes Foto löschen“. Gespeichert wird
  das erste Bild nach dem Countdown. Fotos in falscher Größe (Vorgabe
  640 × 360) und doppelte Bilder werden abgelehnt. `--stand` zeigt den
  Fortschritt als Text, `--terminal` ist der alte Ablauf.
- `sehen/seite.py`: gemeinsame Teile beider Seiten (Schlüssel, Antworten).
- `AUFTRAG.md`: Auftrag für den lokalen KI-Agenten. Er richtet Arbeitskopie,
  Kamera und Seiten ein, gibt Christopher die Links und berichtet am Ende.
  Er sieht keine Fotos an.

**Geprüft:** 110 Tests grün. Seite im Browser mit nachgestellter Kamera auf
Handygröße durchgespielt: Live-Bild, Countdown, Speichern, Platzwechsel,
Löschen, Sperre bei 320 × 180, ohne Schlüssel 403.

**Nicht geprüft:** mit ROS und echter Kamera; der Auftrag ist noch nie
gelaufen.

## 17.12.2026: Werkzeuge für S-1 gebaut

Auftrag des Projektinhabers im Gespräch: „Bereite S-1 vor und ich
bestätige, dass wir die OAK auf einen festen Winkel fixieren.“ Davor am
selben Tag die Entscheidungen E-S1 bis E-S5 (KONZEPT 10).

**Gebaut** (Branch `claude/ki-sehen-s1`, abgezweigt von
`claude/ki-auftraege` auf `c6d5758`):

- `sehen/bildsatz.py`: Bildsatz als Ordner mit Fotos und `bildsatz.json`
  (Wortliste deutsch → englisch, je Foto Rahmen, Entfernung, geprüft).
  Erste Wortliste: Tasse („cup“, „mug“) als Ziel; Flasche, Glas, Schüssel,
  Fernbedienung als Beiwörter. Schreiben ins Repository wird abgelehnt.
- `sehen/treffer.py`: Zuordnung über die Überdeckung der Rahmen, Kriterien
  B1 und B2, Suche der kleinsten Schwelle, die B2 einhält, Paar aus Sucher
  und Prüfer, Zeit.
- `sehen/modelle.py`: YOLO-World und YOLOE (ultralytics), Grounding DINO
  und LLMDet (transformers), dazu eine Attrappe für Tests. Zeit und
  Grafikspeicher je Modell.
- `werkzeuge/vergleichen.py`: Lauf, Ablage, Bericht, Ergebnis als JSON.
  Rückgabewert 0 nur, wenn ein Sucher oder ein Paar die Kriterien belegt
  erfüllt (B1 für nah und fern, B2 mit mindestens 50 Fotos ohne Tasse).
- `werkzeuge/beschriften.py` mit `beschriften.html`: Rahmen im Browser
  ziehen; nur mit Schlüssel, nur Bilder aus dem Bildsatz.
- `werkzeuge/aufnehmen.py`: speichert das JPEG der Bildweitergabe
  (`/oak/semantic/rgb/compressed`).
- `beispiel/`: zwölf erfundene Bilder.

**Geprüft:**

- 90 Tests grün mit Python 3.11, 3.12 und 3.13, ohne Grafikkarte, Netz und
  ROS. Die Aufrufe von ultralytics und transformers sind darin nachgebaut.
- Echte Modelle ohne Grafikkarte auf drei Probebildern aus dem Netz (keine
  Wohnung): `yolov8s-worldv2.pt`, `yoloe-11s-seg.pt`, `yoloe-26s-seg.pt`,
  Grounding DINO tiny und LLMDet tiny fanden die zwei Fernbedienungen im
  Bild. Die ganze Kette mit Ablage, Paaren und Bericht lief damit durch.
  Fassungen dabei: ultralytics 8.4.244, transformers 5.27.1, torch 2.16.0.
- Die Beschriftungsseite im Browser: Rahmen ziehen, entfernen, speichern,
  Foto ohne Gegenstand; ohne Schlüssel 403.
- Dabei gefunden und behoben: ultralytics legt Hilfsdateien (Textmodell,
  bis 600 MB) im Arbeitsordner ab. Während des Ladens ist das jetzt der
  Gewichte-Ordner, damit nichts im Repository landet.

**Nicht geprüft:**

- Kein Lauf auf der RTX 3090: Zeiten (B4) und Grafikspeicher (B5) sind
  ungemessen.
- Kein Foto der Mastkamera. Ob ein Modell B1 und B2 erfüllt, ist offen.
- `aufnehmen.py` lief nicht mit ROS; geprüft sind nur die Teile ohne ROS.
  Es ist ein zweiter Zuhörer neben `semantic_perception` auf demselben
  Thema; auch das ist nicht erprobt.
- SAM 3 und ein Sprachmodell mit Bild als Prüfer sind nicht angebunden.

**Nachtrag 17.12.2026:** Der Projektinhaber hat die Grenzen B1 bis B5
bestätigt („Grenzen gelten“; KONZEPT 10, E-S8).

**Am Roboter und an der App geändert:** nichts.

**Rückfall:** Ordner nicht benutzen oder Commit zurücknehmen.

## Offen

- Bildgröße beim Suchen: Der Kamerastart ohne Angabe liefert 320 × 180,
  S-1 misst mit 640 × 360 (`oak_params_slam.yaml`). Welches Profil die
  Kamera in S-3 nutzt, hängt an der Last auf dem Jetson und ist offen.
  Befund vom 18.12.2026 beim Schreiben der Fotoanleitung.
- E-S7: Nahsensor für selbst gewählte Standplätze (KONZEPT 7).
- Höhe der Laserebene: geklärt, 0,705 m (S-2, 27.12.2026). Die Fahrsoftware rechnet
  mit 0,75 m.
- Seitlicher Drehfehler der Kamera: B3 erkennt ihn nicht. Vor S-4 braucht es
  dafür eine eigene Prüfung.
- Ob das Tiefenbild der OAK für S-4b die freie Fläche vor dem Tisch prüfen
  darf (berührt die Entscheidung vom 04.11.2026).
- Widerspruch bei der Kameraneigung: `AGENTS.md` nennt waagerecht,
  `oak.launch.py` veröffentlicht 18,94°. Wird in S-2 mit dem festen Winkel
  bereinigt, als eigener Sensor-Schritt.

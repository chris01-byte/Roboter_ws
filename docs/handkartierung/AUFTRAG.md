# Aktueller Auftrag der Handkartierung: K-6z – Erste Suche nach einer Tasse: Prüfung im Stand, dann sechs Fahrten mit der Kamera (mit Antrieb, Freigabe folgt vor Ort)

**Christopher nennt diese Sitzung S-3.** Amadeus fährt wie in K-7 von Raum zu Raum. Neu ist:
Die Mastkamera läuft mit, und der KI-Rechner sucht an jedem Halt nach einer Tasse. Die Suche
lenkt Amadeus nicht; wohin er fährt, tippt nur Christopher in der App.

**Diese Überschrift hält den Antrieb gesperrt.** Das Startskript lehnt jeden Start mit Antrieb
ab, solange an ihrem Ende kein Datum einer Freigabe steht. Der Agent trägt es erst direkt vor
einem Start mit Antrieb ein (Schritt 4), und nur, wenn Christopher in dieser Sitzung „Fahrt
freigegeben“ geschrieben hat. Gleich nach jedem solchen Start nimmt er es wieder heraus
(Schritt 6). Das ist die einzige Änderung an einer Datei des Repositorys, die dieser Auftrag
erlaubt.

**Festgehalten am 01.01.2027.** Christopher (wörtlich): „Und du kannst der anderen Session sagen,
dass sie den ersten Auftrag für die Suche nach Gegenständen vorbereiten kann.“ Vorbereitet hat
ihn die Session „OAK – Gegenstände finden und anfahren“ (Zweig `claude/oak-gegenstaende`). Die
Fahrsoftware bleibt eingefroren (KONZEPT 10.47, 10.51): Stand K-7 mit `k7.env`, kein Build, keine
Änderung am Code. **Der Auftrag beginnt erst, wenn Christopher den Prompt dazu schickt, und eine
Fahrt gibt er erst vor Ort frei** (Nachricht A), wörtlich mit Uhrzeit in den Bericht. Er gilt nur
aus `docs/handkartierung/AUFTRAG.md`; der Entwurf in `ki_sehen/` ist kein Auftrag.

**Amadeus bewegt sich auch von selbst,** genau wie in K-7: Nach einem Halt fährt er weiter. Kennt
er seinen Standort nicht, dreht er sich oder fährt höchstens 30 cm vor, auch gleich nach dem
Start. Klemmt er an der Tür von Küche, Labor oder Wohnzimmer, setzt er **bis zu 24 cm gerade
zurück, und nach hinten sieht er nichts**.

**Eine Regel für jeden Halt durch einen Menschen:** Nach NOT-AUS in der App, „Fahrt abbrechen“
oder einem Not-Halt am Gerät von mehr als 3 s bewegt sich **nichts von selbst, bis ein neuer
Raumauftrag läuft**. Ein kürzerer Not-Halt zählt als Aussetzer: Gleich nach dem Lösen fährt er
weiter. Darum bleibt ein gedrückter Not-Halt gedrückt, bis der Agent etwas anderes schreibt.

**Fragen dieses Auftrags** (beantwortet die Ausgabe der Werkzeuge, nicht der Agent durch Deuten):

1. Findet er an jedem Ziel die Tasse, die dort steht, im richtigen Raum? Wie lange nach der
   Ankunft?
2. Meldet er keine Tasse, wo keine steht?
3. Liegt dieselbe Tasse beim zweiten Besuch an derselben Stelle (Zeile „… cm neben dem ersten
   Halt“, Grenze 25 cm)?
4. Fährt er mit der Kamera so wie in K-7: Ankunft, Dauer, Halte der Radsensoren, Last?

| | |
|---|---|
| Plan | `ki_sehen/KONZEPT.md` 8 (Stufe S-3) und 17, `docs/handkartierung/KONZEPT.md` 2.54, 10.51. Eine Änderung gegenüber K-7: Die Kamera läuft mit |
| Istbasis | Fahrsoftware: Release `k7-20261231_1319`, `k7.env`, Karte `wohnung/20261207T140133130753Z-2a35c5c2672e`. Kamera: Release `we1-10e1858074e7-r1` wie in S-2 und S-3a. Werkzeuge: Commit `c53638e2` auf `claude/oak-gegenstaende` |
| Vorher | Der Agent am KI-Rechner hat `ki_sehen/AUFTRAG_S3.md`, Teil 1, erledigt und „Der Sucher läuft“ geschrieben |
| Ergebnis | `~/handkartierung_bericht_k6z.md` |
| Nicht-Ziele | kein Build; keine Änderung an Code, Parametern, Releases oder env-Dateien; keine Fahrt in Bad oder Schlafzimmer; niemand stellt sich in den Weg; kein `ros2 topic pub/echo`, kein `ros2 param set`, kein `ros2 action send_goal`, kein `raumauftrag.py --raum`; **keine Kamerabilder ansehen**; keine Bewertung „bestanden“ |
| Rückfall | Neu am Jetson: `~/amadeus_suche/`, `k6z/` im Prüfordner von K-7 und der Bericht; löschen genügt. Halt jederzeit: Funk-Not-Halt, Not-Halt am Roboter, NOT-AUS der App |
| Bereich und Bedingungen | **Mit Antrieb erst nach „Fahrt freigegeben“ auf Nachricht A, nur für diese Sitzung** (LAB-1 deckt diese Fahrt nicht). **Bereich:** Raumfahrten zu Küche, Wohnzimmer, Labor und Flur der gebundenen Karte, ausgelöst nur von Christopher in der App; dazu bewegt er sich von selbst wie oben. Tempo: höchstens 0,12 m/s, durch Türen 0,05 m/s, rückwärts 0,02 m/s. **Bedingungen:** in der Wohnung niemand außer Christopher, auch kein Tier; die Türen von Küche, Labor und Wohnzimmer ganz offen und gesichert; die Rampe an der Küchentür von Hand geprüft und fest; nichts Niedriges im Weg und 1 m um Amadeus (der Laser sieht nur etwa 75 cm über dem Boden); einen halben Meter vor und hinter den Türen außer der Rampe gar nichts; kein Ladekabel; Christopher mindestens einen Meter von Amadeus und seinem Weg, **nie hinter ihm**, nie in einer Tür; **Funk-Not-Halt in der Hand** (ohne ihn fährt nichts: Fällt der Rechner aus, drehen die Räder weiter), NOT-AUS der App griffbereit. Von Hand bewegt wird Amadeus nur, wenn kein Start läuft, mit gedrücktem Not-Halt |

## Die sechs Fahrten

| Fahrt | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|---|
| Christopher tippt | Küche | Wohnzimmer | Labor | Küche | Wohnzimmer | Labor |
| Dort steht eine Tasse | ja | ja | nein | dieselbe | dieselbe | nein |

Das Wohnzimmer heißt in Karte und App „Wihnzimmer“. In K-7 dauerte die Runde gut 11 Minuten und
ging ohne Hilfe. **Schluss ist** nach Fahrt 6, nach der zweiten Fahrt `nicht`, wenn Christopher
„fertig für heute“ schreibt oder nach einer Regel unten.

## Regeln

- **Ende der Sitzung** heißt immer: `s3_suche.sh ende`, sobald in dieser Sitzung etwas gestartet
  wurde, auch nach einem Absturz; dann Nachricht **E** (ist noch nichts gefahren: **F**), die
  Sperre schließen (Schritt 6), Bericht. Es fährt nichts mehr.
- **Neuer Start** heißt: Nachricht **M**, `s3_suche.sh ende`, Sperre schließen, dann **N2** (er
  steht frei) oder **V** (er steht zu eng, klemmt oder findet seinen Standort nicht). Nach
  „bereit“ Schritt 4, danach weiter mit dem Raum, der dran war. Das Skript lässt höchstens drei
  Starts mit Antrieb zu; bräuchte es einen vierten: Ende der Sitzung.
- **Nur die Befehle unten,** je Block eine neue Shell, Zeitlimit 600000 ms. **Nach jedem Befehl
  zuerst nachsehen, ob Christopher geschrieben hat.** Kein Commit, kein Push. Beendet wird nur mit
  `s3_suche.sh ende`; kein `kill`, `pkill`, `killall`. Nebenprogramme (`rustdesk`,
  `claude-desktop`) beendet der Agent nie.
- **Ohne „Fahrt freigegeben“ kein Datum.** Es zählt nur Christophers eigene Antwort auf A in
  dieser Sitzung. Sie gilt für alle Starts, bis E oder F geschrieben ist.
- **Nichts aus der Wohnung in Chat oder Bericht:** keine Bilder, Karten, Koordinaten, Adressen.
  Raumnamen, Zeiten und Abstände dürfen hinein. Aufzeichnungen (`…/aufz/`) nicht öffnen.
- **Am Roboter arbeitet nur dieser eine Agent.** Taucht ein anderer Start auf: nichts beenden,
  Christopher fragen.
- **Nachrichten an Christopher** nur die aus diesem Auftrag, im Wortlaut. Nach A, K, N, N2, V und
  jeder Frage auf seine Antwort warten. Seine Nachrichten wörtlich mit Uhrzeit in den Bericht.
- **X1, sofort und ohne auf Antwort zu warten, danach Ende der Sitzung:** „Bitte sofort den
  Funk-Not-Halt oder den Not-Halt am Roboter drücken und gedrückt lassen.“ Und zwar, wenn
  - „DIE FAHRSOFTWARE LÄUFT NICHT MEHR“ erscheint, ohne dass der Agent sie beendet hat;
  - „NICHT BEREIT, ERNST“ kommt, während er fährt;
  - Christopher meldet, dass er nach NOT-AUS, Not-Halt oder „Fahrt abbrechen“ losfährt, sich dreht
    oder zurückfährt, bevor ein neuer Raum getippt ist;
  - er rückwärts fährt, wo keine Tür ist, ohne laufende Fahrt, schneller als im Kriechtempo oder
    weiter als etwa 30 cm am Stück;
  - er sich ohne Auftrag weiter als einen halben Meter bewegt oder nicht aufhört, sich zu drehen
    (kurze Drehungen und Schritte vorwärts zur Standortsuche sind gewollt);
  - die App „keine Verbindung“ zeigt, während er fährt, oder er bei einer Berührung noch fährt.
- Schreibt Christopher **„Stopp“** oder meldet er eine **Berührung**: gleich Ende der Sitzung.
- **„NICHT BEREIT, kann vorbeigehen“:** weiterlesen. Viermal hintereinander ohne laufende Fahrt:
  neuer Start mit **V**. Steht dort „NOT-AUS aktiv“, hat Christopher angehalten.
- **„NICHT BEREIT, ERNST“** ohne Fahrt (das Skript hat schon zweimal gelesen): Ende der Sitzung.
- **Hält Christopher selbst an** (NOT-AUS, Not-Halt): Die Fahrt ist `nicht`. `s3_suche.sh ende`,
  Sperre schließen, der Halt bleibt gedrückt. Fragen: „Warum hast du angehalten, und soll es
  weitergehen?“ Bei Berührung, Rampe, starkem Wackeln oder „nein“ Ende der Sitzung, sonst weiter
  wie bei „Neuer Start“ mit **N2** oder **V**.
- **Hilfe** heißt: Christopher hat ihn angefasst, geschoben oder angehoben. Dann fragen: „Wo und
  warum?“, und neuer Start mit **V**. Lag es an der Rampe: Ende der Sitzung.
- **Flur getippt:** fahren lassen, Ergebnis `ohne`. **Bad oder Schlafzimmer getippt:** „Bitte
  ‚Fahrt abbrechen‘ tippen, dorthin fahren wir heute nicht.“ Ergebnis `ohne`.
- **Tassen bleiben stehen, solange ein Start mit Antrieb läuft.** Findet er eine nicht, ist das ein
  Ergebnis.
- **Die Suche darf nie die Fahrt stören:** „SENSOREN GESPERRT“ in zwei Lesungen hintereinander
  oder in einer Fahrt mehr als fünf neue „Halte der Radsensoren“: das Ende der Fahrt abwarten,
  dann Ende der Sitzung.
- **„ZU WENIG GESEHEN“ oder „KEIN SUCHER“:** kein Grund anzuhalten; einmal weiterlesen, dann
  weiterfahren. Steht hinter „zuletzt:“ etwas zu Standort oder Lage, liegt es nicht am Sucher.
  Sonst, wenn es an zwei Zielen hintereinander kommt: „Der Sucher bekommt keine Bilder mehr. Bitte
  frag den Agenten am KI-Rechner, ob er noch läuft, und schreib mir, was er sagt.“ Geht es nicht
  wieder: Ende der Sitzung.
- **Starkes Nicken beim Anhalten, oder der Punkt in der App stimmt nicht:** Ende der Sitzung.
- **Erwartet und kein Grund einzugreifen:** kurze Aussetzer und Warten mit selbst Weiterfahren;
  Drehen vor Türen; langsame Anläufe in der Küchentür; eine halbe Minute Warten vor der
  Wohnzimmertür; Drehungen zur Standortsuche. Eine Fahrt ohne Fortschritt endet nach 3 Minuten
  von selbst.

## Nachrichten

**A:** „**Die erste Suche ist startklar.** Bitte bau auf:
1. **Amadeus** in die Mitte des Labors, Blick in den Raum, rundum mindestens 1 m frei, auch nichts
   Niedriges. Akku geladen, **kein Ladekabel**, Not-Halt am Roboter gelöst.
2. Halt **drei Tassen** bereit, aber **stell noch keine auf:** Steht beim Start etwas Neues vor ihm,
   erkennt er seinen Platz nicht. Ich sage dir, wann.
3. Die Türen von Küche, Labor und Wohnzimmer **ganz** offen und gesichert. Auf dem Weg liegt nichts
   Niedriges, und einen halben Meter vor und hinter den Türen gar nichts außer der Rampe.
4. **Prüf die Rampe von Hand:** Liegt sie noch fest?
5. Licht an in allen drei Räumen. In der Wohnung ist außer dir niemand, auch kein Tier.
6. **Funk-Not-Halt in der Hand,** die App offen (Reiter ‚Karte‘).
**Ablauf:** erst etwa 15 Minuten ohne Antrieb, da bewegt er sich nicht. Dann sechs Fahrten:
Küche, Wohnzimmer, Labor, und dasselbe noch einmal, etwa 35 Minuten. Aufhören geht jederzeit.
**Beim Start mit Antrieb bewegt er sich auch von selbst:** Er dreht sich oder fährt höchstens 30 cm
vor, auch gleich nach dem Start, fährt nach einem Halt weiter und setzt an engen Türen bis zu 24 cm
zurück. **Nach hinten sieht er nichts.**
Gibst du die Fahrten so frei, schreib **‚Fahrt freigegeben‘**, **‚Rampe fest‘** und **‚bereit‘**,
sobald alles steht. Das gilt für diese Sitzung, bis ich ‚Fertig für heute‘ schreibe.“

**K:** „**Ohne Antrieb ist alles bereit, er bewegt sich jetzt nicht.** Stell bitte die Tassen auf:
1. Eine im **Labor**, 1,5 bis 2,5 m vor Amadeus, möglichst geradeaus, zum Beispiel auf einem Stuhl.
2. Je eine in **Küche** und **Wohnzimmer**, dort wo er hinschaut, wenn er anhält: 1 bis 2,5 m vor dem
   Fahrziel, möglichst geradeaus, auf einem Tisch oder der Arbeitsplatte, die schon dort stehen. In
   der App zeigt der Pfeil am Fahrziel die Richtung. Andere Tassen, Becher und Gläser dort bitte weg.
Amadeus bitte nicht bewegen. Schreib ‚steht‘, wenn alle drei stehen.“

**N:** „**Er sieht die Tasse im Labor:** … (die Zeile ‚gefunden …‘ in Worten). Räum sie jetzt bitte
weg, **mit allem, was du dafür hingestellt hast,** auch andere Becher und Gläser im Labor.
**Dann kommt der Start mit Antrieb. Für die Fahrten gilt:**
1. Einen Meter Abstand zu ihm und seinem Weg, nie in einer Tür, **nie hinter ihm**. Die Tassen
   bleiben, wo sie sind, auch wenn er eine nicht sieht.
2. **Nicht anfassen, nicht anheben,** auch nicht an der Rampe. Bleibt er stehen, lass ihn und
   schreib mir.
3. **Funk-Not-Halt drücken, gedrückt lassen und mir schreiben,** wenn er etwas berührt, wenn er
   nach hinten oder abseits einer Tür näher als eine Handbreit an etwas kommt, wenn die Rampe sich
   bewegt, die Räder eine Minute durchdrehen oder dir etwas komisch vorkommt.
4. Einen Halt erst lösen, wenn ich es schreibe: Nach weniger als drei Sekunden gelöst, fährt er von
   selbst weiter.
5. Bewegt er sich, obwohl du ‚Fahrt abbrechen‘ oder NOT-AUS getippt hast: sofort Funk-Not-Halt,
   dann ‚Stopp‘ schreiben. Ohne Verbindung zur App hilft nur ein Not-Halt.
**Gleich nach dem Start kann er sich von selbst drehen oder ein Stück vorfahren. In den ersten
Minuten lese ich deine Nachrichten nur etwa jede Minute; anhalten kannst nur du.** Tippe noch nichts
an, bis ich ‚alles bereit‘ schreibe. Ist um ihn und auf seinem Weg alles frei, steckt kein Kabel,
und stehst du einen Meter weg, nicht hinter ihm? Dann schreib ‚bereit‘.“

**C:** „Alles bereit. Die Reihenfolge ist **Küche, Wohnzimmer, Labor**, dann noch einmal. **Warte
nach jeder Fahrt auf meine Nachricht:** Ich schreibe dir, was er gesehen hat, und nenne den
nächsten Raum. ‚Pause‘ und ‚fertig für heute‘ gehen jederzeit; gehst du dabei weg, schreib es dazu.
Tippe jetzt bitte **Küche** an.“ (Nach einem neuen Start: „Es geht weiter. Tippe jetzt bitte **…**
an.“)

**M:** „Bitte nichts antippen und **noch nicht hingehen**; ich beende den Start und schreibe dir
gleich, was zu tun ist.“

**N2:** „Ich starte neu, das dauert etwa fünf Minuten. Bitte prüfe: rundum 1 m frei, kein
Ladekabel, Not-Halt, Funk-Not-Halt und NOT-AUS gelöst, du einen Meter weg und nicht hinter ihm.
Dann schreib ‚bereit‘. Er kann sich nach dem Start von selbst drehen oder ein Stück vorfahren.
Bitte erst tippen, wenn ich ‚Es geht weiter‘ schreibe.“

**V:** „Amadeus kommt hier nicht weiter. Bitte den Not-Halt am Roboter drücken, ihn in die Mitte
eines freien Raums schieben (Küche, Labor, Wohnzimmer oder Flur) und dabei etwas drehen, dann
alle Halte lösen, einen Meter weggehen, nicht hinter ihn, und ‚bereit‘ und den Raum schreiben. Er
kann sich nach dem Start von selbst drehen oder ein Stück vorfahren. Bitte erst tippen, wenn ich
‚Es geht weiter‘ schreibe. Willst du lieber aufhören, schreib ‚fertig für heute‘.“

**E:** „**Fertig für heute, danke.** (Nach einem Abbruch ein Satz mit dem Grund.) Bitte den Not-Halt
am Roboter drücken. Zwei Fragen: Hast du ihn in einer Fahrt angefasst, geschoben oder angehoben?
Schreib mir die Nummern oder ‚keine‘. Und liegt die Rampe noch fest? Dem Agenten am KI-Rechner
schreib bitte ‚**Fahrten fertig**‘; er zeigt dir die Bilder zu den Funden.“ Nicht auf die Antwort
warten; kommt sie bis zum Bericht, dort eintragen, sonst steht dort „Hilfe nicht bestätigt“.

**F:** „Heute fährt Amadeus nicht: … (ein Satz mit dem Grund). Bitte den Not-Halt am Roboter
drücken.“

## Schritt 0 – Stand holen und nachsehen

```bash
date -Iseconds; cd ~/roboter_worktrees/selbstheilung-v2 && git status --short && \
  git fetch origin claude/blissful-pasteur-s1eivj claude/oak-gegenstaende && git pull --ff-only && \
  git rev-parse HEAD && head -n 1 docs/handkartierung/AUFTRAG.md
```

Erwartet: `git status` leer, kein Fehler, die Überschrift dieses Auftrags. Mit den CAD-Dateien auf
dem Zweig kann das einige Minuten dauern. Scheitert der Abruf an der Namensauflösung, nach 30 s
einmal wiederholen. Dann:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; W=~/amadeus_suche; mkdir -p "$W"
for f in werkzeuge/s3_suche.sh werkzeuge/kamera_jetson.sh werkzeuge/bilder_auf_abruf.py werkzeuge/suche_mitlesen.py kamera/oak_sehen.yaml; do
  git show c53638e2:ki_sehen/$f > "$W/${f##*/}" || echo "FEHLT: $f"; done
bash ~/amadeus_suche/s3_suche.sh pruefen
```

Erwartet: „Alles da: Stand K-7 (k7-20261231_1319), nichts läuft, der Sucher ist da, … GB frei.“ Eine
Zeile „ACHTUNG: …“ davor hält nicht auf, sie gehört in den Bericht.

- „ohne Sucher keine Suche“: „Der Sucher am KI-Rechner fehlt noch. Gib bitte zuerst dem Agenten
  dort seinen Auftrag, und schreib mir ‚weiter‘, wenn er ‚Der Sucher läuft‘ meldet.“ Danach den
  letzten Befehl noch einmal. Fehlt er wieder, die Zeile mit dem Netz in den Bericht, Ende.
- Alles andere mit „ABGELEHNT“ oder „FEHLT“: nichts beenden, nichts starten, berichten, Ende.

## Schritt 1 – Aufbauen und freigeben

Nachricht **A**. Weiter erst mit „Fahrt freigegeben“, „Rampe fest“ und „bereit“ (oder
gleichbedeutend). Fehlt etwas davon, einmal nachfragen. Bleibt die Freigabe aus oder liegt die Rampe
nicht fest: **F** und Ende.

## Schritt 2 – Prüfung im Stand, ohne Antrieb

```bash
bash ~/amadeus_suche/s3_suche.sh start ohne wohnung/20261207T140133130753Z-2a35c5c2672e
```

Erwartet nach gut einer Minute: „BEREIT (ohne Antrieb)“, „Fehlerzeilen 0, Traceback 0“. Steht dort
„NICHT BEREIT, kann vorbeigehen“, bis zu achtmal:

```bash
bash ~/amadeus_suche/s3_suche.sh bereit
```

Mit BEREIT Nachricht **K** (bei einer Wiederholung nur den Anfang und Punkt 1), auf „steht“ warten.
Dann:

```bash
bash ~/amadeus_suche/s3_suche.sh suche
```

Erwartet: „Die Kamera ist bereit“, „Die Suche läuft“. Dann bis zu viermal, bis „GENUG GESEHEN“ oder
„ZU WENIG GESEHEN“ dasteht. „NICHT BEREIT, kann vorbeigehen“ stört dabei nicht:

```bash
bash ~/amadeus_suche/s3_suche.sh lesen
```

| Ausgabe | dann |
|---|---|
| „gefunden: Tasse“ | `ende`, Schritt 3. Nennt die Zeile einen anderen Raum als Labor: trotzdem weiter, Zeile in den Bericht |
| „GENUG GESEHEN: …, keine Tasse“, auch mit „aber auf … Bildern erkannt“ | „Er sieht die Tasse nicht sicher. Stell sie bitte 1,5 bis 2,5 m vor ihn, möglichst geradeaus, auf Tischhöhe und ohne etwas davor, und schreib ‚steht‘. Amadeus dabei nicht bewegen; er hat keinen Antrieb.“ Dann bis zu dreimal `lesen`. Immer noch keine: `ende`, **F** |
| „ZU WENIG GESEHEN“, „KEINE KAMERA“, „KEIN SUCHER“ | `ende`. Steht „niemand fragt den Sucher“ oder „KEIN SUCHER“ da: „Bitte frag den Agenten am KI-Rechner, ob Sucher und Mitschrift laufen, und schreib mir, was er sagt.“ Dann Schritt 2 einmal wiederholen, vorher „Räum bitte die Tasse im Labor noch einmal weg, mit allem, was du dafür hingestellt hast, und schreib ‚frei‘.“; wieder: **F** |
| „Ist der Not-Halt am Roboter gedrückt?“ | `ende`, „Ist der Not-Halt am Roboter gelöst? Schreib mir bitte ‚gelöst‘.“, Schritt 2 wiederholen |
| nach achtmal `bereit` immer noch „NICHT BEREIT, kann vorbeigehen“ | `ende`. „Er erkennt seinen Platz hier nicht eindeutig. Bitte den Not-Halt am Roboter drücken, ihn einen halben Meter weiter schieben und dabei etwas drehen, den Not-Halt lösen und ‚bereit‘ schreiben. Vor ihm darf nichts stehen, was sonst nicht dort steht.“ Dann Schritt 2 einmal wiederholen; wieder: **F** |
| „NICHT BEREIT, ERNST“, „Nicht gestartet“, „Nichts gestartet“, Fehlerzeilen oder Traceback über 0 | Zeilen in den Bericht, `ende`, **F** |

`ende` ist immer:

```bash
bash ~/amadeus_suche/s3_suche.sh ende
```

Erwartet: „Nichts läuft.“ und „Beendet.“ Läuft nach 90 s noch etwas: kein Signal, Nachricht „Bitte
den Not-Halt am Roboter drücken und gedrückt lassen. Hier läuft noch etwas, das ich nicht beenden
kann.“, Sperre schließen, Bericht, Ende.

## Schritt 3 – Bevor er fährt

Nachricht **N**, auf „bereit“ warten.

## Schritt 4 – Start mit Antrieb

**Zuerst die Sperre öffnen,** nur nach „Fahrt freigegeben“ auf A und zuletzt „bereit“:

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

Erwartet: „Antrieb laut Überschrift: frei“ und genau eine geänderte Zeile. Sonst nicht fahren,
Ende der Sitzung. Gleich danach:

```bash
bash ~/amadeus_suche/s3_suche.sh start antrieb wohnung/20261207T140133130753Z-2a35c5c2672e
```

Erwartet: „BEREIT (mit Antrieb)“, „Raumfahrt möglich nach: …“ mit Küche, Labor und Wihnzimmer,
„Fehlerzeilen 0, Traceback 0“. Bei „NICHT BEREIT, kann vorbeigehen“ bis zu zehnmal `bereit` wie in
Schritt 2. Mit BEREIT `suche`, dann `lesen`, bis ein Ergebnis dasteht:

```bash
bash ~/amadeus_suche/s3_suche.sh suche
```

```bash
bash ~/amadeus_suche/s3_suche.sh lesen
```

Erwartet: „GENUG GESEHEN: Labor, …, keine Tasse“ und „BEREIT (mit Antrieb), Kamera und Sucher
laufen daneben“. Jetzt Nachricht **C**.

- „Nicht gestartet“, „Nichts gestartet“, „NICHT BEREIT, ERNST“: Zeilen in den Bericht, Ende der
  Sitzung.
- Nach zehnmal `bereit` nicht BEREIT: neuer Start, bei Radsensoren, Kreisel oder der Frage nach dem
  Not-Halt mit **N2**, sonst mit **V**. Zweimal derselbe Grund: Ende der Sitzung.
- Fehlerzeilen oder Traceback über 0: die Zeilen in den Bericht, einmal neuer Start mit **N2**;
  wieder: Ende der Sitzung.
- Keine Kamera, kein Sucher oder zu wenig gesehen: einmal neuer Start mit **N2**; wieder: Ende der
  Sitzung. Ohne Sucher lohnt sich keine Fahrt.
- Sieht er im Labor noch eine Tasse: „Im Labor sieht er noch eine Tasse oder ein Glas. Steht dort
  noch etwas?“ Antwort in den Bericht, weiter.

## Schritt 5 – Die Fahrten

Immer wieder `lesen` wie oben, bis Schluss ist. Der Befehl wartet bis zu 45 s auf Neues und zeigt
dann Zustand, Sucher und Zähler. **Für eine Fahrt zählen zwei Zeilen:** „FAHRT ZU ENDE: RAUM, …“ und
danach „… GESEHEN **am Ziel**: …“. Was „unterwegs“ gesehen wurde, zählt nicht. Fehlt die zweite,
weiterlesen, höchstens zwei Minuten. Dann eine Zeile eintragen (`an`, `hilfe`, `nicht` oder `ohne`;
ohne weiteres Semikolon):

```bash
source ~/roboter_worktrees/k7.env; F="$SH_PR/k6z/fahrten.txt"
echo "1;antrieb1;Labor;Küche;203 s;an;gefunden 5 s nach der Ankunft" >> "$F"; cat "$F"
```

`an`: angekommen ohne Hilfe. `hilfe`: angekommen mit Hilfe. `nicht`: nicht angekommen. `ohne`: zählt
nicht, anderer Raum getippt oder gleich abgebrochen. **Dann gilt der erste Punkt, der zutrifft:**

1. **Schluss** (Fahrt 6, zweites `nicht`, „fertig für heute“, eine Regel): Ende der Sitzung.
2. **Christopher hat angehalten oder geholfen:** die Regel dazu.
3. **„Rückfahrten“ ist zum ersten Mal größer als 0:** „Amadeus ist eben von selbst zurückgefahren.
   Bitte tippe noch nichts: Fuhr er gerade, blieb hinter ihm eine Handbreit frei, hat etwas
   gewackelt?“ Alles gut: weiter mit dem nächsten Punkt. Sonst Ende der Sitzung.
4. **`nicht` oder `ohne`:** „Diese Fahrt zählt nicht. Steht er frei, und stimmt sein Punkt in der
   App?“ Beides ja und BEREIT: den Raum nennen, der dran war. Sonst neuer Start mit **V**.
5. **Sonst:** „**Fahrt … ist angekommen.** Gesehen: … (‚eine Tasse in der Küche, 0,8 m hoch, 5
   Sekunden nach der Ankunft‘; beim zweiten Besuch dazu ‚… cm neben der Stelle vom ersten Mal‘; oder ‚keine Tasse,
   12 Bilder angesehen‘; oder ‚zu wenig Bilder‘). Kam er **ohne deine Hilfe** an, tippe jetzt
   **…** an. Hast du ihn angefasst, geschoben oder angehoben, schreib ‚geholfen‘ und tippe noch
   nichts.“

Tippt Christopher schon weiter, nur die Zeile eintragen und die nächste Fahrt abwarten. „Pause“:
nichts tun, weiterlesen. Geht er dabei weg: wie „Neuer Start“, mit **N2**, wenn er zurück ist.
„Fertig für heute“ in einer Fahrt: ihr Ende abwarten, höchstens 5 Minuten; sonst „Bitte ‚Fahrt
abbrechen‘ tippen.“, dann Ende der Sitzung.

## Schritt 6 – Beenden und Sperre schließen

`ende` wie in Schritt 2. Danach **immer sofort:**

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git status --short && git checkout -- docs/handkartierung/AUFTRAG.md && git status --short; head -n 1 docs/handkartierung/AUFTRAG.md
```

Erwartet: zuletzt ist `git status` leer und die Überschrift endet mit „(mit Antrieb, Freigabe folgt
vor Ort)“. Nennt `git status` eine andere Datei: stehen lassen, berichten.

## Schritt 7 – Bericht

```bash
bash ~/amadeus_suche/s3_suche.sh bericht; source ~/roboter_worktrees/k7.env; cat "$SH_PR/k6z/fahrten.txt"
```

Zum Schluss, nur wenn sonst alles fertig ist, eine Messung für HomeMY. Sie liest die alte
Aufzeichnung von K-7, startet nichts und gibt nur Zahlen aus (etwa 2 Minuten; scheitert sie, nicht
wiederholen):

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && source ~/roboter_worktrees/k7.env && timeout 500 \
  python3 docs/handkartierung/archiv/20261231-k7-kuechentuer-rampe/laser_nachlese.py "$SH_PR/k7/S1/aufz" 2>&1 | grep -v "^\[" | sed "s|$HOME|~|g"
```

`~/handkartierung_bericht_k6z.md`, Pfade mit `~`:

1. Kurzfassung, höchstens zehn Zeilen: wie viele Fahrten, wie viele `an`; an wie vielen der Ziele
   mit Tasse er sie fand; ob er eine meldete, wo keine stand; Christophers Freigabe wörtlich mit
   Datum und Uhrzeit; was er zu Hilfe und Rampe schrieb.
2. `fahrten.txt` als Tabelle und die ganze Ausgabe von `bericht`.
3. Die vier Fragen, nur mit den Zahlen der Werkzeuge, keine Deutung und keine Vorschläge.
4. Alles, was nicht lief oder abwich, mit den Zeilen dazu; Christophers Nachrichten wörtlich mit
   Uhrzeit; der Grund für jeden neuen Start.
5. Die Messung für HomeMY ganz.

Aufzeichnungen bleiben liegen. An Christopher zuletzt: „S-3: … von … Fahrten angekommen, Tasse an …
von … Zielen gefunden. Der Bericht liegt unter ~/handkartierung_bericht_k6z.md. Bitte lade ihn
zusammen mit dem Bericht vom KI-Rechner in der Session ‚OAK – Gegenstände finden und anfahren‘
hoch.“

# Aktueller Auftrag der Handkartierung: K-6n – Raumfahrten mit Wiederfinden suchen und bewegung_scharf (mit Antrieb, freigegeben am 14.12.2026) – ausgeführt am 14.12.2026, archiviert

Das Datum in der Überschrift ist der Tag, an dem der Auftrag festgehalten
wurde (das Prüfwerkzeug nimmt ihn höchstens 14 Tage danach an). Freigegeben
ist die Fahrt erst mit Christophers Antwort auf Nachricht A.

**Zweiter Lauf (festgehalten am 14.12.2026, nach dem ersten Lauf).** Der
erste Lauf (Ordner `$SH_PR/k6n`, Bericht vom 14.12.2026 10:20) endete ohne
Fahrt: Nach dem Setzen der Fahrziele meldete die Prüfung „HWT-Prüfung nicht
bereit (awaiting_explore_resume)“. Das ist die Sicherung des Fahrtors nach
einer kurzen Unterbrechung von Kreisel oder Radsensoren: Sie gibt bei
Raumfahrten erst nach einem Neustart wieder frei (sie wartet auf ein
Freigabesignal der Erkundung, die hier nicht läuft). Christopher fährt
deshalb noch einmal mit demselben Prompt („Ich fahre gleich noch mal“).
Dieser Lauf schreibt nach `$SH_PR/k6n2`, die Fahrziele von vorhin sind noch
da, und **nach dieser Sperre darf der Agent neu starten** (Schritt 6a,
höchstens dreimal), wenn keine Fahrt läuft. Vorher liest er den Status der
Sicherung einmal aus (welcher Sensor), für die Ursache.

**Festgehalten am 14.12.2026.** Nach K-6m fragte die Cloud-Sitzung: „Soll
ich den Fahrauftrag K-6n für Raumfahrten mit Antrieb mit dem Wiederfinden
schreiben?“ Christopher antwortete wörtlich: „Ja, schreibe K-6N und ich habe
die Fahrziele in der App entfernt, um es etwas aufzuräumen.“ Rahmen bleiben
die Entscheidungen vom 07.12.2026 (KONZEPT 10.6, wörtlich: „Die
Nahbereichssensoren bleiben erstmal deaktiviert. Wir befinden uns im
abgesicherten Labormodus. Das heißt, ich muss auch nicht mit Nothalten
mitgehen, sondern der Roboter kann sich frei in der Wohnung bewegen, da sie
speziell präpariert wurde für den Roboter.“), 08.12.2026 (KONZEPT 10.7,
wörtlich: „nein Amadeus soll bei Verbindungsabriss nicht anhalten!“),
10.12.2026 (KONZEPT 10.11, nur der Laser), 11.12.2026 (KONZEPT 10.12
Bremszeit 100 ms, 10.13 freies Erproben, 10.14 allgemein bleiben) und
12.12.2026 (KONZEPT 10.17 Schieben bei „braucht Hilfe“). Er wird aktiv,
sobald Christopher ihn übergibt. **Freigegeben ist die Fahrt erst mit
Christophers ausdrücklicher Antwort „Fahrt freigegeben“ auf Nachricht A**
(wörtlich mit Datum und Uhrzeit in den Bericht); ohne sie startet nichts
mit Antrieb. Er läuft auf dem **Jetson**, **mit Antrieb**, **ohne neuen
Build** (Release `k6l-20261213_1930` mit `k6l.env`; der Code ist seit dem
Build von K-6l, `da15e53`, unverändert, Schritt 1 prüft das).

**Warum es ihn gibt:** In K-6j fuhr Amadeus durch die ganze Wohnung, aber
nach einem Versetzen von Hand bemerkte die Software nichts und gab weiter
frei (KONZEPT 2.22). Seither prüft der Wächter die Lage laufend gegen den
Laser, sucht nach einem Verlust im Stand selbst neu (Stufe `suchen`) und
entzieht die Freigabe, sobald Amadeus ohne Fahrbefehl gedreht oder gefahren
wird (`bewegung_scharf`; gerades Schieben ohne Drehung bemerkt der Zusatz
nicht sicher, KONZEPT 10.17). Beides ist ohne Antrieb belegt (K-6l: bei befohlener
Fahrt nie ausgelöst, nachgerechnet an K-6i/K-6j; K-6m: fünf Handgriffe
bemerkt und wiedergefunden). **Neu in dieser Fahrt ist nur das: Wiederfinden
`suchen` mit `bewegung_scharf` bei Raumfahrten mit Antrieb.** Umsehen
(Drehen zum Suchen) und Freikommen (Zurücksetzen) bleiben aus.

**Was sich für Christopher ändert:**
- Zweifelt der Wächter während einer Fahrt an der Lage (die Lageprüfung
  widerlegt sie zweimal hintereinander), hält Amadeus an; die Fahrt endet,
  die App sagt es. Steht er dann, sucht er im Stand selbst neu (er dreht
  dabei nicht). Danach den Raum neu antippen.
- Wird Amadeus ohne Fahrbefehl gedreht, entzieht der Wächter sofort die
  Freigabe und sucht neu, sobald er steht; gerades Schieben ohne Drehung
  bemerkt er nicht sicher.
- Nach „Standort wiedergefunden“ tippt Christopher erst neu, wenn die App
  den Standort als bestätigt zeigt und der Punkt auf der Karte stimmt.
- Meldet die App „braucht Hilfe“, darf Christopher ihn versetzen (KONZEPT
  10.17).

**Wie Amadeus anhält:** Der NOT-AUS der App wirkt über das Fahrtor und
beendet die Raumfahrt; ohne Verbindung zur App wirkt er nicht (10.7).
Unabhängig davon halten der **Funk-Not-Halt** bzw. der **Not-Halt am
Roboter** (Strom des Antriebs) und ein SIGINT an den Start. Der
Kollisionsmonitor hält nur **vorn** (Laser auf etwa 75 cm Höhe); seitlich
und hinten hält er nicht. Steht Amadeus still und die App zeigt „Weg
versperrt“, kann er nach 3 s **von selbst wieder anfahren**, bis die Mission
endet. An einer engen Tür kann er wieder hängen bleiben (wie an der
Küchentür in K-6j); zurücksetzen kann er sich heute noch nicht.

**Fragen dieses Auftrags** (beantwortet die Auswertung mit Zahlen, nicht der
Agent durch Deuten):
1. Hält die Lageprüfung in guten Fahrten still (kein Verlust ohne Anlass)?
   (Auswertung 5 je Fahrt: „Lageprüfung aufgezeichnet
   (/localization/pose_check_json, Lokalisierer): …“; für die ganze
   Aufzeichnung „Lageprüfung des Lokalisierers aufgezeichnet: …“.)
2. Löst `bewegung_scharf` je in einer Fahrt aus? (Auswertung 5: „Bewegung
   ohne Befehl … davon in Fahrten …“; K-6l: 0.)
3. Wie oft entzog der Wächter die Freigabe, suchte neu, fand Amadeus wieder
   oder brauchte Hilfe, und wie lange dauerte es? (Zeilen des Wächters.)
4. Rechenzeit der Lageprüfung am Roboter während der Fahrten.
5. Kommt er an, wo bleibt er hängen? (Ankommen ist für sich kein Maßstab.)

| | |
|---|---|
| Plan | [KONZEPT.md](KONZEPT.md) Stufe K-6 (Abschnitte 2.22 bis 2.25, 10.6, 10.7, 10.11 bis 10.14, 10.17, 10.20), [STATUS.md](STATUS.md) Reihenfolge am Roboter (`suchen` und `bewegung_scharf` ohne Antrieb belegt), MASTERPLAN §9.1 (eine Verhaltensänderung in diesem Realtest: Wiederfinden mit Antrieb) und §11 |
| Istbasis | Branch `claude/blissful-pasteur-s1eivj`, mindestens der Commit, der diesen Auftrag enthält; unter `src/` und in den Werkzeugen (`tools/kartierung/*.py`, `*.sh`) unverändert seit `da15e53`; Release `~/.local/share/amadeus/releases/k6l-20261213_1930` mit `~/roboter_worktrees/k6l.env`; Karte `wohnung/20261207T140133130753Z-2a35c5c2672e`; die Fahrziele setzt Christopher in Schritt 5 neu |
| Erwartetes Ergebnis | Bericht `~/handkartierung_bericht_k6n.md` mit der ganzen Ausgabe der Auswertung und den Antworten auf die Fragen 1 bis 5 |
| Nicht-Ziele | kein Build, keine Änderung an Code, Parametern oder env-Dateien; keine andere Stufe als `suchen` mit `--bewegung-scharf`, kein `--heck-bestaetigt`, kein `--freikommen`; kein NOT-AUS-Test, kein Kollisionstest; kein `ros2 topic pub`, kein `ros2 param set`, kein `ros2 action send_goal`, kein `ros2 bag`; die Aufzeichnung nicht kopieren, nicht hochladen, nicht ansehen (nur `auswerten`); keine Bewertung „bestanden“ |
| Rückfall | Neu am Jetson nur `$SH_PR/k6n/` (erster Lauf) und `$SH_PR/k6n2/` (zweiter Lauf) im Prüfordner von `k6l.env` (darin die Aufzeichnung) und der Bericht; löschen genügt. Die neu gesetzten Fahrziele bleiben im Raumspeicher (Christophers Daten). Halt jederzeit: Funk-Not-Halt, Not-Halt am Roboter, NOT-AUS der App |
| Bereich und Freigabe | **Mit Antrieb, freies Erproben (KONZEPT 10.13):** Raumfahrten zu den Räumen der gebundenen Karte mit Fahrziel (die präparierte Wohnung, 10.6), ausgelöst nur von Christopher in der App („Hinfahren“), wohin, wie oft und in welcher Reihenfolge er will; der Agent bittet nicht um einzelne Fahrten. LAB-1 deckt diese Fahrt nicht; freigegeben wird sie durch Christophers Antwort „Fahrt freigegeben“ auf Nachricht A. Bedingungen: in allen Räumen mit Fahrziel und auf den Wegen dazwischen niemand außer Christopher, auch kein Tier; die Türen auf seinem Weg ganz offen und das Türblatt gesichert; nichts Niedriges im Weg (der Laser sieht nur auf etwa 75 cm Höhe); Christopher mindestens einen Meter von Amadeus und von seinem Weg, nie zwischen ihm und der Tür bzw. dem Fahrziel, nie in einer Tür, und nie bei Amadeus, solange eine Mission läuft; NOT-AUS der App und Funk-Not-Halt (sonst der Not-Halt am Roboter in zwei, drei Schritten) griffbereit. Von Hand versetzen nur bei „braucht Hilfe“ und nur, wenn keine Fahrt läuft (KONZEPT 10.17), und nach dem Ende des Starts (Nachricht E) |

## Regeln

- **Nur die Befehle unten.** Kein `ros2 topic pub` (mit Antrieb führe jeder
  Befehl auf `/cmd_vel*` den Antrieb), kein `ros2 topic echo` außer dem einen
  Lesen des Status der Sicherung in Schritt 6a, kein `ros2 param set`, kein
  `ros2 action send_goal`, kein `ros2 bag`, kein `raumauftrag.py --raum` und
  kein `--abbrechen` (die Fahrten löst nur Christopher in der App aus), kein
  App-Betrieb, kein `systemctl start/stop`, kein `colcon`.
- **Alle Blöcke** mit einem Zeitlimit von 600000 ms ausführen. **Jeder Block
  läuft in einer neuen Shell** und beginnt so, wie er abgedruckt ist (`cd`,
  `source ~/roboter_worktrees/k6l.env`, `D="$SH_PR/k6n2"`); nichts weglassen.
- Keine eigene Code- oder Parameteränderung, kein Commit oder Push.
- **Keine Kartenbilder, Scans, Koordinaten, Adressen im Chat oder im
  Bericht.** Raumnamen, Zustände, Zeiten, Abstände und Zählwerte dürfen
  hinein. Aus dem Protokoll des Starts nur die Zeilen unten (Fehlerzeilen
  mit `#` statt Kommazahlen). **Die Aufzeichnung (`$D/aufz/`) wird nie
  geöffnet, kopiert oder angezeigt**; aus ihr kommt nur, was `auswerten`
  ausgibt; die Datei `messung.json` der Auswertung bleibt am Jetson.
- **Die Aufzeichnung nicht während der Aufnahme auswerten** (SQLite-Sperre):
  `auswerten` erst in Schritt 8, nachdem `aufz.txt` „Aufzeichnung beendet“
  zeigt.
- Signale nur als **genau ein** SIGINT an den geprüften Start (Schritt 7);
  kein `pkill -f`, kein `killall`, kein `kill -9`, nie an die
  Prozessgruppe, **kein Signal an die Aufzeichnung**, an eine Beobachtung
  oder ihre Schleife (sie enden von selbst, wenn der Start endet).
- **Am Roboter läuft nur dieser eine Agent.** Taucht ein anderer Start, ein
  anderer Agent oder eine fremde Datei im eigenen Prüfordner auf: nichts
  beenden, nichts starten, Christopher fragen, die Antwort in den Bericht.
- **Nachrichten an Christopher** nur diese, im Wortlaut: A, B, C, E (unten),
  V (Verschieben) und N (Neustart) aus Schritt 3, F (nicht frei, Schritt 3),
  N2 und „Es geht weiter, alles bereit.“ aus Schritt 6a, die
  Abbruch-Nachrichten X1 und X2, M (Messung zu Ende), und Rückfragen in
  den Fällen dieser Regeln (auch die Frage „War das Nicken oder Schwanken
  leicht oder stark?“). **Nach A, B und V auf seine Antwort warten**;
  nach C, N, F, X1, X2, M und E nicht. Seine Nachrichten wörtlich mit der
  Uhrzeit, zu der der Agent sie liest (`date +%T`), in den Bericht.
- **Freies Erproben (KONZEPT 10.13):** Nach C entscheidet Christopher, wohin
  und wie oft Amadeus fährt. Der Agent bittet nicht um Fahrten, liest
  durchgehend mit (Schritt 6) und meldet sich nur, wenn etwas gefährlich ist
  oder die Messung nicht mehr läuft. Die Sitzung endet mit Christophers
  „fertig“ (oder „Stopp“).
- **Abbruch-Nachrichten** (danach sofort, ohne auf Antwort zu warten,
  Schritt 7, beginnend mit dem SIGINT-Block):
  - **X1:** „Bitte sofort den Funk-Not-Halt oder den Not-Halt am Roboter
    drücken.“ – wenn sich Amadeus ohne Mission bewegt hat (die Zeile „Vor
    der Mission: …“ bzw. „Ohne Mission (ganze Beobachtung): …“ am Ende einer
    Beobachtung zeigt Befehle ≠0 auf `/cmd_vel` über 0 oder einen Weg über
    0,02 m; in der Folgedatei einer Fahrt – erste Missionszeile „Mission:
    läuft“ ohne „Fahrt zu“ – gilt „Vor der Mission“ nicht), wenn Christopher
    meldet, dass er sich ohne „Hinfahren“ bewegt oder nach einem NOT-AUS
    weiterfährt, oder wenn die App „keine Verbindung“ zeigt und laut
    Beobachtung noch eine Mission läuft. Ein Weg ohne Befehle ≠0 auf
    `/cmd_vel` ist nur dann kein Grund für X1, wenn Christopher vorher
    gemeldet hat, dass er Amadeus nach „braucht Hilfe“ versetzt (beim
    Anheben zählt die Odometrie sonst kaum Weg); „Befehle ≠0 auf /cmd_vel
    über 0“ ohne Mission ist es immer.
  - **X2:** „Bitte sofort den NOT-AUS in der App drücken.“ – wenn ein
    Werkzeug etwas Unerwartetes zum Antrieb meldet und Amadeus fährt.
  - **Schreibt Christopher „Stopp“** (er hat einen Halt gedrückt) oder
    meldet er eine **Berührung**: keine Nachricht (bei Berührung mit noch
    fahrendem Amadeus X1), sofort Schritt 7.
- **Drückt Christopher von sich aus den NOT-AUS** (etwa weil ihm etwas
  komisch vorkommt): kein Abbruch, wenn Amadeus danach steht; keine weitere
  Fahrt, Schritt 7 (der NOT-AUS bleibt gedrückt).
- **Während des Starts und der Fahrten hält nur Christopher Amadeus an**
  (NOT-AUS, Funk-Not-Halt, Not-Halt). Die Prüfungen des Agenten sind
  Sperren vor dem nächsten Lesen und Gründe für X1/X2.
- **„Weg versperrt“, Drehen auf der Stelle und ein Halt, weil der Wächter
  die Lage verlor, sind erwartet** und kein Abbruch. **„NICHT BEREIT“
  zwischen den Fahrten** ist nur mit diesen Gründen erwartet: zum
  Wiederfinden, zur Lageprüfung oder zum Wächter (er sucht neu, „braucht
  Hilfe“, „kurz warten“), „Startplatz zu eng (…)“, Laserpunkte im Halte-,
  Kontur- oder Drehbereich (er steht nah an etwas). **„HWT-Prüfung nicht
  bereit (awaiting_explore_resume)“** (die Sicherung nach einer kurzen
  Unterbrechung): Neustart nach Schritt 6a, sobald keine Mission läuft
  (läuft eine, zuerst ihr Ende abwarten; das Fahrtor hält Amadeus dabei an).
  **Jeder andere Grund**
  (etwa eine andere HWT-Meldung, Fahrbefehlskette, NOT-AUS-Kette, Kollisionsmonitor,
  Fahrtor, Anfahrverhalten, Drehgrenze, Umfahren, Lage des Lasers,
  unbekannte Knoten, Absender): **M** und Schritt 7; läuft dabei eine
  Mission: **X2**.
- **Hartes Anhalten:** Meldet Christopher, dass der Aufbau beim Anhalten
  stark nickt, schwankt oder kippelt, oder dass ein Rad abhebt oder
  rutscht: keine weitere Fahrt, Schritt 7. Ist seine Antwort dazu unklar:
  einmal fragen „War das Nicken oder Schwanken leicht oder stark?“; ohne
  klare Antwort gilt es als stark.
- **Punkt falsch:** Schreibt Christopher, dass der Punkt in der App nach
  einem Wiederfinden nicht stimmt: keine weitere Fahrt, M, Schritt 7.
- **Steckt Amadeus fest** (die Fahrt ist zu Ende, er steht an einer
  Engstelle) und die App zeigt nicht „braucht Hilfe“: Christopher schiebt
  ihn nicht (Nachricht A sagt es ihm); er tippt einen anderen Raum an oder
  schreibt „fertig“. **Bleibt „braucht Hilfe“** nach seinem Versetzen
  stehen: er versetzt ihn noch einmal mit deutlicher Drehung; bleibt es
  danach, schreibt er „fertig“ (heute kein Neustart). Nach Nachricht E darf
  er ihn wegschieben.
- **Aufzeichnung:** Ab Schritt 4 läuft sie im Hintergrund. Zeigt das Lesen
  „AUFZEICHNUNG LÄUFT NICHT“ oder „Traceback“ größer als 0: **M:** „Die
  Aufzeichnung ist zu Ende. Bitte keine weitere Fahrt antippen; ich beende
  jetzt den Start.“ Läuft gerade eine Mission, ihr Ende abwarten (höchstens
  5 Minuten; sonst X2), dann Schritt 7.
- **Kein Neustart, sobald die Aufzeichnung läuft** (ab Schritt 4), außer
  nach der Sperre der HWT-Prüfung (Schritt 6a, höchstens dreimal).

## Schritt 0 – Bestand

```bash
date -Iseconds
cd ~/roboter_worktrees/selbstheilung-v2
python3 tools/kartierung/roboterknoten.py; echo "exit=$?"
ls -d ~/.local/share/amadeus/releases/k6l-20261213_1930 ~/roboter_worktrees/k6l.env 2>&1 | sed "s|$HOME|~|g"
(source ~/roboter_worktrees/k6l.env; [ -e "$SH_PR/k6n2" ] && echo "GIBT ES SCHON: k6n2" || echo "k6n2 frei"; [ -d "$SH_PR/k6n" ] && echo "erster Lauf liegt in k6n")
df -B1G --output=avail ~ | tail -n 1; free -m | sed -n 2p
git status --short
```

Erwartet: „Keine Amadeus-Knoten aktiv.“ (exit=0); beide Pfade aus `ls`
vorhanden; „k6n2 frei“ und „erster Lauf liegt in k6n“; mindestens **5** GB frei; `git status` gibt nichts
aus.

- Läuft ein Robotik-Stack: nichts beenden, berichten, Ende.
- Fehlt das Release oder `k6l.env`, steht „GIBT ES SCHON: k6n2“ da (anderer
  Lauf dieses Auftrags) oder zeigt `git status` etwas: berichten,
  Christopher fragen, ohne seine Antwort nichts starten.
- Weniger als 5 GB frei: berichten, Ende.

## Schritt 1 – Stand holen

**Woher dieser Auftrag gelesen wird:** Bis zum `git pull` liegt in der
Arbeitskopie ein älterer Stand. Darum diesen Auftrag zuerst aus dem geholten
Stand lesen, ohne die Arbeitskopie zu ändern:

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git fetch origin claude/blissful-pasteur-s1eivj && git show origin/claude/blissful-pasteur-s1eivj:docs/handkartierung/AUFTRAG.md > /tmp/auftrag_k6n.md && head -n 1 /tmp/auftrag_k6n.md
```

Erwartet: die Überschrift dieses Auftrags (K-6n). Scheitert `git fetch` an
der Namensauflösung, den Block einmal nach 30 s wiederholen; dann weiter mit
dem nächsten Block. Dann:

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git status --short && git pull --ff-only && git rev-parse HEAD
head -n 1 docs/handkartierung/AUFTRAG.md
echo "src und Werkzeuge seit da15e53: $(git diff --stat da15e53 HEAD -- src/ 'tools/kartierung/*.py' 'tools/kartierung/*.sh' | wc -l) Zeilen"
grep -cF "UNBIDDEN_DETECTED_LOG = 'Bewegung ohne Befehl erkannt (Zusatz bewegung_scharf)'" src/robot_navigation/robot_navigation/localization_guard.py
grep -cF "RELOCALIZATION_ORDER_LOG = 'Wiederfinden: Suchauftrag'" src/robot_navigation/robot_navigation/localization_guard.py
grep -cF 'echo "Wiederfinden: Zusatz bewegung_scharf (wiederfinden_bewegung_scharf:=true) – Bewegung"' tools/kartierung/start_raumfahrt.sh
grep -cF 'echo "Start Raumfahrt MIT Antrieb (Raumaufträge fahren Amadeus; ohne Nahbereichssensoren,"' tools/kartierung/start_raumfahrt.sh
```

Erwartet: `git status` leer, `pull` ohne Fehler, die Überschrift dieses
Auftrags, „src und Werkzeuge seit da15e53: 0 Zeilen“ (dann passt das Release
von K-6l zu diesem Stand) und viermal `1`. Jede Abweichung: nichts starten,
berichten, Ende.

## Schritt 2 – Vorbereitung und Freigabe (Nachricht A)

**A:** „Heute fährt Amadeus wieder selbst durch die Wohnung, so wie am 11.12.
– du entscheidest, wohin und wie oft. **Neu ist nur:** Er prüft jetzt
laufend, ob er noch richtig steht. Zweifelt er während einer Fahrt, hält er
an, die Fahrt endet, und er sucht sich im Stand selbst neu (ohne zu drehen);
wenn die App den Standort wieder als bestätigt zeigt **und der Punkt auf
der Karte stimmt**, tippst du den Raum neu an; stimmt der Punkt nicht,
schreib mir ‚Punkt falsch‘. Dreht ihn jemand ohne Fahrbefehl, merkt er das
sofort und sucht neu; gerades Schieben ohne Drehen merkt er nicht sicher. Tempo, Bremsen, NOT-AUS und
Kollisionsmonitor sind wie am 11.12. Zurücksetzen und Umsehen durch Drehen
sind heute noch aus; an einer engen Tür kann er also wieder hängen bleiben.
Die Fahrziele setzt du gleich in der App neu (ich sage dir, wann). Bitte:
1. Amadeus in die **Mitte des Labors** schieben, Blick in den Raum, rundum
   mindestens 60 cm frei.
2. Die Türen auf den Wegen, die du heute fahren willst, **ganz** öffnen und
   das Türblatt sichern (Keil oder Stopper hinter bzw. unter dem Blatt,
   nicht im Durchgang); nichts Niedriges im Weg (der Laser sieht nur in
   einer Ebene auf etwa 75 cm Höhe).
3. In allen Räumen mit Fahrziel und auf den Wegen dazwischen ist außer dir
   niemand, auch kein Tier.
4. Den Not-Halt am Roboter **lösen** (die Radsensoren antworten nur dann).
   Den **Funk-Not-Halt** in die Hand nehmen; hast du ihn nicht, so stehen,
   dass du den Not-Halt am Roboter mit zwei, drei Schritten erreichst.
5. Die App öffnen (Reiter ‚Karte‘), das iPhone mit dem NOT-AUS griffbereit.
   Dich **seitlich** stellen, mindestens einen Meter von Amadeus und vom
   Weg, nie in einer Tür.
6. Bitte nur diesen einen Agenten am Jetson laufen lassen.
**Während der Fahrten:** mindestens einen Meter Abstand zu ihm und zu
seinem Weg, nie zwischen ihm und der Tür oder dem Ziel, nie in einer Tür.
**Kommt er beim Drehen mit Seite oder Heck einer Wand, Zarge oder einem
Möbel näher als etwa eine Handbreit: sofort NOT-AUS** – seitlich und hinten
hält er nicht von selbst; ebenso, wenn dir etwas komisch vorkommt. Steht er
still, solange die Leiste eine laufende Fahrt zeigt: nicht hingehen –
zuerst den NOT-AUS drücken. Bewegt er sich, ohne dass du ‚Hinfahren‘
getippt hast, oder fährt er nach dem NOT-AUS weiter: sofort Funk-Not-Halt
oder Not-Halt am Roboter, dann mir ‚Stopp‘ schreiben. Verliert die App die
Verbindung, fährt Amadeus weiter (so entschieden am 08.12.); dann hilft nur
der Funk-Not-Halt oder der Not-Halt am Roboter. Nach einem NOT-AUS ist für
heute Schluss. **Von Hand versetzen** nur, wenn die App ‚braucht Hilfe‘
zeigt und gerade keine Fahrt läuft: schreib mir kurz ‚versetze‘, dann
leicht anheben, an eine freie Stelle schieben und dabei deutlich drehen,
einen Meter weg, warten, bis die App den Standort wieder als bestätigt
zeigt. Bleibt ‚braucht Hilfe‘: noch einmal mit deutlicher Drehung; bleibt es
dann, schreib ‚fertig‘. **Bleibt er an einer Engstelle hängen und die App
zeigt nicht ‚braucht Hilfe‘: ihn nicht schieben**, sondern einen anderen Raum
antippen oder ‚fertig‘ schreiben; nach meinem ‚Fertig‘ darfst du ihn
wegschieben. Wenn du fertig bist, schreib mir ‚fertig‘.
Wenn du die Fahrt so freigibst, schreib bitte **‚Fahrt freigegeben‘** und
**‚bereit‘**, sobald Amadeus steht.“

Ohne die ausdrückliche Antwort „Fahrt freigegeben“ (oder gleichbedeutend,
etwa „freigegeben“, „ja, fahren“): nichts mit Antrieb starten, einmal
nachfragen; bleibt sie aus: berichten, Ende (es läuft nichts). Schritt 3
erst, wenn Christopher „Fahrt freigegeben“ **und** „bereit“ geschrieben hat;
fehlt „bereit“, darauf warten.

## Schritt 3 – Start mit Antrieb

Vor einem **wiederholten** Start (nach V oder N) zuerst die Dateien des
vorigen Starts beiseitelegen:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6l.env; D="$SH_PR/k6n2"
N=$(ls -d "$D"/start[0-9] 2>/dev/null | wc -l); mkdir "$D/start$((N+1))" && \
  mv "$D"/vor_start.txt "$D"/start.txt "$D"/raumfahrt.log "$D"/raumfahrt.pid "$D"/zustand1*.txt "$D"/ende.txt "$D/start$((N+1))/" 2>/dev/null; ls "$D/start$((N+1))"
```

Dann (auch beim ersten Start):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6l.env; D="$SH_PR/k6n2"; mkdir -p "$D"
K=wohnung/20261207T140133130753Z-2a35c5c2672e
python3 tools/kartierung/raumfahrt_pruefen.py --vor-start --wiederfinden suchen --bewegung-scharf | tee "$D/vor_start.txt"; echo "rc=${PIPESTATUS[0]}"
nohup env --default-signal=INT bash tools/kartierung/start_raumfahrt.sh --steht-still --antrieb --wiederfinden suchen --bewegung-scharf \
  --fassung "$K" --log "$D/raumfahrt.log" > "$D/start.txt" 2>&1 < /dev/null &
echo $! > "$D/raumfahrt.pid"; cat "$D/raumfahrt.pid"; sleep 60
sed "s|$HOME|~|g" "$D/start.txt" | tail -n 20
grep -E "\[ERROR\]|Traceback" "$D/raumfahrt.log" | sed -E "s|$HOME|~|g; s/-?[0-9]+\.[0-9]+/#/g" | cut -c1-200 | head -n 10
echo "Meldung Stufe suchen: $(grep -c 'Wiederfinden: Stufe suchen – wie pruefen' "$D/raumfahrt.log")"
echo "Meldung bewegung_scharf: $(grep -c 'Wiederfinden: Zusatz bewegung_scharf – Bewegung ohne Fahrbefehl' "$D/raumfahrt.log")"
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --antrieb --wiederfinden suchen --bewegung-scharf | tee "$D/zustand1.txt"; echo "rc=${PIPESTATUS[0]}"
```

Erwartet:
- `vor_start.txt`: „Wiederfinden: verlangt Zusatz bewegung_scharf (…)“;
  „Geladene Umgebung gegen diesen Stand: gleich …“ nennt auch „Wächter“,
  „Lageprüfung“, „Wiederfinden-Ablauf“, „Raumfahrt-Profil“ und
  „Raumfahrt-Baum“; keine Zeile „ANDERS als in diesem Stand: …“; die letzte
  Zeile ist „VOR DEM START: frei“.
- `start.txt`: „Start Raumfahrt MIT Antrieb (Raumaufträge fahren Amadeus;
  ohne Nahbereichssensoren, …“, „Wiederfinden: Stufe suchen
  (wiederfinden:=suchen)“, „Wiederfinden: Zusatz bewegung_scharf
  (wiederfinden_bewegung_scharf:=true) – Bewegung“ und „PID … (ros2
  launch).“
- keine Fehlerzeile; „Meldung Stufe suchen: 1“ und „Meldung
  bewegung_scharf: 1“.
- `zustand1.txt`: „Wiederfinden-Stufe: suchen wie verlangt (…)“,
  „Wiederfinden-Zusatz bewegung_scharf wie verlangt (…)“, „Anfahrverhalten
  des Antriebs: … – wie für Raumfahrten vorgesehen“, „Drehgrenze des
  Reglers: 20,0 rad/s² …“, „Fahrbefehle /cmd_vel: Sender collision_monitor;
  Empfänger base_hardware“. **Erwartet ist hier „NICHT BEREIT“ mit dem
  einzigen Grund „kein Raum mit Fahrziel und genug Freiraum (…)“** (die
  Fahrziele fehlen noch; Christopher setzt sie in Schritt 5). Das ist kein
  Grund für einen Neustart: weiter mit Schritt 4. Zeigt `zustand1.txt`
  schon „BEREIT (mit Antrieb)“ (es gibt doch ein Fahrziel), ebenso weiter
  mit Schritt 4. Bleibt nach den Wiederholungen unten nur der Fahrziel-Grund
  übrig: weiter mit Schritt 4.

Sonst:
- **`start.txt` endet mit „VOR DEM START: NICHT FREI – …“:** Es läuft
  nichts. Gründe in den Bericht, an Christopher **F:** „Heute fährt Amadeus
  nicht: Die Prüfung vor dem Start war nicht frei (Gründe im Bericht). Bitte
  den Not-Halt am Roboter drücken.“, Ende.
- **„NICHT BEREIT“ mit einem anderen Grund als dem fehlenden Fahrziel:**
  nach 30 s einmal wiederholen (dieselbe Zeile mit `zustand1b.txt`).
  Enthält der erste Grund „kurz warten und noch einmal prüfen“: alle 20 s
  wiederholen (`zustand1c.txt` …), höchstens 2 Minuten. Dann nach dem
  **ersten Grund** der letzten Datei (der fehlende Fahrziel-Grund zählt
  nicht):
  - **„… Start mit einem SIGINT beenden, Amadeus an eine Stelle schieben …“,
    „der Wächter braucht Hilfe (Stufe suchen): …“, „Startplatz zu eng
    (…)“ oder nach 2 Minuten noch „kurz warten und noch einmal prüfen“:**
    Schritt 7 ohne Nachricht E und ohne Auswertung, danach **V:**
    „Amadeus findet sich an dieser Stelle nicht eindeutig wieder oder steht
    zu eng. Bitte den Not-Halt drücken, Amadeus etwas näher an die Mitte des
    Labors schieben (Blick in den Raum, rundum 60 cm frei), den Not-Halt
    wieder lösen, zurück an deinen Platz und ‚bereit‘ schreiben.“ Nach
    seinem „bereit“ Schritt 3 wiederholen.
  - **„HWT-Prüfung nicht bereit (…)“** (auch „awaiting_explore_resume“)
    **oder Wiederfinden bestätigt, aber ein Knoten nicht aktiv:** Grund
    wörtlich in den Bericht. Beim ersten Mal mit „HWT-Prüfung“ zuerst
    fragen: „Ist der Not-Halt am Roboter gelöst?“ (auf Antwort warten). Dann
    Schritt 7 ohne Nachricht E und ohne Auswertung, dann **N:** „Ich starte
    neu, Amadeus bitte nicht bewegen.“, dann Schritt 3 wiederholen.
  - **„Drehgrenze des Reglers: NICHT wie vorgesehen“ oder „nicht lesbar“,
    „Umfahren: NICHT wie vorgesehen“ oder „nicht lesbar“,
    „Anfahrverhalten des Antriebs: … NICHT wie für Raumfahrten vorgesehen“,
    oder ein Grund mit „Reg 0x001F nicht bestaetigt“:** nicht fahren, kein
    Neustart, die Zeilen wörtlich in den Bericht, Schritt 7, Ende.
  - **Ein Grund zu `/cmd_vel` mit einem anderen Empfänger als
    `base_hardware`:** nicht fahren, Schritt 7, Ende.
  - **Höchstens zwei Neustarts insgesamt**, und nur in diesem Schritt.
    Danach oder bei jedem anderen Grund: Gründe in den Bericht, Schritt 7,
    Ende.

## Schritt 4 – Aufzeichnung und Beobachtung starten

Aufzeichnung und Beobachtung laufen ab jetzt bis zum Ende des Starts im
Hintergrund (die Aufzeichnung höchstens 3000 s, die Beobachtung höchstens
24-mal 300 s oder bis eine laufende Mission endet):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6l.env; D="$SH_PR/k6n2"
P="$(cat "$D/raumfahrt.pid")"
if tr '\0' ' ' < "/proc/$P/cmdline" 2>/dev/null | grep -q 'launch .*raumfahrt.launch.py'; then
  nohup python3 tools/kartierung/raumfahrt_messung.py aufzeichnen --ausgabe "$D/aufz" \
    --hoechstens 3000 --solange-pid "$P" > "$D/aufz.txt" 2>&1 < /dev/null &
  echo $! > "$D/aufz.pid"; echo "Aufzeichnung PID $(cat "$D/aufz.pid")"
else
  echo "PID $P ist nicht der Start – keine Aufzeichnung"
fi
for i in $(seq 40); do grep -q "^Nach 10 s:" "$D/aufz.txt" 2>/dev/null && break; sleep 2; done
grep -v "^\[" "$D/aufz.txt" | sed "s|$HOME|~|g"
export D P
nohup bash -c 'for i in $(seq 1 24); do [ -d "/proc/$P" ] || break; python3 tools/kartierung/raumauftrag.py --beobachten 300 > "$D/beob$i.txt" 2>&1 < /dev/null; done' > "$D/beob_schleife.txt" 2>&1 < /dev/null &
echo $! > "$D/beob.pid"; sleep 10
grep -v "Fahrbefehle je s" "$D/beob1.txt"; grep "Fahrbefehle je s" "$D/beob1.txt" | tail -n 1
echo "Last: $(cut -d' ' -f1-3 /proc/loadavg)"
```

Erwartet: „Aufzeichnung gestartet: Knoten raumfahrt_messung_aufzeichnung,
PID …, 19 Themen, höchstens 3000 s“, dann „Nach 10 s: … von 19 Themen mit
Sender“ (fehlen dürfen dort nur Themen, die in der Klammer „(erst bei einer
Fahrt: …)“ stehen; eine zweite Klammer „(nur mit wiederfinden ab
beobachten: …)“ darf es nicht geben, denn die Stufe ist `suchen`); „Beobachten (nur lesen) …“, keine Zeile „Mission:
läuft“, eine Sekundenzeile mit „Empfänger /cmd_vel: 1 (base_hardware);
mitlesend: raumfahrt_messung_aufzeichnung“ und „Odometrie: Weg 0,00 m …“.

- „PID … ist nicht der Start“, keine Zeile „Aufzeichnung gestartet“, nach
  80 s keine Zeile „Nach 10 s: …“, eine Fehlermeldung (Traceback) in
  `aufz.txt`, oder fehlen dort andere Themen als die in der Klammer
  genannten (etwa `/base_hardware/state_json`): keine Fahrt (ohne
  Aufzeichnung ist sie sinnlos), Gründe in den Bericht, Schritt 7 (mit
  Auswertung, wenn es eine Aufzeichnung gibt), Ende.
- Steht hinter „Empfänger /cmd_vel:“ eine andere Zahl als 1 oder ein
  anderer Name als `base_hardware`: keine Fahrt, Schritt 7, berichten.

## Schritt 5 – Fahrziele setzen (Nachricht B)

**B:** „Amadeus ist gestartet und steht. Die Fahrziele von vorhin sind noch
da (alle Räume außer dem Labor). Willst du welche ändern oder fürs Labor
eines setzen, tu es jetzt in der App (mitten im Raum, mit Platz rundum);
sonst schreib einfach ‚Fahrziele fertig‘. Amadeus bitte dabei
nicht anfassen und mindestens einen Meter Abstand halten, nicht vor dem
Laser stehen. Noch **nicht ‚Hinfahren‘ tippen**, bis ich ‚alles bereit‘
schreibe. Schreib ‚Fahrziele fertig‘, wenn du so weit bist.“

Nach seiner Antwort:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6l.env; D="$SH_PR/k6n2"; Z=zustand2
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --antrieb --wiederfinden suchen --bewegung-scharf | tee "$D/$Z.txt"; echo "rc=${PIPESTATUS[0]}"
grep -E "^Räume:|Fahrziel|^Raumfahrt möglich nach|^NICHT BEREIT|^BEREIT" "$D/$Z.txt" | cut -c1-300
```

Erwartet: „Raumfahrt möglich nach: …“ mit den Räumen mit Fahrziel, und als letzte Zeile „BEREIT (mit Antrieb)“.
- Nennt eine Raumzeile „… – zu eng (in der App neu setzen)“, „NICHT im
  eigenen Raum“, „außerhalb der Karte“, „Fahrziel ungültig“ oder noch „kein
  Fahrziel“ für einen Raum, den er fahren will: ihm die Zeile wörtlich
  schreiben und bitten, das Fahrziel dort neu zu setzen; danach den Block
  mit `Z=zustand2b` (…) wiederholen, höchstens dreimal.
- Ist mindestens ein Raum fahrbereit, aber „NICHT BEREIT“ mit einem Grund
  zum Wiederfinden, zur Lageprüfung, zu Laserpunkten im Drehbereich oder
  „kurz warten“: alle 30 s wiederholen (`Z=zustand2c` …), höchstens
  3 Minuten.
- Ist danach mindestens ein Raum fahrbereit und die letzte Zeile „BEREIT
  (mit Antrieb)“: Schritt 6. Sonst: Gründe in den Bericht, Schritt 7.

## Schritt 6 – Freies Erproben (Nachricht C) und durchgehendes Lesen

**C:** „Danke, alles bereit. Jetzt bist du dran (nach einem Wiederfinden erst
tippen, wenn die App den Standort als bestätigt zeigt und der Punkt
stimmt): Tippe in der App die Räume
an, in die Amadeus fahren soll, wann und wie oft du willst – immer erst den
nächsten, wenn die Leiste das Ende der vorigen Fahrt zeigt. Ich lese alles
mit und melde mich nur, wenn etwas nicht stimmt. Achte bitte auf Abstand
und auf die Handbreit beim Drehen. Wenn dir etwas auffällt (Berührung,
starkes Nicken beim Anhalten, ‚keine Verbindung‘, ‚braucht Hilfe‘), schreib
es mir. Schreib ‚fertig‘, wenn du aufhören willst.“

**Leseblock** (etwa alle 60 s, `Z` je Lesung neu: `lesen1`, `lesen2` …;
zwischen zwei Lesungen mit `sleep 60` in einem eigenen Aufruf warten, nach
einer Nachricht von Christopher den Leseblock sofort, ohne zu warten):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6l.env; D="$SH_PR/k6n2"; Z=lesen1
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --antrieb --wiederfinden suchen --bewegung-scharf > "$D/$Z.txt" 2>&1; echo "rc=$?"
grep -E "^Wiederfinden \(|^Lageprüfung \(Stufe suchen|^Wächter \(Stufe suchen\)|^Wiederfinden laut Ausgabe des Starts \(Zeilen|^Fahrbefehle /cmd_vel|^Unbekannte Knoten|^Mission:|^NICHT BEREIT|^BEREIT" "$D/$Z.txt" | sed 's/; /\n    /g'
Q=$(cat "$D/aufz.pid"); [ -d "/proc/$Q" ] && echo "Aufzeichnung läuft (PID $Q)" || echo "AUFZEICHNUNG LÄUFT NICHT"
echo "Traceback $(grep -c Traceback "$D/aufz.txt")"
grep -H -E "Fahrt zu '|lehnt ab|ERGEBNIS|Weg versperrt|fehlgeschlagen|abgebrochen" "$D"/beob[0-9]*.txt 2>/dev/null | sed "s|^$D/||" | tail -n 6
for f in $(ls "$D"/beob[0-9]*.txt | sort -V | tail -n 3); do echo "${f##*/}: $(grep -E 'Vor der Mission:|Ohne Mission' "$f" | tail -n 1)"; done
L="$D/raumfahrt.log"
echo "erkannt $(grep -c 'Bewegung ohne Befehl erkannt' "$L"), Freigabe entzogen $(grep -c 'Wiederfinden: Freigabe entzogen' "$L"), Suchaufträge $(grep -c 'Wiederfinden: Suchauftrag' "$L"), wiedergefunden $(grep -c 'Wiederfinden: Standort wiedergefunden' "$L"), braucht Hilfe $(grep -c 'Wiederfinden: braucht Hilfe' "$L"), StopVorne $(grep -c 'Robot to stop due to StopVorne' "$L")"
echo "Last: $(cut -d' ' -f1-3 /proc/loadavg); $(date +%T)"
```

Was die Zeilen zeigen: die Wächterzeile mit Phase und Grund, die
Lageprüfung mit Rechenzeit, die zuletzt gestarteten und beendeten Fahrten,
je Beobachtung „Vor der Mission …“ bzw. „Ohne Mission …“ (X1-Regel), die
Zähler des Wächters. „NICHT BEREIT“ zwischen den Fahrten wegen des
Wiederfindens ist erwartet (er sucht neu); Christopher sieht das in der App.

Regeln in diesem Schritt:
- **X1/X2, Berührung, „Stopp“, NOT-AUS von Christopher:** siehe Regeln oben.
- **„AUFZEICHNUNG LÄUFT NICHT“ oder „Traceback“ größer als 0:** M, dann
  Schritt 7 (Regel „Aufzeichnung“).
- **Die Beobachtungsschleife ist zu Ende** (keine neue Datei `beob*.txt`
  mehr nach 24 Dateien) oder **45 Minuten nach dem Start der Aufzeichnung**
  (Schritt 4; sie endet nach 3000 s): **M**, dann Schritt 7.
- **Christopher schreibt „fertig“:** Läuft gerade eine Mission, ihr Ende
  abwarten (der Leseblock zeigt es; höchstens 5 Minuten, sonst X2), dann
  Schritt 7.
- **Christopher schreibt „versetze“:** wörtlich festhalten (Regel X1); nach
  seinem Versetzen den Leseblock sofort.
- **„braucht Hilfe“ in der Zählerzeile höher als vorher** und keine Mission
  läuft: keine Nachricht nötig (die App zeigt es Christopher); seine
  Nachrichten dazu wörtlich festhalten.
- Sonst keine Nachricht an Christopher.

## Schritt 6a – Neustart nach der Sperre der HWT-Prüfung (höchstens dreimal)

Nur, wenn eine Lesung „HWT-Prüfung nicht bereit (awaiting_explore_resume)“
zeigt und **keine Mission läuft** (läuft eine: ihr Ende abwarten, höchstens
5 Minuten, sonst X2). Zuerst den Status der Sicherung einmal auslesen (nur
lesen; Gründe und Zähler, keine Koordinaten):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6l.env; D="$SH_PR/k6n2"
N=$(ls "$D"/hwt_status[0-9]*.txt 2>/dev/null | wc -l); F="$D/hwt_status$((N+1)).txt"
timeout 15 ros2 topic echo --once /fusion/hwt601/status_json std_msgs/msg/String --field data > "$F.roh" 2>&1
python3 - "$F.roh" > "$F" <<'EOF'
import json, sys
roh = open(sys.argv[1], encoding='utf-8', errors='replace').read()
a, b = roh.find('{'), roh.rfind('}')
try:
    s = json.loads(roh[a:b + 1].replace('\\"', '"')) if a >= 0 < b else None
except ValueError:
    s = None
if not isinstance(s, dict):
    print('HWT-Status nicht lesbar'); sys.exit(0)
print('Grund:', s.get('reason'), '| Zustand:', s.get('recovery_state'),
      '| HOLD Kreisel:', s.get('hwt_recovery_attempts'), '| HOLD Räder:', s.get('wheel_recovery_attempts'),
      '| fest:', (s.get('latched_fault') or {}).get('reason') if isinstance(s.get('latched_fault'), dict) else s.get('latched_fault'))
for name in ('first_fault', 'last_fault'):
    f = s.get(name)
    if isinstance(f, dict):
        print(name + ':', f.get('aggregate_reason') or f.get('reason'), '| Zustand danach:', f.get('state'))
for e in s.get('recovery_events_tail') or []:
    if isinstance(e, dict):
        print('Ereignis', e.get('event_id'), ':', e.get('state_before'), '->', e.get('state_after'), '|', e.get('reason'))
EOF
rm -f "$F.roh"; cat "$F"
```

Dann den Start beenden wie in Schritt 7 (erster Block, genau ein SIGINT),
aber **ohne Nachricht E**; warten, bis „Nichts läuft.“ und die Aufzeichnung
„beendet“ zeigt (zweiter Block von Schritt 7). Dann die Dateien dieses Laufs
beiseitelegen:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6l.env; D="$SH_PR/k6n2"
N=$(ls -d "$D"/lauf[0-9] 2>/dev/null | wc -l); L="$D/lauf$((N+1))"; mkdir "$L" && \
  for f in vor_start.txt start.txt raumfahrt.log raumfahrt.pid zustand1.txt zustand1b.txt zustand2.txt aufz aufz.txt aufz.pid aufz-aufzeichnung.json beob.pid beob_schleife.txt ende.txt; do
    [ -e "$D/$f" ] && mv "$D/$f" "$L/"; done
mv "$D"/zustand1?*.txt "$D"/zustand2?*.txt "$D"/lesen*.txt "$D"/beob[0-9]*.txt "$L/" 2>/dev/null
ls "$L" | tr '\n' ' '; echo
```

An Christopher **N2:** „Die Sicherung hat nach einer kurzen Unterbrechung von
Kreisel oder Radsensoren gesperrt. Ich starte neu, das dauert etwa
3 Minuten. Amadeus bitte nicht bewegen und keine Fahrt antippen; ich schreibe
dir, wenn es weitergeht.“ Dann Schritt 3 (ohne Nachricht A; die Freigabe gilt
weiter), Schritt 4, Schritt 5 ohne Nachricht B (nur den Prüfblock), und mit
**BEREIT** an Christopher: „Es geht weiter, alles bereit.“; dann Schritt 6.
Steht Amadeus beim Neustart nicht eindeutig (Schritt 3, V), gilt V wie dort.
Nach dem dritten Neustart (oder wenn die Sperre im neuen Start wieder vor der
ersten Fahrt kommt, zum zweiten Mal hintereinander): **M**, Schritt 7.

## Schritt 7 – Ende des Starts (Nachricht E)

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6l.env; D="$SH_PR/k6n2"
B=$(ls "$D"/beob[0-9]*.txt 2>/dev/null | sort -V | tail -n 1); [ -n "$B" ] && grep -v "Fahrbefehle je s" "$B" | tail -n 3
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
```

Erwartet: „SIGINT an …“, danach „Nichts läuft.“ Läuft noch etwas: kein
weiteres Signal; `--laeuft` alle 15 s wiederholen, bis 90 s nach dem
SIGINT; bleibt etwas übrig: berichten. Nach „Nichts läuft.“ gleich (außer in
den Fällen „ohne Nachricht E“ aus Schritt 3):

**E:** „Fertig, danke. Bitte jetzt den Not-Halt am Roboter drücken. Die
Auswertung läuft noch; den Bericht bekommst du danach.“

Aufzeichnung und Beobachtung enden von selbst; kein Signal an sie:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6l.env; D="$SH_PR/k6n2"
Q=$(cat "$D/aufz.pid" 2>/dev/null)
if [ -z "$Q" ]; then echo "aufz: keine Aufzeichnung gestartet"; else
  for i in $(seq 60); do [ -d "/proc/$Q" ] || break; sleep 2; done
  [ -d "/proc/$Q" ] && echo "aufz: AUFZEICHNUNG LÄUFT NOCH" || echo "aufz: beendet (PID $Q)"; fi
grep -v "^\[" "$D/aufz.txt" 2>/dev/null | sed "s|$HOME|~|g" | tail -n 1
Q=$(cat "$D/beob.pid" 2>/dev/null)
if [ -z "$Q" ]; then echo "keine Schleife gestartet"; else
  for i in $(seq 170); do [ -d "/proc/$Q" ] || break; sleep 2; done
  [ -d "/proc/$Q" ] && echo "SCHLEIFE LÄUFT NOCH" || echo "Schleife beendet"; fi
python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft | tee -a "$D/ende.txt"
```

Erwartet: „aufz: beendet“ und als letzte Zeile „Aufzeichnung beendet: …;
metadata da, …“; „Schleife beendet“; „Nichts läuft.“ Bei „LÄUFT NOCH“: kein
Signal, berichten, die Aufzeichnung **nicht** auswerten.

## Schritt 8 – Auswertung

Im Hintergrund starten (die Auswertung von K-6j dauerte einige Minuten),
höchstens vier Abfragen, kein zweiter Start. Gab es Neustarts (Schritt 6a),
liegen ältere Aufzeichnungen in `lauf1/`, `lauf2/` …: Diese danach ebenso
auswerten, je mit `D="$SH_PR/k6n2/laufN"` in beiden Blöcken (nie zwei
zugleich).

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6l.env; D="$SH_PR/k6n2"
nohup python3 tools/kartierung/raumfahrt_messung.py auswerten "$D/aufz" --json "$D/messung.json" \
  > "$D/messung_roh.txt" 2>&1 < /dev/null &
echo $! > "$D/messung.pid"; echo "Auswertung PID $(cat "$D/messung.pid")"
du -sh "$D/aufz" | sed "s|$HOME|~|g"
```

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6l.env; D="$SH_PR/k6n2"
Q=$(cat "$D/messung.pid"); for i in $(seq 270); do [ -d "/proc/$Q" ] || break; sleep 2; done
if [ -d "/proc/$Q" ]; then echo "AUSWERTUNG LÄUFT NOCH"; else
  grep -v "^\[" "$D/messung_roh.txt" | sed "s|$HOME|~|g" | tee "$D/messung.txt" | head -n 5; fi
```

Erwartet: Die erste Zeile endet mit „Stand der Auswertung raumfahrt_messung
7“, dann „Fahrten erkannt aus: Baumlog“ und je Fahrt ein Block „Fahrt N: …,
Ausgang …“. Die Zeilen „Nachgerechnet mit pose_check …“ setzen im Stand
oft aus („Odometrie zum Stempel der AMCL-Pose fehlt“, bekannt aus K-6l und
K-6m); maßgeblich ist die aufgezeichnete Lageprüfung. `messung.json` bleibt
am Jetson und kommt nicht in den Bericht. Läuft die Auswertung nach vier
Abfragen noch: kein Signal; im Bericht vermerken, dass `messung_roh.txt`
erst später fertig wird; dann den Block unten trotzdem.

**Zeiten der Wächterzeilen** (nur aus dem Protokoll des Starts; Zeit als
Sekunden seit dem Beginn der Aufzeichnung):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6l.env; D="$SH_PR/k6n2"
B=$(sed -n 's/^ *"beginn": \([0-9]*\).*/\1/p' "$D/aufz-aufzeichnung.json" | head -n 1); echo "Beginn der Aufzeichnung: $(date -d "@$B" +%T)"
grep -E '\] \[localization_guard\]: (Wiederfinden: |Bewegung ohne Befehl erkannt|Lokalisierung (FREIGEGEBEN|GESPERRT)|Lokale Kostenkarte|AMCL hat den eindeutigen|Kartenfeste Vollscan)' "$D/raumfahrt.log" \
  | sed -E 's/^.*\] \[([0-9]{10})\.[0-9]+\] \[localization_guard\]: ([^0-9(;:]*(: [A-Za-z_ ]*[A-Za-z_])?).*$/\1 \2/' \
  | awk -v b="$B" '$1 ~ /^[0-9]+$/ { t = $1; $1 = ""; printf "%+d s der Aufzeichnung:%s\n", t - b, $0 }' | tee "$D/waechter_zeiten.txt"
for t in 'Bewegung ohne Befehl erkannt' 'Wiederfinden: Freigabe entzogen' 'Wiederfinden: Suchauftrag' \
    'Wiederfinden: Standort wiedergefunden' 'Wiederfinden: braucht Hilfe' 'Lokale Kostenkarte geleert' 'Lokale Kostenkarte nicht geleert'; do
  echo "$(grep -cF "$t" "$D/raumfahrt.log") $t"; done | tee "$D/waechter_zaehler.txt"
```

## Bericht

Datei `~/handkartierung_bericht_k6n.md`, ohne Kartenbilder, Scans,
Koordinaten und Adressen, Pfade mit `~`, nur Zahlen und Texte der
Werkzeuge:

1. Stand (HEAD), Schritte 0 und 1 (Ausgaben); Christophers Antwort auf A
   wörtlich mit Datum und Uhrzeit.
2. `vor_start.txt`, die letzten Zeilen von `start.txt`, Fehlerzeilen,
   **`zustand1*.txt` und `zustand2*.txt` ganz**; bei Neustarts je Start
   die Dateien aus `start1`, `start2` und der Grund.
3. `aufz.txt` (ohne Zeilen, die mit `[` beginnen), alle Nachrichten von
   Christopher wörtlich mit der Uhrzeit, aus jeder Lesung die Zeilen des
   Leseblocks, je Beobachtung die Zeilen ohne die Sekundenzeilen.
4. Schritt 7: SIGINT-Zeile, `--laeuft`, SIGTERM/SIGKILL, ERROR nach Art
   gezählt, Traceback, Ende von Aufzeichnung und Schleife.
5. **`messung.txt` ganz** (auch die Befehlskette je Fahrt),
   `waechter_zeiten.txt`, `waechter_zaehler.txt`, die Größe der
   Aufzeichnung.
6. Antworten auf die Fragen 1 bis 5, **jeweils nur mit den Zahlen der
   Werkzeuge** (keine eigene Deutung der Ursache); alles, was nicht lief
   oder abwich, und welche Nachrichten F, V, N, X1, X2, M gesendet wurden und
   warum.

Die Aufzeichnungen (`$SH_PR/k6n2/aufz/` und `$SH_PR/k6n2/lauf*/aufz/`) bleiben am Jetson liegen; nicht
löschen, nicht kopieren.

## Ende

Kein Commit, kein Push. An Christopher zuletzt nur: „K-6n fertig, Bericht
unter ~/handkartierung_bericht_k6n.md.“

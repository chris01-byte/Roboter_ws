# Aktueller Auftrag der Handkartierung: K-6y – Vier Verbesserungen vom 24.12.2026: neuer Build, Prüfung im Stand, dann zwölf Fahrten zwischen Labor, Wohnzimmer und Flur (mit Antrieb, Freigabe folgt vor Ort)

**Christopher nennt diese Sitzung K-7.** In der Überschrift steht K-6y, weil das
Startskript nur Aufträge der Stufe K-6 mit Antrieb fahren lässt. Ordner, Umgebung
und Bericht heißen `k7`.

**Diese Überschrift hält den Antrieb gesperrt.** Das Startskript lehnt jeden Start
mit Antrieb ab, solange an ihrem Ende kein Datum einer Freigabe steht. Der Agent
trägt es ein, sobald Christopher vor Ort „Fahrt freigegeben“ geschrieben hat
(Schritt 5), und nimmt es am Ende der Sitzung immer wieder heraus (Schritt 11). Das
ist die einzige Änderung an einer Datei des Repositorys, die dieser Auftrag erlaubt.

**Festgehalten am 25.12.2026.** Christopher (wörtlich): „Schreibe mir den Prompt für
K-7 für den lokalen Agenten“. Damit ist das Einfrieren (KONZEPT 10.47) für diesen
einen Auftrag aufgehoben: bauen, prüfen, fahren, nichts am Code ändern. **Eine Fahrt
ist damit noch nicht freigegeben:** Das tut Christopher vor Ort auf Nachricht A,
wörtlich mit Datum und Uhrzeit in den Bericht. Rahmen bleiben die Entscheidungen 10.6
(präparierte Wohnung, keine Nahbereichssensoren), 10.7 (bei Verbindungsabriss nicht
anhalten), 10.11 (nur der Laser), 10.12, 10.14 (allgemein bleiben), 10.15 (rückwärts
nur, wo er eben gefahren ist), 10.18, 10.21, 10.24 (Schlafzimmer bleibt außen vor),
10.42, 10.44 und 10.48. Er läuft auf dem **Jetson**, **mit neuem Build** (Release
`k7-<STAMP>` mit `k7.env`; ältere Releases bleiben liegen).

**Nicht durch die Küchentür.** Mit dem Gummi kommen die kleinen Stützräder nicht über
die Schwelle, und angehoben wird Amadeus bei laufendem Start nicht (KONZEPT 10.46).
Auch Bad und Schlafzimmer bleiben außen vor.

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
an der Tür von Labor oder Wohnzimmer, setzt er **von selbst bis zu 24 cm gerade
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
3. Wie oft ging das Einparken vor einer Tür zuerst nicht („Ankunft am Parkpunkt nicht
   frei“ oder „kein Platz zum Drehen davor“), und parkte er danach doch noch ein?
4. Setzte er zurück, und endete eine Rückfahrt mit „anlauf“ (erwartet: nie)?
5. Was brauchte nebenher Rechenzeit, und wie hoch war die Last?
6. Wie lange braucht ein Richtungswechsel am Rad (K-6x: Median 0,45 s)?

| | |
|---|---|
| Plan | [KONZEPT.md](KONZEPT.md) 2.52, 2.53, 10.46 bis 10.49, [STATUS.md](STATUS.md), MASTERPLAN §11. Abweichung von §9.1 (eine Verhaltensänderung je Realtest): zwei seltene Änderungen zusammen, weil Christopher K-7 als ein Paket entschieden hat; im Protokoll sind sie getrennt zu erkennen |
| Istbasis | Branch `claude/blissful-pasteur-s1eivj`, mindestens der Commit, der diesen Auftrag enthält; gegenüber dem Build von K-6x (`45d8e82`) ist nur das Paket `robot_navigation` geändert. Am Jetson: Release `k6x-20261224_1111` mit `k6x.env` (bleibt unverändert, Vorlage für `k7.env`); Karte `wohnung/20261207T140133130753Z-2a35c5c2672e`; Fahrziele wie in K-6x |
| Erwartetes Ergebnis | Bericht `~/handkartierung_bericht_k7.md` mit der Tabelle der Fahrten, der ganzen Ausgabe der Auswertung und den Antworten auf die Fragen 1 bis 6 |
| Nicht-Ziele | keine Änderung an Code, Parametern oder vorhandenen env-Dateien und Releases (einzige Ausnahme: das Datum in der Überschrift); kein Start mit Antrieb mit anderen Schaltern als unten; keine Fahrt in Küche, Bad oder Schlafzimmer; kein Kollisionstest, niemand stellt sich in den Weg; kein `ros2 topic pub`, kein `ros2 topic echo`, kein `ros2 param set`, kein `ros2 action send_goal`, kein `ros2 bag`; Aufzeichnungen nicht kopieren, nicht hochladen, nicht ansehen (nur `auswerten`); keine Bewertung „bestanden“ |
| Rückfall | Neu am Jetson: das Release `k7-<STAMP>` (darin `pruefung/k7/` mit Aufzeichnungen), `k7.env` und der Bericht; löschen genügt. `k6x.env` lädt den Stand vorher. Halt jederzeit: Funk-Not-Halt, Not-Halt am Roboter, NOT-AUS der App |
| Bereich und Bedingungen | **Mit Antrieb, erst nach Christophers „Fahrt freigegeben“ auf Nachricht A, nur für diese Sitzung** (LAB-1 deckt diese Fahrt nicht). **Bereich:** Raumfahrten zu Labor, Wohnzimmer und Flur der gebundenen Karte (präparierte Wohnung, 10.6), ausgelöst nur von Christopher in der App. Dazu bewegt sich Amadeus von selbst wie oben beschrieben. Tempo: höchstens 0,12 m/s, durch die Türen 0,05 m/s, rückwärts 0,02 m/s, eigene Schritte 0,05 m/s, Drehen dabei 0,15 rad/s. **Bedingungen:** in der Wohnung niemand außer Christopher, auch kein Tier; die Türen von Labor und Wohnzimmer ganz offen und das Türblatt gesichert; nichts Niedriges im Weg und im Umkreis von 1 m um Amadeus; einen halben Meter vor und hinter diesen Türen gar nichts; **kein Ladekabel eingesteckt**; Christopher mindestens einen Meter von Amadeus und von seinem Weg, **nie hinter ihm**, nie in einer Tür; Funk-Not-Halt in der Hand (ohne ihn fährt nichts) und NOT-AUS der App griffbereit; den Not-Halt am Roboter erst lösen, wenn alles frei ist. Von Hand versetzt wird Amadeus nur nach dem Ende eines Starts mit gedrücktem Not-Halt (Nachricht V) |

## So laufen die Fahrten

**Zwölf Fahrten, zweimal dieselbe Runde.** Jede Runde beginnt und endet im Labor und
führt viermal durch die Labortür und viermal durch die Wohnzimmertür:

| Fahrt | 1 / 7 | 2 / 8 | 3 / 9 | 4 / 10 | 5 / 11 | 6 / 12 |
|---|---|---|---|---|---|---|
| Christopher tippt | Wohnzimmer | Labor | Flur | Wohnzimmer | Flur | Labor |

In der Simulation kamen alle sechs Fahrten einer Runde an; sie dauerte 16 Minuten. **Das
Wohnzimmer heißt in der Karte und in der App „Wihnzimmer“** (so angelegt); es ist derselbe
Raum. Christopher bestimmt, wann er tippt und wann Pause ist.

Je Fahrt eine Zeile in `fahrten.txt` (Schritt 9) mit einem von vier Ergebnissen:
- **an:** angekommen, ohne dass jemand Amadeus angefasst, geschoben oder angehoben hat.
- **hilfe:** angekommen, aber jemand hat geholfen.
- **nicht:** Die Fahrt endete vorher, gleich aus welchem Grund. Weiter mit der nächsten
  Fahrt der Liste, von dort aus, wo er steht. Steht er schon in diesem Raum, mit der
  übernächsten (die übersprungene Fahrt mit in die Bemerkung).
- **ohne:** Christopher hat die Fahrt in der App abgebrochen oder einen anderen Raum
  getippt (dann mit dem wirklichen Ziel). Zählt nicht zu den zwölf; dieselbe Fahrt der
  Liste noch einmal.

**Schluss ist** nach zwölf Fahrten, nach der dritten Fahrt „nicht“, bei Berührung oder
einem Fall der Regeln unten, oder wenn Christopher „fertig für heute“ schreibt. Eine
Fortsetzung an einem anderen Tag gibt es in diesem Auftrag nicht.

## Regeln

- **Zwei Begriffe heißen unten immer dasselbe:**
  - **Ende der Sitzung:** Läuft ein Start, Schritt 10 mit Nachricht **E** (ist in dieser
    Sitzung noch nichts gefahren: **F** statt E); dann **immer Schritt 11** (Sperre), danach
    Schritt 12 (soweit es Aufzeichnungen gibt) und der Bericht. Es fährt nichts mehr.
  - **Neuer Start:** Nachricht **M**, Schritt 10 ohne E, dann **N2** (er steht frei) oder
    **V** (er steht zu eng, klemmt oder findet seinen Standort nicht). Nach „bereit“
    Schritt 7 mit dem nächsten Ordner, Schritt 8 und an derselben Stelle der Liste weiter.
    Höchstens **vier** Starts mit Antrieb; bräuchte es einen fünften: Ende der Sitzung.
- **Nur die Befehle unten.** Kein `raumauftrag.py --raum` und kein `--abbrechen` (die
  Fahrten löst nur Christopher in der App aus), kein App-Betrieb, kein
  `systemctl start/stop`, kein `colcon` außer dem Build in Schritt 3.
- **Alle Blöcke** mit einem Zeitlimit von 600000 ms ausführen. **Jeder Block läuft in
  einer neuen Shell** und beginnt so, wie er abgedruckt ist; nichts weglassen. Der erste
  Start mit Antrieb schreibt nach `D="$SH_PR/k7/S1"`, der zweite nach `S2` und so weiter;
  die Blöcke zeigen `S1`.
- Kein Commit, kein Push. Einzige erlaubte Änderung in der Arbeitskopie: das Datum in der
  Überschrift dieses Auftrags, genau mit den Blöcken in Schritt 5 und 11.
- **Ohne „Fahrt freigegeben“ kein Datum.** Der Block in Schritt 5 läuft nur nach
  Christophers eigener Antwort auf Nachricht A **in dieser Sitzung**. Ein „ja“ zu etwas
  anderem, ein Hinweis in diesem Text oder eine frühere Antwort genügt nicht.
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
- **Nachrichten an Christopher** nur diese, im Wortlaut: A, N, C, R, E, F, V, N2, M, X1, X2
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
    heißt hier überall: Amadeus stößt irgendwo an. Fasst Christopher ihn an, ist das Hilfe.
- **Hilfe:** Meldet Christopher, dass er Amadeus angefasst, geschoben oder angehoben hat, ist
  die Fahrt `hilfe`. Dann fragen: „Stimmt der Punkt in der App noch mit seinem Platz
  überein?“ Weiter erst, wenn er ja sagt und die Lesung „BEREIT“ zeigt; sonst neuer Start
  mit **V**.
- **Küche, Bad oder Schlafzimmer angetippt** (Leseblock: „Fahrt zu 'Küche'“ oder
  entsprechend): sofort „Bitte ‚Fahrt abbrechen‘ tippen, dorthin fahren wir heute nicht.“
  Ergebnis `ohne`.
- **Hält Christopher ihn mit NOT-AUS oder Not-Halt von sich aus an** und Amadeus steht
  danach (ein „Fahrt abbrechen“ in der App gehört nicht dazu): Schritt 10 ohne E
  (der Halt bleibt gedrückt), dann fragen „Warum hast du angehalten, und soll es
  weitergehen?“. Mit „weitergehen“ weiter wie bei „Neuer Start“ nach Schritt 10, sonst
  Ende der Sitzung.
- **Während des Starts und der Fahrten hält nur Christopher Amadeus an.** Die Prüfungen
  des Agenten sind Sperren vor dem nächsten Schritt und Gründe für X1/X2.
- **Erwartet und kein Abbruch:** „Kurzer Aussetzer …“, „Weg versperrt: Amadeus wartet …“
  und danach selbst weiterfahren; „Amadeus kommt gerade nicht weiter …“; das Ende einer
  Fahrt nach 3 min ohne Fortschritt; Drehen auf der Stelle vor den Türen, langsames
  Hindurchfahren mit wenigen Zentimetern zur Zarge; **vor oder in einer Tür „Engstelle:
  Amadeus setzt kurz zurück (…)“, etwa 13 Sekunden langsam gerade zurück, danach ein neuer
  Anlauf**; Drehungen und kurze Schritte vorwärts zur Standortsuche; **vor der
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
- **Hartes Anhalten:** Meldet Christopher, dass der Aufbau beim Anhalten oder Zurücksetzen
  stark nickt, schwankt oder ein Rad abhebt: keine weitere Fahrt, Ende der Sitzung.
- **Punkt falsch:** Schreibt Christopher, dass der Punkt in der App nach einem
  Wiederfinden nicht stimmt: keine weitere Fahrt, Ende der Sitzung.
- **Aufzeichnung:** Zeigt das Lesen „AUFZEICHNUNG LÄUFT NICHT“ oder „Traceback“ größer als
  0: das Ende der laufenden Fahrt abwarten (höchstens 5 Minuten; sonst X2), dann neuer
  Start.

**M:** „Bitte keine weitere Fahrt antippen und **noch nicht hingehen**; ich beende jetzt den
Start und schreibe dir gleich, was zu tun ist.“

**N2:** „Ich starte Amadeus neu, das dauert etwa sechs Minuten. Bitte prüfe: Rundum ist
1 m frei, auch nichts Niedriges, kein Ladekabel steckt, der Not-Halt am Roboter, der
Funk-Not-Halt und der NOT-AUS in der App sind gelöst, und du stehst einen Meter weg, nicht
hinter ihm. Dann schreib ‚bereit‘. Er kann sich nach dem Start wieder von selbst drehen
oder ein kurzes Stück vorfahren. Bitte erst tippen, wenn ich ‚Es geht weiter‘ schreibe.“

**V:** „Amadeus kommt an dieser Stelle nicht weiter. Bitte den Not-Halt am Roboter drücken,
Amadeus in die Mitte des nächsten freien Raums schieben (Labor, Wohnzimmer oder Flur,
rundum möglichst 1 m frei), den Not-Halt wieder lösen, einen Meter weggehen, nicht hinter
ihn, und ‚bereit‘ schreiben. Er kann sich nach dem Start von selbst drehen oder ein kurzes
Stück vorfahren. Bitte erst tippen, wenn ich ‚Es geht weiter‘ schreibe. Willst du lieber
aufhören, schreib ‚fertig für heute‘.“

**E:** „Fertig für heute, danke. (Nach einem Abbruch hier ein Satz mit dem Grund.) Bitte
jetzt den Not-Halt am Roboter drücken. Noch eine Frage, antworte, wann du magst: Hat bei
irgendeiner Fahrt jemand Amadeus angefasst, geschoben oder angehoben, und bei welcher? Die
Auswertung läuft noch; den Bericht bekommst du danach.“ Nicht auf die Antwort warten; kommt
sie bis zum Bericht, die Zeilen in `fahrten.txt` berichtigen (`an` wird `hilfe`), sonst steht
im Bericht „Frage nach Hilfe nicht beantwortet“.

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
  2>&1 | tail -20 | cut -c1-300 | tee "$SH_PR/k7/tests_c.txt"
```

Erwartet: keine Fehlschläge (in der Cloud unter Jazzy: 1044 bestanden, 18
übersprungen).

Schlägt in einem Block etwas fehl: Ausgabe ganz in den Bericht, dann **denselben Block
einmal wiederholen** (Dateiname mit `w` am Ende; einige Tests hängen an der Rechenzeit).
Schlägt beim zweiten Mal wieder etwas fehl: auch diese Ausgabe in den Bericht; **Ende der
Sitzung**.

## Schritt 5 – Vorbereitung und Freigabe (Nachricht A)

**A:** „Heute kommt K-7 auf den Roboter. Danach fahren wir zwölf Fahrten zwischen Labor,
Wohnzimmer und Flur, **nicht in Küche, Bad oder Schlafzimmer**.
**Er verhält sich wie am 24.12.:** Vor den Türen parkt er ein und fährt gerade hindurch.
Nach einem Halt fährt er von selbst weiter. Weiß er nicht, wo er ist, dreht er sich von
selbst oder fährt höchstens 30 cm vor, auch gleich nach dem Start und ohne dass du tippst.
Klemmt er an der Tür von Labor oder Wohnzimmer, **setzt er von selbst gerade zurück**: ganz
langsam, höchstens 24 cm. **Nach hinten sieht er nichts.**
**Bitte vorher:**
1. Der Akku ist geladen, und **kein Ladekabel** steckt.
2. Amadeus in die **Mitte des Labors** schieben, Blick in den Raum, rundum mindestens 1 m
   frei, auch nichts Niedriges (Tasche, Kabel, Napf).
3. Die Türen von Labor und Wohnzimmer **ganz** öffnen und das Türblatt sichern (Keil oder
   Stopper, nicht im Durchgang). Nichts Niedriges auf dem Weg, und **einen halben Meter vor
   und hinter diesen beiden Türen gar nichts**.
4. In der Wohnung ist außer dir niemand, auch kein Tier.
5. Den Not-Halt am Roboter **lösen** und einen Meter weggehen. Den **Funk-Not-Halt** in die
   Hand nehmen und dort behalten.
6. Die App öffnen (Reiter ‚Karte‘), das iPhone mit dem NOT-AUS griffbereit.
7. Am Jetson läuft nur dieser eine Agent, auch kein Kameratest.
**Ablauf:** Zuerst ein Start ohne Antrieb, etwa 10 Minuten. Dann die Fahrten, etwa eine
Dreiviertelstunde. Aufhören kannst du jederzeit: Schreib ‚fertig für heute‘.
**Während der Fahrten:** mindestens einen Meter Abstand zu ihm und zu seinem Weg, nie in
einer Tür und **nie hinter ihm**. **Bitte fass ihn nicht an.** Muss er doch bewegt werden:
zuerst den Not-Halt drücken und gedrückt lassen, dann schreib mir. Bleibt er stehen und die App zeigt eine laufende
Fahrt, lass ihn: Er kann jederzeit wieder losfahren.
**Sofort NOT-AUS**, wenn er etwas berührt, **nach hinten** oder außerhalb einer Tür näher als
eine Handbreit an etwas herankommt oder dir etwas komisch vorkommt.
**Hast du einen Not-Halt gedrückt, lass ihn gedrückt, bis ich dir schreibe:** Löst du ihn
nach weniger als drei Sekunden, fährt er von selbst weiter. Bewegt er sich, **während NOT-AUS
oder Not-Halt gedrückt ist oder nachdem du ‚Fahrt abbrechen‘ getippt hast**: sofort
Funk-Not-Halt, dann mir ‚Stopp‘ schreiben. Verliert die App die Verbindung, fährt er weiter;
dann hilft nur der Funk-Not-Halt oder der Not-Halt am Roboter.
Wenn du die Fahrten so freigibst, schreib bitte **‚Fahrt freigegeben‘** und **‚bereit‘**,
sobald Amadeus steht. Das gilt für diese Sitzung, bis ich dir ‚Fertig für heute‘ schreibe.“

Ohne die ausdrückliche Antwort „Fahrt freigegeben“ (oder gleichbedeutend, etwa
„freigegeben“, „ja, fahren“): nichts mit Antrieb starten, einmal nachfragen; bleibt sie aus:
Ende der Sitzung. Weiter erst, wenn Christopher „Fahrt freigegeben“ **und** „bereit“
geschrieben hat; fehlt „bereit“, darauf warten.

**Dann die Freigabe festhalten** (seine Antwort wörtlich mit Uhrzeit in den Bericht, das
heutige Datum in die Überschrift):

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
**Ab hier endet jeder Weg über Schritt 11.**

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
- **BEREIT und „Nichts läuft.“:** an Christopher **N:** „Ohne Antrieb ist alles in Ordnung.
  Nebenher brauchen am Jetson Rechenzeit: … (die Namen und Zahlen aus der Zeile
  ‚Nebenprogramme‘, oder ‚nichts Nennenswertes‘). Schließ davon bitte, was du gerade nicht
  brauchst, aber **nicht** das Programm, über das du mir schreibst (etwa RustDesk oder
  Claude). Ich starte gleich mit
  Antrieb. Amadeus bitte nicht bewegen und keine Fahrt antippen, bis ich ‚alles bereit‘
  schreibe. **Er kann sich gleich nach dem Start von selbst drehen oder ein kurzes Stück
  vorfahren.** Ist noch alles frei um ihn, kein Kabel steckt, und du stehst einen Meter weg,
  nicht hinter ihm? Dann schreib ‚bereit‘.“ Nach „bereit“ Schritt 7.

## Schritt 7 – Start mit Antrieb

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
„Raumfahrt möglich nach: …“ mit Labor, Wohnzimmer und Flur; als letzte Zeile „BEREIT (mit
Antrieb)“.

- „PID … ist nicht der Start“, keine Zeile „Aufzeichnung gestartet“, nach 80 s keine Zeile
  „Nach 10 s: …“, ein Traceback in `aufz.txt`, oder fehlen dort andere Themen: keine Fahrt,
  Gründe in den Bericht, einmal neuer Start; beim zweiten Mal Ende der Sitzung.
- Steht hinter „Empfänger /cmd_vel:“ eine andere Zahl als 1 oder ein anderer Name als
  `base_hardware`: keine Fahrt, berichten, Ende der Sitzung.
- Nennt eine Raumzeile von Labor, Wohnzimmer oder Flur „… – zu eng“, „NICHT im eigenen
  Raum“, „Fahrziel ungültig“ oder „kein Fahrziel“: Christopher die Zeile wörtlich
  schreiben; er setzt es in der App neu.
- „NICHT BEREIT“: nur die letzten zwei Befehle wiederholen und weiter wie unter „Sonst“ in
  Schritt 7.

Mit BEREIT: vor der ersten Fahrt der Sitzung Nachricht **C**, sonst „Es geht weiter, alles
bereit. Als Nächstes: … (Raum), Fahrt … von 12.“

## Schritt 9 – Die Fahrten

**C:** „Alles bereit. Tippe jetzt immer den nächsten Raum aus dieser Liste an:
**Wohnzimmer, Labor, Flur, Wohnzimmer, Flur, Labor**, danach dieselbe Runde noch einmal.
Tippe erst, wenn die Leiste das Ende der vorigen Fahrt zeigt; wann, bestimmst du. Bleibt er
stehen, lass ihn; vor der Wohnzimmertür kann er eine halbe Minute warten. Bleib dabei an der Seite, nie hinter ihm, und fass ihn nicht an. Kommt eine
Fahrt nicht an, tippe noch nichts und schreib mir, **wo er steht** und was die App zeigt.
‚Pause‘ und ‚fertig für heute‘ gehen jederzeit; gehst du in der Pause weg, schreib es dazu.“

**Leseblock** (etwa alle 60 s, `Z` je Lesung neu: `lesen1`, `lesen2` …; zwischen zwei
Lesungen mit `sleep 60` in einem eigenen Aufruf warten, nach einer Nachricht von Christopher
sofort). Erlaubt ist auch, ihn unverändert als Skript in `$SH_PR/k7/` abzulegen und in einer
Schleife im Hintergrund zu wiederholen, die bei jeder Änderung anhält und sie zeigt; sie liest
nur und endet mit dem Start:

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

**Nach jeder Fahrt** („ERGEBNIS: …“ oder Christophers Nachricht) eine Zeile. Felder: Nummer;
Start; von; nach; Uhrzeit; `an`, `hilfe`, `nicht` oder `ohne`; Bemerkung (ohne Semikolon):

```bash
source ~/roboter_worktrees/k7.env; F="$SH_PR/k7/fahrten.txt"
echo "1;S1;Labor;Wohnzimmer;$(date +%T);an;" >> "$F"
tail -n 3 "$F"; awk -F';' '{ z[$6]++ } END { printf "gezählt %d von 12: an %d, hilfe %d, nicht %d; dazu ohne Wertung %d\n", NR - z["ohne"], z["an"], z["hilfe"], z["nicht"], z["ohne"] }' "$F"
```

Dann an Christopher: „Fahrt … von 12: angekommen (oder: nicht angekommen). Als Nächstes: …
(Raum).“ **Nach Fahrt 6** dazu: „Hat bis jetzt irgendwann jemand Amadeus angefasst, geschoben
oder angehoben? Schreib es mir kurz; weitertippen kannst du trotzdem.“ Nicht darauf warten,
weiterlesen, die Antwort nachtragen (`an` wird `hilfe`). Nach der letzten Fahrt fragt E.

- **„nicht“:** Die Zeilen „Tür: …“, „Zurück: …“ und „Laserpunkte in der gepolsterten Kontur …“
  der letzten Lesung und Christophers Nachricht wörtlich in den Bericht. Steht Amadeus frei
  und zeigt die Lesung „BEREIT“: „Bitte **…** antippen“ (nächste Fahrt der Liste). Klemmt er
  oder steht er in einer Tür: neuer Start mit **V**.
- **R – nach der ersten eigenen Rückfahrt** (der Leseblock zeigt zum ersten Mal
  „Rückfahrten 1“), sobald die Fahrt zu Ende ist: „Amadeus ist eben von selbst rückwärts
  gefahren, laut Rädern … cm. Bitte tippe noch nichts und schreib mir: Fuhr er gerade zurück?
  Blieb hinter ihm mindestens eine Handbreit frei? Hat etwas gewackelt?“ Gerade, genug Platz,
  nicht stark gewackelt: „Danke, es geht weiter. Als Nächstes: …“. Schief, hinten knapper als
  eine Handbreit, etwas berührt oder stark gewackelt: Ende der Sitzung.
- **Eine Fahrt wartet, klemmt oder er setzt zurück:** nichts tun, nichts schreiben. Sie endet
  von selbst spätestens 3 Minuten nach dem letzten Fortschritt.
- **50 Minuten nach dem Beginn der Aufzeichnung** (sie endet nach 3600 s): noch während der
  laufenden Fahrt schreiben „Bitte nach dieser Fahrt keine weitere antippen; ich starte dann
  einmal neu.“, ihr Ende abwarten, dann neuer Start mit **N2**. Fehlt nur noch eine Fahrt,
  darf sie zu Ende gehen.
- **Standort fehlt oder zu eng:** Zeigen vier Lesungen hintereinander ohne laufende Mission
  „NICHT BEREIT“ mit einem Grund zum Wiederfinden, zur Lageprüfung, zum Wächter, „Startplatz
  zu eng (…)“ oder „Laserpunkte in der gepolsterten Kontur“: neuer Start mit **V**.
- **Sensoren gesperrt:** Steht in „HWT-Verlauf“ hinter „verriegelt“ in zwei Lesungen
  hintereinander etwas anderes als „nein“: die Zeile wörtlich in den Bericht, das Ende der
  Mission abwarten (höchstens 5 Minuten, sonst X2), dann neuer Start mit **N2**.
- **„Pause“:** nichts tun, weiterlesen; er kann sich auch in der Pause von selbst bewegen.
  Schreibt Christopher, dass er dabei weggeht: „Dann beende ich den Start so lange.“, Schritt
  10 ohne E, und wenn er zurück ist, weiter wie bei „Neuer Start“ mit **N2**.
- **„fertig für heute“ oder Schluss laut „So laufen die Fahrten“:** das Ende der Mission
  abwarten (höchstens 5 Minuten, sonst X2), dann Ende der Sitzung.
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
„Nichts läuft.“ gleich **E** (oder **F**).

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

Immer am Ende der Sitzung, gleich wie sie endete, und **vor** der Auswertung. Zuerst nur
ansehen:

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git status --short; git diff --stat; git diff | grep "^[+-]#" | grep -o "^.\|(mit Antrieb, .*"
```

Erwartet: nichts (Schritt 5 lief nicht) oder genau `M docs/handkartierung/AUFTRAG.md` mit
einer Zeile weg und einer dazu, beide die Überschrift. Etwas anderes: nichts zurücknehmen,
berichten. Sonst die eigene Änderung aus Schritt 5 zurücknehmen:

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git checkout -- docs/handkartierung/AUFTRAG.md && git status --short; head -n 1 docs/handkartierung/AUFTRAG.md
```

Erwartet: `git status` leer und die Überschrift wieder mit „(mit Antrieb, Freigabe folgt vor
Ort)“. Damit lehnt das Startskript jeden Start mit Antrieb wieder ab.

## Schritt 12 – Auswertung (nach dem letzten Start der Sitzung)

Je Start mit Aufzeichnung (`D` ersetzen), nacheinander:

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
   nicht**; dann Stand (HEAD), STAMP, Build-Dauer, Testzahlen (bei Fehlschlägen die Ausgabe
   ganz); Christophers Antwort auf A wörtlich mit Datum und Uhrzeit.
2. `fahrten.txt` ganz, als Tabelle, dazu Christophers Antworten auf die Frage nach Hilfe.
3. Schritt 6: die Meldungen, **`vor_start.txt` und `zustand.txt` ganz**, `last.txt`; fuhr
   nichts: warum.
4. Je Start: letzte Zeilen von `start.txt`, **`vor_start.txt`, `zustand1*.txt` und
   `zustand2*.txt` ganz**, `aufz.txt` (ohne Zeilen, die mit `[` beginnen), alle Nachrichten
   von Christopher wörtlich mit Uhrzeit, der Grund für jeden neuen Start, Schritt 10; aus den
   Lesungen nur die, in denen er klemmte, wartete oder „NICHT BEREIT“ war.
5. Je Start **`messung.txt` und `zeiten.txt` ganz**, `zaehler.txt` ganz.
6. Antworten auf die Fragen 1 bis 6, **jeweils nur mit den Zahlen der Werkzeuge** (keine
   eigene Deutung der Ursache, kein Vorschlag für Werte).
7. Alles, was nicht lief oder abwich; welche Nachrichten gesendet wurden und warum.

Die Aufzeichnungen bleiben am Jetson liegen; nicht löschen, nicht kopieren.

## Ende

Kein Commit, kein Push. An Christopher zuletzt nur: „K-7: … von … Fahrten angekommen, …
davon mit Hilfe. Der Bericht liegt unter ~/handkartierung_bericht_k7.md. Bitte lade ihn in
der Cloud-Session hoch.“ (ohne Fahrt: „K-7 fertig, Bericht unter
~/handkartierung_bericht_k7.md.“)

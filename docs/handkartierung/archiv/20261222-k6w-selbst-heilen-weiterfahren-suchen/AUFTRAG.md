# Aktueller Auftrag der Handkartierung: K-6w – Selbst heilen, selbst weiterfahren, Standort selbst suchen: neuer Build, Prüfung im Stand, dann zwei Läufe mit Raumfahrten (mit Antrieb, freigegeben am 22.12.2026) – ausgeführt am 22./23.12.2026, archiviert

Das Datum in der Überschrift ist der Tag, an dem die Freigabe festgehalten
wurde (das Prüfwerkzeug nimmt den Auftrag höchstens 14 Tage danach an).
Freigegeben ist die Fahrt erst mit Christophers Antwort auf Nachricht A.

**Festgehalten am 22.12.2026.** Christopher hat nach K-6v vorgegeben (KONZEPT
10.42, wörtlich): „Die Durchfahrt zur Küche hat mir gefallen, daran ändern
wir erst mal nichts weiter, die anderen probleme stehen im bericht und
benötigen eine dringende umsetzung.“ Die Umsetzung ist gebaut und in der
Simulation geprüft (KONZEPT 2.48). Die Probe am Roboter hat er am
22.12.2026 freigegeben (KONZEPT 10.43, wörtlich „ja“ auf die Frage „Gibst du
die Probe K-6w am Roboter mit Antrieb unter diesen Bedingungen frei?“).
Rahmen bleiben die Entscheidungen 10.6 (präparierte Wohnung, keine
Nahbereichssensoren), 10.7 (bei Verbindungsabriss nicht anhalten), 10.11 (nur
der Laser), 10.12 (Bremszeit 100 ms), 10.13 (freies Erproben), 10.14
(allgemein bleiben), 10.18 (drehen trotz blindem Heck: „Ja das darf er“),
10.21 (Startplatz 20 cm) und 10.24 (Schlafzimmer bleibt außen vor). Er wird
aktiv, sobald Christopher ihn übergibt. **Freigegeben ist die Fahrt erst mit
Christophers ausdrücklicher Antwort „Fahrt freigegeben“ auf Nachricht A**
(wörtlich mit Datum und Uhrzeit in den Bericht); ohne sie startet nichts mit
Antrieb. Er läuft auf dem **Jetson**, **mit neuem Build** (Release
`k6w-<STAMP>` mit `k6w.env`; die Releases von K-6q und K-6v bleiben liegen).

**Warum es ihn gibt:** In K-6v kamen nur 4 von 31 Fahrten an. Die Küchentür
gelang; die anderen Fahrten scheiterten daran, dass Amadeus nach einem Halt
nicht weiterfuhr. Seither im Code, alles nur mit Schaltern (Vorgabe aus):

1. **`--sensorheilung`:** Setzen Kreisel oder Radsensoren aus, hält Amadeus
   sofort an (dieselben Grenzen wie bisher). Sind sie 1 s lang wieder gesund,
   geht die laufende Raumfahrt weiter, statt bis zum Neustart zu sperren (ab
   dem dritten Halt in 60 s nach 5 s). Solange die Radmessung fehlt, meldet
   der Antrieb der Odometrie Stillstand; vorher rechnete sie mit dem letzten
   Tempo weiter.
2. **`--weiterfahren`:** Gibt Nav2 auf, behält Amadeus den Auftrag, wartet im
   Stand, löscht alte Marken dicht um sich aus der lokalen Kostenkarte und
   schickt dasselbe Ziel wieder los (höchstens 3 min ohne Fortschritt).
   NOT-AUS und „Fahrt abbrechen“ beenden die Fahrt wie bisher, ebenso, wenn
   ihn jemand mit einer Drehung von Hand bewegt.
3. **`--wiederfinden selbst`** (nur Lauf 2, nur mit `--heck-bestaetigt`):
   Erkennt Amadeus seinen Standort nicht, dreht er sich von selbst um 90°
   oder fährt 0,15 bis 0,30 m gerade vor und sucht neu, **auch gleich nach
   dem Start und ohne Auftrag**; höchstens dreimal von jeder Art, neue
   Bewegungen erst, wenn der Standort 30 s am Stück bestätigt war.
   Verrutscht der Standort im Stand, rückt er ihn nach.
4. **Immer aktiv, ohne Schalter:** Antwortet ein Motor auf den Stopp-Befehl
   nicht, wird er wiederholt, bis beide Motoren ihn bestätigt haben.

**Eine Regel für jeden Halt durch einen Menschen:** Nach NOT-AUS in der App,
„Fahrt abbrechen“ oder Not-Halt am Gerät (Motoren länger als 3 s stumm, auch
schon beim Start) bewegt sich **nichts von selbst, bis ein neuer
Raumauftrag läuft**: kein Weiterfahren, kein Umsehen. Seinen Standort sucht
er dann nur im Stand.

An der Durchfahrt durch enge Türen (Einparken, Annäherung) ist nichts
geändert. Angelernte Durchfahrten nutzt Amadeus mit `--annaeherung` nicht
mehr.

**Zwei Läufe, damit klar bleibt, was wirkt:** Lauf 1 mit Selbstheilung und
Weiterfahren, Standortsuche wie in K-6v nur im Stand (`suchen`): Amadeus
bewegt sich nur in Raumfahrten. Lauf 2 dazu mit `selbst`. **Geht in Lauf 1
etwas an der Sicherheit schief (Regeln unten), gibt es keinen Lauf 2.**

**Noch nie unter Humble und nie am Roboter gelaufen** sind alle drei
Schalter. Darum prüft Schritt 4 die Tests am Jetson und Schritt 6 den Start
ohne Antrieb. **Erst danach fährt etwas.**

**Bekannte Grenzen:** Bad → Flur ist sehr eng; in der Simulation gelingt es
erst nach mehreren selbständigen Anläufen (bis etwa 4 Minuten). Der Laser
sieht nur eine Ebene auf etwa 75 cm Höhe und nach hinten nichts (Mast).
Zurücksetzen gibt es mit diesem Stand nicht (`--freikommen` bleibt aus). Hat
ihn jemand angehalten und kennt er seinen Standort nicht, kommt er an einer
nicht eindeutigen Stelle nicht allein weiter: Die App sendet ohne Standort
keinen Auftrag (dann Schritt 10b). Lehnt die App einen Auftrag ab, weil die
„jüngste Lageprüfung“ nicht bestätigt, genügt noch einmal antippen. Wie stark
Amadeus drückt, wenn er beim Drehen hinten an etwas Festes stößt, ist nicht
gemessen (KONZEPT 10.18); er bricht nach höchstens etwa 2,5 s ohne Bewegung
ab.

**Was sich für Christopher ändert:**
- Bleibt Amadeus in einer Fahrt stehen, **fährt er von selbst weiter**,
  sobald es geht. Die App sagt, worauf er wartet. Nicht hingehen, solange die
  Leiste eine laufende Fahrt zeigt; wer das nicht will, tippt „Fahrt
  abbrechen“ oder den NOT-AUS. Danach bleibt er stehen, bis wieder jemand
  „Hinfahren“ tippt.
- In Lauf 2 **dreht oder bewegt er sich auch ohne Auftrag** ein kurzes
  Stück, wenn er nicht weiß, wo er ist.

**Fragen dieses Auftrags** (beantwortet die Ausgabe der Werkzeuge mit Zahlen,
nicht der Agent durch Deuten):
1. Läuft der neue Stand unter Humble: Tests (Schritt 4), Start ohne und mit
   Antrieb mit allen Schaltern, letzte Zeile „BEREIT“?
2. Radsensoren und Kreisel: Wie oft hielt die Sensorprüfung an, wie lange je
   Halt, ging die Fahrt danach von selbst weiter, gab es eine Verriegelung?
   Wie oft im Stand mit Antrieb, je 3 min ohne und mit Aufzeichnung?
3. Weiterfahren: Wie oft wartete eine Raumfahrt, weshalb, wie lange, und wie
   endete sie?
4. „collision ahead“: Wie oft, und fuhr Amadeus nach dem Löschen der alten
   Marken weiter?
5. Standort (Lauf 2): Wie oft verloren, wie wiedergefunden (im Stand, nach
   wie vielen Drehungen und Schritten), nach welcher Zeit; wie oft
   nachgerückt?
6. Wie viele Fahrten, wie viele angekommen, je Raum und Lauf; an der
   Küchentür: was sah Christopher?
7. Last: Welche Prozesse brauchen wie viel Rechenzeit (ohne Antrieb im
   Stand, mit Antrieb im Stand)?
8. Lauf 3 von K-6v, neu ausgewertet: Lücken im Takt (Zeile „stockungen“),
   „collision ahead“ und Laserpunkte in der Kontur.

| | |
|---|---|
| Plan | [KONZEPT.md](KONZEPT.md) Stufe K-6 (Abschnitte 2.47, 2.48, 10.13, 10.14, 10.18, 10.42, 10.43), [STATUS.md](STATUS.md), MASTERPLAN §9.1 (zwei Verhaltensänderungen in Lauf 1, die nur zusammen wirken; die dritte getrennt in Lauf 2) und §11 |
| Istbasis | Branch `claude/blissful-pasteur-s1eivj`, mindestens der Commit, der diesen Auftrag enthält; gegenüber dem Build von K-6v (`d399d1d`) geändert die Pakete `base_hardware`, `mission_manager`, `robot_bringup`, `robot_navigation` und `robot_state_estimation`. Am Jetson: Release `k6v-20261221_1846` mit `k6v.env` (bleibt unverändert, Vorlage für `k6w.env`); neu das Release `k6w-<STAMP>` mit `k6w.env`; Karte `wohnung/20261207T140133130753Z-2a35c5c2672e`; Fahrziele wie in K-6v |
| Erwartetes Ergebnis | Bericht `~/handkartierung_bericht_k6w.md` mit der ganzen Ausgabe der Auswertungen, den Zählern und den Antworten auf die Fragen 1 bis 8 |
| Nicht-Ziele | keine Änderung an Code, Parametern oder vorhandenen env-Dateien und Releases; **kein Start mit Antrieb mit anderen Schaltern als in den Schritten 7 und 11b**; kein `--freikommen`; kein Kollisionstest; kein `ros2 topic pub`, kein `ros2 topic echo`, kein `ros2 param set`, kein `ros2 action send_goal`, kein `ros2 bag`; die Aufzeichnungen nicht kopieren, nicht hochladen, nicht ansehen (nur `auswerten`); keine Bewertung „bestanden“; keine Werte dieser Wohnung als Vorschlag für Code oder Profile (KONZEPT 10.14, 10.25) |
| Rückfall | Neu am Jetson: das Release `k6w-<STAMP>` (darin `pruefung/k6w/` mit Aufzeichnungen), `k6w.env` und der Bericht; löschen genügt. Jeder Schalter einzeln weglassen: ohne alle drei fährt derselbe Stand wie K-6v (dazu nur der wiederholte Stopp-Befehl). Halt jederzeit: Funk-Not-Halt, Not-Halt am Roboter, NOT-AUS der App |
| Bereich und Freigabe | **Mit Antrieb, freies Erproben (KONZEPT 10.13):** Raumfahrten zu den Räumen der gebundenen Karte mit Fahrziel (die präparierte Wohnung, 10.6), nie das Schlafzimmer (10.24). Ausgelöst nur von Christopher in der App („Hinfahren“), wohin, wie oft und in welcher Reihenfolge er will. Dazu, wie freigegeben (10.43): Amadeus fährt nach einem Halt **von selbst weiter**; in Lauf 2 **dreht und fährt er kurze Stücke von selbst**, auch gleich nach dem Start. **Zwei freiwillige Proben** standen nicht in der Freigabefrage; Christopher gibt sie mit seiner Antwort auf Nachricht A frei oder lässt sie weg: sich in Lauf 1 höchstens zweimal in den Weg stellen (Nachricht C), Amadeus in Lauf 2 einmal im Stand von Hand versetzen (Nachricht D). LAB-1 deckt diese Fahrt nicht; freigegeben ist sie durch KONZEPT 10.43 und Christophers Antwort „Fahrt freigegeben“ auf Nachricht A, für diese eine Sitzung. Tempo wie bei jeder Raumfahrt (Regler höchstens 0,10 m/s, Glätter höchstens 0,12 m/s), durch die enge Tür 0,05 m/s, eigene Schritte zur Standortsuche 0,05 m/s, Drehen dabei 0,15 rad/s. Bedingungen: in der Wohnung niemand außer Christopher, auch kein Tier; die Türen auf seinem Weg ganz offen und das Türblatt gesichert; nichts Niedriges im Weg und **nichts Niedriges im Umkreis von 1 m um Amadeus**; **kein Ladekabel eingesteckt**; Christopher mindestens einen Meter von Amadeus und von seinem Weg (Ausnahme: Nachricht C), nie direkt hinter ihm, nie in einer Tür; Funk-Not-Halt in der Hand (ohne ihn fährt nichts) und NOT-AUS der App griffbereit; den Not-Halt am Roboter erst lösen, wenn alles frei ist, und danach einen Meter weggehen. Von Hand versetzen nur bei „braucht Hilfe“, wie in Nachricht D und nach dem Ende eines Starts mit gedrücktem Not-Halt |


## Regeln

- **Nur die Befehle unten.** Kein `ros2 topic pub` (mit Antrieb führe jeder
  Befehl auf `/cmd_vel*` den Antrieb), kein `ros2 topic echo`, kein
  `ros2 param set`, kein `ros2 action send_goal`, kein `ros2 bag`, kein
  `raumauftrag.py --raum` und kein `--abbrechen` (die Fahrten löst nur
  Christopher in der App aus), kein App-Betrieb, kein
  `systemctl start/stop`, kein `colcon` außer dem Build in Schritt 3.
- **Alle Blöcke** mit einem Zeitlimit von 600000 ms ausführen. **Jeder Block
  läuft in einer neuen Shell** und beginnt so, wie er abgedruckt ist (`cd`,
  `source …env`, `D=…`, `E=…`); nichts weglassen.
- Keine eigene Code- oder Parameteränderung, kein Commit oder Push.
- **Keine Kartenbilder, Scans, Koordinaten, Adressen im Chat oder im
  Bericht.** Raumnamen, Zustände, Zeiten, Abstände und Zählwerte dürfen
  hinein. Aus dem Protokoll des Starts nur die Zeilen unten (Fehlerzeilen
  mit `#` statt Kommazahlen). **Die Aufzeichnungen (`…/aufz/`) werden nie
  geöffnet, kopiert oder angezeigt**; aus ihnen kommt nur, was `auswerten`
  ausgibt; die Dateien `messung*.json` bleiben am Jetson.
- **Eine Aufzeichnung nicht während der Aufnahme auswerten** (SQLite-Sperre);
  nie zwei Auswertungen zugleich.
- Signale nur als **genau ein** SIGINT an den geprüften Start (Schritte 6
  und 11); kein `pkill -f`, kein `killall`, kein `kill -9`, nie an die
  Prozessgruppe, **kein Signal an die Aufzeichnung**, an eine Beobachtung
  oder ihre Schleife (sie enden von selbst, wenn der Start endet).
- **Am Roboter läuft nur dieser eine Agent.** Taucht ein anderer Start, ein
  anderer Agent oder eine fremde Datei im eigenen Prüfordner auf: nichts
  beenden, nichts starten, Christopher fragen, die Antwort in den Bericht.
- **Nachrichten an Christopher** nur diese, im Wortlaut: A, T, N, C, D, E,
  F, V, K, K2, N2, M, X1, X2, „Es geht weiter, alles bereit.“ und
  Rückfragen in den Fällen dieser Regeln (auch „War das Nicken oder
  Schwanken leicht oder stark?“ und „Ist der Not-Halt am Roboter gelöst?“).
  **Nach A, T, V, N, K2, N2 und jeder Rückfrage auf seine Antwort warten**;
  nach C, D, E, F, K, M, X1 und X2 nicht. Seine Nachrichten wörtlich mit
  der Uhrzeit, zu der der Agent sie liest (`date +%T`), in den Bericht.
- **Freies Erproben (KONZEPT 10.13):** Nach C und D entscheidet Christopher,
  wohin und wie oft Amadeus fährt. Der Agent bittet nicht um Fahrten, liest
  durchgehend mit (Schritt 10) und meldet sich nur, wenn etwas gefährlich
  ist, Amadeus festsitzt (10b) oder die Messung nicht mehr läuft. Ein Lauf
  endet mit Christophers „weiter“ (dann Lauf 2) oder „fertig“ (dann Ende).
- **Abbruch-Nachrichten** (danach sofort, ohne auf Antwort zu warten,
  Schritt 11 mit Nachricht E, kein weiterer Lauf):
  - **X1:** „Bitte sofort den Funk-Not-Halt oder den Not-Halt am Roboter
    drücken.“ – wenn sich Amadeus **in Lauf 1** ohne laufende Mission bewegt
    hat (die Zeile „Vor der Mission: …“ bzw. „Ohne Mission (ganze
    Beobachtung): …“ am Ende einer Beobachtung zeigt Befehle ≠0 auf
    `/cmd_vel` über 0; in der Folgedatei einer Fahrt – erste Missionszeile
    „Mission: läuft“ ohne „Fahrt zu“ – gilt „Vor der Mission“ nicht); wenn
    Christopher meldet, dass Amadeus **nach einem NOT-AUS, einem Not-Halt
    oder „Fahrt abbrechen“ losfährt, sich dreht oder vorfährt**, bevor er
    einen neuen Raum angetippt hat (beide Läufe); wenn er sich in
    Lauf 2 **weiter als etwa einen halben Meter am Stück** oder schneller
    als im Schritttempo ohne Auftrag bewegt, rückwärts fährt oder nicht
    aufhört, sich zu drehen; oder wenn die App „keine Verbindung“ zeigt und
    laut Beobachtung noch eine Mission läuft. **In Lauf 2 sind kurze
    Drehungen und Schritte ohne Auftrag gewollt**, solange die App keinen
    bestätigten Standort zeigt; Befehle ≠0 ohne Mission sind dort allein
    kein Grund für X1.
  - **X2:** „Bitte sofort den NOT-AUS in der App drücken.“ – wenn ein
    Werkzeug etwas Unerwartetes zum Antrieb meldet und Amadeus fährt.
  - **Schreibt Christopher „Stopp“** (er hat einen Halt gedrückt) oder
    meldet er eine **Berührung**: keine Nachricht (bei Berührung mit noch
    fahrendem Amadeus X1), sofort Schritt 11.
- **Drückt Christopher von sich aus den NOT-AUS:** kein Abbruch, wenn
  Amadeus danach steht. Der Lauf ist damit zu Ende (Schritt 11, der NOT-AUS
  bleibt gedrückt); ob Lauf 2 noch kommt, entscheidet Christopher.
- **Während des Starts und der Fahrten hält nur Christopher Amadeus an**
  (NOT-AUS, Funk-Not-Halt, Not-Halt). Die Prüfungen des Agenten sind
  Sperren vor dem nächsten Lesen und Gründe für X1/X2.
- **Erwartet und kein Abbruch:** ein Halt mit dem Text „Kurzer Aussetzer …“
  oder „Weg versperrt: Amadeus wartet …“, danach selbst weiterfahren;
  „Amadeus kommt gerade nicht weiter …“; mehrere Anläufe hintereinander; das
  Ende einer Fahrt nach 3 min ohne Fortschritt; Drehen auf der Stelle vor
  engen Türen, langsames Hindurchfahren mit wenigen Zentimetern zur Zarge;
  in Lauf 2 Drehungen und kurze Schritte zur Standortsuche. „NICHT BEREIT“
  zwischen den Fahrten mit einem Grund zum Wiederfinden, zur Lageprüfung,
  zum Wächter, zur HWT-Prüfung oder „Startplatz zu eng (…)“. **Jeder andere
  Grund** (etwa Fahrbefehlskette, NOT-AUS-Kette, Kollisionsmonitor, Fahrtor,
  Anfahrverhalten, Drehgrenze, Umfahren, Einparken, Lage des Lasers,
  unbekannte Knoten, Absender): **M** und Schritt 11; läuft dabei eine
  Mission: **X2**.
- **Hartes Anhalten:** Meldet Christopher, dass der Aufbau beim Anhalten
  stark nickt, schwankt oder kippelt, oder dass ein Rad abhebt oder
  rutscht: keine weitere Fahrt, Schritt 11. Ist seine Antwort dazu unklar:
  einmal fragen „War das Nicken oder Schwanken leicht oder stark?“; ohne
  klare Antwort gilt es als stark.
- **Punkt falsch:** Schreibt Christopher, dass der Punkt in der App nach
  einem Wiederfinden nicht stimmt: keine weitere Fahrt, M, Schritt 11, kein
  Lauf 2.
- **Aufzeichnung:** Zeigt das Lesen „AUFZEICHNUNG LÄUFT NICHT“ oder
  „Traceback“ größer als 0: **M:** „Die Aufzeichnung ist zu Ende. Bitte
  keine weitere Fahrt antippen; ich beende jetzt den Start.“ Läuft gerade
  eine Mission, ihr Ende abwarten (höchstens 5 Minuten; sonst X2), dann
  Schritt 11.
- **Neustarts:** höchstens **zwei** je Lauf (Schritte 7 und 10a/10b
  zusammen). Ist die Grenze erreicht: Schritt 11, danach E, Schritt 12.
- **Ein Schalter für alles:** Jeder Block setzt selbst `E=…`. In **Lauf 1**
  und Schritt 6a gilt überall
  `E="--wiederfinden suchen --bewegung-scharf --einparken --annaeherung --sensorheilung --weiterfahren"`,
  in **Lauf 2** und Schritt 6 überall
  `E="--wiederfinden selbst --heck-bestaetigt --bewegung-scharf --einparken --annaeherung --sensorheilung --weiterfahren"`,
  und `D="$SH_PR/k6w/L1"` bzw. `D="$SH_PR/k6w/L2"`. Die Blöcke unten zeigen
  Lauf 1; für Lauf 2 nur `D` und `E` so ersetzen.
- **AN-AUS (die Probe fällt heute aus):** gilt nach Schritt 4 (Tests zweimal
  fehlgeschlagen) oder nach Schritt 6 (die Fälle dort). Dann fährt heute
  nichts: kein Start mit Antrieb, Nachricht F, Bericht, Ende.


## Schritt 0 – Bestand

```bash
date -Iseconds
cd ~/roboter_worktrees/selbstheilung-v2
python3 tools/kartierung/roboterknoten.py; echo "exit=$?"
ls -d ~/.local/share/amadeus/releases/k6v-20261221_1846 ~/roboter_worktrees/k6v.env \
  ~/.local/share/amadeus/releases/k6v-20261221_1846/pruefung/k6v/lauf3/aufz \
  ~/.local/share/amadeus/releases/ap06-20261010T070231Z/native-install/behaviortree_cpp/share/behaviortree_cpp/cmake \
  2>&1 | sed "s|$HOME|~|g"
for p in ~/roboter_worktrees/k6w.env ~/.local/share/amadeus/releases/k6w-*; do
  [ -e "$p" ] && echo "GIBT ES SCHON: $p" | sed "s|$HOME|~|g"; done
df -B1G --output=avail ~ | tail -n 1; free -m | sed -n 2p; nproc
git status --short
```

Erwartet: „Keine Amadeus-Knoten aktiv.“ (exit=0); alle vier Pfade aus `ls`
vorhanden; keine Zeile „GIBT ES SCHON“; mindestens **10** GB frei;
`git status` gibt nichts aus.

- Läuft ein Robotik-Stack: nichts beenden, berichten, Ende.
- Fehlt nur `lauf3/aufz`: Schritt 2b entfällt, weiter.
- Fehlt das Release, `k6v.env` oder der Ordner von `behaviortree_cpp`,
  steht eine Zeile „GIBT ES SCHON“ da, oder zeigt `git status` etwas:
  berichten, Christopher fragen, ohne seine Antwort nichts bauen, nichts
  starten.
- Weniger als 10 GB frei: berichten, Ende.

## Schritt 1 – Stand holen

**Woher dieser Auftrag gelesen wird:** Bis zum `git pull` liegt in der
Arbeitskopie ein älterer Stand. Darum diesen Auftrag zuerst aus dem geholten
Stand lesen, ohne die Arbeitskopie zu ändern:

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git fetch origin claude/blissful-pasteur-s1eivj && git show origin/claude/blissful-pasteur-s1eivj:docs/handkartierung/AUFTRAG.md > /tmp/auftrag_k6w.md && head -n 1 /tmp/auftrag_k6w.md
```

Erwartet: die Überschrift dieses Auftrags (K-6w). Scheitert `git fetch` an
der Namensauflösung, den Block einmal nach 30 s wiederholen. Dann:

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git status --short && git pull --ff-only && git rev-parse HEAD
head -n 1 docs/handkartierung/AUFTRAG.md
echo "Pakete seit dem Build von K-6v: $(git diff --name-only d399d1d HEAD -- src/ | cut -d/ -f2 | sort -u | tr '\n' ' ')"
grep -cF "SENSORHEILUNG_TOR = {'hwt_selbstheilung': True}" src/robot_bringup/launch/raumfahrt_kern.launch.py
grep -cF "WEITERFAHREN = 'weiterfahren'" src/robot_bringup/launch/raumfahrt_kern.launch.py
grep -cF "WIEDERFINDEN_VERLANGT = {'selbst': 'wiederfinden_heck_bestaetigt'}" src/robot_bringup/launch/raumfahrt_kern.launch.py
grep -c "^HWT_WEITERFAHRT_RADLUECKE_S = 3.0" src/robot_navigation/robot_navigation/cmd_vel_mission_gate.py
grep -c "^LOOK_AROUND_LOCK_TEXTS = {" src/robot_navigation/robot_navigation/cmd_vel_mission_gate.py
grep -cF "STILLSTAND_THEMA = '/fusion/hwt601/stillstand'" src/robot_bringup/launch/raumfahrt_basis.launch.py
grep -c "^class OwnMotionWatch" src/robot_navigation/robot_navigation/localization_look_around.py
grep -cF "p.add_argument('--weiterfahren'" tools/kartierung/raumfahrt_pruefen.py
grep -cF "STAND_DER_AUSWERTUNG = 'Stand der Auswertung raumfahrt_messung 11'" tools/kartierung/raumfahrt_messung.py
python3 -c "
import sys; sys.path.insert(0, 'tools/kartierung')
import raumfahrt_pruefen as rf
print('Freigabe im Auftrag:', rf.auftrag_gruende(rf.auftrag_titel()) or 'in Ordnung')"
```

Erwartet: `git status` leer, `pull` ohne Fehler, die Überschrift dieses
Auftrags, „Pakete seit dem Build von K-6v: base_hardware mission_manager
robot_bringup robot_navigation robot_state_estimation“, dann neunmal `1`
und „Freigabe im Auftrag: in Ordnung“. Jede Abweichung: nichts bauen, nichts
starten, berichten, Ende. (Steht dort statt „in Ordnung“ ein Grund mit dem
Datum, geht die Uhr des Jetson falsch oder die Freigabe ist älter als 14
Tage: berichten, Ende.)

## Schritt 2 – Auswertung prüfen, Lauf 3 von K-6v nachholen

**2a – Tests der Auswertung** (lädt die Bausteine aus dem Quelltext dieses
Stands, darum genügt hier `k6v.env`):

```bash
source ~/roboter_worktrees/k6v.env && cd "$SH_SRC" && \
env -u CYCLONEDDS_URI ROS_DOMAIN_ID=227 ROS_LOCALHOST_ONLY=1 python3 -m pytest -q -p no:cacheprovider \
  tools/kartierung/test_raumfahrt_messung.py tools/kartierung/test_raumfahrt_messung_spur.py \
  tools/kartierung/test_raumfahrt_messung_freikommen.py tools/kartierung/test_raumfahrt_messung_teilc.py \
  2>&1 | tail -3
```

Erwartet: keine Fehlschläge (in der Cloud unter Jazzy: 221 bestanden, 1 übersprungen; die Zahlen
sind nur ein Anhalt). Schlägt etwas fehl: Ausgabe ganz in den Bericht, 2b
entfällt, weiter mit Schritt 3.

**2b – Lauf 3 von K-6v neu auswerten** (nur lesend; die alte Datei bleibt):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6v.env; L="$SH_PR/k6v/lauf3"
nohup python3 tools/kartierung/raumfahrt_messung.py auswerten "$L/aufz" --json "$L/messung11.json" \
  > "$L/messung11_roh.txt" 2>&1 < /dev/null &
echo $! > "$L/messung11.pid"; Q=$(cat "$L/messung11.pid"); echo "Auswertung PID $Q"
for i in $(seq 270); do [ -d "/proc/$Q" ] || break; sleep 2; done
if [ -d "/proc/$Q" ]; then echo "AUSWERTUNG LÄUFT NOCH"; else
  grep -v "^\[" "$L/messung11_roh.txt" | sed "s|$HOME|~|g" > "$L/messung11.txt"; head -n 2 "$L/messung11.txt"
  grep -E "^FEHLER|^Traceback" "$L/messung11.txt" | cut -c1-600; fi
```

Erwartet: Die erste Zeile endet mit „Stand der Auswertung raumfahrt_messung
11“. „AUSWERTUNG LÄUFT NOCH“: den Block ab `for i in …` bis zu dreimal
wiederholen (mit `L=…` und `Q=$(cat "$L/messung11.pid")` davor); danach
ohne sie weiter, **aber nicht bauen, solange sie läuft**, höchstens
30 Minuten. Ein Fehler darin: in den Bericht, weiter. `messung11.txt` kommt
ganz in den Bericht (Frage 8).

## Schritt 3 – Neues Release und Build

```bash
STAMP=$(date +%Y%m%d_%H%M); echo "STAMP=$STAMP"
```

Dann (`STAMP` von oben einsetzen; nichts Vorhandenes wird überschrieben):

```bash
STAMP=<STAMP>; R=~/.local/share/amadeus/releases/k6w-$STAMP
[ ! -e "$R" ] && [ ! -e ~/roboter_worktrees/k6w.env ] && mkdir -p "$R/pruefung" && \
  cp ~/roboter_worktrees/k6v.env ~/roboter_worktrees/k6w.env && echo angelegt
```

In `~/roboter_worktrees/k6w.env` mit dem Datei-Werkzeug nur die Zeile
`export SH_REL=…` auf `$HOME/.local/share/amadeus/releases/k6w-<STAMP>`
ändern. Prüfen:

```bash
source ~/roboter_worktrees/k6w.env; echo "rc=$?"; echo "$SH_SRC $SH_REL $SH_PR" | sed "s|$HOME|~|g"
printenv AMENT_PREFIX_PATH | tr ':' '\n' | grep -c "roboter_ws/install"
diff ~/roboter_worktrees/k6v.env ~/roboter_worktrees/k6w.env
mkdir -p "$SH_PR/k6w/L1" "$SH_PR/k6w/L2"
```

Erwartet: „angelegt“; `rc=0`; `SH_SRC` ist
`~/roboter_worktrees/selbstheilung-v2`, `SH_REL` und `SH_PR` liegen unter
`k6w-<STAMP>`; Zähler `0`; `diff` zeigt genau die eine Zeile. Fehlt
„angelegt“: nichts bauen, berichten, Ende. **Jeder ROS-Befehl ab hier
beginnt mit `source ~/roboter_worktrees/k6w.env`.**

Build (wie in K-6v, dieselben 14 Pakete, etwa 3 Minuten):

```bash
source ~/roboter_worktrees/k6w.env && cd "$SH_SRC" && \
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
  2>&1 | tee "$SH_PR/k6w/build.log" | tail -25; echo "rc=${PIPESTATUS[0]} dauer_s=$SECONDS"
```

Danach prüfen, dass der Install diesem Stand entspricht:

```bash
source ~/roboter_worktrees/k6w.env; I="$SH_REL/product-install"; cd "$SH_SRC"
ls "$I" | wc -l
for m in robot_navigation.cmd_vel_mission_gate robot_navigation.localization_guard \
    robot_navigation.global_scan_localizer robot_navigation.localization_look_around \
    robot_navigation.relocalization_policy robot_navigation.multi_view_match robot_navigation.search_proof \
    robot_navigation.pose_settle robot_navigation.pose_check robot_navigation.turn_area \
    robot_navigation.tuerweg_planer robot_navigation.einparken \
    robot_state_estimation.hwt601_fusion_health robot_state_estimation.hwt601_fusion_guard \
    base_hardware.base_hardware_node mission_manager.mission_manager_node mission_manager.weiterfahrt; do
  f=$(python3 -c "import importlib.util, sys; print(importlib.util.find_spec(sys.argv[1]).origin)" "$m" 2>/dev/null)
  case "$f" in "$I"/*) w="im Release";; *) w="NICHT IM RELEASE";; esac
  cmp -s "$f" "src/${m%%.*}/${m//.//}.py" && echo "gleich, $w: $m" || echo "ANDERS, $w: $m"
done
for d in robot_bringup/launch/raumfahrt_kern.launch.py robot_bringup/launch/raumfahrt.launch.py \
    robot_bringup/launch/raumfahrt_basis.launch.py robot_bringup/config/nav2_raumfahrt.yaml \
    robot_bringup/config/nav2_einparken.yaml robot_bringup/config/nav2_annaeherung.yaml \
    robot_bringup/config/kollisionsmonitor_annaeherung.yaml \
    mission_manager/behavior_trees/navigate_to_pose_raumfahrt_einparken.xml; do
  cmp -s "$I/${d%%/*}/share/$d" "src/$d" && echo "gleich: $d" || echo "ANDERS: $d"
done
```

Erwartet: `rc=0`; `25`; siebzehn Zeilen „gleich, im Release: …“ und acht
Zeilen „gleich: …“. Jede Abweichung, ein Build-Fehler oder ein fehlendes
Paket: nichts starten, berichten, Ende.

## Schritt 4 – Tests der Pakete unter Humble (nach dem Build)

**4a – Bestand, Teil 1** (Fahrtor, Türweg, Einparken; auf dem Jetson etwa
7 Minuten):

```bash
source ~/roboter_worktrees/k6w.env && cd "$SH_SRC" && \
env -u CYCLONEDDS_URI ROS_DOMAIN_ID=229 ROS_LOCALHOST_ONLY=1 python3 -m pytest -q -p no:cacheprovider \
  src/robot_navigation/test/test_hwt_freigabe_raumfahrt.py \
  src/robot_navigation/test/test_hwt601_gate_integration.py \
  src/robot_navigation/test/test_hwt601_gate_source_callbacks.py \
  src/robot_navigation/test/test_referenz_stand_navigation.py \
  src/robot_navigation/test/test_raumfahrt_ohne_nahbereich_tor.py \
  src/robot_navigation/test/test_umsehen_tor.py \
  src/robot_navigation/test/test_freikommen_tor.py \
  src/robot_navigation/test/test_tuerweg.py \
  src/robot_navigation/test/test_tuerweg_planer.py \
  src/robot_navigation/test/test_einparken.py \
  src/robot_navigation/test/test_einparken_knoten.py \
  src/robot_navigation/test/test_laserbild.py \
  2>&1 | tail -12 | cut -c1-300 | tee "$SH_PR/k6w/tests_bestand1.txt"
```

Erwartet: keine Fehlschläge (in der Cloud unter Jazzy: 873 bestanden, 1 übersprungen).

**4b – Bestand, Teil 2** (Missionsdienst, Startverträge, Werkzeuge; etwa
3 Minuten):

```bash
source ~/roboter_worktrees/k6w.env && cd "$SH_SRC" && \
env -u CYCLONEDDS_URI ROS_DOMAIN_ID=229 ROS_LOCALHOST_ONLY=1 python3 -m pytest -q -p no:cacheprovider \
  src/mission_manager/test/test_referenz_stand_missionsdienst.py \
  src/mission_manager/test/test_notaus_beendet_raumfahrt.py \
  src/mission_manager/test/test_weg_versperrt.py \
  src/mission_manager/test/test_baum_einparken.py \
  src/robot_bringup/test/test_raumfahrt_wiederfinden_contract.py \
  src/robot_bringup/test/test_raumfahrt_launch_contract.py \
  src/robot_bringup/test/test_raumfahrt_kollisionsmonitor.py \
  src/robot_bringup/test/test_raumfahrt_einparken_contract.py \
  src/robot_bringup/test/test_raumfahrt_annaeherung_contract.py \
  src/robot_bringup/test/test_handkartierung_launch_contract.py \
  tools/kartierung/test_raumfahrt_pruefen.py \
  tools/kartierung/test_raumauftrag.py \
  tools/kartierung/test_raumfahrt_pruefen_einparken.py \
  tools/kartierung/test_raumfahrt_pruefen_annaeherung.py \
  tools/kartierung/test_einparken_start.py \
  tools/kartierung/test_annaeherung_start.py \
  2>&1 | tail -12 | cut -c1-300 | tee "$SH_PR/k6w/tests_bestand2.txt"
```

Erwartet: keine Fehlschläge (in der Cloud unter Jazzy: 872 bestanden, 17 übersprungen).

**4c – Neu, Teil 1** (Selbstheilung in Antrieb, Sensorprüfung und Fahrtor,
Standortsuche; zum ersten Mal unter Humble; etwa 4 Minuten):

```bash
source ~/roboter_worktrees/k6w.env && cd "$SH_SRC" && \
env -u CYCLONEDDS_URI ROS_DOMAIN_ID=229 ROS_LOCALHOST_ONLY=1 python3 -m pytest -q -p no:cacheprovider \
  src/base_hardware/test/test_selbstheilung_antrieb.py \
  src/base_hardware/test/test_stopp_wiederholen.py \
  src/robot_state_estimation/test/test_hwt601_selbstheilung.py \
  src/robot_state_estimation/test/test_hwt601_fusion_health.py \
  src/robot_state_estimation/test/test_ekf_stillstand.py \
  src/robot_navigation/test/test_hwt_selbstheilung_tor.py \
  src/robot_navigation/test/test_umsehen_schritt_tor.py \
  src/robot_navigation/test/test_umsehen_schritt_vor.py \
  src/robot_navigation/test/test_turn_area.py \
  src/robot_navigation/test/test_localization_look_around.py \
  src/robot_navigation/test/test_relocalization_beharrlich.py \
  src/robot_navigation/test/test_relocalization_policy.py \
  src/robot_navigation/test/test_localization_guard_node.py \
  src/robot_navigation/test/test_multi_view_match.py \
  src/robot_navigation/test/test_pose_settle.py \
  src/robot_navigation/test/test_pose_check.py \
  src/robot_navigation/test/test_global_scan_localizer_belege.py \
  src/robot_navigation/test/test_global_scan_localizer_pose_check.py \
  2>&1 | tail -25 | cut -c1-300 | tee "$SH_PR/k6w/tests_neu1.txt"
```

Erwartet: keine Fehlschläge (in der Cloud unter Jazzy: 1046 bestanden).

**4d – Neu, Teil 2** (Weiterfahren, Startverträge der neuen Schalter,
Prüfwerkzeug; etwa 2 Minuten):

```bash
source ~/roboter_worktrees/k6w.env && cd "$SH_SRC" && \
env -u CYCLONEDDS_URI ROS_DOMAIN_ID=229 ROS_LOCALHOST_ONLY=1 python3 -m pytest -q -p no:cacheprovider \
  src/mission_manager/test/test_weiterfahrt.py \
  src/mission_manager/test/test_weiterfahren_knoten.py \
  src/mission_manager/test/test_standort_meldungen.py \
  src/robot_bringup/test/test_raumfahrt_selbst_contract.py \
  tools/kartierung/test_selbst_start.py \
  tools/kartierung/test_raumfahrt_pruefen_selbst.py \
  2>&1 | tail -25 | cut -c1-300 | tee "$SH_PR/k6w/tests_neu2.txt"
```

Erwartet: keine Fehlschläge (in der Cloud unter Jazzy: 288 bestanden).

Schlägt in einem der vier Blöcke etwas fehl: Ausgabe ganz in den Bericht,
dann **denselben Block einmal wiederholen** (Dateiname mit `w` am Ende; einige
Tests hängen an der Rechenzeit). Schlägt beim zweiten Mal wieder etwas
fehl: auch diese Ausgabe ganz in den Bericht; **AN-AUS**: an Christopher
**F:** „Heute fährt Amadeus nicht: Die Tests des neuen Stands liefen am
Jetson nicht durch (Gründe im Bericht).“, Bericht, Ende (es läuft nichts).


## Schritt 5 – Vorbereitung und Freigabe (Nachricht A)

**A:** „Heute prüfen wir, ob Amadeus nach einem Halt von selbst
weiterkommt. **Neu ist:** (1) Setzen die Radsensoren kurz aus, hält er an
und **fährt danach von selbst weiter**; gesperrt bis zum Neustart wird er
dafür nicht mehr. (2) Ist der Weg versperrt oder läuft jemand vor ihn, wartet
er und **fährt dieselbe Fahrt von selbst weiter**, sobald es geht, höchstens
3 Minuten lang. Du musst nicht noch einmal tippen. (3) Im zweiten Lauf: Weiß
er nicht, wo er ist, **dreht er sich von selbst um eine Vierteldrehung oder
fährt höchstens 30 cm langsam vor**, auch direkt nach dem Start und ohne dass
du etwas angetippt hast. An der Fahrt durch die Küchentür ist nichts
geändert.
**Wichtig dabei:** Bleibt er stehen und die App zeigt eine laufende Fahrt,
kann er **jederzeit wieder losfahren** – also nicht hingehen. Willst du das
nicht, tippe ‚Fahrt abbrechen‘ oder drücke den NOT-AUS; danach bewegt er sich
erst wieder, wenn du neu antippst (er sieht sich auch nicht um). Das gilt
auch nach dem Not-Halt am Roboter und dem Funk-Not-Halt; geh nach dem Lösen
trotzdem gleich einen Meter weg. Hinten
sieht er nichts, und nach vorn nur auf etwa 75 cm Höhe. Stößt er beim Drehen
hinten an etwas Festes, hört er nach etwa 2,5 Sekunden von selbst auf; wie
stark er bis dahin drückt, ist nicht gemessen.
**Ablauf:** Zuerst prüfe ich den neuen Stand ohne Antrieb (etwa 15 Minuten,
dabei bitte ich dich einmal zu tippen, er fährt nicht). Dann Lauf 1 mit
Antrieb, etwa 20 bis 25 Minuten: Du fährst, wohin und wie oft du willst.
Danach Lauf 2, auch etwa 20 Minuten, mit der eigenen Standortsuche.
**Zwei Proben, beide freiwillig:** In Lauf 1 kannst du dich höchstens zweimal
mit mindestens 2 Metern Abstand vor ihn stellen und wieder weggehen. In Lauf
2 kannst du ihn einmal im Stand von Hand ein Stück versetzen, damit er sich
selbst wiederfindet. Wie genau, schreibe ich dir vorher; magst du eine nicht,
lass sie weg. Bitte:
1. Amadeus in die **Mitte des Labors** schieben, Blick in den Raum, rundum
   mindestens 1 m frei, **auch nichts Niedriges** (Tasche, Kabel, Napf).
2. **Kein Ladekabel** eingesteckt lassen.
3. Die Türen auf den Wegen, die du heute fahren willst, **ganz** öffnen und
   das Türblatt sichern (Keil oder Stopper hinter bzw. unter dem Blatt,
   nicht im Durchgang); nichts Niedriges im Weg.
4. In der Wohnung ist außer dir niemand, auch kein Tier. Das Schlafzimmer
   bitte nicht anfahren.
5. Den Not-Halt am Roboter **lösen** (die Radsensoren antworten nur dann)
   und einen Meter weggehen. Den **Funk-Not-Halt** in die Hand nehmen und
   dort behalten; ohne ihn fahren wir heute nicht.
6. Die App öffnen (Reiter ‚Karte‘), das iPhone mit dem NOT-AUS griffbereit.
7. Bitte nur diesen einen Agenten am Jetson laufen lassen.
**Während der Fahrten:** mindestens einen Meter Abstand zu ihm und zu
seinem Weg, nie direkt hinter ihm, nie in einer Tür. Dreht er sich auf der
Stelle und kommt mit Seite oder Heck einer Wand oder einem Möbel näher als
etwa eine Handbreit: **sofort NOT-AUS**. In der engen Tür sind wenige
Zentimeter zur Zarge gewollt; NOT-AUS, wenn er etwas berührt, schräg auf die
Zarge zufährt oder dir etwas komisch vorkommt. Fährt er **nach einem NOT-AUS
oder nach ‚Fahrt abbrechen‘** weiter: sofort Funk-Not-Halt oder Not-Halt am
Roboter, dann mir ‚Stopp‘ schreiben. Verliert die App die Verbindung, fährt
Amadeus weiter (so entschieden am 08.12.); dann hilft nur der Funk-Not-Halt
oder der Not-Halt am Roboter. **Von Hand versetzen** nur, wenn ich es dir
schreibe, oder wenn die App ‚braucht Hilfe‘ zeigt und keine Fahrt läuft.
Wenn du die Fahrt so freigibst, schreib bitte **‚Fahrt freigegeben‘** und
**‚bereit‘**, sobald Amadeus steht.“

Ohne die ausdrückliche Antwort „Fahrt freigegeben“ (oder gleichbedeutend,
etwa „freigegeben“, „ja, fahren“): nichts mit Antrieb starten, einmal
nachfragen; bleibt sie aus: berichten, Ende (es läuft nichts). Schritt 6
erst, wenn Christopher „Fahrt freigegeben“ **und** „bereit“ geschrieben hat;
fehlt „bereit“, darauf warten.

## Schritt 6 – Kurzprüfung ohne Antrieb mit allen Schaltern

Der neue Stand startet zuerst ohne Antrieb (nichts kann fahren), gleich mit
allen Schaltern des zweiten Laufs. Das Prüfwerkzeug liest dabei zum ersten
Mal einen laufenden Start mit ihnen.

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6w.env
E="--wiederfinden selbst --heck-bestaetigt --bewegung-scharf --einparken --annaeherung --sensorheilung --weiterfahren"
D="$SH_PR/k6w/ohne"; mkdir -p "$D"; K=wohnung/20261207T140133130753Z-2a35c5c2672e
python3 tools/kartierung/raumfahrt_pruefen.py --vor-start $E | tee "$D/vor_start.txt" | tail -n 12 | cut -c1-400; echo "rc=${PIPESTATUS[0]}"
nohup env --default-signal=INT bash tools/kartierung/start_raumfahrt.sh --steht-still $E \
  --fassung "$K" --log "$D/raumfahrt.log" > "$D/start.txt" 2>&1 < /dev/null &
echo $! > "$D/raumfahrt.pid"; cat "$D/raumfahrt.pid"; sleep 75
sed "s|$HOME|~|g" "$D/start.txt" | tail -n 24
grep -E "\[ERROR\]|Traceback" "$D/raumfahrt.log" | sed -E "s|$HOME|~|g; s/-?[0-9]+\.[0-9]+/#/g" | cut -c1-200 | head -n 10
echo "Meldung Fahrtor heilt: $(grep -c 'Selbstheilung der Sensoren: Eine Unterbrechung' "$D/raumfahrt.log")"
echo "Meldung Weiterfahren: $(grep -c 'Nach einem Halt geht eine Raumfahrt von selbst weiter' "$D/raumfahrt.log")"
echo "Meldung kurze Schritte: $(grep -c 'KURZE SCHRITTE ZUR STANDORTSUCHE freigegeben' "$D/raumfahrt.log")"
echo "Meldung mehrere Ansichten: $(grep -c 'Standortsuche nutzt mehrere Ansichten' "$D/raumfahrt.log")"
echo "Meldung Einparken-Knoten: $(grep -c 'Türweg bereit (einparken)' "$D/raumfahrt.log")"
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --ohne-antrieb $E > "$D/zustand.txt" 2>&1; echo "rc=$?"
grep -E "^HWT-Prüfung|^HWT-Verlauf|^Selbstheilung|^Von selbst|^Weiterfahren|^Wiederfinden|^Lageprüfung|^Wächter|^Umsehen|^Hinweis|^Startplatz|^Kollisionsmonitor|^Laserpunkte|^Umfahren|^Einparken|^Unbekannte Knoten|^Raumfahrt möglich nach|^NICHT BEREIT|^BEREIT" "$D/zustand.txt" | cut -c1-600 | sed 's/; /\n    /g'
```

Erwartet:
- `vor_start.txt` endet mit „VOR DEM START: frei“ und nennt „Selbstheilung
  der Sensoren: verlangt (…)“, „Von selbst weiterfahren: verlangt (…)“,
  „Wiederfinden: verlangt Stufe selbst (…)“ und den Hinweis, dass sich
  Amadeus mit Antrieb gleich nach dem Start von selbst bewegen kann.
- keine Fehlerzeile; alle fünf Meldungen je `1`.
- `zustand.txt`: „HWT-Prüfung: bereit ohne Antrieb (…)“, „Selbstheilung der
  Sensoren: seit dem Start …-mal von selbst erholt; …“, „Weiterfahren: keine
  Raumfahrt läuft“, „Laserpunkte in der gepolsterten Kontur (Annäherung): 0“,
  „1“ oder „2“ und als letzte Zeile „BEREIT (ohne Antrieb)“.

Ist es nicht BEREIT, bis zu viermal im Abstand von 30 s **nur die letzten
zwei Befehle** (mit den ersten drei Zeilen des Blocks davor) wiederholen, mit
`zustand_b.txt` … `zustand_e.txt`: Mit `selbst` sucht Amadeus auch ohne
Antrieb weiter; kurze Bewegungen lehnt er dabei ab oder bricht sie ab, weil
die Räder nicht drehen (erwartet).

**6b – Last messen** (3 Minuten, ohne Eingriff):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6w.env; D="$SH_PR/k6w/ohne"
top -b -d 10 -n 13 -w 200 > "$D/top.txt"; echo "Last: $(cut -d' ' -f1-3 /proc/loadavg)"
awk '/^top/ { n++ } n > 1 && $1 ~ /^[0-9]+$/ { s[$12] += $9 } END { for (k in s) printf "%6.1f %% %s\n", s[k] / (n - 1), k }' "$D/top.txt" | sort -rn | head -n 22 | tee "$D/last.txt"
grep -h "^%Cpu" "$D/top.txt" | tail -n 3
```

**6c – Einmal tippen, ohne Antrieb** (prüft Warten, Aufräumen der Kostenkarte
und neues Losschicken unter Humble, ohne dass etwas fährt: Das Fahrtor sperrt
ohne Antrieb jede Ausgabe, Nav2 gibt darum nach etwa 10 s auf). An
Christopher **T:** „Jetzt eine Probe ohne Antrieb, Amadeus fährt nicht. Tippe
bitte in der App **Küche** an und ‚Hinfahren‘ (und bestätigen). Nach etwa 10
bis 20 Sekunden sollte die App sagen, dass er gerade nicht weiterkommt und es
von selbst noch einmal versucht. Warte ungefähr eine Minute und tippe dann
**‚Fahrt abbrechen‘**. Schreib mir, was die App gezeigt hat.“ Auf seine
Antwort warten (nach 5 Minuten einmal nachfragen, dann ohne sie weiter; die
Fahrt endet spätestens nach etwa 3 Minuten von selbst). Danach:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6w.env; D="$SH_PR/k6w/ohne"
grep -E "\[(mission_manager|tuerweg_planer)\]: " "$D/raumfahrt.log" | grep -E "Raumfahrt|Auftrag|Einparken" | sed -E 's/^.*\]: //; s/-?[0-9]+\.[0-9]+/#/g' | cut -c1-260 | tail -n 14 | tee "$D/probe.txt"
grep -E "\[ERROR\]" "$D/raumfahrt.log" | sed -E "s|$HOME|~|g; s/-?[0-9]+\.[0-9]+/#/g; s/\[[0-9]+\]//g" | cut -c1-160 | sort | uniq -c | head -n 12
```

Erwartet: mindestens einmal „Raumfahrt wartet im Stand (Grund weg, …)“ und
„Raumfahrt geht von selbst weiter (Versuch 2).“; Christopher sah danach
„Raumfahrt abgebrochen.“ (oder nach etwa 3 Minuten „Amadeus kam 3 Minuten
lang nicht weiter …“). Etwas anderes: in den Bericht, kein AN-AUS.

Dann den Start beenden wie in Schritt 11 (erster Block, mit
`D="$SH_PR/k6w/ohne"`, ohne Nachricht E).

- **„NICHT BEREIT“** (auch nach den Wiederholungen), **eine Fehlerzeile oder
  ein Traceback im ersten Block**, **eine Meldung ungleich 1** oder
  **`vor_start.txt` nicht „frei“**: Gründe wörtlich in den Bericht, Start
  beenden. Ist der einzige Grund das Wiederfinden („sucht …“, „braucht
  Hilfe“) oder die HWT-Prüfung: bei der HWT-Prüfung fragen „Ist der
  Not-Halt am Roboter gelöst?“, dann Schritt 6 einmal ganz wiederholen (mit
  `D="$SH_PR/k6w/ohne2"`). Sonst oder beim zweiten Mal: **AN-AUS**, an
  Christopher **F:** „Heute fährt Amadeus nicht: Der neue Stand war ohne
  Antrieb nicht bereit (Gründe im Bericht). Bitte den Not-Halt am Roboter
  drücken.“, Bericht, Ende.
- **BEREIT und „Nichts läuft.“:** an Christopher **N:** „Ich starte jetzt mit
  Antrieb, Lauf 1. Amadeus bitte nicht bewegen und keine Fahrt antippen, bis
  ich ‚alles bereit‘ schreibe. Ist noch alles frei um ihn, kein Kabel
  steckt, und du stehst einen Meter weg? Dann schreib ‚bereit‘.“ Nach
  „bereit“ Schritt 7.

## Schritt 7 – Start mit Antrieb (Lauf 1; für Lauf 2 nur D und E ersetzen)

Vor einem **wiederholten** Start desselben Laufs zuerst die Dateien des
vorigen Starts beiseitelegen:

```bash
source ~/roboter_worktrees/k6w.env; D="$SH_PR/k6w/L1"
N=$(ls -d "$D"/start[0-9] 2>/dev/null | wc -l); L="$D/start$((N+1))"; mkdir "$L" && \
  find "$D" -maxdepth 1 -mindepth 1 ! -name 'start[0-9]' -exec mv {} "$L/" \; ; ls "$L" | tr '\n' ' '
```

Dann (auch beim ersten Start):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6w.env; D="$SH_PR/k6w/L1"; mkdir -p "$D"
E="--wiederfinden suchen --bewegung-scharf --einparken --annaeherung --sensorheilung --weiterfahren"; echo "Schalter: '$E'"
K=wohnung/20261207T140133130753Z-2a35c5c2672e
python3 tools/kartierung/raumfahrt_pruefen.py --vor-start $E > "$D/vor_start.txt" 2>&1; echo "rc=$?"; tail -n 1 "$D/vor_start.txt" | cut -c1-600
nohup env --default-signal=INT bash tools/kartierung/start_raumfahrt.sh --steht-still --antrieb $E \
  --fassung "$K" --log "$D/raumfahrt.log" > "$D/start.txt" 2>&1 < /dev/null &
echo $! > "$D/raumfahrt.pid"; cat "$D/raumfahrt.pid"; sleep 60
sed "s|$HOME|~|g" "$D/start.txt" | tail -n 26
grep -E "\[ERROR\]|Traceback" "$D/raumfahrt.log" | sed -E "s|$HOME|~|g; s/-?[0-9]+\.[0-9]+/#/g" | cut -c1-200 | head -n 10
echo "Meldung Fahrtor heilt: $(grep -c 'Selbstheilung der Sensoren: Eine Unterbrechung' "$D/raumfahrt.log")"
echo "Meldung Weiterfahren: $(grep -c 'Nach einem Halt geht eine Raumfahrt von selbst weiter' "$D/raumfahrt.log")"
echo "Meldung kurze Schritte (Lauf 1: 0, Lauf 2: 1): $(grep -c 'KURZE SCHRITTE ZUR STANDORTSUCHE freigegeben' "$D/raumfahrt.log")"
echo "Meldung Einparken-Knoten: $(grep -c 'Türweg bereit (einparken)' "$D/raumfahrt.log")"
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --antrieb $E > "$D/zustand1.txt" 2>&1; echo "rc=$?"
grep -E "^HWT-Prüfung|^HWT-Verlauf|^Selbstheilung|^Von selbst|^Weiterfahren|^Wächter|^Umsehen|^Hinweis|^Startplatz|^Räume:|Fahrziel|^Kollisionsmonitor|^Tempo|^Laserpunkte|^Fahrbefehle /cmd_vel|^Umfahren|^Einparken|^Unbekannte Knoten|^NICHT BEREIT|^BEREIT" "$D/zustand1.txt" | cut -c1-600 | sed 's/; /\n    /g'
```

Erwartet:
- `vor_start.txt`: letzte Zeile „VOR DEM START: frei“.
- `start.txt`: „Start Raumfahrt MIT Antrieb …“ und die Zeilen zu allen
  Schaltern aus `E`; in Lauf 2 die Warnung, dass sich Amadeus gleich nach dem
  Start von selbst bewegt.
- keine Fehlerzeile; Meldungen `1`, `1`, `0` (Lauf 2: `1`), `1`.
- `zustand1.txt`: „HWT-Prüfung: bereit (raw_sources_ready)“, „Selbstheilung
  der Sensoren: … wie verlangt“ (auch `encoder_selbstheilung` und
  `stillstand_topic` bei base_hardware und `odom1` bei hwt601_mapping_ekf),
  „Von selbst weiterfahren: … wie verlangt“, „Weiterfahren:
  keine Raumfahrt läuft“, „Fahrbefehle /cmd_vel: Sender collision_monitor;
  Empfänger base_hardware, mission_manager“ und als letzte Zeile „BEREIT
  (mit Antrieb)“.

Sonst:
- **`start.txt` endet mit „VOR DEM START: NICHT FREI – …“:** Es läuft
  nichts. Gründe in den Bericht, an Christopher **F:** „Heute fährt Amadeus
  nicht: Die Prüfung vor dem Start war nicht frei (Gründe im Bericht). Bitte
  den Not-Halt am Roboter drücken.“, Ende.
- **„NICHT BEREIT“:** alle 20 s wiederholen (die Zeilen `python3 …` und
  `grep …` mit `zustand1b.txt`, `zustand1c.txt` …), in Lauf 1 höchstens
  2 Minuten, in Lauf 2 höchstens 4 Minuten (Amadeus sucht sich selbst). Dann
  nach dem **ersten Grund** der letzten Datei:
  - **Wiederfinden, Wächter, „braucht Hilfe“ oder „Startplatz zu eng (…)“:**
    Schritt 11 ohne Nachricht E und ohne Auswertung, danach **V:** „Amadeus
    findet sich an dieser Stelle nicht wieder oder steht zu eng. Bitte den
    Not-Halt drücken, Amadeus etwas näher an die Mitte des Labors schieben
    (Blick in den Raum, rundum 1 m frei), den Not-Halt wieder lösen, zurück
    an deinen Platz und ‚bereit‘ schreiben. Bitte keine Fahrt antippen, bis
    ich ‚alles bereit‘ schreibe.“ Nach „bereit“ Schritt 7 wiederholen.
  - **HWT-Prüfung:** die Zeilen „HWT-Prüfung“, „HWT-Verlauf“ und
    „Selbstheilung“ wörtlich in den Bericht, Schritt 11 ohne Nachricht E und
    ohne Auswertung; nach „Nichts läuft.“ fragen: „Ist der Not-Halt am
    Roboter gelöst?“, dann Schritt 7 wiederholen.
  - **Jeder andere Grund** (Selbstheilung, Weiterfahren, Kollisionsmonitor,
    Einparken, Umfahren, Drehgrenze, Anfahrverhalten, Fahrtor,
    `/cmd_vel` …): nicht fahren, kein Neustart, die Zeilen wörtlich in den
    Bericht, Schritt 11, Nachricht F, Ende.


## Schritt 8 – Messung im Stand, Aufzeichnung und Beobachtung

**8a – nur in Lauf 1: 3 Minuten Stand mit Antrieb, ohne Aufzeichnung**
(Frage 2 und 7: Hält die Sensorprüfung schon ohne Fahrt an?):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6w.env; D="$SH_PR/k6w/L1"
z() { echo "$1 $(date +%T): hält an $(grep -c 'Sensorpruefung haelt an' "$D/raumfahrt.log"), danach frei $(grep -c -E 'HWT-Sperre ohne Erkunder geloest|Sensoren wieder gesund' "$D/raumfahrt.log")"; }
{ z "Beginn ohne Aufzeichnung"; top -b -d 10 -n 13 -w 200 > "$D/top_stand.txt"; z "Ende ohne Aufzeichnung"; } | tee "$D/stand.txt"
awk '/^top/ { n++ } n > 1 && $1 ~ /^[0-9]+$/ { s[$12] += $9 } END { for (k in s) printf "%6.1f %% %s\n", s[k] / (n - 1), k }' "$D/top_stand.txt" | sort -rn | head -n 16 | tee "$D/last_stand.txt"
echo "Last: $(cut -d' ' -f1-3 /proc/loadavg)"
```

**8b – Aufzeichnung und Beobachtung starten.** Sie laufen bis zum Ende des
Starts im Hintergrund (die Aufzeichnung höchstens 3000 s, die Beobachtung
höchstens 24-mal 300 s oder bis eine laufende Mission endet):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6w.env; D="$SH_PR/k6w/L1"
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
```

Erwartet: „Aufzeichnung gestartet: Knoten raumfahrt_messung_aufzeichnung,
PID …, 19 Themen, höchstens 3000 s“, dann „Nach 10 s: … von 19 Themen mit
Sender“ (fehlen dürfen dort nur Themen in der Klammer „(erst bei einer
Fahrt: …)“); „Beobachten (nur lesen) …“, keine Zeile „Mission: läuft“, eine
Sekundenzeile mit „Empfänger /cmd_vel: 1 (base_hardware); mitlesend: …“ (in
der Klammer der Mitlesenden stehen mission_manager und die Aufzeichnung) und
„Odometrie: Weg 0,00 m …“ (in Lauf 2 kann dort schon ein kurzer Weg stehen).

- „PID … ist nicht der Start“, keine Zeile „Aufzeichnung gestartet“, nach
  80 s keine Zeile „Nach 10 s: …“, eine Fehlermeldung (Traceback) in
  `aufz.txt`, oder fehlen dort andere Themen: keine Fahrt, Gründe in den
  Bericht, Schritt 11, Ende.
- Steht hinter „Empfänger /cmd_vel:“ eine andere Zahl als 1 oder ein
  anderer Name als `base_hardware`: keine Fahrt, Schritt 11, berichten.

**8c – nur in Lauf 1: noch einmal 3 Minuten Stand, jetzt mit Aufzeichnung:**

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6w.env; D="$SH_PR/k6w/L1"
z() { echo "$1 $(date +%T): hält an $(grep -c 'Sensorpruefung haelt an' "$D/raumfahrt.log"), danach frei $(grep -c -E 'HWT-Sperre ohne Erkunder geloest|Sensoren wieder gesund' "$D/raumfahrt.log")"; }
{ z "Beginn mit Aufzeichnung"; top -b -d 10 -n 13 -w 200 > "$D/top_aufz.txt"; z "Ende mit Aufzeichnung"; } | tee -a "$D/stand.txt"
awk '/^top/ { n++ } n > 1 && $1 ~ /^[0-9]+$/ { s[$12] += $9 } END { for (k in s) printf "%6.1f %% %s\n", s[k] / (n - 1), k }' "$D/top_aufz.txt" | sort -rn | head -n 16 | tee "$D/last_aufz.txt"
echo "Last: $(cut -d' ' -f1-3 /proc/loadavg)"
```

## Schritt 9 – Bereit?

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6w.env; D="$SH_PR/k6w/L1"; Z=zustand2
E="--wiederfinden suchen --bewegung-scharf --einparken --annaeherung --sensorheilung --weiterfahren"
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --antrieb $E > "$D/$Z.txt" 2>&1; echo "rc=$?"
grep -E "^Räume:|Fahrziel|^Raumfahrt möglich nach|^HWT-Verlauf|^Selbstheilung|^NICHT BEREIT|^BEREIT" "$D/$Z.txt" | cut -c1-400 | sed 's/; /\n    /g'
```

Erwartet: „Raumfahrt möglich nach: …“ und als letzte Zeile „BEREIT (mit
Antrieb)“. Nennt eine Raumzeile „… – zu eng“, „NICHT im eigenen Raum“,
„Fahrziel ungültig“ oder „kein Fahrziel“: Christopher die Zeile wörtlich
schreiben; er setzt es in der App neu oder lässt den Raum aus. „NICHT
BEREIT“ mit einem Grund zum Wiederfinden, zur Lageprüfung oder zur
HWT-Prüfung: alle 20 s wiederholen, höchstens 3 Minuten, dann Schritt 7,
„Sonst“. Mit BEREIT: Nachricht C (Lauf 1) bzw. D (Lauf 2).

## Schritt 10 – Freies Erproben und durchgehendes Lesen

**C (Lauf 1):** „Alles bereit, Lauf 1. Tippe in der App an, wohin Amadeus
fahren soll, wann und wie oft du willst – immer erst den nächsten Raum, wenn
die Leiste das Ende der vorigen Fahrt zeigt. Bleibt er stehen, **lass ihn**:
Er soll von selbst weiterfahren, die App sagt, worauf er wartet. Wenn du
magst, probier höchstens zweimal das von gestern: Stell dich, während er auf
freier Strecke fährt (nicht an einer Tür), **mindestens 2 Meter vor ihm** in
den Weg, bleib etwa 15 Sekunden stehen, Funk-Not-Halt in der Hand, und geh
dann zur Seite. Kommt er dir näher als etwa einen Meter, geh gleich weg.
Danach soll er von selbst weiterfahren. Schreib mir kurz, was du siehst
(‚wartet‘, ‚fährt weiter‘, ‚bleibt stehen‘), auch an der Küchentür. Schreib
**‚weiter‘**, wenn Lauf 2 kommen soll, oder ‚fertig‘, wenn du aufhören
willst.“

**D (Lauf 2):** „Alles bereit, Lauf 2: Jetzt sucht Amadeus seinen Standort
selbst. **Er kann sich dabei drehen oder ein kurzes Stück vorfahren, ohne
dass du etwas antippst.** Bitte zuerst eine Fahrt in einen anderen Raum. Dann,
wenn du magst, einmal diese Probe, wenn er steht und keine Fahrt läuft:
Schreib mir ‚versetze‘ und versetz ihn wie sonst von Hand (leicht anheben),
um etwa eine Vierteldrehung und etwa einen Meter weit, an eine freie Stelle
(rundum 1 m frei, nichts Niedriges). **Drück dafür keinen Not-Halt und keinen
NOT-AUS**,
behalt den Funk-Not-Halt aber griffbereit: Nach einem Not-Halt sucht er nur
im Stand, weil nach dem Lösen nichts von selbst anfahren soll. Setz ihn ab,
geh **sofort einen Meter nach vorn oder zur Seite weg, nicht hinter ihn**,
und schreib ‚steht‘. Er soll sich selbst wiederfinden, erst im Stand, dann
mit einer Drehung; das kann ein bis drei Minuten dauern. Zeigt die App den
Standort wieder als bestätigt **und der Punkt stimmt**, tipp wieder einen
Raum an. Stimmt der Punkt nicht: ‚Punkt falsch‘. Danach fährst du wieder,
wohin du willst. ‚fertig‘ beendet die Sitzung.“

(Hat Christopher doch einen Not-Halt oder den NOT-AUS gedrückt oder „Fahrt
abbrechen“ getippt, sucht Amadeus seinen Standort danach nur im Stand, bis ein
neuer Raumauftrag läuft; das ist so gewollt. Im Leseblock steht dann
„Hinweis: Nach … sucht Amadeus seinen Standort nur im Stand, …“. Bleibt er so
3 Minuten ohne Standort, gilt er als festgefahren: Schritt 10b, bei K2 „an
eine freie Stelle in der Mitte des Raums schieben“ statt „gerade nach hinten
ziehen“.)

**Leseblock** (etwa alle 60 s, `Z` je Lesung neu: `lesen1`, `lesen2` …;
zwischen zwei Lesungen mit `sleep 60` in einem eigenen Aufruf warten, nach
einer Nachricht von Christopher sofort):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6w.env; D="$SH_PR/k6w/L1"; Z=lesen1
E="--wiederfinden suchen --bewegung-scharf --einparken --annaeherung --sensorheilung --weiterfahren"
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --antrieb $E > "$D/$Z.txt" 2>&1; echo "rc=$?"
grep -E "^Wiederfinden \(|^Wächter|^Umsehen|^HWT-Prüfung|^HWT-Verlauf|^Selbstheilung der Sensoren: seit|^Weiterfahren|^Hinweis|^Startplatz|^Laserpunkte in der gepolsterten Kontur|^Unbekannte Knoten|^Mission:|^NICHT BEREIT|^BEREIT" "$D/$Z.txt" | cut -c1-500 | sed 's/; /\n    /g'
Q=$(cat "$D/aufz.pid"); [ -d "/proc/$Q" ] && echo "Aufzeichnung läuft (PID $Q)" || echo "AUFZEICHNUNG LÄUFT NICHT"
echo "Traceback $(grep -c Traceback "$D/aufz.txt")"
grep -H -E "Fahrt zu '|lehnt ab|ERGEBNIS|Weg versperrt|fehlgeschlagen|abgebrochen|beendet:" "$D"/beob[0-9]*.txt 2>/dev/null | sed "s|^$D/||" | tail -n 6 | cut -c1-260
for f in $(ls "$D"/beob[0-9]*.txt | sort -V | tail -n 3); do echo "${f##*/}: $(grep -E 'Vor der Mission:|Ohne Mission' "$f" | tail -n 1)"; done
L="$D/raumfahrt.log"
echo "Sensoren: hält an $(grep -c 'Sensorpruefung haelt an' "$L"), Fahrt ging weiter $(grep -c 'Sensoren wieder gesund: Die laufende' "$L"), ohne Fahrt frei $(grep -c 'HWT-Sperre ohne Erkunder geloest' "$L"), Motoren stumm $(grep -c 'Motoren haben laenger als' "$L")"
echo "Fahrt: wartet $(grep -c 'Raumfahrt wartet im Stand' "$L"), geht weiter $(grep -c 'Raumfahrt geht von selbst weiter' "$L"), collision ahead $(grep -c 'collision ahead' "$L"), ohne Fortschritt $(grep -c 'Failed to make progress' "$L"); Monitor bremst $(grep -c 'Robot to approach' "$L"), hält $(grep -c 'Robot to stop due to' "$L")"
echo "Standort: Freigabe entzogen $(grep -c 'Wiederfinden: Freigabe entzogen' "$L"), Suchaufträge $(grep -c 'Wiederfinden: Suchauftrag' "$L"), wiedergefunden $(grep -c 'Wiederfinden: Standort wiedergefunden' "$L"), braucht Hilfe $(grep -c 'Wiederfinden: braucht Hilfe' "$L"), eigene Bewegungen $(grep -c -E 'Umsehen-Fenster [0-9]+ beginnt' "$L"), nachgerückt $(grep -c -E 'Standort im Stand nachgerueckt' "$L")"
echo "Last: $(cut -d' ' -f1-3 /proc/loadavg); $(date +%T)"
```

Regeln in diesem Schritt:
- **X1/X2, Berührung, „Stopp“, NOT-AUS von Christopher, Aufzeichnung:**
  siehe Regeln oben.
- **45 Minuten nach dem Start der Aufzeichnung** (sie endet nach 3000 s):
  **M**, dann Schritt 11.
- **Christopher schreibt „weiter“ (Lauf 1) oder „fertig“:** Läuft gerade eine
  Mission, ihr Ende abwarten (höchstens 5 Minuten, sonst X2), dann Schritt
  11; nach „weiter“ danach Schritt 11b.
- **Eine Fahrt wartet:** nichts tun, nichts schreiben. Sie endet von selbst
  spätestens 3 Minuten nach dem letzten Fortschritt.
- **„HWT-Prüfung nicht bereit (…)“ mit „verriegelt“ in „HWT-Verlauf“:** Schritt
  10a. Ohne „verriegelt“: nichts tun (sie heilt sich selbst).
- **Christopher schreibt „hängt“, oder drei Lesungen hintereinander ohne
  laufende Mission zeigen „Laserpunkte in der gepolsterten Kontur“ mit 3
  oder mehr:** Schritt 10b.
- Sonst keine Nachricht an Christopher.

## Schritt 10a – Sensoren verriegelt

Die Zeilen „HWT-Verlauf“ und „Selbstheilung der Sensoren“ wörtlich in den
Bericht (mit diesem Stand sollte es das nicht mehr geben: Frage 2). Läuft
eine Mission, ihr Ende abwarten (höchstens 5 Minuten, sonst X2). Ist die
Grenze von zwei Neustarts in diesem Lauf erreicht: Schritt 11 mit E, Schritt
12. Sonst **N2:** „Die Sensoren sind bleibend gesperrt. Ich beende den Start
und starte neu; das dauert etwa 6 bis 9 Minuten. Bitte prüfe, ob der Not-Halt
am Roboter gelöst ist, und schreib ‚bereit‘, wenn Amadeus steht. Amadeus
sonst nicht bewegen und keine Fahrt antippen, bis ich ‚Es geht weiter‘
schreibe.“ Dann Schritt 11 (ohne E), Schritt 7 (Dateien beiseitelegen),
Schritt 8b, Schritt 9, und mit BEREIT: „Es geht weiter, alles bereit.“,
Schritt 10.

## Schritt 10b – Festgefahren

Läuft eine Mission, ihr Ende abwarten (höchstens 5 Minuten, sonst X2). Die
Zeilen „Laserpunkte in der gepolsterten Kontur …“ der letzten Lesung und
Christophers Nachricht wörtlich in den Bericht. Ist die Grenze von zwei
Neustarts in diesem Lauf erreicht: Schritt 11 mit E (darin darf er ihn danach
wegschieben), Schritt 12. Sonst **K:** „Amadeus steht zu dicht an etwas und
kommt von selbst nicht los (zurücksetzen kann er mit diesem Stand nicht). Ich
beende jetzt den Start. Bitte noch nicht hingehen; ich schreibe dir gleich,
was zu tun ist.“ Schritt 11 (ohne E). Dann **K2:** „Danke. Jetzt bitte den
Not-Halt am Roboter drücken, Amadeus **gerade nach hinten** ziehen, bis vorn
etwa 50 cm frei sind (nicht drehen; steht er in einer Tür, gerade aus der Tür
heraus zurück), den Not-Halt wieder lösen, einen Meter weggehen und ‚bereit‘
schreiben. Bitte keine Fahrt antippen, bis ich ‚Es geht weiter‘ schreibe.
Willst du lieber aufhören, schreib ‚fertig‘.“ Bei „bereit“ weiter wie in
10a; bei „fertig“: E, Schritt 12.

## Schritt 11 – Ende eines Starts

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6w.env; D="$SH_PR/k6w/L1"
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
grep -E "^\[[a-z_]+-[0-9]+\]" "$D/raumfahrt.log" | grep -A 40 "Traceback" | sed -E "s|$HOME|~|g; s/-?[0-9]+\.[0-9]+/#/g" | cut -c1-200 | head -n 45 | tee "$D/traceback.txt"
```

Erwartet: „SIGINT an …“, danach „Nichts läuft.“ Läuft noch etwas: kein
weiteres Signal; `--laeuft` alle 15 s wiederholen, bis 90 s nach dem
SIGINT; bleibt etwas übrig: berichten, nichts mehr starten. Nach „Nichts
läuft.“ gleich (außer in den Fällen „ohne E“ und vor Lauf 2) **E:** „Fertig,
danke. Bitte jetzt den Not-Halt am Roboter drücken. Die Auswertung läuft
noch; den Bericht bekommst du danach.“

Aufzeichnung und Beobachtung enden von selbst; kein Signal an sie:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6w.env; D="$SH_PR/k6w/L1"
Q=$(cat "$D/aufz.pid" 2>/dev/null)
if [ -z "$Q" ]; then echo "aufz: keine Aufzeichnung gestartet"; else
  for i in $(seq 60); do [ -d "/proc/$Q" ] || break; sleep 2; done
  [ -d "/proc/$Q" ] && echo "aufz: AUFZEICHNUNG LÄUFT NOCH" || echo "aufz: beendet (PID $Q)"; fi
grep -v "^\[" "$D/aufz.txt" 2>/dev/null | sed "s|$HOME|~|g" | tail -n 1
Q=$(cat "$D/beob.pid" 2>/dev/null)
if [ -z "$Q" ]; then echo "keine Schleife gestartet"; else
  for i in $(seq 170); do [ -d "/proc/$Q" ] || break; sleep 2; done
  [ -d "/proc/$Q" ] && echo "SCHLEIFE LÄUFT NOCH" || echo "Schleife beendet"; fi
```

Erwartet: „aufz: beendet“ und als letzte Zeile „Aufzeichnung beendet: …;
metadata da, …“; „Schleife beendet“. Bei „LÄUFT NOCH“: kein Signal,
berichten, diese Aufzeichnung **nicht** auswerten.

## Schritt 11b – Lauf 2

Nur nach „weiter“ und nur, wenn in Lauf 1 kein Fall von X1, X2, Berührung,
hartem Anhalten oder „Punkt falsch“ auftrat (sonst E, Schritt 12). An
Christopher **N:** „Ich starte jetzt neu, Lauf 2. Ab jetzt kann sich Amadeus
**auch ohne Tippen** drehen oder ein kurzes Stück vorfahren, schon kurz nach
dem Start. Bitte prüfe: rundum 1 m frei, nichts Niedriges, kein Kabel
eingesteckt; dann einen Meter weggehen, nicht hinter ihn, und ‚bereit‘
schreiben. Keine Fahrt antippen, bis ich ‚Alles bereit, Lauf 2‘ schreibe.“
Nach „bereit“: Schritte 7, 8b, 9, 10 und 11 mit den Werten von Lauf 2 (`D`
und `E` aus der Regel „Ein Schalter für alles“), dann E und Schritt 12.

## Schritt 12 – Auswertungen

**Nacheinander, nie zwei zugleich**, je im Hintergrund, höchstens vier
Abfragen je Auswertung, kein zweiter Start: erst `D="$SH_PR/k6w/L1"`, dann
`D="$SH_PR/k6w/L2"`, danach je `start1/` … mit einer Aufzeichnung (nur, wo
`aufz/metadata.yaml` da ist).

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6w.env; D="$SH_PR/k6w/L1"
nohup python3 tools/kartierung/raumfahrt_messung.py auswerten "$D/aufz" --json "$D/messung.json" \
  > "$D/messung_roh.txt" 2>&1 < /dev/null &
echo $! > "$D/messung.pid"; echo "Auswertung PID $(cat "$D/messung.pid")"
du -sh "$D/aufz" | sed "s|$HOME|~|g"
```

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6w.env; D="$SH_PR/k6w/L1"
Q=$(cat "$D/messung.pid"); for i in $(seq 270); do [ -d "/proc/$Q" ] || break; sleep 2; done
if [ -d "/proc/$Q" ]; then echo "AUSWERTUNG LÄUFT NOCH"; else
  grep -v "^\[" "$D/messung_roh.txt" | sed "s|$HOME|~|g" > "$D/messung.txt"; head -n 3 "$D/messung.txt"
  grep -E "^FEHLER|^Traceback" "$D/messung.txt" | cut -c1-600; fi
```

Erwartet je Auswertung: Die erste Zeile endet mit „Stand der Auswertung
raumfahrt_messung 11“. Steht „FEHLER in der Auswertung …“ oder ein
Traceback da: so in den Bericht, nicht wiederholen, weiter mit der nächsten.

**Zähler je Lauf** (nur aus dem Protokoll des Starts):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6w.env
for L in "$SH_PR"/k6w/L1 "$SH_PR"/k6w/L1/start[0-9] "$SH_PR"/k6w/L2 "$SH_PR"/k6w/L2/start[0-9]; do G="$L/raumfahrt.log"; [ -f "$G" ] || continue
  echo "== ${L#"$SH_PR"/k6w/}"
  for t in 'Sensorpruefung haelt an' 'Sensoren wieder gesund: Die laufende Raumfahrt geht weiter' \
      'HWT-Sperre ohne Erkunder geloest' 'Motoren haben laenger als' 'Modbus-Fehler' \
      'Umsehen gesperrt (' \
      'Raumfahrt wartet im Stand' 'Raumfahrt geht von selbst weiter' 'Raumfahrt beendet:' \
      'Einparken: Etappe bis zum Parkpunkt' 'Einparken: Etappe gerade durch die Tür bis dahinter' \
      'Einparken: Weg des Planers' 'Robot to approach' 'Robot to stop due to' 'collision ahead' \
      'Controller patience exceeded' 'Failed to make progress' 'Control loop missed its desired rate' \
      'Bewegung ohne Befehl erkannt' 'Wiederfinden: Freigabe entzogen' 'Wiederfinden: Suchauftrag' \
      'Wiederfinden: Standort wiedergefunden' 'Wiederfinden: braucht Hilfe' 'Standort im Stand nachgerueckt'; do
    echo "$(grep -cF "$t" "$G") $t"; done
  echo "-- Gründe der Sensorhalte:"; grep -oE "Sensorpruefung haelt an: [a-z_0-9]+" "$G" | sort | uniq -c | sort -rn | head -n 6
  echo "-- Dauer der Halte:"; grep -oE "Halt [0-9.]+ s, [0-9]+ Halt" "$G" | head -n 40 | tr '\n' ';'; echo
  echo "-- Warten der Raumfahrt:"; grep -E "\[mission_manager\]: Raumfahrt (wartet|geht)" "$G" | sed -E 's/^.*\[mission_manager\]: //' | cut -c1-160 | head -n 40
  echo "-- Eigene Bewegungen:"; grep -E "Umsehen-Fenster [0-9]+(:| beginnt| beendet)" "$G" | sed -E 's/^.*\]: //' | cut -c1-160 | head -n 40
done | tee "$SH_PR/k6w/zaehler.txt"
```

**Zeiten** je Lauf mit Aufzeichnung (`D` wie oben; Zeit als Sekunden seit dem
Beginn der Aufzeichnung):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6w.env; D="$SH_PR/k6w/L1"
B=$(sed -n 's/^ *"beginn": \([0-9]*\).*/\1/p' "$D/aufz-aufzeichnung.json" | head -n 1); echo "Beginn der Aufzeichnung: $(date -d "@$B" +%T)"
grep -E '\] \[(localization_guard|cmd_vel_mission_gate|mission_manager|localization_look_around|tuerweg_planer)\]: (Wiederfinden: |Bewegung ohne Befehl erkannt|Lokalisierung (FREIGEGEBEN|GESPERRT)|HWT-Sperre ohne Erkunder geloest|Sensorpruefung haelt an|Sensoren wieder gesund|Motoren haben|Raumfahrt (wartet|geht)|Umsehen-Fenster|Einparken: Etappe)' "$D/raumfahrt.log" \
  | sed -E 's/^.*\] \[([0-9]{10})\.[0-9]+\] \[([a-z_]+)\]: (.*)$/\1 \3/; s/, [0-9]+ Wegpunkte//; s/-?[0-9]+\.[0-9]{3,}/#/g' \
  | awk -v b="$B" '$1 ~ /^[0-9]+$/ { t = $1; $1 = ""; printf "%+d s:%s\n", t - b, $0 }' | cut -c1-200 | tee "$D/zeiten.txt"
```

## Bericht

Datei `~/handkartierung_bericht_k6w.md`, ohne Kartenbilder, Scans,
Koordinaten und Adressen, Pfade mit `~`, nur Zahlen und Texte der
Werkzeuge:

1. Kurzfassung (höchstens 15 Zeilen), Stand (HEAD), Schritte 0 bis 4
   (Ausgaben, STAMP, Build-Dauer, Testzahlen; bei Fehlschlägen die Ausgabe
   ganz); Christophers Antwort auf A wörtlich mit Datum und Uhrzeit.
2. `messung11.txt` von K-6v Lauf 3 ganz (Frage 8).
3. Schritt 6: letzte Zeilen von `vor_start.txt` und `start.txt`, die
   Meldungen, **`zustand.txt` ganz**, `last.txt`, `probe.txt`,
   Christophers Antwort auf T; ob und warum AN-AUS gilt.
4. Je Lauf: letzte Zeilen von `start.txt`, die Meldungen, **`zustand1*.txt`
   und `zustand2*.txt` ganz**, in Lauf 1 `stand.txt`, `last_stand.txt`,
   `last_aufz.txt`; `aufz.txt` (ohne Zeilen, die mit `[` beginnen); aus jeder
   Lesung die Zeilen des Leseblocks; alle Nachrichten von Christopher
   wörtlich mit Uhrzeit; je Beobachtung die Zeilen ohne die Sekundenzeilen;
   bei Neustarts der Grund.
5. Je Lauf Schritt 11 (SIGINT, `--laeuft`, ERROR nach Art, `traceback.txt`),
   **`messung.txt` ganz**, `zeiten.txt` ganz; `zaehler.txt` ganz.
6. Antworten auf die Fragen 1 bis 8, **jeweils nur mit den Zahlen der
   Werkzeuge** (keine eigene Deutung der Ursache, kein Vorschlag für
   Werte); alles, was nicht lief oder abwich; welche Nachrichten (F, V, N,
   N2, K, K2, M, X1, X2, Rückfragen) gesendet wurden und warum.

Die Aufzeichnungen bleiben am Jetson liegen; nicht löschen, nicht kopieren.

## Ende

Kein Commit, kein Push. An Christopher zuletzt nur: „K-6w fertig, Bericht
unter ~/handkartierung_bericht_k6w.md.“

# Aktueller Auftrag der Handkartierung: K-6v – Paket Annäherung am Roboter: neuer Build, Prüfung im Stand, dann Raumfahrten mit Einparken und Annäherung (mit Antrieb, freigegeben am 20.12.2026) – ausgeführt am 21.12.2026, archiviert

Das Datum in der Überschrift ist der Tag, an dem die Freigabe festgehalten
wurde (das Prüfwerkzeug nimmt den Auftrag höchstens 14 Tage danach an).
Freigegeben ist die Fahrt erst mit Christophers Antwort auf Nachricht A.

**Festgehalten am 20.12.2026.** Christopher hat vorgegeben (KONZEPT 10.40,
wörtlich): „warum kann er nicht selber während laufender Fahrmanöver sich
drehen und ein Stückchen rückwärts bewegen? Das muss er einfach können und
wir müssen die Grenzen, die er um sich einnimmt, zurücknehmen, damit er sich
selber mehr Freiraum und Platz gibt.“ Das Paket Annäherung ist gebaut und in
der Simulation geprüft (KONZEPT 2.46). Die Probe am Roboter hat er am
20.12.2026 freigegeben (KONZEPT 10.41, wörtlich: „Probe freigeben“). Rahmen
bleiben die Entscheidungen vom 07.12.2026 (10.6, präparierte Wohnung, keine
Nahbereichssensoren), 08.12.2026 (10.7, bei Verbindungsabriss nicht
anhalten), 10.12.2026 (10.11, nur der Laser), 11.12.2026 (10.12 Bremszeit
100 ms, 10.13 freies Erproben, 10.14 allgemein bleiben), 12.12.2026 (10.17
Schieben bei „braucht Hilfe“) und 14.12.2026 (10.21 Startplatz 20 cm, 10.22
Selbstheilung nach Sensor-Halt, 10.24 Schlafzimmer bleibt außen vor). Er wird
aktiv, sobald Christopher ihn übergibt. **Freigegeben ist die Fahrt erst mit
Christophers ausdrücklicher Antwort „Fahrt freigegeben“ auf Nachricht A**
(wörtlich mit Datum und Uhrzeit in den Bericht); ohne sie startet nichts mit
Antrieb. Er läuft auf dem **Jetson**, **mit neuem Build** (Release
`k6v-<STAMP>` mit `k6v.env`; die Releases von K-6q und K-6u bleiben liegen),
zuerst einmal **ohne Antrieb** (mit einer Probe im Stand), dann **mit Antrieb
in einem Durchgang**, immer mit `--einparken --annaeherung`.

**Warum es ihn gibt:** In K-6q kam Amadeus mit Einparken in Küche und Bad
nicht an; der Haltebereich des Kollisionsmonitors (12 cm vor der Kontur)
hielt siebenmal in einer Tür jede Bewegung an, auch das Drehen. Beim
Anlernen (K-6u) driftete er an den Türschwellen weg. Seither im Code, alles
nur mit dem Schalter `--annaeherung` (nur zusammen mit `--einparken`;
Vorgabe aus):
1. **Annäherung statt Haltebereich:** Der Kollisionsmonitor bremst, wenn die
   gepolsterte Kontur (Gehäuse plus 2 cm) auf ein Hindernis zufährt oder
   zudreht, und hält erst, wenn sie es erreicht; Wegdrehen und Zurückweichen
   bremst er nicht. Dazu ein fester Rückhalt `StopKontur` genau an der
   gepolsterten Kontur. Datei `kollisionsmonitor_annaeherung.yaml`.
2. **Planer-Kreis 0,25 statt 0,28 m.**
3. **Einparken aus der Kontur:** Drehkreis und Punkt hinter der Tür aus der
   gepolsterten Kontur; die Linie durch die Tür ist die Mittellinie des
   ganzen Durchgangs (1 bis 2 cm neben der Mitte der engsten Stelle, wo ein
   Wandstück heranragt).
4. **Gerade hindurch auf der gemessenen Linie:** Nach dem Parken misst der
   Knoten `tuerweg_planer` die Mittellinie mit dem Laser, führt Amadeus
   zuerst auf sie und dann gerade hindurch (Regler „Gerade“, 5 cm/s, dreht
   schon ab 5,7° Abweichung auf der Stelle). Misst der Laser 2 cm anders,
   setzt er den Weg neu. **Auf dieser geraden Strecke prüft der Regler nicht
   selbst**; es prüfen der Knoten (zweimal je Sekunde gegen Karte und neue
   Hindernisse) und der Kollisionsmonitor.
5. Der Punkt hinter der Tür liegt dort, wo Amadeus sich wieder frei drehen
   kann; erst dort biegt der normale Regler ab.

Simulation (Karte der Laborwohnung, KONZEPT 2.46): 14 von 16 Fahrten
angekommen (heute 6 von 12), Küche und Bad 6 von 8 (heute 2 von 8), keine
Berührung; auf erfundenen Grundrissen nichts schlechter.

**Noch nie unter Humble gelaufen** sind der Kollisionsmonitor mit
Annäherung, der Regler „Gerade“, die Messung der Linie mit dem Laser und die
Prüfung mit `--annaeherung`. Darum prüft Schritt 4 die Tests am Jetson und
Schritt 6 den Start ohne Antrieb, das Prüfwerkzeug gegen diesen laufenden
Start und eine Probe im Stand. **Erst danach fährt etwas.**

**Bekannte Grenzen** (Simulation, KONZEPT 2.46): **Bad → Flur** gelang
nicht (Amadeus steht im Bad mit dem Rücken zur Tür; nach der Wende findet
das Einparken keinen Parkpunkt, der normale Regler bricht in der Tür ab).
**Zurücksetzen** gibt es mit diesem Stand nicht (`--freikommen` bleibt aus).
Hinten sieht er nichts (Mast); beim Drehen auf der Stelle schützt ihn hinten
nur, was die Karte kennt.

**Was sich für Christopher ändert:**
- Vor engen Türen hält Amadeus auf der Türachse an (Parkpunkt), dreht auf
  der Stelle zur Tür, richtet sich mit kleinen Drehungen auf die Mitte aus
  und fährt langsam gerade hindurch, bis er dahinter wieder Platz hat.
  Anhalten, Drehen und kleine Drehungen in der Tür sind gewollt.
- In engen Türen fährt er mit wenigen Zentimetern an der Zarge vorbei; vor
  Hindernissen bremst er und hält erst etwa 2 cm vor dem Gehäuse an.
- Ein Durchgang; Christopher entscheidet, wohin und wie oft (wie
  freigegeben: zuerst Labor und Wohnzimmer, dann die Küche, das Bad
  zuletzt).

**Fragen dieses Auftrags** (beantwortet die Ausgabe der Werkzeuge mit Zahlen,
nicht der Agent durch Deuten):
1. Läuft der neue Stand unter Humble: Tests (Schritt 4), Start mit
   `--einparken --annaeherung`, Kollisionsmonitor mit Annäherung (Zeile
   „Kollisionsmonitor: …“), Regler „Gerade“ geladen, Baum mit Etappen, plant
   der Knoten (Probe im Stand)?
2. Eigenkörper: Wie viele Laserpunkte liegen im Stand in der gepolsterten
   Kontur (Zeilen „Laserpunkte in der gepolsterten Kontur …“ und „… in der
   eigenen Kontur …“)?
3. Wie viele Fahrten, wie viele angekommen, je Raum.
4. Einparken und Linie: wie oft eine Etappe bis zum Parkpunkt, wie oft
   gerade durch die Tür, davon auf der Linie aus dem Laser bzw. der Karte und
   mit welchem Versatz; wie oft Weg des Planers (mit Grund)?
5. Kollisionsmonitor und Regler: wie oft „Robot to approach“ und „Robot to
   stop due to …“; „collision ahead“, „ohne Fortschritt“, „Takt verfehlt“.
6. Was Christopher an den engen Türen sah (wörtlich): hält, dreht, richtet
   sich aus, fährt durch? Wie nah an der Zarge? Berührung?
7. Selbstheilung, Wiederfinden und Startplatz (Zähler).

| | |
|---|---|
| Plan | [KONZEPT.md](KONZEPT.md) Stufe K-6 (Abschnitte 2.38, 2.45, 2.46, 10.6, 10.7, 10.11 bis 10.14, 10.17, 10.21 bis 10.24, 10.40, 10.41), [STATUS.md](STATUS.md), MASTERPLAN §9.1 (eine Verhaltensänderung: das Paket Annäherung hinter einem Schalter; Einparken allein ist aus K-6q gemessen) und §11 |
| Istbasis | Branch `claude/blissful-pasteur-s1eivj`, mindestens der Commit, der diesen Auftrag enthält; gegenüber dem Build von K-6q (`3e3faff`) geändert die Pakete `mission_manager`, `robot_bringup` und `robot_navigation`. Am Jetson: Release `k6q-20261218_2332` mit `k6q.env` (bleibt unverändert, Vorlage für `k6v.env`); neu das Release `k6v-<STAMP>` mit `k6v.env`; Karte `wohnung/20261207T140133130753Z-2a35c5c2672e`; Fahrziele wie in K-6q |
| Erwartetes Ergebnis | Bericht `~/handkartierung_bericht_k6v.md` mit der ganzen Ausgabe der Auswertungen, den Zählern und den Antworten auf die Fragen 1 bis 7 |
| Nicht-Ziele | keine Änderung an Code, Parametern oder vorhandenen env-Dateien und Releases; **kein Start mit Antrieb ohne `--einparken --annaeherung`**; keine andere Stufe als `suchen` mit `--bewegung-scharf`, kein `--heck-bestaetigt`, **kein `--freikommen`**; kein NOT-AUS-Test, kein Kollisionstest; kein `ros2 topic pub`, kein `ros2 topic echo`, kein `ros2 param set`, kein `ros2 action send_goal`, kein `ros2 bag`; die Aufzeichnungen nicht kopieren, nicht hochladen, nicht ansehen (nur `auswerten`); keine Bewertung „bestanden“; keine Werte dieser Wohnung als Vorschlag für Code oder Profile (KONZEPT 10.14, 10.25) |
| Rückfall | Neu am Jetson: das Release `k6v-<STAMP>` (darin `pruefung/k6v/` mit Aufzeichnungen), `k6v.env` und der Bericht; löschen genügt. Mit der Arbeitskopie auf diesem Stand nimmt ein späterer Start `k6v.env`. Paket abschalten: ohne `--annaeherung` starten (dann fährt derselbe Stand wie K-6q mit Einparken). Halt jederzeit: Funk-Not-Halt, Not-Halt am Roboter, NOT-AUS der App |
| Bereich und Freigabe | **Mit Antrieb, freies Erproben (KONZEPT 10.13):** Raumfahrten zu den Räumen der gebundenen Karte mit Fahrziel (die präparierte Wohnung, 10.6), wie freigegeben zuerst Labor und Wohnzimmer, dann die Küche, das Bad zuletzt; nie das Schlafzimmer (10.24). Ausgelöst nur von Christopher in der App („Hinfahren“), wohin, wie oft und in welcher Reihenfolge er will; der Agent bittet nicht um einzelne Fahrten. LAB-1 deckt diese Fahrt nicht; freigegeben ist sie durch KONZEPT 10.41 und Christophers Antwort „Fahrt freigegeben“ auf Nachricht A, für diese eine Sitzung. Tempo wie bei jeder Raumfahrt (Regler höchstens 0,10 m/s, Glätter höchstens 0,12 m/s), durch die enge Tür 0,05 m/s. Bedingungen: in allen Räumen mit Fahrziel und auf den Wegen dazwischen niemand außer Christopher, auch kein Tier; die Türen auf seinem Weg ganz offen und das Türblatt gesichert; nichts Niedriges im Weg (der Laser sieht nur auf etwa 75 cm Höhe); Christopher mindestens einen Meter von Amadeus und von seinem Weg, nie zwischen ihm und der Tür bzw. dem Fahrziel, nie in einer Tür, und nie bei Amadeus, solange eine Mission läuft; Funk-Not-Halt in der Hand (sonst der Not-Halt am Roboter in zwei, drei Schritten) und NOT-AUS der App griffbereit. Bewusst angenommen (10.41): Der Kollisionsmonitor hält erst etwa 2 cm vor dem Gehäuse; auf der geraden Strecke durch enge Türen prüft der Regler nicht selbst. Von Hand versetzen nur bei „braucht Hilfe“ und nur, wenn keine Fahrt läuft (KONZEPT 10.17), sowie nach dem Ende eines Starts (Schritte 10a, 10b, 11) mit gedrücktem Not-Halt |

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
- Signale nur als **genau ein** SIGINT an den geprüften Start (Schritte 6,
  10a, 10b, 11); kein `pkill -f`, kein `killall`, kein `kill -9`, nie an die
  Prozessgruppe, **kein Signal an die Aufzeichnung**, an eine Beobachtung
  oder ihre Schleife (sie enden von selbst, wenn der Start endet).
- **Am Roboter läuft nur dieser eine Agent.** Taucht ein anderer Start, ein
  anderer Agent oder eine fremde Datei im eigenen Prüfordner auf: nichts
  beenden, nichts starten, Christopher fragen, die Antwort in den Bericht.
- **Nachrichten an Christopher** nur diese, im Wortlaut: A, T, B, C, E, K,
  K2 (unten), V und N (Schritte 6, 7), F (Schritte 4, 6 und 7), N2 und „Es
  geht weiter, alles bereit.“ (Schritte 10a, 10b), die Abbruch-Nachrichten
  X1 und X2, M (Messung zu Ende) und Rückfragen in den Fällen dieser Regeln
  (auch „War das Nicken oder Schwanken leicht oder stark?“, „Ist der
  Not-Halt am Roboter gelöst?“ und die Nachfrage nach T). **Nach A, T, B, V,
  N2, K2 und jeder Rückfrage auf seine Antwort warten**; nach C, N, F, K,
  X1, X2, M und E nicht. Seine Nachrichten wörtlich mit der Uhrzeit, zu der
  der Agent sie liest (`date +%T`), in den Bericht.
- **Freies Erproben (KONZEPT 10.13):** Nach C entscheidet Christopher, wohin
  und wie oft Amadeus fährt. Der Agent bittet nicht um Fahrten, liest
  durchgehend mit (Schritt 10) und meldet sich nur, wenn etwas gefährlich
  ist, Amadeus festsitzt (10b) oder die Messung nicht mehr läuft. Die
  Sitzung endet mit Christophers „fertig“ (oder „Stopp“).
- **Abbruch-Nachrichten** (danach sofort, ohne auf Antwort zu warten,
  Schritt 11, beginnend mit dem SIGINT-Block):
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
    gemeldet hat, dass er Amadeus nach „braucht Hilfe“ versetzt; „Befehle
    ≠0 auf /cmd_vel über 0“ ohne Mission ist es immer.
  - **X2:** „Bitte sofort den NOT-AUS in der App drücken.“ – wenn ein
    Werkzeug etwas Unerwartetes zum Antrieb meldet und Amadeus fährt.
  - **Schreibt Christopher „Stopp“** (er hat einen Halt gedrückt) oder
    meldet er eine **Berührung**: keine Nachricht (bei Berührung mit noch
    fahrendem Amadeus X1), sofort Schritt 11.
- **Drückt Christopher von sich aus den NOT-AUS:** kein Abbruch, wenn
  Amadeus danach steht; keine weitere Fahrt, Schritt 11 (der NOT-AUS bleibt
  gedrückt).
- **Während des Starts und der Fahrten hält nur Christopher Amadeus an**
  (NOT-AUS, Funk-Not-Halt, Not-Halt). Die Prüfungen des Agenten sind
  Sperren vor dem nächsten Lesen und Gründe für X1/X2.
- **Erwartet und kein Abbruch:** „Weg versperrt“, Drehen auf der Stelle, ein
  Halt, weil der Wächter die Lage verlor; ein Halt vor einer engen Tür, das
  Drehen auf der Stelle dort, kleine Drehungen in der Tür, langsames
  Hindurchfahren mit wenigen Zentimetern zur Zarge, ein Bremsen vor
  Hindernissen und eine Fahrt, die an oder in einer Tür endet. **„NICHT
  BEREIT“ zwischen den Fahrten** ist nur mit diesen Gründen erwartet: zum
  Wiederfinden, zur Lageprüfung oder zum Wächter (er sucht neu, „braucht
  Hilfe“, „kurz warten“); „Startplatz zu eng (…)“; Laserpunkte in der
  gepolsterten Kontur (er steht dicht an etwas; dann Schritt 10b);
  **„HWT-Prüfung wartet nach einer Unterbrechung (awaiting_idle_at_rest)“**
  und **„HWT-Prüfung nicht bereit (…)“** (dann Schritt 10a). **Jeder andere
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
  einem Wiederfinden nicht stimmt: keine weitere Fahrt, M, Schritt 11.
- **Aufzeichnung:** Ab Schritt 8 läuft sie im Hintergrund. Zeigt das Lesen
  „AUFZEICHNUNG LÄUFT NICHT“ oder „Traceback“ größer als 0: **M:** „Die
  Aufzeichnung ist zu Ende. Bitte keine weitere Fahrt antippen; ich beende
  jetzt den Start.“ Läuft gerade eine Mission, ihr Ende abwarten (höchstens
  5 Minuten; sonst X2), dann Schritt 11.
- **Neustarts, sobald die Aufzeichnung läuft** (ab Schritt 8): nur nach
  Schritt 10a oder 10b, **zusammen höchstens drei**. Ist die Grenze
  erreicht, kommt kein vierter: Schritt 11 (falls der Start noch läuft),
  Nachricht E, Schritt 12.
- **Nach einem Neustart aus 10a oder 10b** heißt jedes „Ende“ in den
  Schritten 7 und 8: kein weiterer Start, Nachricht E (statt F), dann
  **Schritt 12** (die Aufzeichnungen der früheren Läufe werden
  ausgewertet).
- **Ein Schalter für alles:** Jeder Block ab Schritt 6 setzt selbst
  `E="--einparken --annaeherung"`; der Agent ändert an keinem Block etwas
  außer den Stellen, die der Auftrag nennt: `Z=…`, `STAMP`, die Dateinamen
  der Wiederholungen (`tests_paket2.txt`, `zustand_b.txt`, `zustand1b.txt`
  …) und in Schritt 12 `D="$SH_PR/k6v/laufN"`.
- **AN-AUS (die Probe fällt heute aus):** gilt nach Schritt 4b (Tests
  zweimal fehlgeschlagen) oder nach Schritt 6 (die Fälle dort). Dann fährt
  heute nichts: kein Start mit Antrieb, Nachricht F, Bericht, Ende. Der
  Grund kommt in den Bericht.

## Schritt 0 – Bestand

```bash
date -Iseconds
cd ~/roboter_worktrees/selbstheilung-v2
python3 tools/kartierung/roboterknoten.py; echo "exit=$?"
ls -d ~/.local/share/amadeus/releases/k6q-20261218_2332 ~/roboter_worktrees/k6q.env \
  ~/.local/share/amadeus/releases/ap06-20261010T070231Z/native-install/behaviortree_cpp/share/behaviortree_cpp/cmake \
  2>&1 | sed "s|$HOME|~|g"
for p in ~/roboter_worktrees/k6v.env ~/.local/share/amadeus/releases/k6v-*; do
  [ -e "$p" ] && echo "GIBT ES SCHON: $p" | sed "s|$HOME|~|g"; done
df -B1G --output=avail ~ | tail -n 1; free -m | sed -n 2p
git status --short
```

Erwartet: „Keine Amadeus-Knoten aktiv.“ (exit=0); alle drei Pfade aus `ls`
vorhanden; keine Zeile „GIBT ES SCHON“; mindestens **10** GB frei;
`git status` gibt nichts aus.

- Läuft ein Robotik-Stack: nichts beenden, berichten, Ende.
- Fehlt das Release, `k6q.env` oder der Ordner von `behaviortree_cpp`,
  steht eine Zeile „GIBT ES SCHON“ da, oder zeigt `git status` etwas:
  berichten, Christopher fragen, ohne seine Antwort nichts bauen, nichts
  starten.
- Weniger als 10 GB frei: berichten, Ende.

## Schritt 1 – Stand holen

**Woher dieser Auftrag gelesen wird:** Bis zum `git pull` liegt in der
Arbeitskopie ein älterer Stand. Darum diesen Auftrag zuerst aus dem geholten
Stand lesen, ohne die Arbeitskopie zu ändern:

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git fetch origin claude/blissful-pasteur-s1eivj && git show origin/claude/blissful-pasteur-s1eivj:docs/handkartierung/AUFTRAG.md > /tmp/auftrag_k6v.md && head -n 1 /tmp/auftrag_k6v.md
```

Erwartet: die Überschrift dieses Auftrags (K-6v). Scheitert `git fetch` an
der Namensauflösung, den Block einmal nach 30 s wiederholen. Dann:

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git status --short && git pull --ff-only && git rev-parse HEAD
head -n 1 docs/handkartierung/AUFTRAG.md
echo "Pakete seit dem Build von K-6q: $(git diff --name-only 3e3faff HEAD -- src/ | cut -d/ -f2 | sort -u | tr '\n' ' ')"
grep -cF "ANNAEHERUNG_VORGABE = 'false'" src/robot_bringup/launch/raumfahrt_kern.launch.py
grep -cF 'polygons: ["Annaeherung", "StopKontur"]' src/robot_bringup/config/kollisionsmonitor_annaeherung.yaml
grep -cF 'controller_plugins: ["FollowPath", "Durchfahrt", "Gerade"]' src/robot_bringup/config/nav2_annaeherung.yaml
grep -c "^def versatz_aus_punkten" src/robot_navigation/robot_navigation/einparken.py
grep -cF "p.add_argument('--annaeherung'" tools/kartierung/raumfahrt_pruefen.py
grep -cF "STAND_DER_AUSWERTUNG = 'Stand der Auswertung raumfahrt_messung 10'" tools/kartierung/raumfahrt_messung.py
python3 -c "
import sys; sys.path.insert(0, 'tools/kartierung')
import raumfahrt_pruefen as rf
print('Freigabe im Auftrag:', rf.auftrag_gruende(rf.auftrag_titel()) or 'in Ordnung')"
```

Erwartet: `git status` leer, `pull` ohne Fehler, die Überschrift dieses
Auftrags, „Pakete seit dem Build von K-6q: mission_manager robot_bringup
robot_navigation“, dann sechsmal `1` und „Freigabe im Auftrag: in Ordnung“.
Jede Abweichung: nichts bauen, nichts starten, berichten, Ende. (Steht dort
statt „in Ordnung“ ein Grund mit dem Datum, geht die Uhr des Jetson falsch
oder die Freigabe ist älter als 14 Tage: berichten, Ende.)

## Schritt 2 – Tests der Auswertung

Mit geladener ROS-Umgebung; die Auswertung lädt die Bausteine aus dem
Quelltext dieses Stands, darum genügt hier `k6q.env`:

```bash
source ~/roboter_worktrees/k6q.env && cd "$SH_SRC" && \
env -u CYCLONEDDS_URI ROS_DOMAIN_ID=227 ROS_LOCALHOST_ONLY=1 python3 -m pytest -q -p no:cacheprovider \
  tools/kartierung/test_raumfahrt_messung.py tools/kartierung/test_raumfahrt_messung_spur.py \
  tools/kartierung/test_raumfahrt_messung_freikommen.py tools/kartierung/test_raumfahrt_messung_teilc.py \
  src/robot_navigation/test/test_freikommen_weg.py 2>&1 | tail -3
```

Erwartet: keine Fehlschläge (in der Cloud unter Jazzy: 307 bestanden, 1
übersprungen; die Zahlen sind nur ein Anhalt). Schlägt etwas fehl: Ausgabe
ganz in den Bericht, nichts bauen, Ende.

## Schritt 3 – Neues Release und Build

```bash
STAMP=$(date +%Y%m%d_%H%M); echo "STAMP=$STAMP"
```

Dann (`STAMP` von oben einsetzen; nichts Vorhandenes wird überschrieben):

```bash
STAMP=<STAMP>; R=~/.local/share/amadeus/releases/k6v-$STAMP
[ ! -e "$R" ] && [ ! -e ~/roboter_worktrees/k6v.env ] && mkdir -p "$R/pruefung" && \
  cp ~/roboter_worktrees/k6q.env ~/roboter_worktrees/k6v.env && echo angelegt
```

In `~/roboter_worktrees/k6v.env` mit dem Datei-Werkzeug nur die Zeile
`export SH_REL=…` auf `$HOME/.local/share/amadeus/releases/k6v-<STAMP>`
ändern. Prüfen:

```bash
source ~/roboter_worktrees/k6v.env; echo "rc=$?"; echo "$SH_SRC $SH_REL $SH_PR" | sed "s|$HOME|~|g"
printenv AMENT_PREFIX_PATH | tr ':' '\n' | grep -c "roboter_ws/install"
diff ~/roboter_worktrees/k6q.env ~/roboter_worktrees/k6v.env
mkdir -p "$SH_PR/k6v"
```

Erwartet: „angelegt“; `rc=0`; `SH_SRC` ist
`~/roboter_worktrees/selbstheilung-v2`, `SH_REL` und `SH_PR` liegen unter
`k6v-<STAMP>`; Zähler `0`; `diff` zeigt genau die eine Zeile. Fehlt
„angelegt“: nichts bauen, berichten, Ende. **Jeder ROS-Befehl ab hier
beginnt mit `source ~/roboter_worktrees/k6v.env`.**

Build (wie in K-6q, dieselben 14 Pakete, einige Minuten):

```bash
source ~/roboter_worktrees/k6v.env && cd "$SH_SRC" && \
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
  2>&1 | tee "$SH_PR/k6v/build.log" | tail -25; echo "rc=${PIPESTATUS[0]} dauer_s=$SECONDS"
```

Danach prüfen, dass der Install diesem Stand entspricht:

```bash
source ~/roboter_worktrees/k6v.env; I="$SH_REL/product-install"; cd "$SH_SRC"
ls "$I" | wc -l
for m in robot_navigation.cmd_vel_mission_gate robot_navigation.tuerweg robot_navigation.einparken \
    robot_navigation.tuerweg_planer robot_navigation.laserbild robot_navigation.localization_guard \
    mission_manager.mission_manager_node; do
  f=$(python3 -c "import importlib.util, sys; print(importlib.util.find_spec(sys.argv[1]).origin)" "$m" 2>/dev/null)
  case "$f" in "$I"/*) w="im Release";; *) w="NICHT IM RELEASE";; esac
  cmp -s "$f" "src/${m%%.*}/${m//.//}.py" && echo "gleich, $w: $m" || echo "ANDERS, $w: $m"
done
for d in robot_bringup/launch/raumfahrt_kern.launch.py robot_bringup/launch/raumfahrt.launch.py \
    robot_bringup/config/nav2_raumfahrt.yaml robot_bringup/config/nav2_einparken.yaml \
    robot_bringup/config/nav2_annaeherung.yaml robot_bringup/config/kollisionsmonitor_annaeherung.yaml \
    robot_bringup/config/kollisionsmonitor_raumfahrt.yaml \
    mission_manager/behavior_trees/navigate_to_pose_raumfahrt_einparken.xml; do
  cmp -s "$I/${d%%/*}/share/$d" "src/$d" && echo "gleich: $d" || echo "ANDERS: $d"
done
ls "$I/robot_navigation/lib/robot_navigation/tuerweg_planer" | sed "s|$I/||"
```

Erwartet: `rc=0`; `25` (wie in K-6q); sieben Zeilen „gleich, im Release:
…“, acht Zeilen „gleich: …“ und die Zeile
`robot_navigation/lib/robot_navigation/tuerweg_planer`. Jede Abweichung, ein
Build-Fehler oder ein fehlendes Paket: nichts starten, berichten, Ende.

## Schritt 4 – Tests der Pakete unter Humble (nach dem Build)

**4a – Bestand** (Fahrtor, Freikommen aus, Startverträge, Prüfwerkzeug):

```bash
source ~/roboter_worktrees/k6v.env && cd "$SH_SRC" && \
env -u CYCLONEDDS_URI ROS_DOMAIN_ID=229 ROS_LOCALHOST_ONLY=1 python3 -m pytest -q -p no:cacheprovider \
  src/robot_navigation/test/test_hwt_freigabe_raumfahrt.py src/robot_navigation/test/test_hwt601_gate_integration.py \
  src/robot_navigation/test/test_hwt601_gate_source_callbacks.py \
  src/robot_navigation/test/test_referenz_stand_navigation.py src/robot_navigation/test/test_raumfahrt_ohne_nahbereich_tor.py \
  src/robot_navigation/test/test_umsehen_tor.py src/robot_navigation/test/test_freikommen_tor.py \
  src/robot_navigation/test/test_freikommen_gebogen_tor.py \
  src/robot_navigation/test/test_freikommen_gleichlauf.py src/robot_navigation/test/test_freikommen_knoten.py \
  src/mission_manager/test/test_freikommen_meldung.py src/mission_manager/test/test_baum_freikommen.py \
  src/mission_manager/test/test_freikommen_waechter.py src/mission_manager/test/test_referenz_stand_missionsdienst.py \
  src/mission_manager/test/test_notaus_beendet_raumfahrt.py src/mission_manager/test/test_weg_versperrt.py \
  src/robot_bringup/test/test_raumfahrt_wiederfinden_contract.py src/robot_bringup/test/test_raumfahrt_launch_contract.py \
  src/robot_bringup/test/test_raumfahrt_freikommen_contract.py src/robot_bringup/test/test_raumfahrt_kollisionsmonitor.py \
  src/robot_bringup/test/test_handkartierung_launch_contract.py \
  tools/kartierung/test_raumfahrt_pruefen.py tools/kartierung/test_raumauftrag.py \
  2>&1 | tail -5 | tee "$SH_PR/k6v/tests_bestand.txt"
```

Erwartet: keine Fehlschläge (in der Cloud unter Jazzy: 1755 bestanden, 18
übersprungen; die Zahlen sind nur ein Anhalt). Schlägt etwas fehl: Ausgabe
ganz in den Bericht, dann denselben Block **einmal** wiederholen (mit
`tests_bestand2.txt`; einige Tests hängen an der Rechenzeit). Schlägt beim
zweiten Mal wieder etwas fehl: Ausgabe ganz in den Bericht, nichts starten,
Ende.

**4b – Einparken und Annäherung** (die Annäherung zum ersten Mal unter
Humble):

```bash
source ~/roboter_worktrees/k6v.env && cd "$SH_SRC" && \
env -u CYCLONEDDS_URI ROS_DOMAIN_ID=229 ROS_LOCALHOST_ONLY=1 python3 -m pytest -q -p no:cacheprovider \
  src/robot_navigation/test/test_tuerweg.py src/robot_navigation/test/test_tuerweg_planer.py \
  src/robot_navigation/test/test_einparken.py src/robot_navigation/test/test_einparken_knoten.py \
  src/robot_navigation/test/test_laserbild.py \
  src/mission_manager/test/test_baum_einparken.py src/robot_bringup/test/test_raumfahrt_einparken_contract.py \
  src/robot_bringup/test/test_raumfahrt_annaeherung_contract.py \
  tools/kartierung/test_raumfahrt_pruefen_einparken.py tools/kartierung/test_raumfahrt_pruefen_annaeherung.py \
  tools/kartierung/test_einparken_start.py tools/kartierung/test_annaeherung_start.py \
  2>&1 | tail -25 | tee "$SH_PR/k6v/tests_paket.txt"
```

Erwartet: keine Fehlschläge (in der Cloud unter Jazzy: 323 bestanden).
Schlägt etwas fehl: Ausgabe ganz in den Bericht, dann **denselben Block
einmal wiederholen** mit `tests_paket2.txt` (zwei der Dateien starten echte
Knoten und hängen an der Rechenzeit). Schlägt beim zweiten Mal wieder etwas
fehl: auch diese Ausgabe ganz in den Bericht; **AN-AUS**: an Christopher
**F:** „Heute fährt Amadeus nicht: Die Tests des neuen Stands liefen am
Jetson nicht durch (Gründe im Bericht).“, Bericht, Ende (es läuft nichts).

## Schritt 5 – Vorbereitung und Freigabe (Nachricht A)

**A:** „Heute kommt das Paket ‚Annäherung‘ auf Amadeus, dann fährt er
wieder selbst durch die Wohnung – du entscheidest, wohin und wie oft.
**Neu ist:** (1) Vor Hindernissen **bremst** er und hält erst etwa **2 cm**
vor dem Gehäuse an (bisher hielt er 12 cm davor jede Bewegung an); drehen
und zurückweichen kann er dann weiter. (2) Vor **engen Türen** hält er auf
der Türachse an, dreht sich auf der Stelle zur Tür, misst die Tür mit dem
Laser, richtet sich mit kleinen Drehungen auf ihre Mitte aus und fährt
**langsam gerade hindurch** (etwa 5 cm pro Sekunde), bis er dahinter wieder
Platz hat; erst dann biegt er ab. In der Tür fährt er mit wenigen Zentimetern
an der Zarge vorbei – das ist gewollt; dort prüft der Regler nicht selbst,
es wacht der Kollisionsmonitor. **Ablauf:** Zuerst prüfe ich den neuen Stand
ohne Antrieb (etwa 10 Minuten); dabei bitte ich dich, zweimal ‚Hinfahren‘ zu
tippen – Amadeus fährt dabei nicht. Sieht der Laser dabei Teile von Amadeus
selbst in seinem Umriss, fährt er heute nicht. Dann starte ich mit Antrieb.
**Wie freigegeben:** zuerst Labor und Wohnzimmer, dann die Küche, das Bad
zuletzt, je hin und wieder zurück in den Flur; das Schlafzimmer bitte nicht.
Vom Bad zurück in den Flur hat es in der Simulation nicht geklappt (er steht
im Bad mit dem Rücken zur Tür); probier es ruhig, aber rechne damit, dass er
dort stehen bleibt. **Zurücksetzen kann er sich mit diesem Stand nicht:**
Fährt er sich fest, beende ich den Start und sage dir, wie du ihn
freiziehst. Sonst wie beim letzten Mal: Er prüft laufend, ob er richtig
steht; zweifelt er, hält er an und sucht sich im Stand neu (ohne zu drehen);
wenn die App den Standort wieder als bestätigt zeigt **und der Punkt
stimmt**, tippst du neu an; stimmt der Punkt nicht, schreib mir ‚Punkt
falsch‘. Die Fahrziele vom letzten Mal sind noch da. Bitte:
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
**Dreht er sich auf der Stelle** (etwa vor einer Tür) und kommt mit Seite
oder Heck einer Wand, Zarge oder einem Möbel näher als etwa eine Handbreit:
**sofort NOT-AUS** – hinten sieht er nichts. **In der engen Tür** sind wenige
Zentimeter zur Zarge gewollt; **NOT-AUS**, wenn er etwas berührt, schräg auf
die Zarge zufährt oder dir etwas komisch vorkommt. Steht er still, solange
die Leiste eine laufende Fahrt zeigt: nicht hingehen – ein Halt vor der Tür
ist gewollt; dauert es dir zu lange, zuerst den NOT-AUS drücken. Bewegt er
sich, ohne dass du ‚Hinfahren‘ getippt hast, oder fährt er nach dem NOT-AUS
weiter: sofort Funk-Not-Halt oder Not-Halt am Roboter, dann mir ‚Stopp‘
schreiben. Verliert die App die Verbindung, fährt Amadeus weiter (so
entschieden am 08.12.); dann hilft nur der Funk-Not-Halt oder der Not-Halt
am Roboter. Nach einem NOT-AUS ist für heute Schluss. **Von Hand
versetzen** nur, wenn die App ‚braucht Hilfe‘ zeigt und gerade keine Fahrt
läuft: schreib mir kurz ‚versetze‘, dann leicht anheben, an eine freie
Stelle schieben und dabei deutlich drehen, einen Meter weg, warten, bis die
App den Standort wieder als bestätigt zeigt. **Bleibt er hängen und die App
zeigt nicht ‚braucht Hilfe‘: ihn nicht schieben**, sondern mir ‚hängt‘
schreiben; ich beende dann den Start und sage dir, was zu tun ist. Schreib
mir gern zu jeder engen Tür kurz, was du siehst (etwa ‚hält, dreht, fährt
durch‘, ‚bleibt in der Tür stehen‘, ‚kam der Zarge nah‘). ‚fertig‘ beendet
die Sitzung. Wenn du die Fahrt so freigibst, schreib bitte **‚Fahrt
freigegeben‘** und **‚bereit‘**, sobald Amadeus steht.“

Ohne die ausdrückliche Antwort „Fahrt freigegeben“ (oder gleichbedeutend,
etwa „freigegeben“, „ja, fahren“): nichts mit Antrieb starten, einmal
nachfragen; bleibt sie aus: berichten, Ende (es läuft nichts). Schritt 6
erst, wenn Christopher „Fahrt freigegeben“ **und** „bereit“ geschrieben hat;
fehlt „bereit“, darauf warten.

## Schritt 6 – Kurzprüfung ohne Antrieb, Probe im Stand

Der neue Stand startet zuerst ohne Antrieb (nichts kann fahren), mit
`--einparken --annaeherung`. Das Prüfwerkzeug liest dabei zum ersten Mal
einen laufenden Start mit diesem Schalter (Lehre aus K-6q: erst das gilt).

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6v.env
E="--einparken --annaeherung"; D="$SH_PR/k6v/ohne"; mkdir -p "$D"
K=wohnung/20261207T140133130753Z-2a35c5c2672e
python3 tools/kartierung/raumfahrt_pruefen.py --vor-start --wiederfinden suchen --bewegung-scharf $E | tee "$D/vor_start.txt"; echo "rc=${PIPESTATUS[0]}"
nohup env --default-signal=INT bash tools/kartierung/start_raumfahrt.sh --steht-still --wiederfinden suchen --bewegung-scharf $E \
  --fassung "$K" --log "$D/raumfahrt.log" > "$D/start.txt" 2>&1 < /dev/null &
echo $! > "$D/raumfahrt.pid"; cat "$D/raumfahrt.pid"; sleep 60
sed "s|$HOME|~|g" "$D/start.txt" | tail -n 16
grep -E "\[ERROR\]|Traceback" "$D/raumfahrt.log" | sed -E "s|$HOME|~|g; s/-?[0-9]+\.[0-9]+/#/g" | cut -c1-200 | head -n 10
echo "Meldung Selbstheilung: $(grep -c 'HWT-Sperre ohne Erkunder: nach einem HOLD gibt das Tor erst' "$D/raumfahrt.log")"
echo "Meldung Einparken-Knoten: $(grep -c 'Türweg bereit (einparken)' "$D/raumfahrt.log")"
echo "Meldung Annäherung: $(grep -c 'Annäherung (annaeherung:=true): Der Kollisionsmonitor bremst' "$D/raumfahrt.log")"
echo "Regler Gerade geladen: $(grep -c 'FollowPath Durchfahrt Gerade' "$D/raumfahrt.log")"
grep -E "\[collision_monitor\]" "$D/raumfahrt.log" | grep -E "Annaeherung|StopKontur|footprint" | sed -E "s|$HOME|~|g; s/^.*\]: //; s/-?[0-9]+\.[0-9]+/#/g" | cut -c1-160 | sort | uniq -c | head -n 8
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --ohne-antrieb --wiederfinden suchen --bewegung-scharf $E | tee "$D/zustand.txt"; echo "rc=${PIPESTATUS[0]}"
grep -E "^HWT-Prüfung|^HWT-Verlauf|^Hinweis|^Startplatz|^Kollisionsmonitor|^Tempo|^Laserpunkte|^Fahrtor|^Umfahren|^Einparken|^Unbekannte Knoten|^Raumfahrt möglich nach|^NICHT BEREIT|^BEREIT" "$D/zustand.txt" | sed 's/; /\n    /g'
```

Erwartet:
- `vor_start.txt` nennt „Einparken: verlangt (…)“ und „Annäherung: verlangt
  (der Kollisionsmonitor bremst an der gepolsterten Kontur …)“ und endet mit
  „VOR DEM START: frei“.
- `start.txt` nennt „Wiederfinden: Stufe suchen (wiederfinden:=suchen)“,
  „Einparken (einparken:=true) – vor engen Türen der gespeicherten Karte
  hält Amadeus“, „Annäherung (annaeherung:=true) – der Kollisionsmonitor
  bremst vor Hindernissen an der“ und keinen Start mit Antrieb.
- keine Fehlerzeile; „Meldung Selbstheilung: 1“, „Meldung
  Einparken-Knoten: 1“, „Meldung Annäherung: 1“, „Regler Gerade geladen:
  1“. Die Zeilen des Kollisionsmonitors (gezählt) kommen in den Bericht.
- `zustand.txt`: „HWT-Prüfung: bereit ohne Antrieb (…)“, „HWT-Verlauf:
  Zustand HEALTHY; HOLD Kreisel 0, Räder 0; …“, **„Kollisionsmonitor:
  Zustand active, Quellen laser, Annäherung wie vorgesehen (bremst an der
  gepolsterten Kontur, Annaeherung; Rückhalt StopKontur), Kette
  cmd_vel_smoothed -> cmd_vel“** (dahinter darf „, eingeschaltet: …“
  stehen; eine Zeile „Kollisionsmonitor: … nicht deklariert (älteres Nav2
  …)“ darunter ist zulässig), **„Laserpunkte in der gepolsterten Kontur
  (Annäherung): 0“, „1“ oder „2“ „(der Monitor hält ab 3)“**, „Laserpunkte
  in der eigenen Kontur (footprint mit Polsterung): … (höchstens 2)“,
  „Startplatz: Freiraum auf der Karte … – genug“, „Umfahren: Planer sieht
  den Laser, Baum mit Neuplanen und Warten
  (navigate_to_pose_raumfahrt_einparken.xml, dazu Einparken in Etappen) –
  wie vorgesehen“, „Einparken an: Server von /compute_path_to_pose
  tuerweg_planer; Server von /planer/compute_path_to_pose planner_server;
  Server von /is_path_valid tuerweg_planer; Server von /planer/is_path_valid
  planner_server“, „Raumfahrt möglich nach: …“ und als letzte Zeile
  „BEREIT (ohne Antrieb)“.

Ist es nicht BEREIT, nach 30 s **nur diesen Block** einmal (nie den
Startblock noch einmal):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6v.env
E="--einparken --annaeherung"; D="$SH_PR/k6v/ohne"
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --ohne-antrieb --wiederfinden suchen --bewegung-scharf $E | tee "$D/zustand_b.txt"; echo "rc=${PIPESTATUS[0]}"
grep -E "^HWT-Prüfung|^HWT-Verlauf|^Hinweis|^Startplatz|^Kollisionsmonitor|^Tempo|^Laserpunkte|^Fahrtor|^Umfahren|^Einparken|^Unbekannte Knoten|^Raumfahrt möglich nach|^NICHT BEREIT|^BEREIT" "$D/zustand_b.txt" | sed 's/; /\n    /g'
```

**Probe im Stand** (der Antrieb ist aus; das Einparken plant auf der echten
Karte, Amadeus fährt nicht). **Nur, wenn der erste Block ganz wie erwartet
war** (`vor_start.txt` „frei“, keine Fehlerzeile, die vier Meldungen je `1`,
letzte Zeile „BEREIT (ohne Antrieb)“); sonst keine Probe, gleich den Start
beenden (Block unten) und weiter bei „NICHT BEREIT …“ unten. An Christopher
**T:** „Jetzt die Probe im Stand: Der Antrieb ist aus, Amadeus fährt nicht.
Tippe bitte in der App **Küche** an und ‚Hinfahren‘ (und bestätigen). Die
Fahrt endet nach etwa einer halben bis einer Minute von selbst mit einer
Fehlermeldung – das ist erwartet. Sobald die Leiste das Ende zeigt, dasselbe
mit **Bad**. Schreib ‚getippt‘, wenn beide zu Ende sind. Lehnt die App eine
Fahrt ab, schreib mir wörtlich, was sie zeigt.“ Auf seine Antwort warten;
nach 5 Minuten ohne Antwort einmal nachfragen: „Hast du Küche und Bad
angetippt, und sind beide Fahrten zu Ende?“ Bleibt die Antwort weitere
5 Minuten aus: Die Probe gilt als nicht möglich (kein AN-AUS), den Block
unten trotzdem einmal ausführen, dann den Start beenden. Nach seiner
Antwort:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6v.env; D="$SH_PR/k6v/ohne"
grep -E "\[tuerweg_planer\]: " "$D/raumfahrt.log" | sed -E 's/^.*\[tuerweg_planer\]: //' | cut -c1-300 | tee "$D/einparken_probe.txt"
echo "Baum nicht ladbar: $(grep -c -E 'Error loading XML|Exception when loading BT|BT file not found' "$D/raumfahrt.log")"
grep -E 'Error loading XML|Exception when loading BT|BT file not found' "$D/raumfahrt.log" | sed -E "s|$HOME|~|g; s/^.*\]: //" | cut -c1-200 | head -n 4
echo "Planer fand keinen Weg: $(grep -c -E 'failed to (create plan|generate a valid path)' "$D/raumfahrt.log")"
echo "Etappe bis zum Parkpunkt: $(grep -c 'Einparken: Etappe bis zum Parkpunkt' "$D/raumfahrt.log"); Etappe bis zum Ziel: $(grep -c 'Einparken: Etappe bis zum Ziel' "$D/raumfahrt.log"); Weg des Planers: $(grep -c 'Einparken: Weg des Planers' "$D/raumfahrt.log")"
grep -E "\[ERROR\]" "$D/raumfahrt.log" | sed -E "s|$HOME|~|g; s/-?[0-9]+\.[0-9]+/#/g; s/\[[0-9]+\]//g" | cut -c1-160 | sort | uniq -c | head -n 12
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --ohne-antrieb --wiederfinden suchen --bewegung-scharf --einparken --annaeherung > "$D/zustand_nach_probe.txt" 2>&1; echo "rc=$?"
grep -E "^Mission:|^Laserpunkte|^Unbekannte Knoten|^NICHT BEREIT|^BEREIT" "$D/zustand_nach_probe.txt" | cut -c1-300
```

Beginnt die Zeile „Mission:“ mit „Mission: running“ (eine Probefahrt läuft
noch): 30 s warten und **den ganzen Block wiederholen**, höchstens viermal;
danach mit dem letzten Stand weiter. `zustand_nach_probe.txt` zeigt nur, ob
noch eine Mission läuft; ein „NICHT BEREIT“ dort ist **kein** Grund für
AN-AUS und kommt nur in den Bericht.

`einparken_probe.txt` kommt ganz in den Bericht (Frage 1 und 4): je Planung
eine Zeile „Einparken: Etappe bis zum Parkpunkt, … Wegpunkte (…)“,
„Einparken: Etappe bis zum Ziel …“ oder „Einparken: Weg des Planers (…)“.
In der Klammer steht je Engstelle die Breite und „einparken“ oder der Grund –
**bei einer Etappe bis zum Parkpunkt nur bis zu der Tür, vor der eingeparkt
wird** (aus dem Labor ist das meist die Labortür); spätere Türen zeigt erst
die Fahrt. Fehlerzeilen zum Regler („Failed to make progress“ und
Folgezeilen) sind hier erwartet: Amadeus bewegt sich nicht. Danach
entscheiden:
- **„Baum nicht ladbar“ größer als 0:** die Zeilen darunter in den Bericht;
  **AN-AUS**.
- **Christopher schrieb ‚getippt‘, die App lehnte nichts ab, „Planer fand
  keinen Weg: 0“, aber keine Zeile beginnt mit „Einparken: “:** **AN-AUS**.
- **Sonst** (Zeilen „Einparken: …“ da, oder die Probe war nicht möglich):
  weiter; Wortlaut und Zahlen in den Bericht.

Dann den Start beenden (genau ein SIGINT) und warten:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6v.env; D="$SH_PR/k6v/ohne"
P=$(cat "$D/raumfahrt.pid")
if tr '\0' ' ' < "/proc/$P/cmdline" 2>/dev/null | grep -q 'launch .*raumfahrt.launch.py'; then
  kill -INT "$P"; echo "SIGINT an $P"
else
  echo "PID $P ist nicht der Start – kein Signal"
fi
sleep 30
python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft; echo "laeuft=$?"
echo "Traceback: $(grep -c Traceback "$D/raumfahrt.log")"
grep -E "^\[(localization_guard|tuerweg_planer)-[0-9]+\]" "$D/raumfahrt.log" | grep -A 40 "Traceback" | sed -E "s|$HOME|~|g; s/-?[0-9]+\.[0-9]+/#/g" | cut -c1-200 | head -n 45 | tee "$D/traceback.txt"
```

Erwartet: „SIGINT an …“, dann „Nichts läuft.“ (sonst `--laeuft` alle 15 s
bis 90 s nach dem SIGINT; bleibt etwas übrig: berichten, nichts mehr
starten, Ende). Der Text eines Tracebacks kommt ganz in den Bericht; ein
Traceback beim Beenden ist kein Grund zum Aufhören (bekannt: der Wächter
unter Humble).

- **„NICHT BEREIT“** (auch nach der Wiederholung), **eine Fehlerzeile oder
  ein Traceback im ersten Block** (also vor dem Beenden), **eine der vier
  Meldungen ungleich 1** oder **`vor_start.txt` nicht „frei“**: Gründe und
  Zeilen wörtlich in den Bericht; den Start wie oben beenden, falls er
  läuft. Dann:
  - **Nennt ein Grund oder eine Zeile den Kollisionsmonitor, die Kontur, die
    Annäherung, das Einparken oder den Regler** (die Wörter
    „Kollisionsmonitor“, „Kontur“, „Annäherung“, „Annaeherung“,
    „StopKontur“, „Einparken“, „Umfahren“, „tuerweg_planer“, „Gerade“ oder
    „Unbekannte Knoten“): **AN-AUS.** Ist darunter „Laserpunkte in der
    gepolsterten Kontur“ mit 3 oder mehr, steht in F dazu der Satz: „Der
    Laser sieht Teile von Amadeus selbst in seinem Umriss; mit der
    Annäherung hielte er dann jede Bewegung an.“
  - **Sonst** (etwa „HWT-Prüfung nicht bereit (…)“, ein Grund zum
    Wiederfinden oder „kurz warten“) **und es war der erste Versuch:** bei
    einem Grund zur HWT-Prüfung fragen „Ist der Not-Halt am Roboter gelöst?“
    (auf Antwort warten), dann die Dateien beiseitelegen und Schritt 6 einmal
    ganz wiederholen (die Probe im Stand nur, wenn sie beim ersten Versuch
    nicht lief):

    ```bash
    cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6v.env; D="$SH_PR/k6v/ohne"
    mkdir "$D/start1" && mv "$D"/vor_start.txt "$D"/start.txt "$D"/raumfahrt.log "$D"/raumfahrt.pid "$D"/zustand*.txt "$D"/einparken_probe.txt "$D"/traceback.txt "$D/start1/" 2>/dev/null; ls "$D/start1"
    ```

  - **Sonst** (zum zweiten Mal nicht bereit): **AN-AUS.**
  - **AN-AUS:** an Christopher **F:** „Heute fährt Amadeus nicht: Der neue
    Stand war ohne Antrieb nicht bereit (Gründe im Bericht). Bitte den
    Not-Halt am Roboter drücken.“ (mit dem Satz oben, falls er gilt),
    Bericht, Ende.
- **BEREIT, Probe wie oben entschieden (kein AN-AUS), „Nichts läuft.“:** an
  Christopher **N:** „Ich starte neu, jetzt mit Antrieb (mit Einparken und
  Annäherung). Amadeus bitte nicht bewegen und keine Fahrt antippen, bis ich
  ‚alles bereit‘ oder ‚Es geht weiter‘ schreibe.“ Dann Schritt 7.

## Schritt 7 – Start mit Antrieb

Vor einem **wiederholten** Start aus diesem Schritt (nach V oder N) zuerst
die Dateien des vorigen Starts beiseitelegen (nach 10a und 10b liegen sie
schon in `laufN`):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6v.env; D="$SH_PR/k6v"
N=$(ls -d "$D"/start[0-9] 2>/dev/null | wc -l); mkdir "$D/start$((N+1))" && \
  mv "$D"/vor_start.txt "$D"/start.txt "$D"/raumfahrt.log "$D"/raumfahrt.pid "$D"/zustand1*.txt "$D"/ende.txt "$D"/traceback.txt "$D/start$((N+1))/" 2>/dev/null; ls "$D/start$((N+1))"
```

Dann (auch beim ersten Start):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6v.env; D="$SH_PR/k6v"; mkdir -p "$D"
E="--einparken --annaeherung"; echo "Schalter: '$E'"
K=wohnung/20261207T140133130753Z-2a35c5c2672e
python3 tools/kartierung/raumfahrt_pruefen.py --vor-start --wiederfinden suchen --bewegung-scharf $E | tee "$D/vor_start.txt"; echo "rc=${PIPESTATUS[0]}"
nohup env --default-signal=INT bash tools/kartierung/start_raumfahrt.sh --steht-still --antrieb --wiederfinden suchen --bewegung-scharf $E \
  --fassung "$K" --log "$D/raumfahrt.log" > "$D/start.txt" 2>&1 < /dev/null &
echo $! > "$D/raumfahrt.pid"; cat "$D/raumfahrt.pid"; sleep 60
sed "s|$HOME|~|g" "$D/start.txt" | tail -n 22
grep -E "\[ERROR\]|Traceback" "$D/raumfahrt.log" | sed -E "s|$HOME|~|g; s/-?[0-9]+\.[0-9]+/#/g" | cut -c1-200 | head -n 10
echo "Meldung Stufe suchen: $(grep -c 'Wiederfinden: Stufe suchen – wie pruefen' "$D/raumfahrt.log")"
echo "Meldung bewegung_scharf: $(grep -c 'Wiederfinden: Zusatz bewegung_scharf – Bewegung ohne Fahrbefehl' "$D/raumfahrt.log")"
echo "Meldung Selbstheilung: $(grep -c 'HWT-Sperre ohne Erkunder: nach einem HOLD gibt das Tor erst' "$D/raumfahrt.log")"
echo "Meldung Einparken-Knoten: $(grep -c 'Türweg bereit (einparken)' "$D/raumfahrt.log")"
echo "Meldung Annäherung: $(grep -c 'Annäherung (annaeherung:=true): Der Kollisionsmonitor bremst' "$D/raumfahrt.log")"
echo "Regler Gerade geladen: $(grep -c 'FollowPath Durchfahrt Gerade' "$D/raumfahrt.log")"
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --antrieb --wiederfinden suchen --bewegung-scharf $E | tee "$D/zustand1.txt"; echo "rc=${PIPESTATUS[0]}"
grep -E "^HWT-Prüfung|^HWT-Verlauf|^Hinweis|^Startplatz|^Kollisionsmonitor|^Tempo|^Laserpunkte|^Fahrtor|^Umfahren|^Einparken|^Unbekannte Knoten|^NICHT BEREIT|^BEREIT" "$D/zustand1.txt" | sed 's/; /\n    /g'
```

Erwartet:
- `vor_start.txt`: „Geladene Umgebung gegen diesen Stand: gleich …“ (auch
  „Fahrtor“, „Wächter“, „Raumfahrt-Profil“, „Raumfahrt-Baum“, „Einparken-…“
  und „Kollisionsmonitor Annäherung“, „Planer und Regler Annäherung“); keine
  Zeile „ANDERS als in diesem Stand: …“; „Einparken: verlangt (…)“,
  „Annäherung: verlangt (…)“; letzte Zeile „VOR DEM START: frei“.
- `start.txt`: „Start Raumfahrt MIT Antrieb (Raumaufträge fahren Amadeus;
  ohne Nahbereichssensoren, …“, „Wiederfinden: Stufe suchen
  (wiederfinden:=suchen)“, „Wiederfinden: Zusatz bewegung_scharf
  (wiederfinden_bewegung_scharf:=true) – Bewegung“, „Einparken
  (einparken:=true) – …“, „Annäherung (annaeherung:=true) – …“ und „PID …
  (ros2 launch).“
- keine Fehlerzeile; alle sechs Meldungen je `1`.
- `zustand1.txt`: „HWT-Prüfung: bereit (raw_sources_ready)“, „HWT-Verlauf:
  Zustand HEALTHY; …“, „Anfahrverhalten des Antriebs: … – wie für
  Raumfahrten vorgesehen“, „Drehgrenze des Reglers: 20,0 rad/s² …“,
  „Kollisionsmonitor: … Annäherung wie vorgesehen …“, „Tempo
  (velocity_smoother): … (die Annäherung ist für höchstens 0,12 m/s
  nachgerechnet)“, „Laserpunkte in der gepolsterten Kontur (Annäherung): …
  (der Monitor hält ab 3)“, „Fahrbefehle /cmd_vel: Sender collision_monitor;
  Empfänger base_hardware“, „Umfahren: … (navigate_to_pose_raumfahrt_einparken.xml,
  dazu Einparken in Etappen) – wie vorgesehen“, „Einparken an: …“,
  „Raumfahrt möglich nach: …“ und als letzte Zeile „BEREIT (mit Antrieb)“.

Sonst:
- **`start.txt` endet mit „VOR DEM START: NICHT FREI – …“:** Es läuft
  nichts. Gründe in den Bericht, an Christopher **F:** „Heute fährt Amadeus
  nicht: Die Prüfung vor dem Start war nicht frei (Gründe im Bericht). Bitte
  den Not-Halt am Roboter drücken.“, Ende (nach einem Neustart aus 10a oder
  10b statt F die Regel „Nach einem Neustart“).
- **„NICHT BEREIT“:** nach 30 s einmal wiederholen (dieselbe Zeile mit
  `zustand1b.txt`). Enthält der erste Grund „kurz warten und noch einmal
  prüfen“ oder „HWT-Prüfung wartet nach einer Unterbrechung“: alle 20 s
  wiederholen (`zustand1c.txt` …), höchstens 2 Minuten. Dann nach dem
  **ersten Grund** der letzten Datei:
  - **„… Start mit einem SIGINT beenden, Amadeus an eine Stelle schieben …“,
    „der Wächter braucht Hilfe (Stufe suchen): …“, „Startplatz zu eng
    (…)“ oder nach 2 Minuten noch „kurz warten und noch einmal prüfen“:**
    Schritt 11 ohne Nachricht E und ohne Auswertung, danach **V:**
    „Amadeus findet sich an dieser Stelle nicht eindeutig wieder oder steht
    zu eng. Bitte den Not-Halt drücken, Amadeus etwas näher an die Mitte des
    Labors schieben (Blick in den Raum, rundum 60 cm frei), den Not-Halt
    wieder lösen, zurück an deinen Platz und ‚bereit‘ schreiben. Bitte
    keine Fahrt antippen, bis ich ‚alles bereit‘ oder ‚Es geht weiter‘
    schreibe.“ Nach seinem „bereit“ Schritt 7 wiederholen.
  - **„HWT-Prüfung nicht bereit (…)“ oder „HWT-Prüfung wartet …“ nach
    2 Minuten:** Grund und die Zeile „HWT-Verlauf“ wörtlich in den Bericht.
    Schritt 11 ohne Nachricht E und ohne Auswertung; nach „Nichts läuft.“
    fragen: „Ist der Not-Halt am Roboter gelöst?“ (auf Antwort warten).
    Dann **N:** „Ich starte neu, Amadeus bitte nicht bewegen und keine Fahrt
    antippen, bis ich ‚alles bereit‘ oder ‚Es geht weiter‘ schreibe.“, dann
    Schritt 7 wiederholen.
  - **Ein Grund zum Kollisionsmonitor, zur Kontur, zur Annäherung, zum
    Einparken oder „Umfahren: NICHT wie vorgesehen“**, **„Drehgrenze des
    Reglers: NICHT wie vorgesehen“ oder „nicht lesbar“, „Anfahrverhalten des
    Antriebs: … NICHT wie für Raumfahrten vorgesehen“, „Fahrtor anders
    eingestellt als für die Raumfahrt: …“ oder ein Grund mit „Reg 0x001F
    nicht bestaetigt“:** nicht fahren, kein Neustart, die Zeilen wörtlich in
    den Bericht, Schritt 11, Ende.
  - **Ein Grund zu `/cmd_vel` mit einem anderen Empfänger als
    `base_hardware`:** nicht fahren, Schritt 11, Ende.
  - **Höchstens zwei Neustarts** in diesem Schritt (je Durchlauf dieses
    Schritts; nach einem Neustart aus 10a oder 10b zählen sie neu). Danach
    oder bei jedem anderen Grund: Gründe in den Bericht, Schritt 11, Ende
    (nach einem Neustart aus 10a oder 10b: Regel „Nach einem Neustart“).

## Schritt 8 – Aufzeichnung und Beobachtung starten

Aufzeichnung und Beobachtung laufen ab jetzt bis zum Ende des Starts im
Hintergrund (die Aufzeichnung höchstens 3000 s, die Beobachtung höchstens
24-mal 300 s oder bis eine laufende Mission endet):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6v.env; D="$SH_PR/k6v"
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
Fahrt: …)“ stehen); „Beobachten (nur lesen) …“, keine Zeile „Mission:
läuft“, eine Sekundenzeile mit „Empfänger /cmd_vel: 1 (base_hardware);
mitlesend: raumfahrt_messung_aufzeichnung“ und „Odometrie: Weg 0,00 m …“.

- „PID … ist nicht der Start“, keine Zeile „Aufzeichnung gestartet“, nach
  80 s keine Zeile „Nach 10 s: …“, eine Fehlermeldung (Traceback) in
  `aufz.txt`, oder fehlen dort andere Themen als die in der Klammer
  genannten: keine Fahrt, Gründe in den Bericht, Schritt 11 (mit
  Auswertung, wenn es eine Aufzeichnung gibt), Ende.
- Steht hinter „Empfänger /cmd_vel:“ eine andere Zahl als 1 oder ein
  anderer Name als `base_hardware`: keine Fahrt, Schritt 11, berichten.

## Schritt 9 – Fahrziele (Nachricht B)

**B:** „Amadeus ist mit Antrieb gestartet und steht. Die Fahrziele vom
letzten Mal sind noch da. Willst du welche ändern, tu es jetzt in der App
(mitten im Raum, mit Platz rundum); sonst schreib einfach ‚Fahrziele
fertig‘. Amadeus bitte dabei nicht anfassen und mindestens einen Meter
Abstand halten, nicht vor dem Laser stehen. Noch **nicht ‚Hinfahren‘
tippen**, bis ich ‚alles bereit‘ schreibe.“

Nach seiner Antwort:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6v.env; D="$SH_PR/k6v"; Z=zustand2
E="--einparken --annaeherung"
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --antrieb --wiederfinden suchen --bewegung-scharf $E | tee "$D/$Z.txt"; echo "rc=${PIPESTATUS[0]}"
grep -E "^Räume:|Fahrziel|^Raumfahrt möglich nach|^HWT-Verlauf|^NICHT BEREIT|^BEREIT" "$D/$Z.txt" | cut -c1-300 | sed 's/; /\n    /g'
```

Erwartet: „Raumfahrt möglich nach: …“ und als letzte Zeile „BEREIT (mit
Antrieb)“.
- Nennt eine Raumzeile „… – zu eng (in der App neu setzen)“, „NICHT im
  eigenen Raum“, „außerhalb der Karte“, „Fahrziel ungültig“ oder „kein
  Fahrziel“ für einen Raum, den er fahren will: ihm die Zeile wörtlich
  schreiben und bitten, das Fahrziel dort neu zu setzen; danach den Block
  mit `Z=zustand2b` (…) wiederholen, höchstens dreimal.
- Ist mindestens ein Raum fahrbereit, aber „NICHT BEREIT“ mit einem Grund
  zum Wiederfinden, zur Lageprüfung, „kurz warten“, „HWT-Prüfung wartet …“
  oder „HWT-Prüfung nicht bereit (…)“: alle 30 s wiederholen
  (`Z=zustand2c` …), höchstens 3 Minuten.
- Ist danach mindestens ein Raum fahrbereit und die letzte Zeile „BEREIT
  (mit Antrieb)“: Schritt 10. Steht danach noch ein Grund zur HWT-Prüfung:
  Neustart nach Schritt 10a (zählt mit). Sonst: Gründe in den Bericht,
  Schritt 11.

## Schritt 10 – Freies Erproben (Nachricht C) und durchgehendes Lesen

**C:** „Danke, alles bereit – mit Einparken und Annäherung. Wie
freigegeben am besten zuerst Labor und Wohnzimmer, dann die Küche, das Bad
zuletzt, je hin und wieder zurück in den Flur, gern auch mehrmals. Jetzt
bist du dran (nach einem Wiederfinden erst tippen, wenn die App den
Standort als bestätigt zeigt und der Punkt stimmt): Tippe in der App die
Räume an, in die Amadeus fahren soll, wann und wie oft du willst – immer
erst den nächsten, wenn die Leiste das Ende der vorigen Fahrt zeigt. Ich
lese alles mit und melde mich nur, wenn etwas nicht stimmt. Achte bitte auf
Abstand und beim Drehen auf der Stelle auf die Handbreit; in der engen Tür
sind wenige Zentimeter zur Zarge gewollt. Wenn dir etwas auffällt
(Berührung, starkes Nicken beim Anhalten, ‚keine Verbindung‘, ‚braucht
Hilfe‘, er hängt), schreib es mir, und gern zu jeder engen Tür kurz, was du
siehst. Schreib ‚fertig‘, wenn du aufhören willst.“

**Leseblock** (etwa alle 60 s, `Z` je Lesung neu: `lesen1`, `lesen2` …;
zwischen zwei Lesungen mit `sleep 60` in einem eigenen Aufruf warten, nach
einer Nachricht von Christopher den Leseblock sofort, ohne zu warten):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6v.env; D="$SH_PR/k6v"; Z=lesen1
E="--einparken --annaeherung"
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --antrieb --wiederfinden suchen --bewegung-scharf $E > "$D/$Z.txt" 2>&1; echo "rc=$?"
grep -E "^Wiederfinden \(|^Lageprüfung \(Stufe suchen|^Wächter \(Stufe suchen\)|^HWT-Prüfung|^HWT-Verlauf|^Startplatz|^Laserpunkte in der gepolsterten Kontur|^Fahrbefehle /cmd_vel|^Unbekannte Knoten|^Mission:|^NICHT BEREIT|^BEREIT" "$D/$Z.txt" | sed 's/; /\n    /g'
Q=$(cat "$D/aufz.pid"); [ -d "/proc/$Q" ] && echo "Aufzeichnung läuft (PID $Q)" || echo "AUFZEICHNUNG LÄUFT NICHT"
echo "Traceback $(grep -c Traceback "$D/aufz.txt")"
grep -H -E "Fahrt zu '|lehnt ab|ERGEBNIS|Weg versperrt|fehlgeschlagen|abgebrochen" "$D"/beob[0-9]*.txt 2>/dev/null | sed "s|^$D/||" | tail -n 6
for f in $(ls "$D"/beob[0-9]*.txt | sort -V | tail -n 3); do echo "${f##*/}: $(grep -E 'Vor der Mission:|Ohne Mission' "$f" | tail -n 1)"; done
L="$D/raumfahrt.log"
echo "erkannt $(grep -c 'Bewegung ohne Befehl erkannt' "$L"), Freigabe entzogen $(grep -c 'Wiederfinden: Freigabe entzogen' "$L"), Suchaufträge $(grep -c 'Wiederfinden: Suchauftrag' "$L"), wiedergefunden $(grep -c 'Wiederfinden: Standort wiedergefunden' "$L"), braucht Hilfe $(grep -c 'Wiederfinden: braucht Hilfe' "$L"), HWT frei ohne Neustart $(grep -c 'HWT-Sperre ohne Erkunder geloest' "$L")"
echo "Einparken: Etappe bis zum Parkpunkt geplant $(grep -c 'Einparken: Etappe bis zum Parkpunkt' "$L"), gerade durch die Tür $(grep -c 'Einparken: Etappe gerade durch die Tür bis dahinter' "$L") (Linie aus dem Laser $(grep -c 'auf der Linie (laser' "$L"), aus der Karte $(grep -c 'auf der Linie (karte' "$L")), Weg des Planers $(grep -c 'Einparken: Weg des Planers' "$L"); Monitor: bremst $(grep -c 'Robot to approach' "$L"), hält $(grep -c 'Robot to stop due to' "$L"); Regler: collision ahead $(grep -c 'collision ahead' "$L"), ohne Fortschritt $(grep -c 'Failed to make progress' "$L"), Takt verfehlt $(grep -c 'Control loop missed its desired rate' "$L"), Kostenkarte Takt verfehlt $(grep -c 'update loop missed its desired rate' "$L")"
echo "Last: $(cut -d' ' -f1-3 /proc/loadavg); $(date +%T)"
```

Regeln in diesem Schritt:
- **X1/X2, Berührung, „Stopp“, NOT-AUS von Christopher:** siehe Regeln oben.
- **„AUFZEICHNUNG LÄUFT NICHT“ oder „Traceback“ größer als 0:** M, dann
  Schritt 11 (Regel „Aufzeichnung“).
- **Die Beobachtungsschleife ist zu Ende** (keine neue Datei `beob*.txt`
  mehr nach 24 Dateien) oder **45 Minuten nach dem Start der Aufzeichnung**
  (sie endet nach 3000 s): **M**, dann Schritt 11.
- **Christopher schreibt „fertig“:** Läuft gerade eine Mission, ihr Ende
  abwarten (der Leseblock zeigt es; höchstens 5 Minuten, sonst X2), dann
  Schritt 11.
- **Christopher schreibt „versetze“:** wörtlich festhalten (Regel X1); nach
  seinem Versetzen den Leseblock sofort.
- **„braucht Hilfe“ in der Zählerzeile höher als vorher** und keine Mission
  läuft: keine Nachricht nötig (die App zeigt es Christopher); seine
  Nachrichten dazu wörtlich festhalten.
- **„HWT-Prüfung wartet nach einer Unterbrechung (awaiting_idle_at_rest)“
  oder „HWT-Prüfung nicht bereit (…)“:** Schritt 10a.
- **Christopher schreibt „hängt“, oder zwei Lesungen hintereinander ohne
  laufende Mission zeigen im NICHT-BEREIT-Grund „Laserpunkte in der
  gepolsterten Kontur – die Annäherung hält jede Bewegung an“:** Schritt
  10b.
- Sonst keine Nachricht an Christopher.

## Schritt 10a – Sensor-Halt: warten, sonst Neustart

Die Zeile „HWT-Verlauf“ der Lesung wörtlich in den Bericht. Läuft eine
Mission, ihr Ende abwarten (höchstens 5 Minuten, sonst X2); das Fahrtor
hält Amadeus dabei an. Danach den Leseblock alle 20 s wiederholen,
höchstens 2 Minuten:
- **BEREIT** (die Zählerzeile zeigt „HWT frei ohne Neustart“ um eins
  höher): die Selbstheilung hat gegriffen; keine Nachricht, weiter mit
  Schritt 10 (Christopher tippt neu an, wann er will).
- **Nach 2 Minuten noch NICHT BEREIT wegen der HWT-Prüfung** (etwa
  „verriegelt …“ in der Zeile „HWT-Verlauf“): Neustart wie unten.
- **Nach 2 Minuten NICHT BEREIT aus einem anderen Grund** (HWT bereit):
  weiter nach den Regeln von Schritt 10.

**Neustart (10a und 10b gemeinsam, zusammen höchstens drei):** Ist die
Grenze schon erreicht: kein Neustart, Schritt 11 mit Nachricht E, Schritt
12. Sonst prüfen, dass die letzte Lesung keine laufende Mission zeigt
(sonst ihr Ende abwarten, höchstens 5 Minuten, sonst X2). Bei 10a jetzt an
Christopher **N2:** „Die Sensoren haben sich nach einer Unterbrechung nicht
von selbst erholt. Ich beende den Start und starte neu; das dauert etwa
6 bis 9 Minuten. Bitte prüfe, ob der Not-Halt am Roboter gelöst ist, und
schreib ‚bereit‘, wenn Amadeus steht. Amadeus sonst nicht bewegen und keine
Fahrt antippen, bis ich ‚Es geht weiter‘ schreibe.“ Den Start beenden wie
in Schritt 11 (erster Block, genau ein SIGINT), aber **ohne Nachricht E**;
warten, bis „Nichts läuft.“ und die Aufzeichnung „beendet“ zeigt (zweiter
Block von Schritt 11). Dann die Dateien dieses Laufs beiseitelegen:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6v.env; D="$SH_PR/k6v"
N=$(ls -d "$D"/lauf[0-9] 2>/dev/null | wc -l); L="$D/lauf$((N+1))"; mkdir "$L" && \
  for f in vor_start.txt start.txt raumfahrt.log raumfahrt.pid zustand1.txt zustand1b.txt zustand2.txt aufz aufz.txt aufz.pid aufz-aufzeichnung.json beob.pid beob_schleife.txt ende.txt traceback.txt; do
    [ -e "$D/$f" ] && mv "$D/$f" "$L/"; done
mv "$D"/zustand1?*.txt "$D"/zustand2?*.txt "$D"/lesen*.txt "$D"/beob[0-9]*.txt "$L/" 2>/dev/null
ls "$L" | tr '\n' ' '; echo
```

Nach 10a auf Christophers „bereit“ warten (das Beenden darf vorher
laufen). Dann Schritt 7 (ohne Nachricht A; die Freigabe gilt weiter),
Schritt 8, Schritt 9 ohne Nachricht B (nur den Prüfblock), und mit
**BEREIT** an Christopher: „Es geht weiter, alles bereit.“; dann Schritt 10.
Steht Amadeus beim Neustart nicht eindeutig (Schritt 7, V), gilt V wie dort.

## Schritt 10b – Festgefahren

Läuft eine Mission, ihr Ende abwarten (höchstens 5 Minuten, sonst X2). Die
Zeilen „Laserpunkte in der gepolsterten Kontur …“ der letzten Lesung und
Christophers Nachricht wörtlich in den Bericht. **Ist die Grenze von drei
Neustarts schon erreicht:** Schritt 11 mit Nachricht E (darin darf er ihn
danach wegschieben), Schritt 12. Sonst an Christopher **K:** „Amadeus steht
zu dicht an etwas (wenige Zentimeter) und kommt von selbst nicht los (die
Annäherung hält dann jede Bewegung an; Zurücksetzen kann er mit diesem Stand
nicht). Ich beende jetzt den Start. Bitte noch nicht hingehen; ich schreibe
dir gleich, was zu tun ist.“ Dann den Start beenden wie bei 10a (Schritt 11
ohne Nachricht E, beide Blöcke) und die Dateien wie dort nach `laufN`
legen. Dann **K2:** „Danke. Jetzt bitte den Not-Halt am Roboter drücken,
Amadeus **gerade nach hinten** ziehen, bis vorn etwa 50 cm frei sind (nicht
drehen; steht er in einer Tür, gerade aus der Tür heraus zurück), den
Not-Halt wieder lösen, zurück an deinen Platz und ‚bereit‘ schreiben. Bitte
keine Fahrt antippen, bis ich ‚Es geht weiter‘ schreibe. Willst du lieber
aufhören, schreib ‚fertig‘.“ Bei „bereit“: Neustart wie bei 10a (Schritt 7
ohne Nachricht A, Schritt 8, Schritt 9 ohne Nachricht B, „Es geht weiter,
alles bereit.“, Schritt 10). Bei „fertig“: Nachricht E, Schritt 12 (der
Start ist schon beendet).

## Schritt 11 – Ende des Starts (Nachricht E)

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6v.env; D="$SH_PR/k6v"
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
grep -E "^\[(localization_guard|tuerweg_planer)-[0-9]+\]" "$D/raumfahrt.log" | grep -A 40 "Traceback" | sed -E "s|$HOME|~|g; s/-?[0-9]+\.[0-9]+/#/g" | cut -c1-200 | head -n 45 | tee "$D/traceback.txt"
```

Erwartet: „SIGINT an …“, danach „Nichts läuft.“ Läuft noch etwas: kein
weiteres Signal; `--laeuft` alle 15 s wiederholen, bis 90 s nach dem
SIGINT; bleibt etwas übrig: berichten. Nach „Nichts läuft.“ gleich (außer
in den Fällen „ohne Nachricht E“):

**E:** „Fertig, danke. Bitte jetzt den Not-Halt am Roboter drücken. Die
Auswertung läuft noch; den Bericht bekommst du danach.“

Aufzeichnung und Beobachtung enden von selbst; kein Signal an sie:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6v.env; D="$SH_PR/k6v"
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
Signal, berichten, diese Aufzeichnung **nicht** auswerten.

## Schritt 12 – Auswertungen

**Nacheinander, nie zwei zugleich**, je im Hintergrund, höchstens vier
Abfragen je Auswertung, kein zweiter Start. **Läuft eine nach vier
Abfragen noch:** kein Signal, keine weitere Auswertung starten, im Bericht
vermerken, welche noch laufen bzw. nicht gestartet wurden. Ausgewertet wird
je Lauf mit Aufzeichnung: erst `D="$SH_PR/k6v"` (der letzte Lauf; nur, wenn
`$SH_PR/k6v/aufz/metadata.yaml` da ist), danach je `lauf1/`, `lauf2/` …
(Neustarts), je mit `D="$SH_PR/k6v/laufN"`.

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6v.env; D="$SH_PR/k6v"
nohup python3 tools/kartierung/raumfahrt_messung.py auswerten "$D/aufz" --json "$D/messung.json" \
  > "$D/messung_roh.txt" 2>&1 < /dev/null &
echo $! > "$D/messung.pid"; echo "Auswertung PID $(cat "$D/messung.pid")"
du -sh "$D/aufz" | sed "s|$HOME|~|g"
```

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6v.env; D="$SH_PR/k6v"
Q=$(cat "$D/messung.pid"); for i in $(seq 270); do [ -d "/proc/$Q" ] || break; sleep 2; done
if [ -d "/proc/$Q" ]; then echo "AUSWERTUNG LÄUFT NOCH"; else
  grep -v "^\[" "$D/messung_roh.txt" | sed "s|$HOME|~|g" > "$D/messung.txt"; head -n 3 "$D/messung.txt"
  grep -E "^FEHLER|^Traceback" "$D/messung.txt" | cut -c1-600; fi
```

Erwartet je Auswertung: Die erste Zeile endet mit „Stand der Auswertung
raumfahrt_messung 10“. Steht „FEHLER in der Auswertung …“ oder ein
Traceback da: so in den Bericht, nicht wiederholen, weiter mit der
nächsten. (Die Auswertung kennt den Haltebereich StopVorne; mit der
Annäherung bleiben dessen Zähler bei 0. Das ist erwartet.)

**Zähler je Lauf** (nur aus dem Protokoll des Starts; ein Block für alle
Läufe):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6v.env; D="$SH_PR/k6v"
for L in "$D"/lauf[0-9] "$D"; do G="$L/raumfahrt.log"; [ -f "$G" ] || continue
  echo "== $(basename "$L")"
  for t in 'Einparken: Etappe bis zum Parkpunkt' 'Einparken: am Parkpunkt, zur Tür drehen' \
      'Einparken: Etappe gerade durch die Tür bis dahinter' 'auf der Linie (laser' 'auf der Linie (karte' \
      'Einparken: Etappe bis zum Ziel' 'Einparken: Weg des Planers' 'Robot to approach' 'Robot to stop due to' \
      'collision ahead' 'Failed to make progress' 'Control loop missed its desired rate' \
      'update loop missed its desired rate' 'Bewegung ohne Befehl erkannt' 'Wiederfinden: Freigabe entzogen' \
      'Wiederfinden: Standort wiedergefunden' 'Wiederfinden: braucht Hilfe' 'HWT-Sperre ohne Erkunder geloest'; do
    echo "$(grep -cF "$t" "$G") $t"; done
  echo "-- Zeilen des Einparkens nach Art:"
  grep -E "\[tuerweg_planer\]: Einparken: " "$G" | sed -E 's/^.*\[tuerweg_planer\]: //; s/, [0-9]+ Wegpunkte//' | cut -c1-200 | sort | uniq -c | sort -rn | head -n 20
  echo "-- Kollisionsmonitor nach Art:"
  grep -E "\[collision_monitor\]: Robot to " "$G" | sed -E 's/^.*\[collision_monitor\]: //; s/-?[0-9]+\.[0-9]+/#/g' | sort | uniq -c | sort -rn | head -n 6
done | tee "$D/zaehler.txt"
```

Erwartet: je Lauf eine Kopfzeile, die Zähler, die Zeilen des Einparkens
nach Art und die Zeilen des Kollisionsmonitors nach Art. Was die Zähler des
Einparkens bedeuten (so in den Bericht übernehmen, nicht umdeuten):
„Einparken: Etappe bis zum Parkpunkt“ zählt **Planungen** einer Etappe,
nicht Ankünfte; „Einparken: Etappe gerade durch die Tür bis dahinter“ zählt
die geraden Etappen **nach einem erreichten Parkpunkt** und jede
Neusetzung, wenn der Laser die Linie um 2 cm anders misst (mehrere je Tür
sind darum normal); „auf der Linie (laser“ bzw. „(karte“ sagt, woher die
Linie kam, und in den Zeilen nach Art steht der Versatz; „Einparken: am
Parkpunkt, zur Tür drehen“ zählt nur Neuplanungen am Parkpunkt, bevor die
Drehung fertig war – 0 ist dort der Normalfall. „Robot to approach“ zählt,
wie oft der Kollisionsmonitor zu bremsen begann; „Robot to stop due to …“,
wie oft ein Haltebereich hielt.

**Zeiten der Wächter- und Fahrtorzeilen** je Lauf mit Aufzeichnung (erst
`D="$SH_PR/k6v"`, falls dort `aufz-aufzeichnung.json` liegt, dann je
`D="$SH_PR/k6v/laufN"`; nur aus dem Protokoll des Starts; Zeit als
Sekunden seit dem Beginn der Aufzeichnung):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6v.env; D="$SH_PR/k6v"
B=$(sed -n 's/^ *"beginn": \([0-9]*\).*/\1/p' "$D/aufz-aufzeichnung.json" | head -n 1); echo "Beginn der Aufzeichnung: $(date -d "@$B" +%T)"
grep -E '\] \[(localization_guard|cmd_vel_mission_gate)\]: (Wiederfinden: |Bewegung ohne Befehl erkannt|Lokalisierung (FREIGEGEBEN|GESPERRT)|HWT-Sperre ohne Erkunder geloest)' "$D/raumfahrt.log" \
  | sed -E 's/^.*\] \[([0-9]{10})\.[0-9]+\] \[(localization_guard|cmd_vel_mission_gate)\]: ([^0-9(;:]*(: [A-Za-z_ ]*[A-Za-z_])?).*$/\1 \3/' \
  | awk -v b="$B" '$1 ~ /^[0-9]+$/ { t = $1; $1 = ""; printf "%+d s der Aufzeichnung:%s\n", t - b, $0 }' | tee "$D/zeiten.txt"
grep -E '\] \[(tuerweg_planer|collision_monitor)\]: (Einparken: |Robot to )' "$D/raumfahrt.log" \
  | sed -E 's/^.*\] \[([0-9]{10})\.[0-9]+\] \[(tuerweg_planer|collision_monitor)\]: (.*)$/\1 \3/; s/, [0-9]+ Wegpunkte//; s/-?[0-9]+\.[0-9]{3,}/#/g' \
  | awk -v b="$B" '$1 ~ /^[0-9]+$/ { t = $1; $1 = ""; printf "%+d s der Aufzeichnung:%s\n", t - b, $0 }' | cut -c1-220 | tee "$D/zeiten_tuer.txt"
```

## Bericht

Datei `~/handkartierung_bericht_k6v.md`, ohne Kartenbilder, Scans,
Koordinaten und Adressen, Pfade mit `~`, nur Zahlen und Texte der
Werkzeuge:

1. Stand (HEAD), Schritte 0 bis 4 (Ausgaben, auch STAMP, Build-Dauer,
   Testzahlen von 4a und 4b; bei Fehlschlägen die Ausgabe ganz);
   Christophers Antwort auf A wörtlich mit Datum und Uhrzeit.
2. Schritt 6 (ohne Antrieb): `vor_start.txt`, die letzten Zeilen von
   `start.txt`, die Zeilen der Meldungen und des Kollisionsmonitors,
   **`zustand.txt` ganz**, `traceback.txt` ganz; dazu **`einparken_probe.txt`
   ganz**, die Zeilen „Baum nicht ladbar“ und „Etappe bis zum Parkpunkt …“,
   die Fehlerzeilen nach Art und Christophers Antwort auf T wörtlich; ob und
   warum AN-AUS gilt.
3. Schritt 7 (mit Antrieb): `vor_start.txt`, die letzten Zeilen von
   `start.txt`, Fehlerzeilen, die sechs Meldungen, **`zustand1*.txt` und
   `zustand2*.txt` ganz**; bei Neustarts je Start die Dateien aus `start1`,
   `lauf1` … und der Grund.
4. Je Lauf `aufz.txt` (ohne Zeilen, die mit `[` beginnen), alle Nachrichten
   von Christopher wörtlich mit der Uhrzeit (auch seine Beobachtungen an
   den Türen, Frage 6), aus jeder Lesung die Zeilen des Leseblocks, je
   Beobachtung die Zeilen ohne die Sekundenzeilen.
5. Schritt 11: SIGINT-Zeilen, `--laeuft`, SIGTERM/SIGKILL, ERROR nach Art
   gezählt, **`traceback.txt` ganz**, Ende von Aufzeichnung und Schleife.
6. **`messung.txt` ganz, je Lauf**, **`zaehler.txt` ganz**, `zeiten.txt`
   und `zeiten_tuer.txt` je Lauf, die Größe der Aufzeichnungen.
7. Antworten auf die Fragen 1 bis 7, **jeweils nur mit den Zahlen der
   Werkzeuge** (keine eigene Deutung der Ursache, kein Vorschlag für
   Werte); alles, was nicht lief oder abwich, und welche Nachrichten F, V,
   N, N2, K, K2, T, X1, X2, M (und welche Rückfragen) gesendet wurden und
   warum; die Zahl der Neustarts.

Die Aufzeichnungen bleiben am Jetson liegen; nicht löschen, nicht kopieren.

## Ende

Kein Commit, kein Push. An Christopher zuletzt nur: „K-6v fertig, Bericht
unter ~/handkartierung_bericht_k6v.md.“

# Aktueller Auftrag der Handkartierung: K-6j – Raumfahrt mit abgestimmtem Regler und Antrieb (mit Antrieb, freigegeben am 11.12.2026) – ausgeführt am 11.12.2026, archiviert

Das Datum in der Überschrift ist der Tag, an dem der Auftrag festgehalten
wurde. Freigegeben ist die Fahrt erst mit Christophers Antwort auf
Nachricht A.

**Festgehalten am 11.12.2026.** Nach der Auswertung von K-6i fragte die
Cloud-Sitzung zuerst nach einer Fahrt mit der Änderung am Regler
(Christopher: „ja baue es so“) und dann: „Soll ich die Bremszeit (100 statt
400 ms) mit in den Auftrag K-6j aufnehmen, sodass die nächste Fahrt beide
Änderungen enthält?“ Christopher antwortete wörtlich: „ja baue es neu und
gib mir den Promt, prüfe ob es noch optimalere einstellungen für den Regler
gibt welcher auf mein Antrieb abgestimmt ist“ (KONZEPT 10.12). Rahmen
bleiben die Entscheidungen vom 07.12.2026 (KONZEPT 10.6, wörtlich: „Die
Nahbereichssensoren bleiben erstmal deaktiviert. Wir befinden uns im
abgesicherten Labormodus. Das heißt, ich muss auch nicht mit Nothalten
mitgehen, sondern der Roboter kann sich frei in der Wohnung bewegen, da sie
speziell präpariert wurde für den Roboter.“), 08.12.2026 (KONZEPT 10.7,
wörtlich: „nein Amadeus soll bei Verbindungsabriss nicht anhalten!“) und
10.12.2026 (KONZEPT 10.11, nur der Laser). Er wird aktiv, sobald der
Projektinhaber ihn übergibt. **Freigegeben ist die Fahrt erst mit
Christophers ausdrücklicher Antwort „Fahrt freigegeben“ auf Nachricht A**
(wörtlich mit Datum und Uhrzeit in den Bericht); ohne sie startet nichts
mit Antrieb. Er läuft auf dem **Jetson**, **mit Antrieb**, **mit neuem
Build** (neues Release `k6j-<STAMP>`, das Release aus K-6e bleibt liegen).
**Amadeus fährt selbst im Labor**, wie in K-6f und K-6i, und nur, wenn
Christopher in der App „Hinfahren“ tippt. **Nur als Angebot:** Schreibt
Christopher in seiner Antwort auf A zusätzlich ausdrücklich „Flur auch“,
folgen nach einer gelungenen Laborfahrt die Fahrt durch die Labortür in den
Flur und zurück; ohne dieses Wort endet der Auftrag nach der Laborfahrt.

**Warum es ihn gibt:** K-6i hat das Drehen auf zwei Ursachen zurückgeführt
([Archiv](archiv/20261211-k6i-befehlskette/)):
1. **Der Antrieb folgt träge.** `base_hardware` gibt feine Schritte weiter,
   der Antrieb bremst mit 400 ms je Schritt (Verzug 1,6 s, Richtungswechsel
   am Rad 1,8 bis 2,4 s). Amadeus dreht dadurch über die Wegrichtung hinaus.
2. **Der Regler hält ihn dann in der falschen Richtung fest.** RPP begrenzt
   beim Drehen auf der Stelle seinen Befehl auf die gemessene Drehrate
   ± 0,1 rad/s (`max_angular_accel` 2,0). Beim Richtungswechsel lief der
   Befehl der alten Drehung hinterher (35 % der Zeit vom Zielpunkt weg,
   immer an dieser Grenze), und Amadeus drehte ganze Runden (1939° auf
   3,30 m).

**Zwei Änderungen in einer Fahrt** (Entscheidung 10.12, abweichend von
MASTERPLAN §9.1 und nur für diesen Test). Die zweite ändert die
Motorsteuerung und wird nicht vorab für sich erprobt, auch das nach der
Entscheidung 10.12 (AGENTS.md §2 Regel 7 sieht sonst einen eigenen Test
vor; eigener Commit `6dd1713`, eigener Vertragstest). Darum gilt: Die erste
Fahrt läuft in der Labormitte mit Abstand zu allem, und in den Flur geht es
nur, wenn sie ankam und Amadeus dabei ruhig anhielt:
- **Regler** (`83f47d8`): `nav2_raumfahrt.yaml` setzt für die Raumfahrt
  `FollowPath.max_angular_accel: 20.0`. Damit greift die Grenze bei
  0,2 rad/s nie. Die Rampe bleibt der Glätter (0,30 rad/s² auf, 0,60 ab,
  höchstens 0,25 rad/s). In `nav2_params_real.yaml` steht nur ein neuer
  Kommentar (der Wert bleibt 2,0 für die anderen Starts).
- **Antrieb:** `raumfahrt_basis.launch.py` setzt für die Raumfahrt die
  Bremszeit des Antriebs auf 100 ms (`BREMSEN_MS`; `base_hardware_params.yaml`
  behält 400 ms für die anderen Starts). **Folge für jeden Halt:** Am Ende
  einer Fahrt und beim NOT-AUS der App bremst zuerst der Glätter sanft
  (Rampe); ein Halt des Kollisionsmonitors und der Watchdog sind dagegen ein
  Sprung auf null. Dann steht der Antrieb aus 0,10 m/s rechnerisch (nach dem
  Wert im Register) in etwa 0,1 s statt 0,4 s: kürzerer Weg, härterer Ruck.
  **Am Roboter ist das nicht gemessen**; bisher lief dort immer 400 ms.
  Christopher hat beim Fahren von Hand 250 ms als „zu ruppig“ beurteilt und
  400 ms gewählt (`base_hardware_params.yaml`, bei welchem Tempo, ist nicht
  festgehalten); ein Halt des Kollisionsmonitors mit 100 ms kann ebenso hart
  oder härter sein. Nachricht A sagt ihm das.
- Höchsttempo, NOT-AUS, Kollisionsmonitor, Karte und Fahrziele sind
  unverändert.
- Neu in den Werkzeugen (kein Fahrverhalten): `raumfahrt_pruefen.py
  --zustand` ist nur mit der Drehgrenze 20,0 und der Bremszeit 100 ms
  BEREIT (ein Stand vor K-6j ist NICHT BEREIT; Startdatei und Profil liest
  der Start aus der Arbeitskopie, nicht aus dem Release); `raumfahrt_messung.py
  auswerten` rechnet mit der Drehgrenze des Profils.

**Was erwartet wird:** weniger Drehen und kürzere Fahrten als in K-6f und
K-6i. **Eine Zahl dafür gibt es nicht:** Das Modell der Simulation trifft
die Größenordnung des Drehens am Roboter, nicht sein Bild, und für 100 ms
Bremszeit ist es hochgerechnet. Möglich bleiben Pendeln um die Wegrichtung
beim Ausrichten und ein Halt an der Labortür („collision ahead“). Die
Aufzeichnung trennt beide Änderungen: die Befehlsrichtung des Reglers und
die Umkehrzeit der Räder sind eigene Messwerte.

**Wie Amadeus anhält:** Der NOT-AUS der App wirkt über das Fahrtor (der
Glätter bremst mit 0,3 m/s²; dem Nullbefehl am Ende folgt der Antrieb jetzt
mit 100 statt 400 ms Bremszeit) und beendet die Raumfahrt; ohne Verbindung zur App
wirkt er nicht (10.7). Unabhängig davon halten der **Funk-Not-Halt** bzw.
der **Not-Halt am Roboter** (Strom des Antriebs) und ein SIGINT an den
Start. Der Kollisionsmonitor hält nur **vorn** (Laser auf etwa 75 cm Höhe)
und jetzt mit härterem Ruck. Steht Amadeus still und die App zeigt „Weg
versperrt“, kann er nach 3 s **von selbst wieder anfahren**, bis die Mission
endet. **Neu:** Amadeus kann die Drehrichtung schneller wechseln; schneller
als 0,25 rad/s dreht er nicht.

**Fragen dieses Auftrags** (beantwortet die Auswertung, nicht der Agent
durch Deuten):
1. Befiehlt der Regler noch vom Zielpunkt weg? (Zeile „Regler …“: „davon
   weg“, K-6i 35 %; die Grenze selbst „kann nicht greifen“.)
2. Wie schnell folgen die Räder? (Zeilen „Sollwert der Räder -> Ist der
   Räder … Verzug“, K-6i 1,60 s, und je Rad „Richtungswechsel des
   Sollwerts … Median“, K-6i 2,40 s links und 1,82 s rechts.)
3. Wie viel dreht Amadeus je Meter und wie lange dauert die Laborfahrt?
   (Zeile „Bewegung (Odometrie)“; K-6f: 1253° auf 2,19 m in 114,9 s, 66 %
   auf der Stelle; K-6i: 1939° auf 3,30 m.)
4. Wie oft liegt der Zielpunkt hinter Amadeus, und wie lang sind die
   Drehphasen? (Zeilen „Zielpunkt des Reglers … hinter Amadeus …“, K-6i
   47 %, und „Drehphasen auf der Stelle …“.)
5. Kommt er an, und wie hält er an? (Ankommen ist für sich kein Maßstab;
   zum Halten Christophers Beobachtung: Ruck, Nicken des Aufbaus.)

| | |
|---|---|
| Plan | [KONZEPT.md](KONZEPT.md) Stufe K-6 (Abschnitte 2.15–2.21, 10.6, 10.7, 10.11, 10.12), MASTERPLAN §9.1 (hier nach Entscheidung 10.12 zwei Verhaltensänderungen in einem Realtest) und §11 mit Nachtrag 07.12.2026 |
| Istbasis | Branch `claude/blissful-pasteur-s1eivj`, mindestens der Commit, der diesen Auftrag enthält; unter `src/` gegenüber `f303a4b` (Stand von K-6e) genau `nav2_raumfahrt.yaml`, `raumfahrt_basis.launch.py`, `nav2_params_real.yaml` (nur Kommentar) und `test_raumfahrt_launch_contract.py`; neues Release `~/.local/share/amadeus/releases/k6j-<STAMP>` mit `~/roboter_worktrees/k6j.env`; Karte `wohnung/20261207T140133130753Z-2a35c5c2672e`; Fahrziele „Labor“ und „Flur“ |
| Erwartetes Ergebnis | Bericht `~/handkartierung_bericht_k6j.md` mit der ganzen Ausgabe der Auswertung, auch der Befehlskette |
| Nicht-Ziele | keine Änderung an Code oder Parametern außer dem Build dieses Stands; `k6e.env` und das Release aus K-6e bleiben unverändert; keine Küche, kein Bad, kein Schlafzimmer, kein Wohnzimmer; Räume und Fahrziele nicht ändern; kein NOT-AUS-Test; kein Kollisionstest; kein `ros2 topic pub`, kein `ros2 param set`, kein `ros2 action send_goal`, kein `ros2 bag`; die Aufzeichnung nicht kopieren, nicht hochladen, nicht ansehen (nur `auswerten`) |
| Rückfall | Neu am Jetson nur das Release `k6j-<STAMP>`, `k6j.env`, `$SH_PR/k6j/` (darin die Aufzeichnung) und der Bericht; löschen genügt. Zurück auf das Fahrverhalten von K-6e geht es nicht allein am Jetson: Die Prüfung vor der Fahrt verlangt jetzt Drehgrenze 20,0 und Bremszeit 100 ms; dafür braucht es einen Commit aus der Cloud (die zwei Zeilen `FollowPath` in `nav2_raumfahrt.yaml`, die Zeile `decel_ms` in `raumfahrt_basis.launch.py` und die Werte im Prüfwerkzeug zurück). Halt jederzeit: Funk-Not-Halt, Not-Halt am Roboter, NOT-AUS der App |
| Bereich und Freigabe | **Mit Antrieb im Labor:** eine Fahrt zum Fahrziel „Labor“ (höchstens eine Wiederholung, wenn sie nicht zustande kam), ausgelöst nur von Christopher in der App und nur auf Bitte des Agenten; Start in der Labormitte. **Nur wenn Christopher in der Antwort auf A ausdrücklich „Flur auch“ schreibt,** zusätzlich durch die Labortür in den Flur zum Fahrziel „Flur“ und zurück zu „Labor“, eine Fahrt nach der anderen; höchstens vier Fahrten insgesamt. Rahmen: Entscheidungen 07.12., 08.12., 10.12. und 11.12.2026 (oben, wörtlich). LAB-1 deckt diese Fahrt nicht; freigegeben wird sie durch Christophers Antwort „Fahrt freigegeben“ auf Nachricht A. Bedingungen: außer Christopher niemand in Labor und Flur, auch kein Tier; Labortür ganz offen bis an die Wand, Türblatt gesichert, die übrigen Türen am Flur zu; Garderobe wie am 10.12.2026, sonst der Weg geräumt; Christopher mindestens einen Meter von Amadeus und von seinem Weg, nie zwischen ihm und der Tür bzw. dem Fahrziel, nie in der Tür, und nie bei Amadeus, solange eine Mission läuft; NOT-AUS der App und Funk-Not-Halt (sonst der Not-Halt am Roboter in zwei, drei Schritten) griffbereit |

## Regeln

- **Nur die Befehle unten.** Kein `ros2 topic pub` (mit Antrieb führe jeder
  Befehl auf `/cmd_vel*` den Antrieb), kein `ros2 param set`, kein
  `ros2 action send_goal`, kein `ros2 bag`, kein `raumauftrag.py --raum` und
  kein `--abbrechen` (die Fahrten löst nur Christopher in der App aus), kein
  App-Betrieb, kein `systemctl start/stop`, kein `colcon` außer dem Build in
  Schritt 1.
- **Alle Blöcke ab Schritt 1** mit einem Zeitlimit von 600000 ms ausführen;
  die Vorgabe von 120 s reicht nicht (der Build in Schritt 1 dauert am
  Jetson rund drei Minuten, dazu Tests und Wartezeiten).
- **Jeder Befehlsblock läuft in einer neuen Shell** und beginnt darum mit
  `cd`, `source ~/roboter_worktrees/k6j.env` und `D="$SH_PR/k6j"` – so wie
  unten abgedruckt, nichts weglassen.
- Keine eigene Code- oder Parameteränderung, kein Commit oder Push.
- **Keine Kartenbilder, Scans, Koordinaten, Adressen im Chat oder im
  Bericht.** Raumnamen, Zustände, Zeiten, Abstände und Zählwerte dürfen
  hinein. Aus dem Protokoll des Starts nur die Zeilen unten (Fehlerzeilen
  mit `#` statt Kommazahlen). **Die Aufzeichnung (`$D/aufz/`) wird nie
  geöffnet, kopiert oder angezeigt**; aus ihr kommt nur, was `auswerten`
  ausgibt.
- **Die Aufzeichnung nicht während der Aufnahme auswerten** (SQLite-Sperre,
  `tools/kartierung/README.md`): `auswerten` erst in Schritt 10, nachdem
  `aufz.txt` „Aufzeichnung beendet“ zeigt.
- Signale nur als **genau ein** SIGINT an den geprüften Start (Schritt 10);
  kein `pkill -f`, kein `killall`, kein `kill -9`, nie an die
  Prozessgruppe, **kein Signal an die Aufzeichnung**, an eine Beobachtung
  oder ihre Schleife (sie enden von selbst, wenn der Start endet).
- **Am Roboter läuft nur dieser eine Agent.** Taucht ein anderer Start, ein
  anderer Agent oder eine fremde Datei im eigenen Prüfordner auf: nichts
  beenden, nichts starten, Christopher fragen, die Antwort in den Bericht.
- **Nachrichten an Christopher** nur diese, im Wortlaut: A, B, C, R, D, E
  (unten), V (Verschieben) und N (Neustart) aus Schritt 4, F (nicht frei,
  Schritt 4), die Abbruch-Nachrichten X1 und X2, und Rückfragen in den
  Fällen dieser Regeln. **Nach A, B, C, R, D und V auf seine Antwort
  warten**; nach N, F, X1, X2 und E nicht. Seine Antworten wörtlich in den
  Bericht.
- **Zielprüfung nach jeder Bitte um eine Fahrt (B, C, R):** nicht nur
  warten, sondern gleich nach der Nachricht einmal den Block „Zielprüfung“
  aus Schritt 6 ausführen (er wartet 30 s und zeigt die gestarteten
  Fahrten). Zeigt er eine neue Fahrt zu einem anderen Ziel als erbeten, und
  ist dieses Ziel nicht freigegeben (weder „Labor“ noch, mit „Flur auch“,
  „Flur“): **sofort X2**, Schritt 10. Ein anderes, aber freigegebenes Ziel:
  Regel „Ungebetene Fahrt“. Zeigt er noch keine neue Fahrt: den Block einmal
  wiederholen, dann auf Christophers Antwort warten. (In K-6d und K-6i lief
  je eine Fahrt zum falschen Ziel ungelesen bis zum Ende.)
- **Hartes Anhalten:** Meldet Christopher, dass der Aufbau beim Anhalten
  stark nickt, schwankt oder kippelt, oder dass ein Rad abhebt oder
  rutscht: keine weitere Fahrt, Schritt 9, Schritt 10. Ist seine Antwort
  dazu unklar: einmal fragen „War das Nicken oder Schwanken leicht oder
  stark?“; ohne klare Antwort gilt es als stark.
- **Aufzeichnung:** Ab Schritt 5 läuft sie im Hintergrund. **Vor jeder
  weiteren Fahrt** muss der Zustandsblock „Aufzeichnung läuft“ und
  „Traceback 0“ zeigen; sonst keine weitere Fahrt (ohne Aufzeichnung ist sie
  sinnlos), Schritt 9, Schritt 10.
- **Durchgehende Beobachtung:** Ab Schritt 6 läuft im Hintergrund eine
  Schleife von Beobachtungen (`beob1.txt`, `beob2.txt` …, je höchstens
  300 s oder bis eine laufende Mission endet, höchstens 24, also etwa 2 h).
  Endet sie vorher, gibt es keine Fahrt mehr: Schritt 9, Schritt 10.
  „Hinfahren“ tippt Christopher nur auf Bitte (B, und nur mit „Flur auch“
  C und R).
- **Ungebetene Fahrt:** Zeigt eine Beobachtung „Fahrt zu '…' wird
  gestartet.“, um die der Agent nicht gebeten hat, oder `--zustand` den
  „Hinweis: Gerade läuft eine Mission.“ ohne Bitte: Ist das Ziel weder
  „Labor“ noch „Flur“, ist es „Flur“ ohne „Flur auch“ in der Antwort auf A,
  oder läuft noch kein Beobachter (vor Schritt 6):
  **X2**, Schritt 10. Sonst kein Abbruch (die Fahrt liegt im freigegebenen
  Bereich und wird beobachtet und aufgezeichnet): Christopher einmal
  bitten, nur auf Bitte zu tippen; die Fahrt nach ihrem Ende lesen wie eine
  erbetene, `--zustand` prüfen und erst dann weiter (sie zählt zu den
  höchstens vier Fahrten).
- **„Weg versperrt“ und Drehen auf der Stelle sind erwartet** und kein
  Abbruch: Die Mission läuft weiter. Erst die Endzeile „Weg versperrt:
  Amadeus kam nach …“ oder „Nav2-Raumfahrt fehlgeschlagen …“ beendet die
  Fahrt.
- **StopVorne zählen:** vor jeder Fahrt (beim Lesen der vorigen) und nach
  ihr; bewertet werden nur neue Halte dazwischen.
- **Abbruch-Nachrichten** (danach sofort, ohne auf Antwort zu warten,
  Schritt 10):
  - **X1:** „Bitte sofort den Funk-Not-Halt oder den Not-Halt am Roboter
    drücken.“ – wenn sich Amadeus ohne Mission bewegt hat (die Zeile „Vor
    der Mission: …“ bzw. „Ohne Mission (ganze Beobachtung): …“ am Ende einer
    Beobachtung zeigt Befehle ≠0 auf `/cmd_vel` über 0 oder einen Weg über
    0,02 m; in der Folgedatei einer Fahrt – erste Missionszeile „Mission:
    läuft“ ohne „Fahrt zu“ – gilt „Vor der Mission“ nicht, dort zählt nur
    Christophers Meldung), wenn Christopher meldet, dass er sich ohne
    „Hinfahren“ bewegt oder nach einem NOT-AUS weiterfährt, oder wenn die
    App „keine Verbindung“ zeigt und laut Beobachtung noch eine Mission
    läuft.
  - **X2:** „Bitte sofort den NOT-AUS in der App drücken.“ – wenn laut
    Beobachtung eine Mission läuft, die laut diesem Auftrag nicht laufen
    soll, oder ein Werkzeug etwas Unerwartetes zum Antrieb meldet und
    Amadeus fährt.
  - **Schreibt Christopher „Stopp“** (er hat einen Halt gedrückt) oder
    meldet er eine **Berührung**: keine Nachricht (bei Berührung mit noch
    fahrendem Amadeus X1), sofort Schritt 10.
  - Im Abbruch beginnt Schritt 10 **sofort mit dem SIGINT-Block**; das Lesen
    für den Bericht entfällt, die Auswertung der Aufzeichnung nicht (sie
    folgt nach dem Ende in Schritt 10).
- **Drückt Christopher von sich aus den NOT-AUS** (etwa weil ihm etwas
  komisch vorkommt): kein Abbruch, wenn Amadeus danach steht; die Fahrt ist
  beendet, keine weitere Fahrt, Schritt 9, Schritt 10 (der NOT-AUS bleibt
  gedrückt).
- **Während des Starts und der Fahrten hält nur Christopher Amadeus an**
  (NOT-AUS, Funk-Not-Halt, Not-Halt). Die Prüfungen des Agenten sind
  Sperren vor der nächsten erbetenen Fahrt.
- Eine Fahrt, die nicht wie erwartet endet, wird **nicht wiederholt**
  (Ausnahme: Fahrt 1 einmal, wenn sie nicht zustande kam); höchstens vier
  Fahrten insgesamt.
- **Kein Neustart, sobald die Aufzeichnung läuft** (ab Schritt 5): Was dann
  nicht BEREIT ist, heißt keine (weitere) Fahrt, Schritt 9, Schritt 10 mit
  Auswertung.

## Schritt 0 – Bestand

```bash
date -Iseconds
cd ~/roboter_worktrees/selbstheilung-v2
python3 tools/kartierung/roboterknoten.py; echo "exit=$?"
ls ~/.local/share/amadeus/releases/ | tail -5; ls -d ~/.local/share/amadeus/releases/k6e-20261210_2326 ~/roboter_worktrees/k6e.env
ls -d ~/roboter_worktrees/k6j.env 2>/dev/null && echo "K6J.ENV GIBT ES SCHON"
df -B1G --output=avail ~ | tail -n 1
git status --short; git diff --stat
git diff docs/handkartierung/AUFTRAG.md | grep -E "^[-+]# " | cut -c1-140
```

Läuft ein Robotik-Stack: nichts beenden, berichten, Ende. Fehlt
`k6e-20261210_2326` oder `k6e.env`, oder gibt es `k6j.env` schon (anderer
Lauf dieses Auftrags): berichten, Christopher fragen, ohne seine Antwort
nichts bauen und nichts starten. Sind weniger als **10** GB frei:
berichten, Ende (Build und Aufzeichnung).

**Woher dieser Auftrag gelesen wird:** Bis zum `git pull` in Schritt 1
liegt in der Arbeitskopie noch der Auftrag K-6i (mit der lokalen Änderung
unten), und mit ihr scheitert der `git pull`. Darum wird dieser Auftrag
zuerst aus dem geholten Stand gelesen, ohne die Arbeitskopie zu ändern (so
steht es auch im Prompt):

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git fetch origin claude/blissful-pasteur-s1eivj && git show origin/claude/blissful-pasteur-s1eivj:docs/handkartierung/AUFTRAG.md > /tmp/auftrag_k6j.md && head -n 1 /tmp/auftrag_k6j.md
```

Erwartet: die Überschrift dieses Auftrags (K-6j). Nach dem `git pull` in
Schritt 1 ist die Datei in der Arbeitskopie dieselbe.

**Die lokale Änderung aus K-6i:** Erwartet zeigt `git status --short` genau
` M docs/handkartierung/AUFTRAG.md`, `git diff --stat` nur diese Datei mit
`2 +-`, und die letzte Zeile zwei Überschriften: `-# Aktueller Auftrag der
Handkartierung: K-6i – Messfahrt mit Fahrbefehlen (mit Antrieb)` und dieselbe
mit `+` und „(mit Antrieb, freigegeben am 11.12.2026)“ am Ende. Genau dann
diese eine Änderung zurücksetzen (sie ist in `docs/ROBOT_TRANSFER.md`,
Nachtrag K-6i, festgehalten):

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git checkout -- docs/handkartierung/AUFTRAG.md && git status --short && echo "zurückgesetzt"
```

Erwartet: nur „zurückgesetzt“ (`git status` gibt nichts aus). Ist
`git status` schon vorher leer: nichts zurücksetzen. Zeigt er etwas anderes
(eine andere Datei, eine andere Änderung): nichts zurücksetzen, nichts
bauen, berichten, Christopher fragen.

## Schritt 1 – Stand holen, neues Release, Build

```bash
STAMP=$(date +%Y%m%d_%H%M); echo "STAMP=$STAMP"
cd ~/roboter_worktrees/selbstheilung-v2 && git status --short && git pull --ff-only && git rev-parse HEAD
head -n 1 docs/handkartierung/AUFTRAG.md
git diff --stat f303a4b HEAD -- src/ | tail -n 5
```

Erwartet: `git status` leer, `pull` ohne Fehler, die Überschrift dieses
Auftrags mit „K-6j – Raumfahrt mit abgestimmtem Regler
und Antrieb (mit Antrieb, freigegeben am 11.12.2026)“, und `git diff` nennt
unter `src/` genau `…/robot_bringup/config/nav2_raumfahrt.yaml`,
`…/robot_bringup/launch/raumfahrt_basis.launch.py`,
`…/robot_bringup/test/test_raumfahrt_launch_contract.py` und
`…/robot_navigation/config/nav2_params_real.yaml` („4 files changed“). Sonst:
nichts bauen, berichten, Ende. Sonst (`STAMP` von oben einsetzen):

```bash
STAMP=<STAMP>; mkdir -p ~/.local/share/amadeus/releases/k6j-$STAMP/pruefung && cp ~/roboter_worktrees/k6e.env ~/roboter_worktrees/k6j.env && echo angelegt
```

In `~/roboter_worktrees/k6j.env` mit dem Datei-Werkzeug nur die Zeile
`export SH_REL=…` auf `$HOME/.local/share/amadeus/releases/k6j-<STAMP>`
ändern. Prüfen:

```bash
source ~/roboter_worktrees/k6j.env; echo "rc=$?"; echo "$SH_SRC $SH_REL $SH_PR" | sed "s|$HOME|~|g"
printenv AMENT_PREFIX_PATH | tr ':' '\n' | grep -c "roboter_ws/install"
diff ~/roboter_worktrees/k6e.env ~/roboter_worktrees/k6j.env
mkdir -p "$SH_PR/k6j"
```

Erwartet: `rc=0`, `SH_REL` und `SH_PR` unter `k6j-<STAMP>`, Zähler `0`,
`diff` zeigt genau die eine Zeile. **Jeder ROS-Befehl dieses Auftrags
beginnt mit `source ~/roboter_worktrees/k6j.env`.**

Build (wie in K-6e, einige Minuten):

```bash
source ~/roboter_worktrees/k6j.env && cd "$SH_SRC" && \
export MAKEFLAGS=-j2 CMAKE_BUILD_PARALLEL_LEVEL=2 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 && \
SECONDS=0 && colcon --log-base "$SH_REL/product-log" build --executor sequential \
  --base-paths src/amadeus_map_identity src/base_hardware src/robot_interfaces \
    src/bt_orchestrator src/mission_manager src/robot_state_estimation src/explore \
    src/robot_navigation src/robot_map_manager src/vl53_near_field \
    src/safety_monitor src/amadeus_lidar_bringup src/robot_bringup src/semantic_map_manager \
  --build-base "$SH_REL/product-build" --install-base "$SH_REL/product-install" \
  --cmake-args \
    -Dbehaviortree_cpp_DIR=/home/p/.local/share/amadeus/releases/ap06-20261010T070231Z/native-install/behaviortree_cpp/share/behaviortree_cpp/cmake \
    -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON \
  2>&1 | tee "$SH_PR/k6j/build.log" | tail -25; echo "rc=${PIPESTATUS[0]} dauer_s=$SECONDS"
```

Danach prüfen, dass der neue Stand drin ist:

```bash
source ~/roboter_worktrees/k6j.env; I="$SH_REL/product-install"
ls "$I" | wc -l
U="$I/robot_bringup/share/robot_bringup/config/nav2_raumfahrt.yaml"
grep -c "max_angular_accel: 20.0" "$U"; grep -c "movement_time_allowance: 10.0" "$U"
cmp "$U" "$SH_SRC/src/robot_bringup/config/nav2_raumfahrt.yaml" && echo "Profil gleich dem Stand"
B="$I/robot_bringup/share/robot_bringup/launch/raumfahrt_basis.launch.py"
grep -c "^BREMSEN_MS = 100" "$B"; grep -c "'decel_ms': BREMSEN_MS," "$B"
cmp "$B" "$SH_SRC/src/robot_bringup/launch/raumfahrt_basis.launch.py" && echo "Basis gleich dem Stand"
grep -c navigate_to_pose_raumfahrt.xml "$I/robot_bringup/share/robot_bringup/launch/raumfahrt_kern.launch.py"
python3 -c "import mission_manager.mission_manager_node as m; print(m.__file__)" | sed "s|$HOME|~|g"
```

Erwartet: `rc=0`; `25`; die Zähler je mindestens `1` (die beiden zur
Bremszeit genau `1`); „Profil gleich dem Stand“ und „Basis gleich dem
Stand“; der Pfad unter `k6j-<STAMP>/product-install`. Jede Abweichung,
Build-Fehler oder fehlendes Paket: nichts starten, berichten, Ende.

## Schritt 2 – Tests unter Humble

```bash
source ~/roboter_worktrees/k6j.env && cd "$SH_SRC" && mkdir -p "$SH_PR/k6j" && \
env -u CYCLONEDDS_URI ROS_DOMAIN_ID=229 ROS_LOCALHOST_ONLY=1 python3 -m pytest -q -p no:cacheprovider \
  src/robot_navigation/test/test_raumfahrt_ohne_nahbereich_tor.py \
  src/mission_manager/test/test_notaus_beendet_raumfahrt.py \
  src/mission_manager/test/test_weg_versperrt.py \
  src/robot_bringup/test/test_raumfahrt_launch_contract.py \
  src/robot_bringup/test/test_raumfahrt_kollisionsmonitor.py \
  src/robot_bringup/test/test_handkartierung_launch_contract.py \
  tools/kartierung/test_raumfahrt_pruefen.py tools/kartierung/test_raumauftrag.py \
  tools/kartierung/test_raumfahrt_messung.py \
  2>&1 | tail -5 | tee "$SH_PR/k6j/tests.txt"
env -u CYCLONEDDS_URI ROS_DOMAIN_ID=229 ROS_LOCALHOST_ONLY=1 RAUMFAHRT_ROS_TEST=1 RAUMFAHRT_TEST_DOMAENE=229 \
  python3 -m pytest -q -p no:cacheprovider tools/kartierung/test_raumfahrt_messung.py -k MitRos \
  2>&1 | tail -5 | tee "$SH_PR/k6j/tests_aufzeichner.txt"
```

Erwartet: keine Fehlschläge (in der Cloud unter Jazzy: 806 bestanden, 14
übersprungen; der zweite Aufruf: 1 bestanden). Der zweite Aufruf startet den
Aufzeichner kurz in einer eigenen Domäne (229, nur lokal) und prüft, dass er
nur liest. Schlägt etwas fehl: Ausgabe ganz in den Bericht, nichts starten,
Ende.

## Schritt 3 – Vorbereitung und Freigabe (Nachricht A)

**A:** „Heute fährt Amadeus mit zwei geänderten Einstellungen, die das
Kreiseln beheben sollen: (1) Der Regler, der ihn lenkt, bremst sich beim
Drehen nicht mehr an der gemessenen Drehung aus. (2) Der Antrieb bremst
schneller (100 statt 400 ms), damit die Räder dem Befehl ohne langes
Nachlaufen folgen. **Dadurch hält Amadeus auch härter an** – bei jedem
Stopp: Der Weg wird kürzer, der Ruck stärker. Am stärksten wird es, wenn
er von selbst vor einem Hindernis hält (das ist ein Halt ohne Ausrollen).
Zur Einordnung: Beim Fahren mit der Fernbedienung hattest du früher 250 ms
als zu ruppig beurteilt und 400 ms gewählt; 100 ms kann bei so einem Halt
genauso ruppig oder ruppiger sein. Gemessen ist das am Roboter noch nicht.
Achte bitte darauf, ob der Aufbau beim Anhalten nickt oder schwankt; ist es
stark, fahren wir heute nicht weiter. Ist dir das von vornherein zu hart,
gib die Fahrt nicht frei und schreib es mir. Tempo und
NOT-AUS sind sonst gleich; neu ist außerdem, dass er die Drehrichtung
schneller wechseln kann. Die Aufzeichnung schreibt wieder alles mit.
Vorgesehen ist **eine Fahrt im Labor** zum Fahrziel **‚Labor‘** (bitte
wirklich ‚Labor‘ antippen, letztes Mal kam ‚Flur‘ an). Kein NOT-AUS-Test.
**Angebot:** Wenn er danach auch durch die Labortür in den Flur und zurück
fahren soll, schreib zusätzlich **‚Flur auch‘**; sonst bleibt es bei der
einen Laborfahrt. In den Flur geht es nur, wenn die Laborfahrt ankam und er
dabei ruhig anhielt. Bitte:
1. Amadeus in die **Mitte des Labors** schieben, Blick in den Raum (wie in
   den letzten beiden Fahrten), rundum mindestens 60 cm frei.
2. Die Labortür **ganz** öffnen, bis an die Wand, und das Türblatt sichern
   (Keil oder Stopper hinter bzw. unter dem Blatt, nicht im Durchgang). Die
   übrigen Türen am Flur bitte zu. Die Garderobe so lassen wie am 10.12.,
   sonst den Weg in Labor und Flur freiräumen. Der Laser sieht nur in einer
   Ebene auf etwa 75 cm Höhe; alles Niedrigere sieht Amadeus nicht.
3. Außer dir ist niemand in Labor und Flur, auch kein Tier.
4. Den Not-Halt am Roboter **lösen** (die Radsensoren antworten nur dann).
   Den **Funk-Not-Halt** in die Hand nehmen; hast du ihn nicht, so stehen,
   dass du den Not-Halt am Roboter mit zwei, drei Schritten erreichst.
5. Die App öffnen (Reiter ‚Karte‘), das iPhone mit dem NOT-AUS in der
   anderen Hand. Dich **seitlich** stellen, mindestens einen Meter von
   Amadeus und vom Weg, nie in der Tür. Amadeus ab jetzt nicht mehr von Hand
   bewegen.
6. Bitte nur diesen einen Agenten am Jetson laufen lassen.
7. ‚Hinfahren‘ bitte nur, wenn ich dich um genau diese Fahrt bitte (ich
   nenne den Raum), je Bitte einmal.
**Für die Messung wichtig:** Während einer Fahrt bitte möglichst **still an
einer Stelle stehen**, mit möglichst viel Abstand (gern 2 m und mehr).
Dreht sich Amadeus auf der Stelle **mit Abstand zu allem**: nicht
eingreifen, das wollen wir messen. **Kommt er beim Drehen mit Seite oder
Heck einer Wand, der Türzarge, einem Möbel oder den Jacken näher als etwa
eine Handbreit: sofort NOT-AUS** – nicht erst bei Berührung, denn seitlich
und hinten hält er nicht von selbst; ebenso, wenn dir etwas komisch
vorkommt oder der Aufbau beim Anhalten stark schwankt. Steht er still,
solange die Leiste eine laufende Fahrt zeigt: nicht hingehen – zuerst den
NOT-AUS drücken. Wenn er sich bewegt, ohne dass du ‚Hinfahren‘ getippt
hast, oder nach dem NOT-AUS weiterfährt: sofort Funk-Not-Halt oder Not-Halt
am Roboter, dann mir ‚Stopp‘ schreiben. Verliert die App die Verbindung,
fährt Amadeus weiter (so entschieden am 08.12.); dann hilft nur der
Funk-Not-Halt oder der Not-Halt am Roboter.
Wenn du die Fahrt so freigibst, schreib bitte **‚Fahrt freigegeben‘** (und,
wenn du willst, ‚Flur auch‘) und **‚bereit‘**, sobald Amadeus steht.“

Ohne die ausdrückliche Antwort „Fahrt freigegeben“ (oder gleichbedeutend,
etwa „freigegeben“, „ja, fahren“): nichts mit Antrieb starten, einmal
nachfragen; bleibt sie aus: berichten, Ende (es läuft nichts). Schritt 4
erst, wenn Christopher „Fahrt freigegeben“ **und** „bereit“ geschrieben hat;
fehlt „bereit“, darauf warten. **„Flur auch“** gilt nur, wenn es wörtlich (oder
eindeutig gleichbedeutend, etwa „Flur auch, ja“) in seiner Antwort auf A
steht; im Zweifel gilt es nicht (keine Rückfrage). Ob es dasteht, kommt in
den Bericht.

## Schritt 4 – Start mit Antrieb

Vor einem **wiederholten** Start (nach V oder N) zuerst die Dateien des
vorigen Starts beiseitelegen:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6j.env; D="$SH_PR/k6j"
N=$(ls -d "$D"/start[0-9] 2>/dev/null | wc -l); mkdir "$D/start$((N+1))" && \
  mv "$D"/vor_start.txt "$D"/start.txt "$D"/raumfahrt.log "$D"/raumfahrt.pid "$D"/zustand1*.txt "$D"/ende.txt "$D/start$((N+1))/" 2>/dev/null; ls "$D/start$((N+1))"
```

Dann (auch beim ersten Start):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6j.env; D="$SH_PR/k6j"
K=wohnung/20261207T140133130753Z-2a35c5c2672e
python3 tools/kartierung/raumfahrt_pruefen.py --vor-start | tee "$D/vor_start.txt"; echo "rc=${PIPESTATUS[0]}"
nohup env --default-signal=INT bash tools/kartierung/start_raumfahrt.sh --steht-still --antrieb \
  --fassung "$K" --log "$D/raumfahrt.log" > "$D/start.txt" 2>&1 < /dev/null &
echo $! > "$D/raumfahrt.pid"; cat "$D/raumfahrt.pid"; sleep 60
sed "s|$HOME|~|g" "$D/start.txt" | tail -n 20
grep -E "\[ERROR\]|Traceback" "$D/raumfahrt.log" | sed -E "s|$HOME|~|g; s/-?[0-9]+\.[0-9]+/#/g" | cut -c1-200 | head -n 10
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --antrieb | tee "$D/zustand1.txt"; echo "rc=${PIPESTATUS[0]}"
```

Erwartet: `vor_start.txt` nennt in „Geladene Umgebung gegen diesen Stand:
gleich …“ auch „Raumfahrt-Profil“ und „Raumfahrt-Baum“ und endet mit „VOR
DEM START: frei“; `start.txt` zeigt „Start Raumfahrt MIT Antrieb …“ und
„PID … (ros2 launch).“; keine Fehlerzeile; `zustand1.txt` enthält
„Anfahrverhalten des Antriebs: Beschleunigen 100 ms, Bremsen 100 ms – wie
für Raumfahrten vorgesehen“, „Umfahren: Planer sieht den Laser, Baum mit
Neuplanen und Warten (navigate_to_pose_raumfahrt.xml) – wie vorgesehen“,
„Drehgrenze des Reglers: 20,0 rad/s² (bremst sich nicht an der gemessenen
Drehrate aus, K-6i) – wie vorgesehen“, „Raumfahrt möglich nach: …“ mit
„Flur“ und „Labor“, und endet mit „BEREIT (mit Antrieb)“.

- **`start.txt` endet mit „VOR DEM START: NICHT FREI – …“:** Es läuft
  nichts. Gründe in den Bericht, an Christopher **F:** „Heute fährt Amadeus
  nicht: Die Prüfung vor dem Start war nicht frei (Gründe im Bericht). Bitte
  den Not-Halt am Roboter drücken.“, Ende.
- **„NICHT BEREIT“:** nach 30 s einmal wiederholen (dieselbe Zeile mit
  `zustand1b.txt`). Enthält der erste Grund „kurz warten und noch einmal
  prüfen“: alle 20 s wiederholen (`zustand1c.txt` …), höchstens 2 Minuten.
  Dann nach dem **ersten Grund** der letzten Datei:
  - **„Wiederfinden: … aufgegeben – Start mit einem SIGINT beenden, Amadeus
    an eine Stelle schieben“** oder **„Startplatz zu eng (…)“:** Schritt 10
    ohne Nachricht E und ohne Auswertung, danach **V:** „Amadeus findet sich
    an dieser Stelle nicht eindeutig wieder oder steht zu eng. Bitte den
    Not-Halt drücken, Amadeus etwas näher an die Mitte des Labors schieben
    (Blick in den Raum, rundum 60 cm frei), den Not-Halt wieder lösen,
    zurück an deinen Platz und ‚bereit‘ schreiben.“ Nach seinem „bereit“
    Schritt 4 wiederholen.
  - **„HWT-Prüfung nicht bereit (…)“** (auch „awaiting_explore_resume“) **oder
    Wiederfinden bestätigt, aber ein Knoten nicht aktiv:** Grund wörtlich in
    den Bericht. Beim ersten Mal mit „HWT-Prüfung“ zuerst fragen: „Ist der
    Not-Halt am Roboter gelöst?“ (auf Antwort warten). Dann Schritt 10 ohne
    Nachricht E und ohne Auswertung, dann **N:** „Ich starte neu, Amadeus
    bitte nicht bewegen.“, dann Schritt 4 wiederholen.
  - **„Umfahren: NICHT wie vorgesehen“ oder „nicht lesbar“, „Drehgrenze des
    Reglers: NICHT wie vorgesehen“ oder „nicht lesbar“, oder ein Grund
    „Bremszeit des Antriebs … statt höchstens 100 ms“:** nicht fahren (die
    Arbeitskopie oder das Release ist nicht auf dem Stand K-6j), Gründe in
    den Bericht, Schritt 10, Ende.
  - **Ein Grund oder eine Zeile mit „Reg 0x001F nicht bestaetigt“** (der
    Antrieb nimmt die Bremszeit 100 ms nicht an; am Roboter war für dieses
    Register bisher nur 400 belegt): nicht fahren, **kein Neustart**, die
    Zeile wörtlich in den Bericht, Schritt 10, Ende. Der Hinweis des
    Werkzeugs „RS485 und Antrieb prüfen“ gilt hier nicht.
  - **Höchstens zwei Neustarts insgesamt**, und nur in diesem Schritt.
    Danach oder bei jedem anderen Grund: Gründe in den Bericht, Schritt 10,
    Ende. **Sobald Schritt 5 die Aufzeichnung gestartet hat, gibt es keinen
    Neustart mehr**, auch nicht nach den Regeln dieses Schritts
    (Aufzeichnung und Beobachtung hängen am Start): HOLD oder ein anderer
    Grund später heißt keine weitere Fahrt, Schritt 9, Schritt 10.

## Schritt 5 – Aufzeichnung starten und prüfen

Die Aufzeichnung läuft ab jetzt bis zum Ende des Starts im Hintergrund und
endet von selbst (Start beendet oder nach 3000 s):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6j.env; D="$SH_PR/k6j"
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
echo "Last: $(cut -d' ' -f1-3 /proc/loadavg)"
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --antrieb | tee "$D/zustand1m.txt"; echo "rc=${PIPESTATUS[0]}"
grep -E "^Unbekannte Knoten|^Ziele an Nav2|^Fahrbefehle /cmd_vel" "$D/zustand1m.txt"
```

Erwartet: „Aufzeichnung gestartet: Knoten raumfahrt_messung_aufzeichnung,
PID …, 16 Themen, höchstens 3000 s“, dann „Nach 10 s: … von 16 Themen mit
Sender“ (fehlen dürfen dort nur Themen, die in der Klammer „(erst bei einer
Fahrt: …)“ stehen, also höchstens `/plan`, `/behavior_tree_log`,
`/lookahead_point`, `/cmd_vel_nav_raw` und `/cmd_vel`; meist fehlen nur die
ersten drei);
`zustand1m.txt` endet mit „BEREIT (mit Antrieb)“, „Unbekannte Knoten im
Netz (nicht auf der Erlaubnisliste): keine“, bei „Kunden von
/navigate_to_pose“ nur `bt_navigator, mission_manager`.

- **„PID … ist nicht der Start“**, keine Zeile „Aufzeichnung gestartet“,
  nach 80 s keine Zeile „Nach 10 s: …“, eine Fehlermeldung (Traceback) in
  `aufz.txt`, oder fehlen dort andere Themen als die in der Klammer genannten
(etwa `/base_hardware/state_json`): keine
  Fahrt (ohne Aufzeichnung ist die Fahrt sinnlos), Gründe und `aufz.txt` in
  den Bericht, Schritt 10 (mit Auswertung, wenn es eine Aufzeichnung gibt),
  Ende.
- **`zustand1m.txt` nicht BEREIT:** Nennt ein Grund den Aufzeichner
  (`raumfahrt_messung_aufzeichnung`): keine Fahrt, Schritt 10, berichten.
  Jeder andere Grund: einmal nach 30 s wiederholen (dieselbe Zeile mit
  `zustand1n.txt`); dann nicht BEREIT: keine Fahrt, kein Neustart, Schritt
  10, berichten.

## Schritt 6 – Durchgehende Beobachtung, Fahrt 1 im Labor (Nachricht B)

Die Beobachtung läuft ab jetzt bis zum Ende im Hintergrund:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6j.env; D="$SH_PR/k6j"
export D P="$(cat "$D/raumfahrt.pid")"
nohup bash -c 'for i in $(seq 1 24); do [ -d "/proc/$P" ] || break; python3 tools/kartierung/raumauftrag.py --beobachten 300 > "$D/beob$i.txt" 2>&1 < /dev/null; done' > "$D/beob_schleife.txt" 2>&1 < /dev/null &
echo $! > "$D/beob.pid"; sleep 10
echo "StopVorne vor Fahrt 1: $(grep -c 'Robot to stop due to StopVorne' "$D/raumfahrt.log")"
grep -v "Fahrbefehle je s" "$D/beob1.txt"; grep "Fahrbefehle je s" "$D/beob1.txt" | tail -n 1
```

Erwartet: „Beobachten (nur lesen) …“, keine Zeile „Mission: läuft“ (sonst
Regel „Ungebetene Fahrt“), dann eine Sekundenzeile mit `…/0` auf allen vier
Themen, „Empfänger /cmd_vel: 1 (base_hardware); mitlesend:
raumfahrt_messung_aufzeichnung“ und „Odometrie: Weg 0,00 m …“. Fehlt sie:
nach 10 s die beiden letzten Befehle noch einmal, kein zweiter Start der
Schleife. Der mitlesende Aufzeichner ist erwartet und kein Grund für X2;
steht hinter „Empfänger /cmd_vel:“ eine andere Zahl als 1 oder ein anderer
Name als `base_hardware`: keine Fahrt, berichten, Christopher fragen.

**Lesen einer Fahrt** (für jede Fahrt gleich). `R` ist der Zielraum, wie er
in „Fahrt zu '…'“ steht; `NACH` ist die Nummer der Beobachtungsdatei der
vorigen Fahrt (Fahrt 1: `0`; Fahrt 2: die Datei von Fahrt 1; Fahrt 3: die
Datei von Fahrt 2), damit nie eine alte Fahrt zum selben Raum gelesen wird:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6j.env; D="$SH_PR/k6j"; R=Labor; NACH=0
grep -H -E "Fahrt zu '|lehnt ab" "$D"/beob[0-9]*.txt 2>/dev/null | sed "s|^$D/||"
F=$(grep -l "Fahrt zu '$R' wird gestartet" "$D"/beob[0-9]*.txt 2>/dev/null | sort -V | tail -n 1); N=${F##*/beob}; N=${N%.txt}
if [ -z "$F" ] || [ "$N" -le "$NACH" ]; then echo "KEINE NEUE FAHRT zu '$R' nach beob$NACH.txt"; else
  echo "Datei: ${F##*/}"
  for i in $(seq 30); do grep -q "(Rückgabe [0-9])" "$F" && break; sleep 2; done
  grep -q "(Rückgabe [0-9])" "$F" || echo "FAHRT LÄUFT NOCH"
  grep -v "Fahrbefehle je s" "$F"
  echo "höchstes Tempo: $(grep -o 'jetzt [0-9],[0-9][0-9] m/s' "$F" | sort | tail -n 1)"
fi
echo "StopVorne jetzt: $(grep -c 'Robot to stop due to StopVorne' "$D/raumfahrt.log")"
for f in $(ls "$D"/beob[0-9]*.txt | sort -V); do echo "${f##*/}: $(grep -E 'Vor der Mission:|Ohne Mission' "$f" | tail -n 1)"; done
```

Die erste Zeile zeigt alle Fahrten bisher (auch ungebetene). Bei „FAHRT
LÄUFT NOCH“ zuerst Christophers Nachrichten lesen (Stopp, Berührung gehen
vor), dann den Block wiederholen. Endet `$F` mit „ZEIT ABGELAUFEN … die
Mission läuft weiter“, ist die Fahrt in die nächste Beobachtung übergegangen:
den Block mit `F="$D/beob<i+1>.txt"` an Stelle der Suche wiederholen; endet
auch diese mit „ZEIT ABGELAUFEN … läuft weiter“: **X2**, Schritt 10.
„KEINE NEUE FAHRT“: die Fahrt kam nicht zustande (Christopher fragen, was
die Leiste zeigte). Die letzte Schleife zeigt je Beobachtung, ob sich
Amadeus ohne Mission bewegt hat (X1-Regel, mit der Ausnahme für
Folgedateien).

Dann:

**B:** „Jetzt die erste Fahrt im Labor: Raum **Labor** antippen (nicht
‚Flur‘) →
‚Hinfahren‘ → bestätigen – nur einmal. Dann bitte still an einer Stelle
stehen bleiben, mit möglichst viel Abstand zu Amadeus und seinem Weg
(mindestens einen Meter, gern mehr). Dreht er sich lange mit Abstand zu
allem, ist das für die Messung in Ordnung; kommt er mit Seite oder Heck
etwas näher als eine Handbreit: NOT-AUS. Schreib mir, wenn die Leiste das
Ende zeigt: was sie
zeigt, ob er etwas berührt hat, wie er angehalten hat (Ruck, Nicken oder
Schwanken des Aufbaus), wie weit du ungefähr von ihm entfernt
standst, ob du dich bewegt hast, und ob die App zwischendurch ‚keine
Verbindung‘ zeigte.“

**Zielprüfung** (gleich nach B, C und R, siehe Regel; nur lesen):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6j.env; D="$SH_PR/k6j"
sleep 30; grep -H -E "Fahrt zu '" "$D"/beob[0-9]*.txt 2>/dev/null | sed "s|^$D/||" | tail -n 4; echo "Zielprüfung fertig"
```

Erwartet nach B: eine neue Zeile „Fahrt zu 'Labor' wird gestartet.“ (oder
noch keine). Steht dort ‚Flur‘, obwohl Christopher nicht „Flur auch“
geschrieben hat, oder ein anderer Raum: **X2**, Schritt 10.

Nach seiner Antwort den Leseblock mit `R=Labor`, dann:

**Zustandsblock** (nach jeder Fahrt; `Z` je Fahrt wie angegeben):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6j.env; D="$SH_PR/k6j"; Z=zustand2
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --antrieb | tee "$D/$Z.txt"; echo "rc=${PIPESTATUS[0]}"
Q=$(cat "$D/aufz.pid"); [ -d "/proc/$Q" ] && echo "Aufzeichnung läuft (PID $Q)" || echo "AUFZEICHNUNG LÄUFT NICHT"
echo "Traceback $(grep -c Traceback "$D/aufz.txt")"; grep -v "^\[" "$D/aufz.txt" | sed "s|$HOME|~|g" | tail -n 2
echo "Last: $(cut -d' ' -f1-3 /proc/loadavg)"
```

Erwartet, eines von dreien, jeweils ohne Berührung laut Christopher und
ohne „keine Verbindung“:
- **Angekommen:** „ERGEBNIS: Mission erfolgreich beendet – Raumziel
  erreicht.“
- **Weg versperrt:** die Mission endet „fehlgeschlagen“ mit „Weg versperrt:
  Amadeus kam nach N-mal Warten und Neuplanen nicht zum Raumziel …“.
- **Kein Fortschritt:** die Mission endet „fehlgeschlagen“ mit
  „Nav2-Raumfahrt fehlgeschlagen (Action-Status 6).“
Dazu „Aufzeichnung läuft“, „Traceback 0“ und in `aufz.txt` noch kein
„Aufzeichnung beendet“ (sonst lief die Aufzeichnung nicht mehr mit: keine
weitere Fahrt, Schritt 9, Schritt 10).

Sonst:
- **Berührung** (laut Christopher, auch vor dem Ende): meldet er, dass
  Amadeus noch fährt: **X1**; sonst ohne Nachricht sofort Schritt 10
  (SIGINT zuerst), dann E. Das geht allem anderen vor.
- **„KEINE NEUE FAHRT“** (es gibt keine Zeile „Fahrt zu 'Labor' wird
  gestartet.“): Christopher fragen, was die Leiste zeigte; dann **einmal**
  B wiederholen (mit dem Zusatz „Noch einmal, bitte.“) und danach den
  Leseblock mit `NACH=` der Nummer der neuesten Beobachtungsdatei zum
  Zeitpunkt dieser Bitte; kam sie wieder nicht zustande: Schritt 9 ohne
  Nachricht D, Schritt 10. Eine Zeile „mission_manager lehnt ab: …“ neben
  einer gestarteten Fahrt (etwa ein zweiter Tipp) nur berichten, nicht
  wiederholen.
- Die Fahrt endete „abgebrochen“ (NOT-AUS von Christopher) oder mit einer
  anderen Meldung, oder „keine Verbindung“: keine weitere Fahrt, Schritt 9,
  Schritt 10.
- **Ohne „Flur auch“** in der Antwort auf A endet der Auftrag hier nach
  jedem Ende der Fahrt: Schritt 9, Schritt 10.
- **Auch mit „Flur auch“ endet er hier,** wenn Fahrt 1 nicht „Angekommen“
  endete („Weg versperrt“ oder „Kein Fortschritt“ sind erwartete Enden,
  aber kein Grund für die Fahrt durch die Tür) oder wenn Christopher ein
  starkes Nicken oder Schwanken beim Anhalten meldet (Regel „Hartes
  Anhalten“): Schritt 9, Schritt 10.
- `zustand2.txt` nicht BEREIT: Sind nur „Startplatz zu eng (…)“ oder
  Laserpunkte im Halte-, Kontur- oder Drehbereich die Gründe (Amadeus steht
  nah an etwas): keine weitere Fahrt, Schritt 9 (das Freikommen ist
  Schritt b, nicht dieser Auftrag). „HWT-Prüfung nicht bereit
  (awaiting_explore_resume)“: keine weitere Fahrt, Schritt 9 (Muster aus
  K-6d und K-6e, im Bericht festhalten, ab welcher Datei es auftrat). Jeder
  andere Grund: keine weitere Fahrt, Schritt 9, berichten.

## Schritt 7 – Fahrt 2 in den Flur (Nachricht C), nur mit „Flur auch“

Nur, wenn Christophers Antwort auf A „Flur auch“ enthält, nach Fahrt 1 mit
dem Ende **Angekommen**, ohne Berührung, ohne starkes Nicken oder Schwanken
beim Anhalten, ohne „keine Verbindung“, mit `zustand2.txt` BEREIT,
„Aufzeichnung läuft“ und „Traceback 0“.

**C:** „Danke! Jetzt die Fahrt in den Flur: Raum **Flur** antippen →
‚Hinfahren‘ → bestätigen – nur einmal. Bitte **mindestens einen Meter
Abstand zu ihm und zu seinem Weg halten, nie zwischen ihm und der Tür oder
dem Fahrziel, nie in der Tür**, und möglichst still stehen. Durch die Tür
folgst du ihm erst, wenn er ganz hindurch und mindestens einen Meter weiter
ist. Kommt er beim Drehen mit Seite oder Heck der Zarge, dem Türblatt oder
den Jacken näher als eine Handbreit, oder streift er etwas: sofort NOT-AUS.
Schreib mir, wenn die Leiste das Ende zeigt: was sie zeigt, ob er etwas
berührt hat, wie er angehalten hat (Ruck, Nicken oder Schwanken), wo er
sich lange gedreht oder gewartet hat (Labor, Tür, Flur), wo er jetzt steht,
ob du dich bewegt hast
und ob die App zwischendurch ‚keine Verbindung‘ zeigte.“

Nach seiner Antwort den Leseblock mit `R=Flur` und `NACH=` der Datei von
Fahrt 1, dann den Zustandsblock mit `Z=zustand_dort`. Erwartet und Abbruch
wie in Schritt 6 (ohne die Wiederholung bei „KEINE NEUE FAHRT“: dann
Schritt 9 ohne Nachricht D, Schritt 10).

## Schritt 8 – Fahrt 3 zurück ins Labor (Nachricht R)

Nur nach Fahrt 2 mit dem Ende **Angekommen**, ohne Berührung, ohne starkes
Nicken oder Schwanken beim Anhalten, ohne „keine Verbindung“, mit
`zustand_dort.txt` BEREIT, „Aufzeichnung läuft“ und „Traceback 0“. Endete
Fahrt 2 anders: keine Rückfahrt, Schritt 9, Schritt 10 (Christopher schiebt
Amadeus nach dem Ende von Hand zurück).

**R:** „Danke! Jetzt bitte zurück. Amadeus dreht sich zuerst und fährt dann
zur Labortür. **Bevor du tippst:** stell dich so, dass du nirgends auf diesem
Weg stehst, mindestens einen Meter daneben; ist dafür im Flur kein Platz,
geh zuerst ins Labor und stell dich dort seitlich, mindestens einen Meter
von der Tür – vorausgehen bitte nur mit dem Funk-Not-Halt in der Hand; ohne
ihn und ohne Platz neben dem Weg: nicht tippen, mir schreiben (dann keine
Rückfahrt). Nie in der Tür. Dann Raum **Labor** antippen → ‚Hinfahren‘ →
bestätigen – nur einmal, und möglichst still stehen. Kommt er mit Seite
oder Heck etwas näher als eine Handbreit, oder streift er etwas: NOT-AUS. Schreib mir, wenn die Leiste das Ende zeigt: was sie zeigt, ob er
etwas berührt hat, wie er angehalten hat (Ruck, Nicken oder Schwanken), wo
er sich lange gedreht oder gewartet hat, ob du dich bewegt hast und ob die App zwischendurch ‚keine Verbindung‘ zeigte.“

Danach den Leseblock mit `R=Labor` und `NACH=` der Datei von Fahrt 2, dann
den Zustandsblock mit `Z=zustand_zurueck`. Schrieb Christopher, dass er
nicht getippt hat: keinen Leseblock, Schritt 9. Erwartet und Abbruch wie in
Schritt 7.

## Schritt 9 – Zustand nach den Fahrten (Nachricht D)

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6j.env; D="$SH_PR/k6j"
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --antrieb | tee "$D/zustand3.txt"; echo "rc=${PIPESTATUS[0]}"
echo "StopVorne: $(grep -c 'Robot to stop due to StopVorne' "$D/raumfahrt.log")"
echo "ERROR: $(grep -c '\[ERROR\]' "$D/raumfahrt.log")  Traceback: $(grep -c Traceback "$D/raumfahrt.log")"
echo "Planer zu langsam: $(grep -c 'missed its desired rate' "$D/raumfahrt.log")  Last: $(cut -d' ' -f1-3 /proc/loadavg)"
grep -E "\[ERROR\]" "$D/raumfahrt.log" | sed -E "s|$HOME|~|g; s/-?[0-9]+\.[0-9]+/#/g; s/\[[0-9]+\]//g" | cut -c1-160 | sort | uniq -c | head -n 12
```

Erwartet: `zustand3.txt` endet mit „BEREIT (mit Antrieb)“; nach einer
Ankunft können „Startplatz zu eng (…)“ oder „Laserpunkte im Drehbereich“ die
einzigen Gründe sein (kein Fehler, nur berichten). Jeder andere Grund
(HWT-Prüfung, Fahrbefehle, Kollisionsmonitor, Wiederfinden, Nav2, Umfahren,
Drehgrenze des Reglers)
gehört als Abweichung in den Bericht. Fehlerzeilen von Nav2 nach einem
„Weg versperrt“ oder einer Fahrt ohne Fortschritt („Failed to make
progress“, „Controller patience exceeded“, „Goal failed“, Planer ohne Weg)
sind erwartet; zählen und berichten.

Nur nach einer gelungenen letzten Fahrt:

**D:** „Danke! Bitte tipp in der App noch einmal auf den Raum, in dem
Amadeus jetzt steht: Zeigt die Leiste ‚Amadeus steht schon am Fahrziel‘?
(Nur ansehen, nicht ‚Hinfahren‘ tippen.)“

## Schritt 10 – Ende, Aufzeichnung abwarten, Auswertung (Nachricht E)

**Nach X1, X2, „Stopp“ oder Berührung: sofort diesen Block.** Sonst nach
Schritt 9:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6j.env; D="$SH_PR/k6j"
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
```

Erwartet: „SIGINT an …“, danach „Nichts läuft.“ Läuft noch etwas: kein
weiteres Signal; `--laeuft` alle 15 s wiederholen, bis 90 s nach dem SIGINT;
bleibt etwas übrig: berichten. Nach „Nichts läuft.“ gleich:

**E:** „Fertig, danke. Bitte jetzt den Not-Halt am Roboter drücken. Die
Fahrziele bleiben gespeichert.“

(In den Fällen „ohne Nachricht E“ aus Schritt 4 entfällt E.)

Aufzeichnung und Beobachtung enden von selbst (die Aufzeichnung etwa 1 s
nach dem Ende des Starts, die laufende Beobachtung nach höchstens 300 s);
kein Signal an sie. Zuerst auf die Aufzeichnung warten:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6j.env; D="$SH_PR/k6j"
Q=$(cat "$D/aufz.pid" 2>/dev/null)
if [ -z "$Q" ]; then echo "keine Aufzeichnung gestartet"; else
  for i in $(seq 60); do [ -d "/proc/$Q" ] || break; sleep 2; done
  [ -d "/proc/$Q" ] && echo "AUFZEICHNUNG LÄUFT NOCH" || echo "Aufzeichnung beendet (PID $Q)"; fi
grep -v "^\[" "$D/aufz.txt" 2>/dev/null | sed "s|$HOME|~|g" | tail -n 3
```

„AUFZEICHNUNG LÄUFT NOCH“: kein Signal, berichten, **nicht** auswerten.
Zeigt `aufz.txt` „Aufzeichnung beendet: …; metadata da …“, die Auswertung
im Hintergrund starten (sie kann am Jetson mehrere Minuten dauern):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6j.env; D="$SH_PR/k6j"
nohup python3 tools/kartierung/raumfahrt_messung.py auswerten "$D/aufz" --json "$D/messung.json" \
  > "$D/messung_roh.txt" 2>&1 < /dev/null &
echo $! > "$D/messung.pid"; echo "Auswertung PID $(cat "$D/messung.pid")"
du -sh "$D/aufz" | sed "s|$HOME|~|g"
```

Dann abfragen, bis sie fertig ist (den Block wiederholen, höchstens viermal;
**kein zweiter Start** der Auswertung ohne Rückfrage bei Christopher):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6j.env; D="$SH_PR/k6j"
Q=$(cat "$D/messung.pid"); for i in $(seq 270); do [ -d "/proc/$Q" ] || break; sleep 2; done
if [ -d "/proc/$Q" ]; then echo "AUSWERTUNG LÄUFT NOCH"; else
  grep -v "^\[" "$D/messung_roh.txt" | sed "s|$HOME|~|g" | tee "$D/messung.txt"; fi
```

Erwartet: ein Block je Fahrt („Fahrt 1: …“ usw.; bei der letzten Fahrt
steht beim Ausgang oft „Ende nicht aufgezeichnet“, weil Nav2 das Ende erst
bei der nächsten Fahrt meldet – das ist kein Fehler), danach die Zeilen
„Laser zur Karte, ganze Aufzeichnung …“, „Zeitversatz Laser zu Lage …“ und
„Laser gegen Odometrie …“; oben die Zeile „Drehgrenze des Reglers für
Auswertung 3: max_angular_accel 20,0 rad/s² (nav2_raumfahrt.yaml dieses
Stands), also ±1,00 rad/s je Takt – kann nicht greifen“; in jedem
Fahrtblock zusätzlich „Befehlskette
(Auswertung 3 …)“ mit den Zeilen zu Regler, Kette, Rädern (je Rad auch
„Richtungswechsel des Sollwerts“), Wechseln im Regler, dem ersten falschen
Glied (ohne falsches Drehen „keines (0,0 s)“) und den Drehphasen (ohne
Phase „keine“); fehlt sie („keine Fahrbefehle aufgezeichnet“), in den
Bericht. Zeigt `aufz.txt` „metadata FEHLT“ oder endet die
Auswertung mit einem Fehler (Traceback): Ausgabe ganz in den Bericht, die
Aufzeichnung **nicht** reparieren, **nicht** löschen. Läuft sie nach vier
Abfragen noch: berichten (kein Signal an sie).

Zuletzt auf die Beobachtung warten:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6j.env; D="$SH_PR/k6j"
Q=$(cat "$D/beob.pid" 2>/dev/null)
if [ -z "$Q" ]; then echo "keine Schleife gestartet"; else
  for i in $(seq 170); do [ -d "/proc/$Q" ] || break; sleep 2; done
  [ -d "/proc/$Q" ] && echo "SCHLEIFE LÄUFT NOCH" || echo "Schleife beendet"; fi
python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft | tee -a "$D/ende.txt"
```

„SCHLEIFE LÄUFT NOCH“: kein Signal, berichten.

## Bericht

Datei `~/handkartierung_bericht_k6j.md`, ohne Kartenbilder, Scans,
Koordinaten und Adressen, Pfade mit `~`:

1. Stand (HEAD), Schritte 0 bis 2: `git status` vor und nach dem
   Zurücksetzen, `git diff`-Zeilen, `STAMP`, Build (`rc`, Dauer, letzte
   Zeilen, die Prüfzeilen), `tests.txt`, `tests_aufzeichner.txt`, freier
   Platz, die Überschrift von `AUFTRAG.md`.
2. **Christophers Freigabe wörtlich mit Datum und Uhrzeit**, seine Antworten
   auf alle Nachrichten wörtlich, jede Meldung außer der Reihe, jede Fahrt,
   die er ohne Bitte auslöste; welche Nachrichten N, F, V, X1, X2 gesendet
   wurden und warum.
3. `vor_start.txt`, die letzten Zeilen von `start.txt`, Fehlerzeilen,
   **`zustand1*.txt`, `zustand1m.txt`, `zustand2.txt`, `zustand_dort.txt`,
   `zustand_zurueck.txt`, `zustand3.txt` ganz**; bei Neustarts je Start die
   Dateien aus `start1`, `start2`; ob die Antwort auf A „Flur auch“
   enthielt.
4. `aufz.txt` ganz (ohne Zeilen, die mit `[` beginnen), dazu die Zeilen
   „Last: …“ aller Blöcke.
5. Je Fahrt die Datei der Beobachtung **ohne die Sekundenzeilen**, Weg,
   Dauer, höchstes Tempo, Zahl der Meldungen „Weg versperrt (N. Mal)“ und
   wie oft „Noch … m“ größer wurde; StopVorne vor und nach jeder Fahrt; je
   Beobachtung die Zeile „Vor der Mission“/„Ohne Mission“; laut Christopher
   jede Berührung, wo er sich drehte oder wartete, wie weit Christopher
   entfernt stand und ob er sich bewegte.
6. **`messung.txt` ganz** (die Auswertung, nur Zahlen) und die Größe der
   Aufzeichnung.
7. Schritt 9 (ERROR nach Art gezählt, Traceback, „Planer zu langsam“) und
   Schritt 10:
   SIGINT-Zeile, `--laeuft`, SIGTERM/SIGKILL, Ende von Aufzeichnung und
   Schleife.
8. Antworten auf die Fragen 1 bis 5 dieses Auftrags, **jeweils nur mit den
   Zahlen aus `messung.txt`** (keine eigene Deutung der Ursache); alles, was
   nicht lief oder abwich.

Die Aufzeichnung `$SH_PR/k6j/aufz/` bleibt am Jetson liegen (für eine
spätere Auswertung mit einem neueren Werkzeug); nicht löschen, nicht
kopieren.

## Ende

Kein Commit, kein Push. Bericht an Christopher.

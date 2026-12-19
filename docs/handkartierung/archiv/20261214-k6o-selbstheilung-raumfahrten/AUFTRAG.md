# Aktueller Auftrag der Handkartierung: K-6o – neuer Build mit Selbstheilung nach Sensor-Halt und Startplatz 20 cm, Raumfahrten (mit Antrieb, freigegeben am 14.12.2026) – ausgeführt am 14.12.2026, archiviert

Das Datum in der Überschrift ist der Tag, an dem der Auftrag festgehalten
wurde (das Prüfwerkzeug nimmt ihn höchstens 14 Tage danach an). Freigegeben
ist die Fahrt erst mit Christophers Antwort auf Nachricht A.

**Festgehalten am 14.12.2026.** Nach K-6n fragte die Cloud-Sitzung: „Soll
ich den Fahrauftrag K-6o so schreiben?“ (zuerst Build und Prüfung ohne
Antrieb, dann Raumfahrten mit Antrieb). Christopher antwortete wörtlich:
„Baue so und beachte entsprechend beim jetzigen und bei den nächsten
Aufträgen den neuen Befund: Der Auslöser muss deshalb heißen:
‚Kollisionsmonitor hält vorn, Nav2 will fahren‘.“ Rahmen bleiben die
Entscheidungen vom 07.12.2026 (KONZEPT 10.6, wörtlich: „Die
Nahbereichssensoren bleiben erstmal deaktiviert. Wir befinden uns im
abgesicherten Labormodus. Das heißt, ich muss auch nicht mit Nothalten
mitgehen, sondern der Roboter kann sich frei in der Wohnung bewegen, da sie
speziell präpariert wurde für den Roboter.“), 08.12.2026 (10.7, wörtlich:
„nein Amadeus soll bei Verbindungsabriss nicht anhalten!“), 10.12.2026
(10.11, nur der Laser), 11.12.2026 (10.12 Bremszeit 100 ms, 10.13 freies
Erproben, 10.14 allgemein bleiben), 12.12.2026 (10.17 Schieben bei „braucht
Hilfe“) und 14.12.2026 (10.21 Startplatz 20 cm, 10.22 Selbstheilung nach
Sensor-Halt, 10.23 neuer Auslöser). Er wird aktiv, sobald Christopher ihn
übergibt. **Freigegeben ist die Fahrt erst mit Christophers ausdrücklicher
Antwort „Fahrt freigegeben“ auf Nachricht A** (wörtlich mit Datum und
Uhrzeit in den Bericht); ohne sie startet nichts mit Antrieb. Er läuft auf
dem **Jetson**, **mit neuem Build** (Release `k6o-<STAMP>` mit `k6o.env`;
die Releases von K-6l, K-6j und K-6e bleiben liegen), zuerst kurz **ohne
Antrieb**, dann **mit Antrieb**.

**Warum es ihn gibt:** In K-6n (KONZEPT 2.26) sperrte dreimal die
HWT-Prüfung (Kreisel und Radsensoren) und zweimal die Startplatzgrenze von
0,50 m; vor der Stube fuhr sich Amadeus an der Türzarge fest, und danach
ließ der Kollisionsmonitor nichts mehr durch. Seither im Code:
1. **Selbstheilung nach Sensor-Halt** (10.22, Schutzbereich Fahrtor): Nach
   einer kurzen Unterbrechung gibt das Fahrtor bei Raumfahrten selbst
   wieder frei, sobald 1 s lang die Quellen gesund sind, keine Fahrt läuft,
   kein Befehl ansteht und die Räder ruhen (vorher erst nach einem
   Neustart). Solange es wartet, meldet die Prüfung `awaiting_idle_at_rest`.
   Ein verriegelter Fehler bleibt bis zum Neustart.
2. **Startplatz 20 cm** (10.21, nur Prüfwerkzeug): Am Startplatz genügen
   0,20 m auf der Karte; Laserpunkte im Drehbereich sind nur ein Hinweis.
3. **Zeile „HWT-Verlauf“** im Prüfwerkzeug: Zustand, HOLDs, erster und
   letzter Fehler (für die Ursache der Sensor-Halte).
4. **Neuer Auslöser in der Auswertung** (10.23): je Halt „neuer Auslöser
   ja/nein“ (Kollisionsmonitor hält vorn, Nav2 will fahren). Nur
   nachgerechnet; das Freikommen nutzt ihn noch nicht, und der
   Kollisionsmonitor hält bei belegtem Haltebereich auch das Zurücksetzen
   an (10.23, Folge). **Darum kann sich Amadeus heute weiter festfahren**;
   dann gilt Schritt 10b.
5. Eingespielt, aber **aus**: Anlauf-Sicherung des Freikommens (Schalter
   `freikommen` bleibt aus); Auswertung 6 Teil C.

**Was sich für Christopher ändert:**
- Nach einer kurzen Sensor-Unterbrechung muss Amadeus nicht mehr neu
  gestartet werden; die laufende Fahrt endet, nach etwa einer Sekunde
  Stillstand tippt er den Raum neu an.
- Er darf an engeren Stellen starten (ab 20 cm frei auf der Karte).
- Fährt sich Amadeus vorn fest (er steht dicht vor etwas und keine Fahrt
  kommt mehr los), beendet der Agent den Start; Christopher zieht ihn dann
  mit gedrücktem Not-Halt gerade zurück, und es geht mit einem Neustart
  weiter (Schritt 10b).

**Fragen dieses Auftrags** (beantwortet die Auswertung mit Zahlen, nicht der
Agent durch Deuten):
1. Selbstheilung: Wie oft gab es ein HOLD, wie oft gab das Fahrtor danach
   ohne Neustart wieder frei, wie lange dauerte es? (Zähler „HWT-Sperre
   ohne Erkunder geloest“, Zeilen „HWT-Verlauf“; den Beginn eines HOLD
   schreibt kein Protokoll, die Dauer ist nur auf die Lesungen genau.)
2. Ursache der Sensor-Halte: erster und letzter Fehler laut „HWT-Verlauf“.
3. Neuer Auslöser: je Halt „neuer Auslöser ja/nein“, Haltebereich,
   Vorschau und Rückweg – in den neuen Fahrten, an der Türzarge (K-6n,
   Lauf 2) und an der Küchentür (K-6j).
4. Startplatz: wie oft „Startplatz zu eng“, mit welchem Freiraum.
5. Kommt er an, wo bleibt er hängen, wie oft fuhr er sich fest (Schritt
   10b)?
6. Lageprüfung und `bewegung_scharf` in den Fahrten (wie K-6n).
7. Voller Text des Tracebacks von `localization_guard` beim Beenden (K-6n).

| | |
|---|---|
| Plan | [KONZEPT.md](KONZEPT.md) Stufe K-6 (Abschnitte 2.22 bis 2.26, 10.6, 10.7, 10.11 bis 10.14, 10.17, 10.20 bis 10.23), [STATUS.md](STATUS.md), MASTERPLAN §9.1 (eine Verhaltensänderung in diesem Realtest: Selbstheilung nach Sensor-Halt; Startplatz und Auswertung ändern kein Fahrverhalten) und §11 |
| Istbasis | Branch `claude/blissful-pasteur-s1eivj`, mindestens der Commit, der diesen Auftrag enthält; gegenüber dem Build von K-6l (`da15e53`) geändert die Pakete `mission_manager`, `robot_bringup` und `robot_navigation`. Am Jetson: Release `k6l-20261213_1930` mit `k6l.env` und der Aufzeichnung `$SH_PR/k6n_lauf2/aufz/` (Prüfordner von `k6l.env`); Release `k6j-20261211_1436` mit `k6j.env` und der Aufzeichnung `$SH_PR/k6j/aufz/`; neu das Release `k6o-<STAMP>` mit `k6o.env`; Karte `wohnung/20261207T140133130753Z-2a35c5c2672e`; Fahrziele in fünf Räumen (Labor ohne) |
| Erwartetes Ergebnis | Bericht `~/handkartierung_bericht_k6o.md` mit der ganzen Ausgabe der Auswertungen und den Antworten auf die Fragen 1 bis 7 |
| Nicht-Ziele | keine Änderung an Code, Parametern oder vorhandenen env-Dateien und Releases; keine andere Stufe als `suchen` mit `--bewegung-scharf`, kein `--heck-bestaetigt`, kein `--freikommen`; kein NOT-AUS-Test, kein Kollisionstest; kein `ros2 topic pub`, kein `ros2 topic echo`, kein `ros2 param set`, kein `ros2 action send_goal`, kein `ros2 bag`; die Aufzeichnungen nicht kopieren, nicht hochladen, nicht ansehen (nur `auswerten`); keine Bewertung „bestanden“ |
| Rückfall | Neu am Jetson: das Release `k6o-<STAMP>` (darin `pruefung/k6o/` mit Aufzeichnungen), `k6o.env`, `$SH_PR/k6n_lauf2/messung_k6o*` (Prüfordner von `k6l.env`), `$SH_PR/k6j/messung_k6o*` (Prüfordner von `k6j.env`) und der Bericht; löschen genügt. Mit der Arbeitskopie auf diesem Stand besteht ein Start mit `k6l.env` die Vorprüfung nicht mehr (Fahrtor geändert); ein späterer Start nimmt `k6o.env`. Halt jederzeit: Funk-Not-Halt, Not-Halt am Roboter, NOT-AUS der App |
| Bereich und Freigabe | **Mit Antrieb, freies Erproben (KONZEPT 10.13):** Raumfahrten zu den Räumen der gebundenen Karte mit Fahrziel (die präparierte Wohnung, 10.6), ausgelöst nur von Christopher in der App („Hinfahren“), wohin, wie oft und in welcher Reihenfolge er will; der Agent bittet nicht um einzelne Fahrten. LAB-1 deckt diese Fahrt nicht; freigegeben wird sie durch Christophers Antwort „Fahrt freigegeben“ auf Nachricht A. Bedingungen: in allen Räumen mit Fahrziel und auf den Wegen dazwischen niemand außer Christopher, auch kein Tier; die Türen auf seinem Weg ganz offen und das Türblatt gesichert; nichts Niedriges im Weg (der Laser sieht nur auf etwa 75 cm Höhe); Christopher mindestens einen Meter von Amadeus und von seinem Weg, nie zwischen ihm und der Tür bzw. dem Fahrziel, nie in einer Tür, und nie bei Amadeus, solange eine Mission läuft; NOT-AUS der App und Funk-Not-Halt (sonst der Not-Halt am Roboter in zwei, drei Schritten) griffbereit. Von Hand versetzen nur bei „braucht Hilfe“ und nur, wenn keine Fahrt läuft (KONZEPT 10.17), sowie nach dem Ende eines Starts (Schritte 10a, 10b, 11) mit gedrücktem Not-Halt |

## Regeln

- **Nur die Befehle unten.** Kein `ros2 topic pub` (mit Antrieb führe jeder
  Befehl auf `/cmd_vel*` den Antrieb), kein `ros2 topic echo`, kein
  `ros2 param set`, kein `ros2 action send_goal`, kein `ros2 bag`, kein
  `raumauftrag.py --raum` und kein `--abbrechen` (die Fahrten löst nur
  Christopher in der App aus), kein App-Betrieb, kein
  `systemctl start/stop`, kein `colcon` außer dem Build in Schritt 3.
- **Alle Blöcke** mit einem Zeitlimit von 600000 ms ausführen. **Jeder Block
  läuft in einer neuen Shell** und beginnt so, wie er abgedruckt ist (`cd`,
  `source …env`, `D=…`); nichts weglassen.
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
  11); kein `pkill -f`, kein `killall`, kein `kill -9`, nie an die
  Prozessgruppe, **kein Signal an die Aufzeichnung**, an eine Beobachtung
  oder ihre Schleife (sie enden von selbst, wenn der Start endet).
- **Am Roboter läuft nur dieser eine Agent.** Taucht ein anderer Start, ein
  anderer Agent oder eine fremde Datei im eigenen Prüfordner auf: nichts
  beenden, nichts starten, Christopher fragen, die Antwort in den Bericht.
- **Nachrichten an Christopher** nur diese, im Wortlaut: A, B, C, E, K, K2
  (unten), V und N (Schritt 7), F (Schritt 6 und 7), N2 und „Es geht
  weiter, alles bereit.“ (Schritte 10a, 10b), die Abbruch-Nachrichten X1
  und X2, M (Messung zu Ende), und Rückfragen in den Fällen dieser Regeln
  (auch „War das Nicken oder Schwanken leicht oder stark?“ und „Ist der
  Not-Halt am Roboter gelöst?“). **Nach A, B, V, N2 und K2 auf seine
  Antwort warten**; nach C, N, F, K, X1, X2, M und E nicht. Seine Nachrichten
  wörtlich mit der Uhrzeit, zu der der Agent sie liest (`date +%T`), in den
  Bericht.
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
  Halt, weil der Wächter die Lage verlor. **„NICHT BEREIT“ zwischen den
  Fahrten** ist nur mit diesen Gründen erwartet: zum Wiederfinden, zur
  Lageprüfung oder zum Wächter (er sucht neu, „braucht Hilfe“, „kurz
  warten“); „Startplatz zu eng (…)“; Laserpunkte im Haltebereich (er
  steht dicht vor etwas; dann Schritt 10b) oder in der Kontur;
  **„HWT-Prüfung wartet nach einer Unterbrechung (awaiting_idle_at_rest)“**
  und **„HWT-Prüfung nicht bereit (…)“** (dann Schritt 10a). **Jeder andere
  Grund** (etwa Fahrbefehlskette, NOT-AUS-Kette, Kollisionsmonitor, Fahrtor,
  Anfahrverhalten, Drehgrenze, Umfahren, Lage des Lasers, unbekannte
  Knoten, Absender): **M** und Schritt 11; läuft dabei eine Mission: **X2**.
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

## Schritt 0 – Bestand

```bash
date -Iseconds
cd ~/roboter_worktrees/selbstheilung-v2
python3 tools/kartierung/roboterknoten.py; echo "exit=$?"
ls -d ~/.local/share/amadeus/releases/k6l-20261213_1930 ~/.local/share/amadeus/releases/k6j-20261211_1436 \
  ~/roboter_worktrees/k6l.env ~/roboter_worktrees/k6j.env \
  ~/.local/share/amadeus/releases/ap06-20261010T070231Z/native-install/behaviortree_cpp/share/behaviortree_cpp/cmake \
  2>&1 | sed "s|$HOME|~|g"
for p in ~/roboter_worktrees/k6o.env ~/.local/share/amadeus/releases/k6o-*; do
  [ -e "$p" ] && echo "GIBT ES SCHON: $p" | sed "s|$HOME|~|g"; done
(source ~/roboter_worktrees/k6l.env; ls -d "$SH_PR/k6n_lauf2/aufz/metadata.yaml" 2>&1 | sed "s|$HOME|~|g"
 grep -c '"ende"' "$SH_PR/k6n_lauf2/aufz-aufzeichnung.json"; ls "$SH_PR/k6n_lauf2" | grep -c '^messung_k6o')
(source ~/roboter_worktrees/k6j.env; ls -d "$SH_PR/k6j/aufz/metadata.yaml" 2>&1 | sed "s|$HOME|~|g"
 grep -c '"ende"' "$SH_PR/k6j/aufz-aufzeichnung.json"; ls "$SH_PR/k6j" | grep -c '^messung_k6o')
df -B1G --output=avail ~ | tail -n 1; free -m | sed -n 2p
git status --short
```

Erwartet: „Keine Amadeus-Knoten aktiv.“ (exit=0); alle fünf Pfade aus `ls`
vorhanden; keine Zeile „GIBT ES SCHON“; je Aufzeichnung (erst K-6n Lauf 2,
dann K-6j) der Pfad zu `metadata.yaml`, dann `1` und `0`; mindestens
**10** GB frei; `git status` gibt nichts aus.

- Läuft ein Robotik-Stack: nichts beenden, berichten, Ende.
- Fehlt ein Release, eine env-Datei, eine Aufzeichnung oder der Ordner von
  `behaviortree_cpp`, steht eine Zeile „GIBT ES SCHON“ da, ist eine Zahl
  `messung_k6o` größer als `0`, oder zeigt `git status` etwas: berichten,
  Christopher fragen, ohne seine Antwort nichts bauen, nichts starten.
- Weniger als 10 GB frei: berichten, Ende.

## Schritt 1 – Stand holen

**Woher dieser Auftrag gelesen wird:** Bis zum `git pull` liegt in der
Arbeitskopie ein älterer Stand. Darum diesen Auftrag zuerst aus dem geholten
Stand lesen, ohne die Arbeitskopie zu ändern:

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git fetch origin claude/blissful-pasteur-s1eivj && git show origin/claude/blissful-pasteur-s1eivj:docs/handkartierung/AUFTRAG.md > /tmp/auftrag_k6o.md && head -n 1 /tmp/auftrag_k6o.md
```

Erwartet: die Überschrift dieses Auftrags (K-6o). Scheitert `git fetch` an
der Namensauflösung, den Block einmal nach 30 s wiederholen. Dann:

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git status --short && git pull --ff-only && git rev-parse HEAD
head -n 1 docs/handkartierung/AUFTRAG.md
echo "Pakete seit dem Build von K-6l: $(git diff --name-only da15e53 HEAD -- src/ | cut -d/ -f2 | sort -u | tr '\n' ' ')"
grep -cF "HWT_FREIGABE_GRUND = 'awaiting_idle_at_rest'" src/robot_navigation/robot_navigation/cmd_vel_mission_gate.py
grep -cF "'hwt_release_without_explorer': True," src/robot_bringup/launch/raumfahrt_kern.launch.py
grep -cF "STARTPLATZ_FREIRAUM_M = 0.20" tools/kartierung/raumfahrt_pruefen.py
grep -cF "STAND_DER_AUSWERTUNG = 'Stand der Auswertung raumfahrt_messung 9'" tools/kartierung/raumfahrt_messung.py
grep -cF "neuer Auslöser (Kollisionsmonitor hält vorn, Nav2 will fahren; KONZEPT " tools/kartierung/raumfahrt_messung.py
grep -cF "FREIKOMMEN_MAX_RUECK_MPS = 0.036" src/robot_navigation/robot_navigation/cmd_vel_mission_gate.py
```

Erwartet: `git status` leer, `pull` ohne Fehler, die Überschrift dieses
Auftrags, „Pakete seit dem Build von K-6l: mission_manager robot_bringup
robot_navigation“, dann sechsmal `1`. Jede Abweichung: nichts bauen,
nichts starten, berichten, Ende.

## Schritt 2 – Tests der Auswertung

Mit geladener ROS-Umgebung; die Auswertung lädt die Bausteine aus dem
Quelltext dieses Stands, darum genügt hier `k6l.env`:

```bash
source ~/roboter_worktrees/k6l.env && cd "$SH_SRC" && \
env -u CYCLONEDDS_URI ROS_DOMAIN_ID=227 ROS_LOCALHOST_ONLY=1 python3 -m pytest -q -p no:cacheprovider \
  tools/kartierung/test_raumfahrt_messung.py tools/kartierung/test_raumfahrt_messung_spur.py \
  tools/kartierung/test_raumfahrt_messung_freikommen.py tools/kartierung/test_raumfahrt_messung_teilc.py \
  src/robot_navigation/test/test_freikommen_weg.py 2>&1 | tail -3
```

Erwartet: keine Fehlschläge (in der Cloud unter Jazzy: 284 bestanden, 1 übersprungen; die Zahlen
sind nur ein Anhalt). Schlägt etwas fehl: Ausgabe ganz in den Bericht,
nichts bauen, Ende.

## Schritt 3 – Neues Release und Build

```bash
STAMP=$(date +%Y%m%d_%H%M); echo "STAMP=$STAMP"
```

Dann (`STAMP` von oben einsetzen; nichts Vorhandenes wird überschrieben):

```bash
STAMP=<STAMP>; R=~/.local/share/amadeus/releases/k6o-$STAMP
[ ! -e "$R" ] && [ ! -e ~/roboter_worktrees/k6o.env ] && mkdir -p "$R/pruefung" && \
  cp ~/roboter_worktrees/k6l.env ~/roboter_worktrees/k6o.env && echo angelegt
```

In `~/roboter_worktrees/k6o.env` mit dem Datei-Werkzeug nur die Zeile
`export SH_REL=…` auf `$HOME/.local/share/amadeus/releases/k6o-<STAMP>`
ändern. Prüfen:

```bash
source ~/roboter_worktrees/k6o.env; echo "rc=$?"; echo "$SH_SRC $SH_REL $SH_PR" | sed "s|$HOME|~|g"
printenv AMENT_PREFIX_PATH | tr ':' '\n' | grep -c "roboter_ws/install"
diff ~/roboter_worktrees/k6l.env ~/roboter_worktrees/k6o.env
mkdir -p "$SH_PR/k6o"
```

Erwartet: „angelegt“; `rc=0`; `SH_SRC` ist
`~/roboter_worktrees/selbstheilung-v2`, `SH_REL` und `SH_PR` liegen unter
`k6o-<STAMP>`; Zähler `0`; `diff` zeigt genau die eine Zeile. Fehlt
„angelegt“: nichts bauen, berichten, Ende. **Jeder ROS-Befehl ab hier
beginnt mit `source ~/roboter_worktrees/k6o.env`** (außer den
Nachrechnungen in Schritt 12).

Build (wie in K-6l, dieselben 14 Pakete, einige Minuten):

```bash
source ~/roboter_worktrees/k6o.env && cd "$SH_SRC" && \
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
  2>&1 | tee "$SH_PR/k6o/build.log" | tail -25; echo "rc=${PIPESTATUS[0]} dauer_s=$SECONDS"
```

Danach prüfen, dass der Install diesem Stand entspricht:

```bash
source ~/roboter_worktrees/k6o.env; I="$SH_REL/product-install"; cd "$SH_SRC"
ls "$I" | wc -l
for m in robot_navigation.cmd_vel_mission_gate robot_navigation.freikommen robot_navigation.freikommen_gleichlauf \
    robot_navigation.freikommen_spur mission_manager.mission_manager_node mission_manager.freikommen_meldung; do
  f=$(python3 -c "import importlib.util, sys; print(importlib.util.find_spec(sys.argv[1]).origin)" "$m" 2>/dev/null)
  case "$f" in "$I"/*) w="im Release";; *) w="NICHT IM RELEASE";; esac
  cmp -s "$f" "src/${m%%.*}/${m//.//}.py" && echo "gleich, $w: $m" || echo "ANDERS, $w: $m"
done
for d in robot_bringup/launch/raumfahrt_kern.launch.py robot_bringup/config/nav2_freikommen.yaml \
    mission_manager/behavior_trees/navigate_to_pose_raumfahrt_freikommen.xml; do
  cmp -s "$I/${d%%/*}/share/$d" "src/$d" && echo "gleich: $d" || echo "ANDERS: $d"
done
```

Erwartet: `rc=0`; `25` (wie in K-6l); sechs Zeilen „gleich, im Release: …“
und drei Zeilen „gleich: …“. Jede Abweichung, ein Build-Fehler oder ein
fehlendes Paket: nichts starten, berichten, Ende.

## Schritt 4 – Tests der Pakete unter Humble (nach dem Build)

```bash
source ~/roboter_worktrees/k6o.env && cd "$SH_SRC" && \
env -u CYCLONEDDS_URI ROS_DOMAIN_ID=229 ROS_LOCALHOST_ONLY=1 python3 -m pytest -q -p no:cacheprovider \
  src/robot_navigation/test/test_hwt_freigabe_raumfahrt.py src/robot_navigation/test/test_hwt601_gate_integration.py \
  src/robot_navigation/test/test_hwt601_gate_source_callbacks.py \
  src/robot_navigation/test/test_referenz_stand_navigation.py src/robot_navigation/test/test_raumfahrt_ohne_nahbereich_tor.py \
  src/robot_navigation/test/test_umsehen_tor.py src/robot_navigation/test/test_freikommen_tor.py \
  src/robot_navigation/test/test_freikommen_gleichlauf.py src/robot_navigation/test/test_freikommen_knoten.py \
  src/mission_manager/test/test_freikommen_meldung.py src/mission_manager/test/test_baum_freikommen.py \
  src/mission_manager/test/test_freikommen_waechter.py src/mission_manager/test/test_referenz_stand_missionsdienst.py \
  src/mission_manager/test/test_notaus_beendet_raumfahrt.py src/mission_manager/test/test_weg_versperrt.py \
  src/robot_bringup/test/test_raumfahrt_wiederfinden_contract.py src/robot_bringup/test/test_raumfahrt_launch_contract.py \
  src/robot_bringup/test/test_raumfahrt_freikommen_contract.py src/robot_bringup/test/test_raumfahrt_kollisionsmonitor.py \
  src/robot_bringup/test/test_handkartierung_launch_contract.py \
  tools/kartierung/test_raumfahrt_pruefen.py tools/kartierung/test_raumauftrag.py \
  2>&1 | tail -5 | tee "$SH_PR/k6o/tests_pakete.txt"
```

Erwartet: keine Fehlschläge (in der Cloud unter Jazzy: 1685 bestanden, 18 übersprungen; die Zahlen
sind nur ein Anhalt). Die Tests decken die Selbstheilung im Fahrtor, die
Schnittstelle des Fahrtors, das Freikommen (aus), die Startverträge, das
Prüfwerkzeug und die Beobachtung ab. Schlägt etwas fehl: Ausgabe ganz in
den Bericht, nichts starten, Ende.

## Schritt 5 – Vorbereitung und Freigabe (Nachricht A)

**A:** „Heute kommt ein neuer Stand auf Amadeus, dann fährt er wieder selbst
durch die Wohnung – du entscheidest, wohin und wie oft. **Neu ist:**
(1) Nach einer kurzen Unterbrechung von Kreisel oder Radsensoren gibt er
nach etwa einer Sekunde Stillstand selbst wieder frei; die Fahrt, die
gerade lief, endet, und du tippst den Raum neu an. (2) Er darf an engeren
Stellen starten (ab 20 cm frei). Sonst wie beim letzten Mal: Er prüft
laufend, ob er richtig steht; zweifelt er, hält er an und sucht sich im
Stand neu (ohne zu drehen); wenn die App den Standort wieder als bestätigt
zeigt **und der Punkt stimmt**, tippst du neu an; stimmt der Punkt nicht,
schreib mir ‚Punkt falsch‘. **Zurücksetzen kann er sich noch nicht:** Fährt
er sich vorn fest, beende ich den Start und sage dir, wie du ihn freiziehst.
Zuerst prüfe ich den neuen Stand etwa 5 Minuten ohne Antrieb, dann starte
ich mit Antrieb. Die Fahrziele von vorhin sind noch da. Bitte:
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
zeigt. **Bleibt er hängen und die App zeigt nicht ‚braucht Hilfe‘: ihn
nicht schieben**, sondern mir ‚hängt‘ schreiben; ich beende dann den Start
und sage dir, was zu tun ist. Wenn du fertig bist, schreib mir ‚fertig‘.
Wenn du die Fahrt so freigibst, schreib bitte **‚Fahrt freigegeben‘** und
**‚bereit‘**, sobald Amadeus steht.“

Ohne die ausdrückliche Antwort „Fahrt freigegeben“ (oder gleichbedeutend,
etwa „freigegeben“, „ja, fahren“): nichts mit Antrieb starten, einmal
nachfragen; bleibt sie aus: berichten, Ende (es läuft nichts). Schritt 6
erst, wenn Christopher „Fahrt freigegeben“ **und** „bereit“ geschrieben hat;
fehlt „bereit“, darauf warten.

## Schritt 6 – Kurzprüfung ohne Antrieb

Der neue Stand startet zuerst ohne Antrieb (nichts kann fahren); geprüft
wird, dass er hochkommt und das Prüfwerkzeug die neuen Zeilen zeigt.

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6o.env; D="$SH_PR/k6o/ohne"; mkdir -p "$D"
K=wohnung/20261207T140133130753Z-2a35c5c2672e
python3 tools/kartierung/raumfahrt_pruefen.py --vor-start --wiederfinden suchen --bewegung-scharf | tee "$D/vor_start.txt"; echo "rc=${PIPESTATUS[0]}"
nohup env --default-signal=INT bash tools/kartierung/start_raumfahrt.sh --steht-still --wiederfinden suchen --bewegung-scharf \
  --fassung "$K" --log "$D/raumfahrt.log" > "$D/start.txt" 2>&1 < /dev/null &
echo $! > "$D/raumfahrt.pid"; cat "$D/raumfahrt.pid"; sleep 60
sed "s|$HOME|~|g" "$D/start.txt" | tail -n 12
grep -E "\[ERROR\]|Traceback" "$D/raumfahrt.log" | sed -E "s|$HOME|~|g; s/-?[0-9]+\.[0-9]+/#/g" | cut -c1-200 | head -n 10
echo "Meldung Selbstheilung: $(grep -c 'HWT-Sperre ohne Erkunder: nach einem HOLD gibt das Tor erst' "$D/raumfahrt.log")"
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --ohne-antrieb --wiederfinden suchen --bewegung-scharf | tee "$D/zustand.txt"; echo "rc=${PIPESTATUS[0]}"
grep -E "^HWT-Prüfung|^HWT-Verlauf|^Hinweis|^Startplatz|^Fahrtor|^Raumfahrt möglich nach|^NICHT BEREIT|^BEREIT" "$D/zustand.txt" | sed 's/; /\n    /g'
```

Erwartet: `vor_start.txt` endet mit „VOR DEM START: frei“; `start.txt`
nennt „Wiederfinden: Stufe suchen (wiederfinden:=suchen)“ und keinen Start
mit Antrieb; keine Fehlerzeile; „Meldung Selbstheilung: 1“; in
`zustand.txt` „HWT-Prüfung: bereit ohne Antrieb (…)“, eine Zeile
„HWT-Verlauf: Zustand HEALTHY; HOLD Kreisel 0, Räder 0; …“, „Startplatz:
Freiraum auf der Karte … – genug“, „Raumfahrt möglich nach: …“ (fünf
Räume) und als letzte Zeile „BEREIT (ohne Antrieb)“. Ist es nicht BEREIT,
nach 30 s **nur diesen Block** einmal (nie den Startblock noch einmal):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6o.env; D="$SH_PR/k6o/ohne"
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --ohne-antrieb --wiederfinden suchen --bewegung-scharf | tee "$D/zustand_b.txt"; echo "rc=${PIPESTATUS[0]}"
grep -E "^HWT-Prüfung|^HWT-Verlauf|^Hinweis|^Startplatz|^Fahrtor|^Raumfahrt möglich nach|^NICHT BEREIT|^BEREIT" "$D/zustand_b.txt" | sed 's/; /\n    /g'
```

Dann den Start beenden (genau ein SIGINT) und warten:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6o.env; D="$SH_PR/k6o/ohne"
P=$(cat "$D/raumfahrt.pid")
if tr '\0' ' ' < "/proc/$P/cmdline" 2>/dev/null | grep -q 'launch .*raumfahrt.launch.py'; then
  kill -INT "$P"; echo "SIGINT an $P"
else
  echo "PID $P ist nicht der Start – kein Signal"
fi
sleep 30
python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft; echo "laeuft=$?"
echo "Traceback: $(grep -c Traceback "$D/raumfahrt.log")"
grep -E "^\[localization_guard-[0-9]+\]" "$D/raumfahrt.log" | grep -A 40 "Traceback" | sed -E "s|$HOME|~|g; s/-?[0-9]+\.[0-9]+/#/g" | cut -c1-200 | head -n 45 | tee "$D/traceback.txt"
```

Erwartet: „SIGINT an …“, dann „Nichts läuft.“ (sonst `--laeuft` alle 15 s
bis 90 s nach dem SIGINT; bleibt etwas übrig: berichten, nichts mehr
starten, Ende). Der Text eines Tracebacks kommt ganz in den Bericht (Frage
7); er ist kein Grund zum Aufhören.

- **BEREIT (ohne Antrieb)** und „Nichts läuft.“: weiter mit Schritt 7,
  vorher an Christopher **N:** „Ich starte neu, Amadeus bitte nicht bewegen
  und keine Fahrt antippen, bis ich ‚alles bereit‘ oder ‚Es geht weiter‘
  schreibe.“
- **„NICHT BEREIT“** (auch nach der Wiederholung): Gründe wörtlich in den
  Bericht. Ist der erste Grund „HWT-Prüfung nicht bereit (…)“ und war es
  der erste Versuch: nach „Nichts läuft.“ fragen „Ist der Not-Halt am
  Roboter gelöst?“ (auf Antwort warten), dann die Dateien beiseitelegen und
  Schritt 6 einmal ganz wiederholen:

  ```bash
  cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6o.env; D="$SH_PR/k6o/ohne"
  mkdir "$D/start1" && mv "$D"/vor_start.txt "$D"/start.txt "$D"/raumfahrt.log "$D"/raumfahrt.pid "$D"/zustand*.txt "$D"/traceback.txt "$D/start1/" 2>/dev/null; ls "$D/start1"
  ```

  Jeder andere Grund oder zum zweiten Mal NICHT BEREIT: an Christopher
  **F:** „Heute fährt Amadeus nicht: Der neue Stand war ohne Antrieb nicht
  bereit (Gründe im Bericht). Bitte den Not-Halt am Roboter drücken.“,
  Ende.

## Schritt 7 – Start mit Antrieb

Vor einem **wiederholten** Start aus diesem Schritt (nach V oder N) zuerst
die Dateien des vorigen Starts beiseitelegen (nach 10a/10b liegen sie schon
in `laufN`):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6o.env; D="$SH_PR/k6o"
N=$(ls -d "$D"/start[0-9] 2>/dev/null | wc -l); mkdir "$D/start$((N+1))" && \
  mv "$D"/vor_start.txt "$D"/start.txt "$D"/raumfahrt.log "$D"/raumfahrt.pid "$D"/zustand1*.txt "$D"/ende.txt "$D"/traceback.txt "$D/start$((N+1))/" 2>/dev/null; ls "$D/start$((N+1))"
```

Dann (auch beim ersten Start):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6o.env; D="$SH_PR/k6o"; mkdir -p "$D"
K=wohnung/20261207T140133130753Z-2a35c5c2672e
python3 tools/kartierung/raumfahrt_pruefen.py --vor-start --wiederfinden suchen --bewegung-scharf | tee "$D/vor_start.txt"; echo "rc=${PIPESTATUS[0]}"
nohup env --default-signal=INT bash tools/kartierung/start_raumfahrt.sh --steht-still --antrieb --wiederfinden suchen --bewegung-scharf \
  --fassung "$K" --log "$D/raumfahrt.log" > "$D/start.txt" 2>&1 < /dev/null &
echo $! > "$D/raumfahrt.pid"; cat "$D/raumfahrt.pid"; sleep 60
sed "s|$HOME|~|g" "$D/start.txt" | tail -n 20
grep -E "\[ERROR\]|Traceback" "$D/raumfahrt.log" | sed -E "s|$HOME|~|g; s/-?[0-9]+\.[0-9]+/#/g" | cut -c1-200 | head -n 10
echo "Meldung Stufe suchen: $(grep -c 'Wiederfinden: Stufe suchen – wie pruefen' "$D/raumfahrt.log")"
echo "Meldung bewegung_scharf: $(grep -c 'Wiederfinden: Zusatz bewegung_scharf – Bewegung ohne Fahrbefehl' "$D/raumfahrt.log")"
echo "Meldung Selbstheilung: $(grep -c 'HWT-Sperre ohne Erkunder: nach einem HOLD gibt das Tor erst' "$D/raumfahrt.log")"
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --antrieb --wiederfinden suchen --bewegung-scharf | tee "$D/zustand1.txt"; echo "rc=${PIPESTATUS[0]}"
grep -E "^HWT-Prüfung|^HWT-Verlauf|^Hinweis|^Startplatz|^Fahrtor|^NICHT BEREIT|^BEREIT" "$D/zustand1.txt" | sed 's/; /\n    /g'
```

Erwartet:
- `vor_start.txt`: „Geladene Umgebung gegen diesen Stand: gleich …“ (auch
  „Fahrtor“, „Wächter“, „Raumfahrt-Profil“, „Raumfahrt-Baum“); keine Zeile
  „ANDERS als in diesem Stand: …“; letzte Zeile „VOR DEM START: frei“.
- `start.txt`: „Start Raumfahrt MIT Antrieb (Raumaufträge fahren Amadeus;
  ohne Nahbereichssensoren, …“, „Wiederfinden: Stufe suchen
  (wiederfinden:=suchen)“, „Wiederfinden: Zusatz bewegung_scharf
  (wiederfinden_bewegung_scharf:=true) – Bewegung“ und „PID … (ros2
  launch).“
- keine Fehlerzeile; „Meldung Stufe suchen: 1“, „Meldung bewegung_scharf:
  1“, „Meldung Selbstheilung: 1“.
- `zustand1.txt`: „HWT-Prüfung: bereit (raw_sources_ready)“, „HWT-Verlauf:
  Zustand HEALTHY; …“, „Anfahrverhalten des Antriebs: … – wie für
  Raumfahrten vorgesehen“, „Drehgrenze des Reglers: 20,0 rad/s² …“,
  „Fahrbefehle /cmd_vel: Sender collision_monitor; Empfänger
  base_hardware“, „Raumfahrt möglich nach: …“ und als letzte Zeile
  „BEREIT (mit Antrieb)“.

Sonst:
- **`start.txt` endet mit „VOR DEM START: NICHT FREI – …“:** Es läuft
  nichts. Gründe in den Bericht, an Christopher **F:** „Heute fährt Amadeus
  nicht: Die Prüfung vor dem Start war nicht frei (Gründe im Bericht). Bitte
  den Not-Halt am Roboter drücken.“, Ende (nach einem Neustart aus 10a/10b
  statt F die Regel „Nach einem Neustart“).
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
  - **„Drehgrenze des Reglers: NICHT wie vorgesehen“ oder „nicht lesbar“,
    „Umfahren: NICHT wie vorgesehen“ oder „nicht lesbar“,
    „Anfahrverhalten des Antriebs: … NICHT wie für Raumfahrten vorgesehen“,
    „Fahrtor anders eingestellt als für die Raumfahrt: …“ oder ein Grund mit
    „Reg 0x001F nicht bestaetigt“:** nicht fahren, kein Neustart, die Zeilen
    wörtlich in den Bericht, Schritt 11, Ende.
  - **Ein Grund zu `/cmd_vel` mit einem anderen Empfänger als
    `base_hardware`:** nicht fahren, Schritt 11, Ende.
  - **Höchstens zwei Neustarts** in diesem Schritt (je Durchgang; nach
    einem Neustart aus 10a/10b zählen sie neu). Danach oder bei jedem
    anderen Grund: Gründe in den Bericht, Schritt 11, Ende (nach einem
    Neustart aus 10a/10b: Regel „Nach einem Neustart“).

## Schritt 8 – Aufzeichnung und Beobachtung starten

Aufzeichnung und Beobachtung laufen ab jetzt bis zum Ende des Starts im
Hintergrund (die Aufzeichnung höchstens 3000 s, die Beobachtung höchstens
24-mal 300 s oder bis eine laufende Mission endet):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6o.env; D="$SH_PR/k6o"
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

**B:** „Amadeus ist mit Antrieb gestartet und steht. Die Fahrziele von
vorhin sind noch da (alle Räume außer dem Labor). Willst du welche ändern,
tu es jetzt in der App (mitten im Raum, mit Platz rundum); sonst schreib
einfach ‚Fahrziele fertig‘. Amadeus bitte dabei nicht anfassen und
mindestens einen Meter Abstand halten, nicht vor dem Laser stehen. Noch
**nicht ‚Hinfahren‘ tippen**, bis ich ‚alles bereit‘ schreibe.“

Nach seiner Antwort:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6o.env; D="$SH_PR/k6o"; Z=zustand2
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --antrieb --wiederfinden suchen --bewegung-scharf | tee "$D/$Z.txt"; echo "rc=${PIPESTATUS[0]}"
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

**C:** „Danke, alles bereit. Jetzt bist du dran (nach einem Wiederfinden erst
tippen, wenn die App den Standort als bestätigt zeigt und der Punkt
stimmt): Tippe in der App die Räume an, in die Amadeus fahren soll, wann
und wie oft du willst – immer erst den nächsten, wenn die Leiste das Ende
der vorigen Fahrt zeigt. Ich lese alles mit und melde mich nur, wenn etwas
nicht stimmt. Achte bitte auf Abstand und auf die Handbreit beim Drehen.
Wenn dir etwas auffällt (Berührung, starkes Nicken beim Anhalten, ‚keine
Verbindung‘, ‚braucht Hilfe‘, er hängt), schreib es mir. Schreib ‚fertig‘,
wenn du aufhören willst.“

**Leseblock** (etwa alle 60 s, `Z` je Lesung neu: `lesen1`, `lesen2` …;
zwischen zwei Lesungen mit `sleep 60` in einem eigenen Aufruf warten, nach
einer Nachricht von Christopher den Leseblock sofort, ohne zu warten):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6o.env; D="$SH_PR/k6o"; Z=lesen1
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --antrieb --wiederfinden suchen --bewegung-scharf > "$D/$Z.txt" 2>&1; echo "rc=$?"
grep -E "^Wiederfinden \(|^Lageprüfung \(Stufe suchen|^Wächter \(Stufe suchen\)|^HWT-Prüfung|^HWT-Verlauf|^Startplatz|^Laserpunkte im Haltebereich|^Fahrbefehle /cmd_vel|^Unbekannte Knoten|^Mission:|^NICHT BEREIT|^BEREIT" "$D/$Z.txt" | sed 's/; /\n    /g'
Q=$(cat "$D/aufz.pid"); [ -d "/proc/$Q" ] && echo "Aufzeichnung läuft (PID $Q)" || echo "AUFZEICHNUNG LÄUFT NICHT"
echo "Traceback $(grep -c Traceback "$D/aufz.txt")"
grep -H -E "Fahrt zu '|lehnt ab|ERGEBNIS|Weg versperrt|fehlgeschlagen|abgebrochen" "$D"/beob[0-9]*.txt 2>/dev/null | sed "s|^$D/||" | tail -n 6
for f in $(ls "$D"/beob[0-9]*.txt | sort -V | tail -n 3); do echo "${f##*/}: $(grep -E 'Vor der Mission:|Ohne Mission' "$f" | tail -n 1)"; done
L="$D/raumfahrt.log"
echo "erkannt $(grep -c 'Bewegung ohne Befehl erkannt' "$L"), Freigabe entzogen $(grep -c 'Wiederfinden: Freigabe entzogen' "$L"), Suchaufträge $(grep -c 'Wiederfinden: Suchauftrag' "$L"), wiedergefunden $(grep -c 'Wiederfinden: Standort wiedergefunden' "$L"), braucht Hilfe $(grep -c 'Wiederfinden: braucht Hilfe' "$L"), StopVorne $(grep -c 'Robot to stop due to StopVorne' "$L"), HWT frei ohne Neustart $(grep -c 'HWT-Sperre ohne Erkunder geloest' "$L")"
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
  laufende Mission zeigen im NICHT-BEREIT-Grund „Laserpunkte im
  Haltebereich – der Kollisionsmonitor hält Amadeus an“:** Schritt 10b.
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
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6o.env; D="$SH_PR/k6o"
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

## Schritt 10b – Vorn festgefahren

Läuft eine Mission, ihr Ende abwarten (höchstens 5 Minuten, sonst X2). Die
Zeilen „Laserpunkte im Haltebereich …“ der letzten Lesung und
Christophers Nachricht wörtlich in den Bericht. **Ist die Grenze von drei
Neustarts schon erreicht:** Schritt 11 mit Nachricht E (darin darf er ihn
danach wegschieben), Schritt 12. Sonst an Christopher **K:**
„Amadeus steht vorn zu dicht an etwas und kommt von selbst nicht los (der
Kollisionsmonitor hält dann auch das Drehen an; Zurücksetzen kann er noch
nicht). Ich beende jetzt den Start. Bitte noch nicht hingehen; ich schreibe
dir gleich, was zu tun ist.“ Dann den Start beenden wie bei 10a (Schritt 11
ohne Nachricht E, beide Blöcke) und die Dateien wie dort nach `laufN`
legen. Dann **K2:** „Danke. Jetzt bitte den Not-Halt am Roboter drücken,
Amadeus **gerade nach hinten** ziehen, bis vorn etwa 50 cm frei sind (nicht
drehen), den Not-Halt wieder lösen, zurück an deinen Platz und ‚bereit‘
schreiben. Bitte keine Fahrt antippen, bis ich ‚Es geht weiter‘ schreibe.
Willst du lieber aufhören, schreib ‚fertig‘.“ Bei „bereit“: Neustart wie
bei 10a (Schritt 7 ohne Nachricht A, Schritt 8, Schritt 9 ohne Nachricht B,
„Es geht weiter, alles bereit.“, Schritt 10). Bei „fertig“: Nachricht E,
Schritt 12 (der Start ist schon beendet).

## Schritt 11 – Ende des Starts (Nachricht E)

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6o.env; D="$SH_PR/k6o"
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
grep -E "^\[localization_guard-[0-9]+\]" "$D/raumfahrt.log" | grep -A 40 "Traceback" | sed -E "s|$HOME|~|g; s/-?[0-9]+\.[0-9]+/#/g" | cut -c1-200 | head -n 45 | tee "$D/traceback.txt"
```

Erwartet: „SIGINT an …“, danach „Nichts läuft.“ Läuft noch etwas: kein
weiteres Signal; `--laeuft` alle 15 s wiederholen, bis 90 s nach dem
SIGINT; bleibt etwas übrig: berichten. Nach „Nichts läuft.“ gleich (außer
in den Fällen „ohne Nachricht E“):

**E:** „Fertig, danke. Bitte jetzt den Not-Halt am Roboter drücken. Die
Auswertung läuft noch; den Bericht bekommst du danach.“

Aufzeichnung und Beobachtung enden von selbst; kein Signal an sie:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6o.env; D="$SH_PR/k6o"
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
vermerken, welche noch laufen bzw. nicht gestartet wurden.
1. die neue Aufzeichnung `$SH_PR/k6o/aufz` (mit `k6o.env`; nur, wenn
   `$SH_PR/k6o/aufz/metadata.yaml` da ist – nach 10b mit „fertig“ liegt
   sie schon in `laufN`), danach je `lauf1/`, `lauf2/` … (Neustarts), je
   mit `D="$SH_PR/k6o/laufN"`;
2. **K-6n Lauf 2** (Türzarge) mit `k6l.env` und `D="$SH_PR/k6n_lauf2"`,
   Ausgabe `messung_k6o*`;
3. **K-6j** (Küchentür) mit `k6j.env` und `D="$SH_PR/k6j"`, Ausgabe
   `messung_k6o*`.

Neue Aufzeichnung (für `laufN` dieselben zwei Blöcke mit dem anderen `D`):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6o.env; D="$SH_PR/k6o"
nohup python3 tools/kartierung/raumfahrt_messung.py auswerten "$D/aufz" --json "$D/messung.json" \
  > "$D/messung_roh.txt" 2>&1 < /dev/null &
echo $! > "$D/messung.pid"; echo "Auswertung PID $(cat "$D/messung.pid")"
du -sh "$D/aufz" | sed "s|$HOME|~|g"
```

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6o.env; D="$SH_PR/k6o"
Q=$(cat "$D/messung.pid"); for i in $(seq 270); do [ -d "/proc/$Q" ] || break; sleep 2; done
if [ -d "/proc/$Q" ]; then echo "AUSWERTUNG LÄUFT NOCH"; else
  grep -v "^\[" "$D/messung_roh.txt" | sed "s|$HOME|~|g" > "$D/messung.txt"; head -n 3 "$D/messung.txt"
  grep -E "^Freikommen, |^  Halt [0-9]|^FEHLER|^Traceback" "$D/messung.txt" | cut -c1-600; fi
```

**K-6n Lauf 2** (erst, wenn die vorige fertig ist):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6l.env; D="$SH_PR/k6n_lauf2"
nohup python3 tools/kartierung/raumfahrt_messung.py auswerten "$D/aufz" --json "$D/messung_k6o.json" \
  > "$D/messung_k6o_roh.txt" 2>&1 < /dev/null &
echo $! > "$D/messung_k6o.pid"; echo "Auswertung PID $(cat "$D/messung_k6o.pid")"
```

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6l.env; D="$SH_PR/k6n_lauf2"
Q=$(cat "$D/messung_k6o.pid"); for i in $(seq 270); do [ -d "/proc/$Q" ] || break; sleep 2; done
if [ -d "/proc/$Q" ]; then echo "AUSWERTUNG LÄUFT NOCH"; else
  grep -v "^\[" "$D/messung_k6o_roh.txt" | sed "s|$HOME|~|g" > "$D/messung_k6o.txt"; head -n 3 "$D/messung_k6o.txt"
  grep -E "^Freikommen, |^  Halt [0-9]|^  Ereignis [0-9]|^  Anlass |^FEHLER|^Traceback" "$D/messung_k6o.txt" | cut -c1-600; fi
```

**K-6j** (erst danach; dieselben zwei Blöcke, aber mit `source
~/roboter_worktrees/k6j.env; D="$SH_PR/k6j"` am Anfang). Die Auswertung
von K-6j dauerte in K-6l lange; läuft sie nach vier Abfragen noch, im
Bericht vermerken, dass `messung_k6o_roh.txt` dort erst später fertig
wird.

Erwartet je Auswertung: Die erste Zeile endet mit „Stand der Auswertung
raumfahrt_messung 9“. „Freikommen, was wäre gewesen (Auswertung 6, Teil A;
…)“ nennt am Ende „neuer Auslöser (Kollisionsmonitor hält vorn, Nav2 will
fahren; KONZEPT 10.23) erfüllt N“, und in Teil A (nicht in Teil B) endet
jede Zeile „Halt k (Fahrt …)“ vor dem Pfeil mit „neuer Auslöser ja“,
„nein“ oder „nicht beurteilbar“ und der Klammer „(Monitor hält vorn: …,
Nav2 will fahren: …, …)“. Teil C beginnt mit
„Freikommen, wann der Anlass entsteht (Auswertung 6, Teil C; …)“.
Steht „FEHLER in der Auswertung …“ oder ein Traceback da: so in den
Bericht, nicht wiederholen, weiter mit der nächsten.

**Zeiten der Wächter- und Fahrtorzeilen** je Lauf mit Aufzeichnung (erst
`D="$SH_PR/k6o"`, falls dort `aufz-aufzeichnung.json` liegt, dann je
`D="$SH_PR/k6o/laufN"`; nur aus dem Protokoll des Starts; Zeit als
Sekunden seit dem Beginn der Aufzeichnung):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6o.env; D="$SH_PR/k6o"
B=$(sed -n 's/^ *"beginn": \([0-9]*\).*/\1/p' "$D/aufz-aufzeichnung.json" | head -n 1); echo "Beginn der Aufzeichnung: $(date -d "@$B" +%T)"
grep -E '\] \[(localization_guard|cmd_vel_mission_gate)\]: (Wiederfinden: |Bewegung ohne Befehl erkannt|Lokalisierung (FREIGEGEBEN|GESPERRT)|HWT-Sperre ohne Erkunder geloest)' "$D/raumfahrt.log" \
  | sed -E 's/^.*\] \[([0-9]{10})\.[0-9]+\] \[(localization_guard|cmd_vel_mission_gate)\]: ([^0-9(;:]*(: [A-Za-z_ ]*[A-Za-z_])?).*$/\1 \3/' \
  | awk -v b="$B" '$1 ~ /^[0-9]+$/ { t = $1; $1 = ""; printf "%+d s der Aufzeichnung:%s\n", t - b, $0 }' | tee "$D/zeiten.txt"
for t in 'Bewegung ohne Befehl erkannt' 'Wiederfinden: Freigabe entzogen' 'Wiederfinden: Suchauftrag' \
    'Wiederfinden: Standort wiedergefunden' 'Wiederfinden: braucht Hilfe' 'HWT-Sperre ohne Erkunder geloest'; do
  echo "$(grep -cF "$t" "$D/raumfahrt.log") $t"; done | tee "$D/zaehler.txt"
```

## Bericht

Datei `~/handkartierung_bericht_k6o.md`, ohne Kartenbilder, Scans,
Koordinaten und Adressen, Pfade mit `~`, nur Zahlen und Texte der
Werkzeuge:

1. Stand (HEAD), Schritte 0 bis 4 (Ausgaben, auch STAMP, Build-Dauer,
   Testzahlen); Christophers Antwort auf A wörtlich mit Datum und Uhrzeit.
2. Schritt 6 (ohne Antrieb): `vor_start.txt`, die letzten Zeilen von
   `start.txt`, `zustand.txt` ganz, `traceback.txt` ganz.
3. Schritt 7 (mit Antrieb): `vor_start.txt`, die letzten Zeilen von
   `start.txt`, Fehlerzeilen, **`zustand1*.txt` und `zustand2*.txt` ganz**;
   bei Neustarts je Start die Dateien aus `start1`, `lauf1` … und der Grund.
4. `aufz.txt` (ohne Zeilen, die mit `[` beginnen), alle Nachrichten von
   Christopher wörtlich mit der Uhrzeit, aus jeder Lesung die Zeilen des
   Leseblocks, je Beobachtung die Zeilen ohne die Sekundenzeilen.
5. Schritt 11: SIGINT-Zeile, `--laeuft`, SIGTERM/SIGKILL, ERROR nach Art
   gezählt, **`traceback.txt` ganz**, Ende von Aufzeichnung und Schleife.
6. **`messung.txt` ganz** (und je `laufN`), aus `messung_k6o.txt` von
   K-6n Lauf 2 und K-6j die Abschnitte „Freikommen, …“ (Teil A, B und C)
   ganz, `zeiten.txt`, `zaehler.txt`, die Größe der Aufzeichnung.
7. Antworten auf die Fragen 1 bis 7, **jeweils nur mit den Zahlen der
   Werkzeuge** (keine eigene Deutung der Ursache); alles, was nicht lief
   oder abwich, und welche Nachrichten F, V, N, N2, K, K2, X1, X2, M
   gesendet wurden und warum.

Die Aufzeichnungen bleiben am Jetson liegen; nicht löschen, nicht kopieren.

## Ende

Kein Commit, kein Push. An Christopher zuletzt nur: „K-6o fertig, Bericht
unter ~/handkartierung_bericht_k6o.md.“

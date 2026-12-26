# Aktueller Auftrag der Handkartierung: K-6q – neuer Build mit feinen Feldern und Einparken vor engen Türen, Raumfahrten erst ohne, dann mit Einparken (mit Antrieb, freigegeben am 16.12.2026) – ausgeführt am 18./19.12.2026, archiviert

Das Datum in der Überschrift ist der Tag, an dem der Auftrag festgehalten
wurde (das Prüfwerkzeug nimmt ihn höchstens 14 Tage danach an). Freigegeben
ist die Fahrt erst mit Christophers Antwort auf Nachricht A.

**Festgehalten am 16.12.2026.** Christopher entschied am 16.12.2026 wörtlich
(KONZEPT 10.32): „Ja, ich baue und simuliere das Einparken vor engen Türen
und dann werde ich es, wenn du es fertig simuliert hast, in der Praxis
umsetzen. Dann werden wir feine Felder in der Praxis fahren am Roboter und
auch einparken vor engen Türen, auch in der Praxis einparken, damit ich mal
ein paar Praxiserkenntnisse gewinnen kann.“ Nach dem Ergebnis der Simulation
entschied er wörtlich (KONZEPT 10.33): „Wir ziehen einparken vor!“ – darum
kommt dieser Auftrag vor K-6p (zurückgestellt,
[Archiv](archiv/20261216-k6p-zurueckgestellt/)). Rahmen bleiben die
Entscheidungen vom 07.12.2026 (KONZEPT 10.6, wörtlich: „Die
Nahbereichssensoren bleiben erstmal deaktiviert. Wir befinden uns im
abgesicherten Labormodus. Das heißt, ich muss auch nicht mit Nothalten
mitgehen, sondern der Roboter kann sich frei in der Wohnung bewegen, da sie
speziell präpariert wurde für den Roboter.“), 08.12.2026 (10.7, wörtlich:
„nein Amadeus soll bei Verbindungsabriss nicht anhalten!“), 10.12.2026
(10.11, nur der Laser), 11.12.2026 (10.12 Bremszeit 100 ms, 10.13 freies
Erproben, 10.14 allgemein bleiben), 12.12.2026 (10.17 Schieben bei „braucht
Hilfe“) und 14.12.2026 (10.21 Startplatz 20 cm, 10.22 Selbstheilung nach
Sensor-Halt, 10.24 Schlafzimmer bleibt außen vor). Er wird aktiv, sobald
Christopher ihn übergibt. **Freigegeben ist die Fahrt erst mit Christophers
ausdrücklicher Antwort „Fahrt freigegeben“ auf Nachricht A** (wörtlich mit
Datum und Uhrzeit in den Bericht); ohne sie startet nichts mit Antrieb. Er
läuft auf dem **Jetson**, **mit neuem Build** (Release `k6q-<STAMP>` mit
`k6q.env`; die Releases von K-6o, K-6l und K-6j bleiben liegen), zuerst
zweimal kurz **ohne Antrieb** (beim zweiten Mal plant das Einparken im
Stand), dann **mit Antrieb in zwei Durchgängen**: erst ohne, dann mit
Einparken.

**Warum es ihn gibt:** In K-6o kam Amadeus in Küche und Bad nicht an (0 von
4 Fahrten); der Regler meldete an den engen Türen 132-mal „collision ahead“.
Die Simulation auf erfundenen Grundrissen fand zwei Ursachen
([Prüfbericht](PRUEFBERICHT_ENGE_TUEREN.md)): Der Regler sieht Wände wegen
der 5 cm großen Felder näher, als sie sind, und Amadeus kommt vor engen
Türen versetzt und schräg an. Seither im Code:
1. **Feine Felder** (10.28, 10.31; Profil `nav2_raumfahrt.yaml`): Die lokale
   Kostenkarte rechnet in Feldern von 2,5 statt 5 cm. Das gilt in diesem
   Build bei jeder Raumfahrt. Simulation: 33 statt 18 von 69 Fahrten
   angekommen, keine Berührung.
2. **Einparken** (10.32; Schalter `--einparken`, Vorgabe aus): Vor
   Engstellen der gespeicherten Karte unter 0,80 m endet die Etappe auf der
   Türachse; Amadeus dreht dort auf der Stelle zur Tür und fährt gerade
   hindurch. Ohne Platz zum Drehen, mit Hindernis auf der Strecke oder ohne
   bekannte Lage bleibt der Weg des Planers. Neu sind der Knoten
   `tuerweg_planer` zwischen Baum und Planer, der Baum mit Etappen und eine
   engere Drehtoleranz am Etappenende (0,15 rad). **Kein zweiter Fahrer:**
   Regler, Fahrtor, Glätter und Kollisionsmonitor arbeiten wie bei jeder
   Fahrt. Simulation: 46 von 69 angekommen, durch 66-cm-Türen 15 statt 6 von
   21, keine Berührung.
3. **Eingespielt, aber aus:** das Zurücksetzen (gerade und gebogen; Fahrtor
   und Knoten `freikommen`). Der Schalter `freikommen` bleibt aus; ohne ihn
   gibt das Fahrtor aus, was der Referenzstand ausgibt (Tests in Schritt 4).
4. Startskript und Prüfwerkzeug kennen `--einparken`.

**Noch nie unter Humble gelaufen** sind der Knoten `tuerweg_planer`, der
Baum mit Etappen und die Prüfung mit `--einparken`. Darum prüft Schritt 4
die Tests am Jetson, und Schritt 6 startet zweimal ohne Antrieb; beim
zweiten Mal plant das Einparken im Stand zu Küche und Bad (Amadeus fährt
dabei nicht). **Erst danach fährt etwas.**

**Bekannte Grenzen des Einparkens** (Prüfbericht 5.11): Plant der Baum
mitten in einer sehr engen Tür neu, kann Amadeus dort stehen bleiben. Ohne
Platz zum Drehen vor der Tür (etwa in Fluren unter 1,10 m Breite) parkt er
nicht ein, dann fährt er wie im ersten Durchgang. Seitlich und hinten
schützt ihn weiter nichts; beim Drehen vor einer Tür achtet Christopher auf
die Handbreit Abstand.

**Was sich für Christopher ändert:**
- **Erster Durchgang (ohne Einparken):** Amadeus fährt wie in K-6o, nur mit
  den feinen Feldern.
- **Zweiter Durchgang (mit Einparken):** Vor engen Türen hält Amadeus etwa
  30 bis 80 cm vor der Tür an, dreht sich auf der Stelle zur Tür (das kann
  bis etwa 20 Sekunden dauern) und fährt dann gerade hindurch. Anhalten und
  Drehen sind gewollt; die Leiste zeigt dabei weiter die laufende Fahrt.
- Zwischen den Durchgängen startet der Agent neu (etwa 6 bis 9 Minuten);
  Christopher schiebt Amadeus dafür mit gedrücktem Not-Halt zurück in die
  Mitte des Labors.
- Wann gewechselt wird, bestimmt Christopher mit „weiter“.

**Fragen dieses Auftrags** (beantwortet die Ausgabe der Werkzeuge mit Zahlen,
nicht der Agent durch Deuten):
1. Läuft der neue Stand unter Humble: Tests (Schritt 4), Start mit und ohne
   `--einparken`, lädt der Baum mit Etappen, plant der Knoten (Schritt 6)?
2. Erkennt das Einparken die engen Türen der echten Karte, und ist davor
   Platz zum Drehen? (Zeilen „Einparken: …“ der Probe im Stand und der
   Fahrten: je Engstelle bis zur ersten, vor der eingeparkt wird, die
   Breite und „einparken“ oder der Grund; spätere Türen zeigt erst die
   Fahrt. Eine Tür, die in der Probe nicht vorkommt, gilt darum nicht als
   „nicht erkannt“.)
3. Feine Felder: Hält der Regler seinen Takt? (Zähler „Takt verfehlt“ von
   Regler und Kostenkarte, Last.)
4. Je Durchgang: wie viele Fahrten, wie viele angekommen, je Raum; wie oft
   „collision ahead“, „ohne Fortschritt“ und Halt des Kollisionsmonitors.
5. Einparken: wie oft eine Etappe bis zum Parkpunkt geplant, wie oft danach
   gerade hindurch (das heißt: am Parkpunkt angekommen und zur Tür gedreht),
   wie oft am Parkpunkt neu geplant, wie oft Weg des Planers (mit Grund)?
6. Was Christopher an den engen Türen sah (wörtlich): hält, dreht, fährt
   durch? Wie nah an der Zarge? Berührung?
7. Selbstheilung, Wiederfinden und Startplatz wie in K-6o (Zähler).

| | |
|---|---|
| Plan | [KONZEPT.md](KONZEPT.md) Stufe K-6 (Abschnitte 2.26, 2.32 bis 2.37, 10.6, 10.7, 10.11 bis 10.14, 10.17, 10.21 bis 10.24, 10.28, 10.31 bis 10.33), [Prüfbericht enge Türen](PRUEFBERICHT_ENGE_TUEREN.md), [STATUS.md](STATUS.md), MASTERPLAN §9.1 (zwei Verhaltensänderungen, nach Christophers Entscheidung 10.32 in einer Sitzung, aber in getrennten Durchgängen gemessen: feine Felder im ersten, dazu Einparken im zweiten) und §11 |
| Istbasis | Branch `claude/blissful-pasteur-s1eivj`, mindestens der Commit, der diesen Auftrag enthält; gegenüber dem Build von K-6o (`23b2492`) geändert die Pakete `mission_manager`, `robot_bringup` und `robot_navigation`. Am Jetson: Release `k6o-20261214_1943` mit `k6o.env` (bleibt unverändert, Vorlage für `k6q.env`); neu das Release `k6q-<STAMP>` mit `k6q.env`; Karte `wohnung/20261207T140133130753Z-2a35c5c2672e`; Fahrziele wie in K-6o |
| Erwartetes Ergebnis | Bericht `~/handkartierung_bericht_k6q.md` mit der ganzen Ausgabe der Auswertungen, den Zählern je Durchgang und den Antworten auf die Fragen 1 bis 7 |
| Nicht-Ziele | keine Änderung an Code, Parametern oder vorhandenen env-Dateien und Releases; keine andere Stufe als `suchen` mit `--bewegung-scharf`, kein `--heck-bestaetigt`, **kein `--freikommen`**; `--einparken` nur in Schritt 6 (`V=2`, ohne Antrieb) und im zweiten Durchgang; kein NOT-AUS-Test, kein Kollisionstest; kein `ros2 topic pub`, kein `ros2 topic echo`, kein `ros2 param set`, kein `ros2 action send_goal`, kein `ros2 bag`; die Aufzeichnungen nicht kopieren, nicht hochladen, nicht ansehen (nur `auswerten`); keine Bewertung „bestanden“; keine Werte dieser Wohnung als Vorschlag für Code oder Profile (KONZEPT 10.14, 10.25) |
| Rückfall | Neu am Jetson: das Release `k6q-<STAMP>` (darin `pruefung/k6q/` mit Aufzeichnungen), `k6q.env` und der Bericht; löschen genügt. Mit der Arbeitskopie auf diesem Stand besteht ein Start mit `k6o.env` die Vorprüfung nicht mehr (Profil, Fahrtor und Start geändert); ein späterer Start nimmt `k6q.env`. Einparken abschalten: ohne `--einparken` starten. Feine Felder zurücknehmen: die Zeile `resolution` im Block `local_costmap` von `nav2_raumfahrt.yaml` entfernen (eigener Commit in der Cloud, neuer Build). Halt jederzeit: Funk-Not-Halt, Not-Halt am Roboter, NOT-AUS der App |
| Bereich und Freigabe | **Mit Antrieb, freies Erproben (KONZEPT 10.13):** Raumfahrten zu den Räumen der gebundenen Karte mit Fahrziel (die präparierte Wohnung, 10.6), ausgelöst nur von Christopher in der App („Hinfahren“), wohin, wie oft und in welcher Reihenfolge er will; der Agent bittet nicht um einzelne Fahrten. LAB-1 deckt diese Fahrt nicht; freigegeben wird sie durch Christophers Antwort „Fahrt freigegeben“ auf Nachricht A; sie gilt für beide Durchgänge dieser Sitzung. Bedingungen: in allen Räumen mit Fahrziel und auf den Wegen dazwischen niemand außer Christopher, auch kein Tier; die Türen auf seinem Weg ganz offen und das Türblatt gesichert; nichts Niedriges im Weg (der Laser sieht nur auf etwa 75 cm Höhe); Christopher mindestens einen Meter von Amadeus und von seinem Weg, nie zwischen ihm und der Tür bzw. dem Fahrziel, nie in einer Tür, und nie bei Amadeus, solange eine Mission läuft; NOT-AUS der App und Funk-Not-Halt (sonst der Not-Halt am Roboter in zwei, drei Schritten) griffbereit. Von Hand versetzen nur bei „braucht Hilfe“ und nur, wenn keine Fahrt läuft (KONZEPT 10.17), sowie nach dem Ende eines Starts (Schritte 10a, 10b, 10c, 11) mit gedrücktem Not-Halt |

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
  10a bis 10c, 11); kein `pkill -f`, kein `killall`, kein `kill -9`, nie an die
  Prozessgruppe, **kein Signal an die Aufzeichnung**, an eine Beobachtung
  oder ihre Schleife (sie enden von selbst, wenn der Start endet).
- **Am Roboter läuft nur dieser eine Agent.** Taucht ein anderer Start, ein
  anderer Agent oder eine fremde Datei im eigenen Prüfordner auf: nichts
  beenden, nichts starten, Christopher fragen, die Antwort in den Bericht.
- **Nachrichten an Christopher** nur diese, im Wortlaut: A, T, P0, B, C,
  W1, W2, C2, E, K, K2 (unten), V und N (Schritte 6, 7), F (Schritt 6 und
  7), N2 und „Es geht weiter, alles bereit.“ (Schritte 10a, 10b), die
  Antwort auf „weiter“ bei EP-AUS (unten), die Abbruch-Nachrichten X1 und
  X2, M (Messung zu Ende), und Rückfragen in den Fällen dieser Regeln
  (auch „War das Nicken oder Schwanken leicht oder stark?“, „Ist der
  Not-Halt am Roboter gelöst?“, „Meinst du ‚fertig‘?“, die Nachfrage
  nach T und die Sätze zu EP-AUS vor A und vor N). **Nach A, T, P0, B,
  V, N2, K2, W2 und jeder Rückfrage auf seine Antwort warten**; nach C,
  C2, N, F, K, W1, X1, X2, M und E nicht. Seine Nachrichten
  wörtlich mit der Uhrzeit, zu der der Agent sie liest (`date +%T`), in den
  Bericht.
- **Freies Erproben (KONZEPT 10.13):** Nach C entscheidet Christopher, wohin
  und wie oft Amadeus fährt. Der Agent bittet nicht um Fahrten, liest
  durchgehend mit (Schritt 10) und meldet sich nur, wenn etwas gefährlich
  ist, Amadeus festsitzt (10b) oder die Messung nicht mehr läuft. Mit
  „weiter“ wechselt er vom ersten zum zweiten Durchgang (Schritt 10c);
  die Sitzung endet mit seinem „fertig“ (oder „Stopp“).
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
  Halt, weil der Wächter die Lage verlor; im zweiten Durchgang dazu ein
  Halt vor einer engen Tür, das Drehen auf der Stelle dort und eine Fahrt,
  die an oder in einer Tür endet. **„NICHT BEREIT“ zwischen den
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
  5 Minuten; sonst X2), dann Schritt 11; im ersten Durchgang ohne EP-AUS
  stattdessen Schritt 10c (dort ohne W1).
- **Neustarts, sobald die Aufzeichnung läuft** (ab Schritt 8): nur nach
  Schritt 10a oder 10b, **je Durchgang zusammen höchstens drei**, und
  einmal für den Wechsel nach Schritt 10c (zählt nicht mit; danach
  beginnt die Zählung neu). Ist die Grenze
  erreicht, kommt kein vierter: im ersten Durchgang ohne EP-AUS Schritt
  10c (statt eines Neustarts im selben Durchgang), sonst Schritt 11
  (falls der Start noch läuft), Nachricht E, Schritt 12.
- **Nach einem Neustart aus 10a, 10b oder 10c** heißt jedes „Ende“ in den
  Schritten 7 und 8: kein weiterer Start, Nachricht E (statt F), dann
  **Schritt 12** (die Aufzeichnungen der früheren Läufe werden
  ausgewertet).
- **Zwei Durchgänge, ein Schalter:** Die Datei `$SH_PR/k6q/schalter.txt`
  nennt den Schalter des laufenden Durchgangs (leer = ohne Einparken,
  `--einparken` = mit). Die Blöcke ab Schritt 7 lesen sie selbst (Zeile
  `E=…`, sie zeigt „Schalter: '…'“); nur das Ende von Schritt 6 und
  Schritt 10c schreiben sie. Neustarts nach 10a und 10b bleiben im selben
  Durchgang. Der Agent ändert an keinem Block etwas außer den Stellen, die
  der Auftrag nennt: `V=…` in Schritt 6, `Z=…`, `STAMP`, die Dateinamen
  der Wiederholungen (`tests_einparken2.txt`, `zustand1b.txt` …) und in
  Schritt 12 `D="$SH_PR/k6q/laufN"`.
- **EP-AUS (das Einparken fällt heute aus):** gilt nach Schritt 4b (Tests
  zweimal fehlgeschlagen) oder nach Schritt 6 (Start mit `--einparken`
  nicht bereit, Baum nicht ladbar, keine Planung, oder Christopher wählt
  „ohne“). Dann gibt es nur den ersten Durchgang: kein Schritt 10c, kein
  Start mit `--einparken`. Schreibt Christopher dann „weiter“: „Das
  Einparken fällt heute aus; du kannst weiterfahren oder ‚fertig‘
  schreiben.“ Der Grund kommt in den Bericht.

## Schritt 0 – Bestand

```bash
date -Iseconds
cd ~/roboter_worktrees/selbstheilung-v2
python3 tools/kartierung/roboterknoten.py; echo "exit=$?"
ls -d ~/.local/share/amadeus/releases/k6o-20261214_1943 ~/roboter_worktrees/k6o.env \
  ~/.local/share/amadeus/releases/ap06-20261010T070231Z/native-install/behaviortree_cpp/share/behaviortree_cpp/cmake \
  2>&1 | sed "s|$HOME|~|g"
for p in ~/roboter_worktrees/k6q.env ~/.local/share/amadeus/releases/k6q-*; do
  [ -e "$p" ] && echo "GIBT ES SCHON: $p" | sed "s|$HOME|~|g"; done
df -B1G --output=avail ~ | tail -n 1; free -m | sed -n 2p
git status --short
```

Erwartet: „Keine Amadeus-Knoten aktiv.“ (exit=0); alle drei Pfade aus `ls`
vorhanden; keine Zeile „GIBT ES SCHON“; mindestens **10** GB frei;
`git status` gibt nichts aus.

- Läuft ein Robotik-Stack: nichts beenden, berichten, Ende.
- Fehlt das Release, `k6o.env` oder der Ordner von `behaviortree_cpp`,
  steht eine Zeile „GIBT ES SCHON“ da, oder zeigt `git status` etwas:
  berichten, Christopher fragen, ohne seine Antwort nichts bauen, nichts
  starten.
- Weniger als 10 GB frei: berichten, Ende.

## Schritt 1 – Stand holen

**Woher dieser Auftrag gelesen wird:** Bis zum `git pull` liegt in der
Arbeitskopie ein älterer Stand. Darum diesen Auftrag zuerst aus dem geholten
Stand lesen, ohne die Arbeitskopie zu ändern:

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git fetch origin claude/blissful-pasteur-s1eivj && git show origin/claude/blissful-pasteur-s1eivj:docs/handkartierung/AUFTRAG.md > /tmp/auftrag_k6q.md && head -n 1 /tmp/auftrag_k6q.md
```

Erwartet: die Überschrift dieses Auftrags (K-6q). Scheitert `git fetch` an
der Namensauflösung, den Block einmal nach 30 s wiederholen. Dann:

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git status --short && git pull --ff-only && git rev-parse HEAD
head -n 1 docs/handkartierung/AUFTRAG.md
echo "Pakete seit dem Build von K-6o: $(git diff --name-only 23b2492 HEAD -- src/ | cut -d/ -f2 | sort -u | tr '\n' ' ')"
grep -cF "resolution: 0.025" src/robot_bringup/config/nav2_raumfahrt.yaml
grep -cF "EINPARKEN_VORGABE = 'false'" src/robot_bringup/launch/raumfahrt_kern.launch.py
grep -c "^BREITE_MAX_M = " src/robot_navigation/robot_navigation/einparken.py
grep -cF "EINPARKEN_BAUM = 'navigate_to_pose_raumfahrt_einparken.xml'" tools/kartierung/raumfahrt_pruefen.py
grep -cF "STAND_DER_AUSWERTUNG = 'Stand der Auswertung raumfahrt_messung 10'" tools/kartierung/raumfahrt_messung.py
ls src/mission_manager/behavior_trees/navigate_to_pose_raumfahrt_einparken.xml src/robot_bringup/config/nav2_einparken.yaml
```

Erwartet: `git status` leer, `pull` ohne Fehler, die Überschrift dieses
Auftrags, „Pakete seit dem Build von K-6o: mission_manager robot_bringup
robot_navigation“, dann fünfmal `1` und die zwei Dateien. Jede Abweichung:
nichts bauen, nichts starten, berichten, Ende.

## Schritt 2 – Tests der Auswertung

Mit geladener ROS-Umgebung; die Auswertung lädt die Bausteine aus dem
Quelltext dieses Stands, darum genügt hier `k6o.env`:

```bash
source ~/roboter_worktrees/k6o.env && cd "$SH_SRC" && \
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
STAMP=<STAMP>; R=~/.local/share/amadeus/releases/k6q-$STAMP
[ ! -e "$R" ] && [ ! -e ~/roboter_worktrees/k6q.env ] && mkdir -p "$R/pruefung" && \
  cp ~/roboter_worktrees/k6o.env ~/roboter_worktrees/k6q.env && echo angelegt
```

In `~/roboter_worktrees/k6q.env` mit dem Datei-Werkzeug nur die Zeile
`export SH_REL=…` auf `$HOME/.local/share/amadeus/releases/k6q-<STAMP>`
ändern. Prüfen:

```bash
source ~/roboter_worktrees/k6q.env; echo "rc=$?"; echo "$SH_SRC $SH_REL $SH_PR" | sed "s|$HOME|~|g"
printenv AMENT_PREFIX_PATH | tr ':' '\n' | grep -c "roboter_ws/install"
diff ~/roboter_worktrees/k6o.env ~/roboter_worktrees/k6q.env
mkdir -p "$SH_PR/k6q"
```

Erwartet: „angelegt“; `rc=0`; `SH_SRC` ist
`~/roboter_worktrees/selbstheilung-v2`, `SH_REL` und `SH_PR` liegen unter
`k6q-<STAMP>`; Zähler `0`; `diff` zeigt genau die eine Zeile. Fehlt
„angelegt“: nichts bauen, berichten, Ende. **Jeder ROS-Befehl ab hier
beginnt mit `source ~/roboter_worktrees/k6q.env`.**

Build (wie in K-6o, dieselben 14 Pakete, einige Minuten):

```bash
source ~/roboter_worktrees/k6q.env && cd "$SH_SRC" && \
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
  2>&1 | tee "$SH_PR/k6q/build.log" | tail -25; echo "rc=${PIPESTATUS[0]} dauer_s=$SECONDS"
```

Danach prüfen, dass der Install diesem Stand entspricht:

```bash
source ~/roboter_worktrees/k6q.env; I="$SH_REL/product-install"; cd "$SH_SRC"
ls "$I" | wc -l
for m in robot_navigation.cmd_vel_mission_gate robot_navigation.freikommen robot_navigation.tuerweg \
    robot_navigation.einparken robot_navigation.tuerweg_planer mission_manager.mission_manager_node; do
  f=$(python3 -c "import importlib.util, sys; print(importlib.util.find_spec(sys.argv[1]).origin)" "$m" 2>/dev/null)
  case "$f" in "$I"/*) w="im Release";; *) w="NICHT IM RELEASE";; esac
  cmp -s "$f" "src/${m%%.*}/${m//.//}.py" && echo "gleich, $w: $m" || echo "ANDERS, $w: $m"
done
for d in robot_bringup/launch/raumfahrt_kern.launch.py robot_bringup/config/nav2_raumfahrt.yaml \
    robot_bringup/config/nav2_einparken.yaml mission_manager/behavior_trees/navigate_to_pose_raumfahrt.xml \
    mission_manager/behavior_trees/navigate_to_pose_raumfahrt_einparken.xml; do
  cmp -s "$I/${d%%/*}/share/$d" "src/$d" && echo "gleich: $d" || echo "ANDERS: $d"
done
ls "$I/robot_navigation/lib/robot_navigation/tuerweg_planer" | sed "s|$I/||"
```

Erwartet: `rc=0`; `25` (wie in K-6o); sechs Zeilen „gleich, im Release: …“,
fünf Zeilen „gleich: …“ und die Zeile
`robot_navigation/lib/robot_navigation/tuerweg_planer`. Jede Abweichung, ein
Build-Fehler oder ein fehlendes Paket: nichts starten, berichten, Ende.

## Schritt 4 – Tests der Pakete unter Humble (nach dem Build)

**4a – Bestand** (Fahrtor, Freikommen aus, Startverträge, Prüfwerkzeug):

```bash
source ~/roboter_worktrees/k6q.env && cd "$SH_SRC" && \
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
  2>&1 | tail -5 | tee "$SH_PR/k6q/tests_pakete.txt"
```

Erwartet: keine Fehlschläge (in der Cloud unter Jazzy: 1755 bestanden, 18
übersprungen; die Zahlen sind nur ein Anhalt). Die Tests decken das Fahrtor
(auch: mit `freikommen` aus gibt es aus, was der Referenzstand ausgibt), die
Selbstheilung, das Freikommen (aus), die Startverträge (auch die feinen
Felder), das Prüfwerkzeug und die Beobachtung ab. Schlägt etwas fehl:
Ausgabe ganz in den Bericht, nichts starten, Ende.

**4b – Einparken** (zum ersten Mal unter Humble):

```bash
source ~/roboter_worktrees/k6q.env && cd "$SH_SRC" && \
env -u CYCLONEDDS_URI ROS_DOMAIN_ID=229 ROS_LOCALHOST_ONLY=1 python3 -m pytest -q -p no:cacheprovider \
  src/robot_navigation/test/test_tuerweg.py src/robot_navigation/test/test_tuerweg_planer.py \
  src/robot_navigation/test/test_einparken.py src/robot_navigation/test/test_einparken_knoten.py \
  src/mission_manager/test/test_baum_einparken.py src/robot_bringup/test/test_raumfahrt_einparken_contract.py \
  tools/kartierung/test_raumfahrt_pruefen_einparken.py tools/kartierung/test_einparken_start.py \
  2>&1 | tail -25 | tee "$SH_PR/k6q/tests_einparken.txt"
```

Erwartet: keine Fehlschläge (in der Cloud unter Jazzy: 217 bestanden).
Schlägt etwas fehl: Ausgabe ganz in den Bericht, dann **denselben Block
einmal wiederholen** mit `tests_einparken2.txt` (zwei der Dateien starten
echte Knoten und hängen an der Rechenzeit). Schlägt beim zweiten Mal wieder
etwas fehl: auch diese Ausgabe ganz in den Bericht; **das Einparken fällt
heute aus (Regel EP-AUS)**, weiter mit Schritt 5.

## Schritt 5 – Vorbereitung und Freigabe (Nachricht A)

Fällt das Einparken schon aus (EP-AUS nach Schritt 4b), Nachricht A
unverändert senden und diesen Satz **davor** setzen: „Vorab: Das Einparken
fällt heute aus (die Tests am Jetson liefen nicht durch). Es gibt darum nur
den ersten Durchgang und nur eine Kurzprüfung ohne Antrieb; alles, was
unten zum Einparken, zum zweimaligen ‚Hinfahren‘ im Stand, zu ‚weiter‘ und
zum zweiten Durchgang steht, gilt heute nicht.“

**A:** „Heute kommt ein neuer Stand auf Amadeus, dann fährt er wieder selbst
durch die Wohnung – du entscheidest, wohin und wie oft. **Neu ist:**
(1) Er rechnet die Hindernisse vor sich in feineren Feldern (2,5 statt
5 cm); das gilt bei jeder Fahrt und soll an engen Türen helfen. (2) Das
**Einparken**: Vor engen Türen hält er etwa 30 bis 80 cm davor an, dreht
sich auf der Stelle zur Tür (das dauert bis etwa 20 Sekunden) und fährt
dann gerade hindurch. Das schalte ich erst im zweiten Durchgang ein.
**Ablauf:** Zuerst prüfe ich den neuen Stand zweimal kurz ohne Antrieb
(zusammen etwa 10 Minuten); beim zweiten Mal bitte ich dich, zweimal
‚Hinfahren‘ zu tippen – Amadeus fährt dabei nicht. Dann starte ich mit
Antrieb: **erster Durchgang ohne Einparken**. Wenn du ‚weiter‘ schreibst,
starte ich neu (etwa 6 bis 9 Minuten), und es folgt der **zweite Durchgang
mit Einparken**. Für den Vergleich wäre gut: in beiden Durchgängen dieselben
Fahrten, am besten **Küche und Bad, je hin und wieder zurück in den Flur**,
wenn es geht zweimal. Das Schlafzimmer bitte nicht antippen (der Planer
findet dorthin keinen Weg). Sonst wie beim letzten Mal: Er prüft laufend,
ob er richtig steht; zweifelt er, hält er an und sucht sich im Stand neu
(ohne zu drehen); wenn die App den Standort wieder als bestätigt zeigt
**und der Punkt stimmt**, tippst du neu an; stimmt der Punkt nicht, schreib
mir ‚Punkt falsch‘. **Zurücksetzen kann er sich noch nicht:** Fährt er sich
vorn fest, beende ich den Start und sage dir, wie du ihn freiziehst. Die
Fahrziele vom letzten Mal sind noch da. Bitte:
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
hält er nicht von selbst; das gilt besonders beim Einparken, wenn er sich
vor einer Tür auf der Stelle dreht. Ebenso NOT-AUS, wenn dir etwas komisch
vorkommt. Steht er still, solange die Leiste eine laufende Fahrt zeigt:
nicht hingehen – beim Einparken ist ein kurzer Halt vor der Tür gewollt;
dauert es dir zu lange, zuerst den NOT-AUS drücken. Bewegt er sich, ohne
dass du ‚Hinfahren‘ getippt hast, oder fährt er nach dem NOT-AUS weiter:
sofort Funk-Not-Halt oder Not-Halt am Roboter, dann mir ‚Stopp‘ schreiben.
Verliert die App die Verbindung, fährt Amadeus weiter (so entschieden am
08.12.); dann hilft nur der Funk-Not-Halt oder der Not-Halt am Roboter.
Nach einem NOT-AUS ist für heute Schluss. **Von Hand versetzen** nur, wenn
die App ‚braucht Hilfe‘ zeigt und gerade keine Fahrt läuft: schreib mir
kurz ‚versetze‘, dann leicht anheben, an eine freie Stelle schieben und
dabei deutlich drehen, einen Meter weg, warten, bis die App den Standort
wieder als bestätigt zeigt. **Bleibt er hängen und die App zeigt nicht
‚braucht Hilfe‘: ihn nicht schieben**, sondern mir ‚hängt‘ schreiben; ich
beende dann den Start und sage dir, was zu tun ist. Schreib mir gern zu
jeder engen Tür kurz, was du siehst (etwa ‚hält, dreht, fährt durch‘,
‚bleibt in der Tür stehen‘, ‚kam der Zarge nah‘). ‚weiter‘ wechselt zum
zweiten Durchgang, ‚fertig‘ beendet die Sitzung. Wenn du die Fahrt so
freigibst, schreib bitte **‚Fahrt freigegeben‘** und **‚bereit‘**, sobald
Amadeus steht.“

Ohne die ausdrückliche Antwort „Fahrt freigegeben“ (oder gleichbedeutend,
etwa „freigegeben“, „ja, fahren“): nichts mit Antrieb starten, einmal
nachfragen; bleibt sie aus: berichten, Ende (es läuft nichts). Schritt 6
erst, wenn Christopher „Fahrt freigegeben“ **und** „bereit“ geschrieben hat;
fehlt „bereit“, darauf warten.

## Schritt 6 – Zwei Kurzprüfungen ohne Antrieb

Der neue Stand startet zuerst ohne Antrieb (nichts kann fahren): einmal ohne
und einmal mit `--einparken`. **Die drei Blöcke dieses Schritts laufen
zweimal: zuerst alle mit `V=1` in der ersten Zeile (ohne Einparken), dann
alle mit `V=2` (mit Einparken).** Nach EP-AUS aus Schritt 4b nur mit `V=1`.
Mit `V=2` kommt zwischen dem ersten und dem dritten Block die Probe im
Stand (unten).

```bash
V=1
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6q.env
case $V in 1) E=""; D="$SH_PR/k6q/ohne";; 2) E="--einparken"; D="$SH_PR/k6q/ohne_ep";; esac; mkdir -p "$D"
K=wohnung/20261207T140133130753Z-2a35c5c2672e
python3 tools/kartierung/raumfahrt_pruefen.py --vor-start --wiederfinden suchen --bewegung-scharf $E | tee "$D/vor_start.txt"; echo "rc=${PIPESTATUS[0]}"
nohup env --default-signal=INT bash tools/kartierung/start_raumfahrt.sh --steht-still --wiederfinden suchen --bewegung-scharf $E \
  --fassung "$K" --log "$D/raumfahrt.log" > "$D/start.txt" 2>&1 < /dev/null &
echo $! > "$D/raumfahrt.pid"; cat "$D/raumfahrt.pid"; sleep 60
sed "s|$HOME|~|g" "$D/start.txt" | tail -n 14
grep -E "\[ERROR\]|Traceback" "$D/raumfahrt.log" | sed -E "s|$HOME|~|g; s/-?[0-9]+\.[0-9]+/#/g" | cut -c1-200 | head -n 10
echo "Meldung Selbstheilung: $(grep -c 'HWT-Sperre ohne Erkunder: nach einem HOLD gibt das Tor erst' "$D/raumfahrt.log")"
echo "Meldung Einparken-Knoten: $(grep -c 'Türweg bereit (einparken)' "$D/raumfahrt.log")"
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --ohne-antrieb --wiederfinden suchen --bewegung-scharf $E | tee "$D/zustand.txt"; echo "rc=${PIPESTATUS[0]}"
grep -E "^HWT-Prüfung|^HWT-Verlauf|^Hinweis|^Startplatz|^Fahrtor|^Umfahren|^Einparken|^Unbekannte Knoten|^Raumfahrt möglich nach|^NICHT BEREIT|^BEREIT" "$D/zustand.txt" | sed 's/; /\n    /g'
```

Erwartet in beiden Durchläufen: `vor_start.txt` endet mit „VOR DEM START:
frei“; `start.txt` nennt „Wiederfinden: Stufe suchen
(wiederfinden:=suchen)“ und keinen Start mit Antrieb; keine Fehlerzeile;
„Meldung Selbstheilung: 1“; in `zustand.txt` „HWT-Prüfung: bereit ohne
Antrieb (…)“, eine Zeile „HWT-Verlauf: Zustand HEALTHY; HOLD Kreisel 0,
Räder 0; …“, „Startplatz: Freiraum auf der Karte … – genug“, „Raumfahrt
möglich nach: …“ und als letzte Zeile „BEREIT (ohne Antrieb)“. Dazu:
- **mit `V=1`:** „Meldung Einparken-Knoten: 0“; „Umfahren: Planer sieht den
  Laser, Baum mit Neuplanen und Warten (navigate_to_pose_raumfahrt.xml) –
  wie vorgesehen“; „Einparken aus: Server von /compute_path_to_pose
  planner_server; Server von /planer/compute_path_to_pose keiner; Server
  von /is_path_valid planner_server; Server von /planer/is_path_valid
  keiner“.
- **mit `V=2`:** `vor_start.txt` nennt „Einparken: verlangt (…)“,
  `start.txt` „Einparken (einparken:=true) – vor engen Türen der
  gespeicherten Karte hält Amadeus“; „Meldung Einparken-Knoten: 1“;
  „Umfahren: … (navigate_to_pose_raumfahrt_einparken.xml, dazu Einparken
  in Etappen) – wie vorgesehen“; „Einparken an: Server von
  /compute_path_to_pose tuerweg_planer; Server von
  /planer/compute_path_to_pose planner_server; Server von /is_path_valid
  tuerweg_planer; Server von /planer/is_path_valid planner_server“.

Ist es nicht BEREIT, nach 30 s **nur diesen Block** einmal (nie den
Startblock noch einmal; `V` wie oben):

```bash
V=1
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6q.env
case $V in 1) E=""; D="$SH_PR/k6q/ohne";; 2) E="--einparken"; D="$SH_PR/k6q/ohne_ep";; esac
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --ohne-antrieb --wiederfinden suchen --bewegung-scharf $E | tee "$D/zustand_b.txt"; echo "rc=${PIPESTATUS[0]}"
grep -E "^HWT-Prüfung|^HWT-Verlauf|^Hinweis|^Startplatz|^Fahrtor|^Umfahren|^Einparken|^Unbekannte Knoten|^Raumfahrt möglich nach|^NICHT BEREIT|^BEREIT" "$D/zustand_b.txt" | sed 's/; /\n    /g'
```

**Nur mit `V=2` – Probe im Stand** (der Antrieb ist aus; das Einparken
plant auf der echten Karte, Amadeus fährt nicht). **Nur, wenn der erste
Block mit `V=2` ganz wie erwartet war:** `vor_start.txt` „frei“, keine
Fehlerzeile, „Meldung Einparken-Knoten: 1“ und als letzte Zeile „BEREIT
(ohne Antrieb)“; sonst keine Probe, gleich den Start beenden (dritter
Block) und weiter bei „Mit `V=2`: NICHT BEREIT …“ unten. An
Christopher **T:** „Jetzt die Probe im Stand: Der Antrieb ist aus, Amadeus
fährt nicht. Tippe bitte in der App **Küche** an und ‚Hinfahren‘ (und
bestätigen). Die Fahrt endet nach etwa einer halben bis einer Minute von
selbst mit einer Fehlermeldung – das ist erwartet. Sobald die Leiste das
Ende zeigt, dasselbe mit **Bad**. Schreib ‚getippt‘, wenn beide zu Ende
sind. Lehnt die App eine Fahrt ab, schreib mir wörtlich, was sie zeigt.“
Auf seine Antwort warten; nach 5 Minuten ohne Antwort einmal nachfragen:
„Hast du Küche und Bad angetippt, und sind beide Fahrten zu Ende?“ Bleibt
die Antwort weitere 5 Minuten aus: Die Probe gilt als nicht möglich (kein
EP-AUS), den Block unten trotzdem einmal ausführen, dann den Start beenden.
Nach seiner Antwort:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6q.env; D="$SH_PR/k6q/ohne_ep"
grep -E "\[tuerweg_planer\]: " "$D/raumfahrt.log" | sed -E 's/^.*\[tuerweg_planer\]: //' | cut -c1-300 | tee "$D/einparken_probe.txt"
echo "Baum nicht ladbar: $(grep -c -E 'Error loading XML|Exception when loading BT|BT file not found' "$D/raumfahrt.log")"
grep -E 'Error loading XML|Exception when loading BT|BT file not found' "$D/raumfahrt.log" | sed -E "s|$HOME|~|g; s/^.*\]: //" | cut -c1-200 | head -n 4
echo "Planer fand keinen Weg: $(grep -c -E 'failed to (create plan|generate a valid path)' "$D/raumfahrt.log")"
echo "Etappe bis zum Parkpunkt: $(grep -c 'Einparken: Etappe bis zum Parkpunkt' "$D/raumfahrt.log"); Etappe bis zum Ziel: $(grep -c 'Einparken: Etappe bis zum Ziel' "$D/raumfahrt.log"); Weg des Planers: $(grep -c 'Einparken: Weg des Planers' "$D/raumfahrt.log")"
grep -E "\[ERROR\]" "$D/raumfahrt.log" | sed -E "s|$HOME|~|g; s/-?[0-9]+\.[0-9]+/#/g; s/\[[0-9]+\]//g" | cut -c1-160 | sort | uniq -c | head -n 12
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --ohne-antrieb --wiederfinden suchen --bewegung-scharf --einparken > "$D/zustand_nach_probe.txt" 2>&1; echo "rc=$?"
grep -E "^Mission:|^Unbekannte Knoten|^NICHT BEREIT|^BEREIT" "$D/zustand_nach_probe.txt" | cut -c1-300
```

Beginnt die Zeile „Mission:“ mit „Mission: running“ (eine Probefahrt läuft
noch): 30 s warten und **den ganzen Block wiederholen**, höchstens viermal;
danach mit dem letzten Stand weiter. `zustand_nach_probe.txt` zeigt nur, ob
noch eine Mission läuft; ein „NICHT BEREIT“ dort ist **kein** Grund für
EP-AUS und kommt nur in den Bericht.

`einparken_probe.txt` kommt ganz in den Bericht (Frage 2): je Planung eine
Zeile „Einparken: Etappe bis zum Parkpunkt, … Wegpunkte (…)“, „Einparken:
Etappe bis zum Ziel …“ oder „Einparken: Weg des Planers (…)“. In der
Klammer steht je Engstelle die Breite und „einparken“ oder der Grund (etwa
„kein Platz zum Drehen davor“, „breit genug ohne Einparken“, „nah an Start
oder Ziel“) – **bei einer Etappe bis zum Parkpunkt nur bis zu der Tür, vor
der eingeparkt wird**; spätere Türen auf dem Weg zeigt erst die Fahrt.
Vollständig ist die Liste nur bei „Weg des Planers (…)“. Fehlerzeilen zum
Regler („Failed to make progress“ und Folgezeilen) sind hier erwartet:
Amadeus bewegt sich nicht. Danach entscheiden:
- **„Baum nicht ladbar“ größer als 0:** die Zeilen darunter in den Bericht;
  **EP-AUS**.
- **Die App lehnte beide Fahrten ab, Christopher antwortete nicht, oder
  „Planer fand keinen Weg“ ist größer als 0 und es gibt keine Zeile, die
  mit „Einparken: “ beginnt:** Wortlaut und Zahlen in den Bericht; die
  Probe gilt als nicht möglich, **kein** EP-AUS.
- **Sonst keine Zeile, die mit „Einparken: “ beginnt** (Christopher schrieb
  ‚getippt‘, die App lehnte nichts ab, „Planer fand keinen Weg: 0“):
  **EP-AUS**.
- **„Etappe bis zum Parkpunkt: 0“, aber Zeilen „Einparken: Weg des
  Planers (…)“:** Das Einparken fand vor keiner Tür auf diesen Wegen einen
  Parkpunkt. An Christopher **P0:** „Die Probe im Stand zeigt: Auf den
  Wegen zu Küche und Bad findet das Einparken vor keiner Tür einen
  Parkpunkt (die Gründe stehen im Bericht). Der zweite Durchgang
  brächte darum voraussichtlich nichts Neues. Willst du ihn trotzdem
  fahren? Schreib ‚mit Einparken‘ oder ‚ohne‘.“ Auf seine Antwort warten;
  bei „ohne“: **EP-AUS**; bei „mit Einparken“ oder einer anderen Antwort
  findet der zweite Durchgang statt.
- **Sonst** (mindestens eine „Etappe bis zum Parkpunkt“): Der zweite
  Durchgang findet statt.

Dann den Start beenden (genau ein SIGINT; `V` wie oben) und warten:

```bash
V=1
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6q.env
case $V in 1) D="$SH_PR/k6q/ohne";; 2) D="$SH_PR/k6q/ohne_ep";; esac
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
Traceback beim Beenden ist kein Grund zum Aufhören.

- **Mit `V=1`: BEREIT (ohne Antrieb)** und „Nichts läuft.“: die drei Blöcke
  mit `V=2` wiederholen (nach EP-AUS aus 4b: gleich weiter wie unten bei
  `V=2`).
- **Mit `V=1`: „NICHT BEREIT“** (auch nach der Wiederholung): Gründe
  wörtlich in den Bericht. Ist der erste Grund „HWT-Prüfung nicht bereit
  (…)“ und war es der erste Versuch: nach „Nichts läuft.“ fragen „Ist der
  Not-Halt am Roboter gelöst?“ (auf Antwort warten), dann die Dateien
  beiseitelegen und Schritt 6 mit `V=1` einmal ganz wiederholen:

  ```bash
  cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6q.env; D="$SH_PR/k6q/ohne"
  mkdir "$D/start1" && mv "$D"/vor_start.txt "$D"/start.txt "$D"/raumfahrt.log "$D"/raumfahrt.pid "$D"/zustand*.txt "$D"/traceback.txt "$D/start1/" 2>/dev/null; ls "$D/start1"
  ```

  Jeder andere Grund oder zum zweiten Mal NICHT BEREIT: an Christopher
  **F:** „Heute fährt Amadeus nicht: Der neue Stand war ohne Antrieb nicht
  bereit (Gründe im Bericht). Bitte den Not-Halt am Roboter drücken.“,
  Ende.
- **Mit `V=2`: „NICHT BEREIT“** (auch nach der Wiederholung), **eine
  Fehlerzeile oder ein Traceback im ersten Block** (also vor dem Beenden),
  **„Meldung Einparken-Knoten“ ungleich 1** oder **`vor_start.txt` nicht
  „frei“**: Gründe und Zeilen wörtlich in den Bericht; den Start mit `V=2`
  wie oben beenden, falls er läuft. Dann:
  - **Nennt kein Grund und keine Fehlerzeile das Einparken** (die Wörter
    „Einparken“, „Umfahren“, „tuerweg_planer“ und „Unbekannte Knoten“
    kommen nicht vor; etwa „HWT-Prüfung nicht bereit (…)“, ein Grund zum
    Wiederfinden oder „kurz warten“) **und war es der erste Versuch mit
    `V=2`:** bei einem Grund zur HWT-Prüfung fragen „Ist der Not-Halt am
    Roboter gelöst?“ (auf Antwort warten), dann die Dateien beiseitelegen
    und die Blöcke mit `V=2` einmal ganz wiederholen:

    ```bash
    cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6q.env; D="$SH_PR/k6q/ohne_ep"
    mkdir "$D/start1" && mv "$D"/vor_start.txt "$D"/start.txt "$D"/raumfahrt.log "$D"/raumfahrt.pid "$D"/zustand*.txt "$D"/traceback.txt "$D/start1/" 2>/dev/null; ls "$D/start1"
    ```

  - **Sonst** (ein Grund nennt das Einparken, oder es war schon der zweite
    Versuch): **EP-AUS**.
- **Nach `V=2` (oder nach `V=1` bei EP-AUS aus 4b)** und „Nichts läuft.“:
  den ersten Durchgang festlegen und Christopher benachrichtigen:

  ```bash
  cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6q.env; D="$SH_PR/k6q"; mkdir -p "$D"
  : > "$D/schalter.txt"; echo "Durchgang 1, Schalter: '$(cat "$D/schalter.txt")'"
  ```

  Erwartet: „Durchgang 1, Schalter: ''“. Dann an Christopher **N:** „Ich
  starte neu, jetzt mit Antrieb (erster Durchgang, ohne Einparken). Amadeus
  bitte nicht bewegen und keine Fahrt antippen, bis ich ‚alles bereit‘ oder
  ‚Es geht weiter‘ schreibe.“ Gilt EP-AUS seit Schritt 6, steht vor N
  dieser Satz: „Das Einparken fällt heute aus (Grund im Bericht); es gibt
  nur den Durchgang ohne Einparken.“ Dann Schritt 7.

## Schritt 7 – Start mit Antrieb

Vor einem **wiederholten** Start aus diesem Schritt (nach V oder N) zuerst
die Dateien des vorigen Starts beiseitelegen (nach 10a, 10b und 10c liegen sie schon
in `laufN`):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6q.env; D="$SH_PR/k6q"
N=$(ls -d "$D"/start[0-9] 2>/dev/null | wc -l); mkdir "$D/start$((N+1))" && \
  mv "$D"/vor_start.txt "$D"/start.txt "$D"/raumfahrt.log "$D"/raumfahrt.pid "$D"/zustand1*.txt "$D"/ende.txt "$D"/traceback.txt "$D/start$((N+1))/" 2>/dev/null; ls "$D/start$((N+1))"
```

Dann (auch beim ersten Start):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6q.env; D="$SH_PR/k6q"; mkdir -p "$D"
E=$(cat "$D/schalter.txt" 2>/dev/null); echo "Schalter: '$E'"
K=wohnung/20261207T140133130753Z-2a35c5c2672e
python3 tools/kartierung/raumfahrt_pruefen.py --vor-start --wiederfinden suchen --bewegung-scharf $E | tee "$D/vor_start.txt"; echo "rc=${PIPESTATUS[0]}"
nohup env --default-signal=INT bash tools/kartierung/start_raumfahrt.sh --steht-still --antrieb --wiederfinden suchen --bewegung-scharf $E \
  --fassung "$K" --log "$D/raumfahrt.log" > "$D/start.txt" 2>&1 < /dev/null &
echo $! > "$D/raumfahrt.pid"; cat "$D/raumfahrt.pid"; sleep 60
sed "s|$HOME|~|g" "$D/start.txt" | tail -n 20
grep -E "\[ERROR\]|Traceback" "$D/raumfahrt.log" | sed -E "s|$HOME|~|g; s/-?[0-9]+\.[0-9]+/#/g" | cut -c1-200 | head -n 10
echo "Meldung Stufe suchen: $(grep -c 'Wiederfinden: Stufe suchen – wie pruefen' "$D/raumfahrt.log")"
echo "Meldung bewegung_scharf: $(grep -c 'Wiederfinden: Zusatz bewegung_scharf – Bewegung ohne Fahrbefehl' "$D/raumfahrt.log")"
echo "Meldung Selbstheilung: $(grep -c 'HWT-Sperre ohne Erkunder: nach einem HOLD gibt das Tor erst' "$D/raumfahrt.log")"
echo "Meldung Einparken-Knoten: $(grep -c 'Türweg bereit (einparken)' "$D/raumfahrt.log")"
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --antrieb --wiederfinden suchen --bewegung-scharf $E | tee "$D/zustand1.txt"; echo "rc=${PIPESTATUS[0]}"
grep -E "^HWT-Prüfung|^HWT-Verlauf|^Hinweis|^Startplatz|^Fahrtor|^Umfahren|^Einparken|^Unbekannte Knoten|^NICHT BEREIT|^BEREIT" "$D/zustand1.txt" | sed 's/; /\n    /g'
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
- **je nach Durchgang** (die Zeile „Schalter: '…'“ am Anfang nennt ihn):
  - **ohne Einparken** (`Schalter: ''`): „Meldung Einparken-Knoten: 0“;
    „Umfahren: Planer sieht den Laser, Baum mit Neuplanen und Warten
    (navigate_to_pose_raumfahrt.xml) – wie vorgesehen“; „Einparken aus:
    Server von /compute_path_to_pose planner_server; Server von
    /planer/compute_path_to_pose keiner; Server von /is_path_valid
    planner_server; Server von /planer/is_path_valid keiner“.
  - **mit Einparken** (`Schalter: '--einparken'`): `start.txt` nennt dazu
    „Einparken (einparken:=true) – vor engen Türen der gespeicherten Karte
    hält Amadeus“; „Meldung Einparken-Knoten: 1“; „Umfahren: …
    (navigate_to_pose_raumfahrt_einparken.xml, dazu Einparken in Etappen) –
    wie vorgesehen“; „Einparken an: Server von /compute_path_to_pose
    tuerweg_planer; Server von /planer/compute_path_to_pose planner_server;
    Server von /is_path_valid tuerweg_planer; Server von
    /planer/is_path_valid planner_server“.

Sonst:
- **`start.txt` endet mit „VOR DEM START: NICHT FREI – …“:** Es läuft
  nichts. Gründe in den Bericht, an Christopher **F:** „Heute fährt Amadeus
  nicht: Die Prüfung vor dem Start war nicht frei (Gründe im Bericht). Bitte
  den Not-Halt am Roboter drücken.“, Ende (nach einem Neustart aus 10a, 10b oder 10c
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
  - **Höchstens zwei Neustarts** in diesem Schritt (je Durchlauf dieses Schritts; nach
    einem Neustart aus 10a, 10b oder 10c zählen sie neu). Danach oder bei jedem
    anderen Grund: Gründe in den Bericht, Schritt 11, Ende (nach einem
    Neustart aus 10a, 10b oder 10c: Regel „Nach einem Neustart“).

## Schritt 8 – Aufzeichnung und Beobachtung starten

Aufzeichnung und Beobachtung laufen ab jetzt bis zum Ende des Starts im
Hintergrund (die Aufzeichnung höchstens 3000 s, die Beobachtung höchstens
24-mal 300 s oder bis eine laufende Mission endet):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6q.env; D="$SH_PR/k6q"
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
letzten Mal sind noch da. Willst du welche ändern,
tu es jetzt in der App (mitten im Raum, mit Platz rundum); sonst schreib
einfach ‚Fahrziele fertig‘. Amadeus bitte dabei nicht anfassen und
mindestens einen Meter Abstand halten, nicht vor dem Laser stehen. Noch
**nicht ‚Hinfahren‘ tippen**, bis ich ‚alles bereit‘ schreibe.“

Nach seiner Antwort:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6q.env; D="$SH_PR/k6q"; Z=zustand2
E=$(cat "$D/schalter.txt" 2>/dev/null); echo "Schalter: '$E'"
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

**C** (erster Durchgang; nach Schritt 10c steht an dieser Stelle C2):
„Danke, alles bereit – erster Durchgang, **ohne Einparken**. Für den
Vergleich am besten Küche und Bad, je hin und wieder zurück in den Flur.
Jetzt bist du dran (nach einem Wiederfinden erst
tippen, wenn die App den Standort als bestätigt zeigt und der Punkt
stimmt): Tippe in der App die Räume an, in die Amadeus fahren soll, wann
und wie oft du willst – immer erst den nächsten, wenn die Leiste das Ende
der vorigen Fahrt zeigt. Ich lese alles mit und melde mich nur, wenn etwas
nicht stimmt. Achte bitte auf Abstand und auf die Handbreit beim Drehen.
Wenn dir etwas auffällt (Berührung, starkes Nicken beim Anhalten, ‚keine
Verbindung‘, ‚braucht Hilfe‘, er hängt), schreib es mir. Schreib ‚weiter‘,
wenn ich zum zweiten Durchgang (mit Einparken) wechseln soll, oder
‚fertig‘, wenn du aufhören willst.“ (Bei EP-AUS statt des letzten Satzes:
„Schreib ‚fertig‘, wenn du aufhören willst.“)

**Leseblock** (etwa alle 60 s, `Z` je Lesung neu: `lesen1`, `lesen2` …;
zwischen zwei Lesungen mit `sleep 60` in einem eigenen Aufruf warten, nach
einer Nachricht von Christopher den Leseblock sofort, ohne zu warten):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6q.env; D="$SH_PR/k6q"; Z=lesen1
E=$(cat "$D/schalter.txt" 2>/dev/null); echo "Schalter: '$E'"
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --antrieb --wiederfinden suchen --bewegung-scharf $E > "$D/$Z.txt" 2>&1; echo "rc=$?"
grep -E "^Wiederfinden \(|^Lageprüfung \(Stufe suchen|^Wächter \(Stufe suchen\)|^HWT-Prüfung|^HWT-Verlauf|^Startplatz|^Laserpunkte im Haltebereich|^Fahrbefehle /cmd_vel|^Unbekannte Knoten|^Mission:|^NICHT BEREIT|^BEREIT" "$D/$Z.txt" | sed 's/; /\n    /g'
Q=$(cat "$D/aufz.pid"); [ -d "/proc/$Q" ] && echo "Aufzeichnung läuft (PID $Q)" || echo "AUFZEICHNUNG LÄUFT NICHT"
echo "Traceback $(grep -c Traceback "$D/aufz.txt")"
grep -H -E "Fahrt zu '|lehnt ab|ERGEBNIS|Weg versperrt|fehlgeschlagen|abgebrochen" "$D"/beob[0-9]*.txt 2>/dev/null | sed "s|^$D/||" | tail -n 6
for f in $(ls "$D"/beob[0-9]*.txt | sort -V | tail -n 3); do echo "${f##*/}: $(grep -E 'Vor der Mission:|Ohne Mission' "$f" | tail -n 1)"; done
L="$D/raumfahrt.log"
echo "erkannt $(grep -c 'Bewegung ohne Befehl erkannt' "$L"), Freigabe entzogen $(grep -c 'Wiederfinden: Freigabe entzogen' "$L"), Suchaufträge $(grep -c 'Wiederfinden: Suchauftrag' "$L"), wiedergefunden $(grep -c 'Wiederfinden: Standort wiedergefunden' "$L"), braucht Hilfe $(grep -c 'Wiederfinden: braucht Hilfe' "$L"), StopVorne $(grep -c 'Robot to stop due to StopVorne' "$L"), HWT frei ohne Neustart $(grep -c 'HWT-Sperre ohne Erkunder geloest' "$L")"
echo "Einparken: Etappe bis zum Parkpunkt geplant $(grep -c 'Einparken: Etappe bis zum Parkpunkt' "$L"), dort neu geplant $(grep -c 'Einparken: am Parkpunkt, zur Tür drehen' "$L"), angekommen und gerade hindurch $(grep -c 'zuerst gerade hindurch' "$L"), Weg des Planers $(grep -c 'Einparken: Weg des Planers' "$L"); Regler: collision ahead $(grep -c 'collision ahead' "$L"), ohne Fortschritt $(grep -c 'Failed to make progress' "$L"), Takt verfehlt $(grep -c 'Control loop missed its desired rate' "$L"), Kostenkarte Takt verfehlt $(grep -c 'update loop missed its desired rate' "$L")"
echo "Last: $(cut -d' ' -f1-3 /proc/loadavg); $(date +%T)"
```

Regeln in diesem Schritt:
- **X1/X2, Berührung, „Stopp“, NOT-AUS von Christopher:** siehe Regeln oben.
- **„AUFZEICHNUNG LÄUFT NICHT“ oder „Traceback“ größer als 0:** M, dann
  Schritt 11 (Regel „Aufzeichnung“).
- **Die Beobachtungsschleife ist zu Ende** (keine neue Datei `beob*.txt`
  mehr nach 24 Dateien) oder **45 Minuten nach dem Start der Aufzeichnung**
  (sie endet nach 3000 s): **M**, dann Schritt 11; im ersten Durchgang
  ohne EP-AUS stattdessen Schritt 10c (dort ohne W1).
- **Christopher schreibt „fertig“:** Läuft gerade eine Mission, ihr Ende
  abwarten (der Leseblock zeigt es; höchstens 5 Minuten, sonst X2), dann
  Schritt 11.
- **Christopher schreibt „weiter“:** im ersten Durchgang ohne EP-AUS
  Schritt 10c; im zweiten Durchgang einmal nachfragen: „Meinst du
  ‚fertig‘?“; bei EP-AUS die Antwort aus der Regel EP-AUS.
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

**Neustart (10a und 10b gemeinsam, je Durchgang zusammen höchstens drei):**
Ist die Grenze schon erreicht: kein Neustart im selben Durchgang; im ersten
Durchgang ohne EP-AUS Schritt 10c, sonst Schritt 11 mit Nachricht E,
Schritt 12. Sonst prüfen, dass die letzte Lesung keine laufende Mission zeigt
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
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6q.env; D="$SH_PR/k6q"
N=$(ls -d "$D"/lauf[0-9] 2>/dev/null | wc -l); L="$D/lauf$((N+1))"; mkdir "$L" && \
  for f in vor_start.txt start.txt raumfahrt.log raumfahrt.pid zustand1.txt zustand1b.txt zustand2.txt aufz aufz.txt aufz.pid aufz-aufzeichnung.json beob.pid beob_schleife.txt ende.txt traceback.txt; do
    [ -e "$D/$f" ] && mv "$D/$f" "$L/"; done
mv "$D"/zustand1?*.txt "$D"/zustand2?*.txt "$D"/lesen*.txt "$D"/beob[0-9]*.txt "$L/" 2>/dev/null
cp "$D/schalter.txt" "$L/" 2>/dev/null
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
Neustarts in diesem Durchgang schon erreicht:** im ersten Durchgang ohne
EP-AUS Schritt 10c (mit W2 schiebt er Amadeus ins Labor), sonst Schritt 11
mit Nachricht E (darin darf er ihn danach wegschieben), Schritt 12. Sonst an Christopher **K:**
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
Schritt 12 (der Start ist schon beendet). Schreibt er im ersten Durchgang
ohne EP-AUS „weiter“: Schritt 10c ab dem Block, der den Schalter setzt
(der Start ist schon beendet, die Dateien liegen in `laufN`), danach W2
(K2 gilt dann nicht mehr).

## Schritt 10c – Wechsel zum zweiten Durchgang (mit Einparken)

Nur einmal, nur aus dem ersten Durchgang und nie nach EP-AUS. Läuft eine
Mission, ihr Ende abwarten (höchstens 5 Minuten, sonst X2). Dann an
Christopher **W1:** „Ich beende jetzt den ersten Durchgang. Bitte keine
Fahrt mehr antippen und Amadeus noch nicht anfassen; ich schreibe gleich,
was zu tun ist.“ Den Start beenden wie in Schritt 11 (erster Block, genau
ein SIGINT), aber **ohne Nachricht E**; warten, bis „Nichts läuft.“ und die
Aufzeichnung „beendet“ zeigt (zweiter Block von Schritt 11). Dann die
Dateien des ersten Durchgangs beiseitelegen (der Block von Schritt 10a, er
legt sie nach `laufN`) und den Schalter setzen:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6q.env; D="$SH_PR/k6q"
[ -e "$D/raumfahrt.log" ] && echo "DATEIEN NOCH NICHT BEISEITEGELEGT" || { echo "--einparken" > "$D/schalter.txt"; echo "Durchgang 2, Schalter: '$(cat "$D/schalter.txt")'"; }
for L in "$D"/lauf[0-9]; do [ -d "$L" ] || continue; echo "${L##*/}: Schalter '$(cat "$L/schalter.txt" 2>/dev/null)'"; done
```

Erwartet: „Durchgang 2, Schalter: '--einparken'“ und je früherem Lauf eine
Zeile mit dem leeren Schalter. Steht „DATEIEN NOCH NICHT BEISEITEGELEGT“
da: erst den Block von Schritt 10a ausführen, dann diesen noch einmal.

Dann **W2:** „Danke. Jetzt bitte den Not-Halt am Roboter drücken, Amadeus
wieder in die **Mitte des Labors** schieben (Blick in den Raum, rundum
60 cm frei), den Not-Halt wieder lösen, zurück an deinen Platz und ‚bereit‘
schreiben. Bitte keine Fahrt antippen, bis ich ‚Es geht weiter‘ schreibe.
Willst du lieber aufhören, schreib ‚fertig‘.“ Bei „fertig“: Nachricht E,
Schritt 12 (der Start ist schon beendet). Bei „bereit“: Schritt 7 (ohne
Nachricht A; die Freigabe gilt weiter), Schritt 8, Schritt 9 ohne
Nachricht B (nur den Prüfblock), und mit **BEREIT** an Christopher **C2:**
„Es geht weiter, jetzt **mit Einparken**: Vor engen Türen hält Amadeus an,
dreht sich auf der Stelle zur Tür und fährt dann gerade hindurch; das
Anhalten und Drehen ist gewollt. Achte beim Drehen besonders auf Seite und
Heck (näher als eine Handbreit an Wand, Zarge oder Möbel: sofort NOT-AUS).
Fahr bitte möglichst dieselben Ziele wie im ersten Durchgang, und schreib
mir zu jeder engen Tür kurz, was du siehst. Schreib ‚fertig‘, wenn du
aufhören willst.“ Dann Schritt 10.

Steht Amadeus beim Neustart nicht eindeutig (Schritt 7, V), gilt V wie
dort. Zeigt Schritt 7 im zweiten Durchgang einen Grund, der das Einparken
nennt („Einparken an: …“ mit einem Grund, „Umfahren: NICHT wie
vorgesehen“, „Unbekannte Knoten“): Gründe wörtlich in den Bericht,
Schritt 11 ohne Auswertung dieses Starts, Nachricht E, Schritt 12 (der
erste Durchgang wird ausgewertet).

## Schritt 11 – Ende des Starts (Nachricht E)

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6q.env; D="$SH_PR/k6q"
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
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6q.env; D="$SH_PR/k6q"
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
je Lauf mit Aufzeichnung: erst `D="$SH_PR/k6q"` (der letzte Lauf; nur, wenn
`$SH_PR/k6q/aufz/metadata.yaml` da ist), danach je `lauf1/`, `lauf2/` …
(der erste Durchgang und Neustarts), je mit `D="$SH_PR/k6q/laufN"`.

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6q.env; D="$SH_PR/k6q"
nohup python3 tools/kartierung/raumfahrt_messung.py auswerten "$D/aufz" --json "$D/messung.json" \
  > "$D/messung_roh.txt" 2>&1 < /dev/null &
echo $! > "$D/messung.pid"; echo "Auswertung PID $(cat "$D/messung.pid")"
du -sh "$D/aufz" | sed "s|$HOME|~|g"
```

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6q.env; D="$SH_PR/k6q"
Q=$(cat "$D/messung.pid"); for i in $(seq 270); do [ -d "/proc/$Q" ] || break; sleep 2; done
if [ -d "/proc/$Q" ]; then echo "AUSWERTUNG LÄUFT NOCH"; else
  grep -v "^\[" "$D/messung_roh.txt" | sed "s|$HOME|~|g" > "$D/messung.txt"; head -n 3 "$D/messung.txt"
  echo "Schalter dieses Laufs: '$(cat "$D/schalter.txt" 2>/dev/null)'"
  grep -E "^FEHLER|^Traceback" "$D/messung.txt" | cut -c1-600; fi
```

Erwartet je Auswertung: Die erste Zeile endet mit „Stand der Auswertung
raumfahrt_messung 10“. Steht „FEHLER in der Auswertung …“ oder ein
Traceback da: so in den Bericht, nicht wiederholen, weiter mit der
nächsten.

**Zähler je Lauf** (nur aus dem Protokoll des Starts; ein Block für alle
Läufe):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6q.env; D="$SH_PR/k6q"
for L in "$D"/lauf[0-9] "$D"; do G="$L/raumfahrt.log"; [ -f "$G" ] || continue
  echo "== $(basename "$L") – Schalter: '$(cat "$L/schalter.txt" 2>/dev/null)'"
  for t in 'Einparken: Etappe bis zum Parkpunkt' 'Einparken: am Parkpunkt, zur Tür drehen' 'zuerst gerade hindurch' \
      'Einparken: Etappe bis zum Ziel' 'Einparken: Weg des Planers' 'collision ahead' 'Failed to make progress' \
      'Control loop missed its desired rate' 'update loop missed its desired rate' 'Robot to stop due to StopVorne' \
      'Bewegung ohne Befehl erkannt' 'Wiederfinden: Freigabe entzogen' 'Wiederfinden: Standort wiedergefunden' \
      'Wiederfinden: braucht Hilfe' 'HWT-Sperre ohne Erkunder geloest'; do
    echo "$(grep -cF "$t" "$G") $t"; done
  echo "-- Zeilen des Einparkens nach Art:"
  grep -E "\[tuerweg_planer\]: Einparken: " "$G" | sed -E 's/^.*\[tuerweg_planer\]: //; s/, [0-9]+ Wegpunkte//' | cut -c1-200 | sort | uniq -c | sort -rn | head -n 20
done | tee "$D/zaehler.txt"
```

Erwartet: je Lauf eine Kopfzeile mit dem Schalter (`''` im ersten
Durchgang, `'--einparken'` im zweiten; „k6q“ ist der letzte Lauf), die
Zähler und im zweiten Durchgang die Zeilen des Einparkens nach Art. Im
ersten Durchgang stehen die Zähler des Einparkens auf 0. Was die Zähler des
Einparkens bedeuten (so in den Bericht übernehmen, nicht umdeuten):
„Einparken: Etappe bis zum Parkpunkt“ zählt **Planungen** einer Etappe,
nicht Ankünfte; „zuerst gerade hindurch“ zählt die Etappen **nach einem
erreichten Parkpunkt** (angekommen und zur Tür gedreht); „Einparken: am
Parkpunkt, zur Tür drehen“ zählt nur Neuplanungen am Parkpunkt, bevor die
Drehung fertig war – 0 ist dort der Normalfall und heißt nicht, dass
Amadeus nicht drehte.

**Zeiten der Wächter- und Fahrtorzeilen** je Lauf mit Aufzeichnung (erst
`D="$SH_PR/k6q"`, falls dort `aufz-aufzeichnung.json` liegt, dann je
`D="$SH_PR/k6q/laufN"`; nur aus dem Protokoll des Starts; Zeit als
Sekunden seit dem Beginn der Aufzeichnung):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6q.env; D="$SH_PR/k6q"
B=$(sed -n 's/^ *"beginn": \([0-9]*\).*/\1/p' "$D/aufz-aufzeichnung.json" | head -n 1); echo "Beginn der Aufzeichnung: $(date -d "@$B" +%T)"
grep -E '\] \[(localization_guard|cmd_vel_mission_gate)\]: (Wiederfinden: |Bewegung ohne Befehl erkannt|Lokalisierung (FREIGEGEBEN|GESPERRT)|HWT-Sperre ohne Erkunder geloest)' "$D/raumfahrt.log" \
  | sed -E 's/^.*\] \[([0-9]{10})\.[0-9]+\] \[(localization_guard|cmd_vel_mission_gate)\]: ([^0-9(;:]*(: [A-Za-z_ ]*[A-Za-z_])?).*$/\1 \3/' \
  | awk -v b="$B" '$1 ~ /^[0-9]+$/ { t = $1; $1 = ""; printf "%+d s der Aufzeichnung:%s\n", t - b, $0 }' | tee "$D/zeiten.txt"
grep -E '\] \[tuerweg_planer\]: Einparken: ' "$D/raumfahrt.log" \
  | sed -E 's/^.*\] \[([0-9]{10})\.[0-9]+\] \[tuerweg_planer\]: (.*)$/\1 \2/; s/, [0-9]+ Wegpunkte//' \
  | awk -v b="$B" '$1 ~ /^[0-9]+$/ { t = $1; $1 = ""; printf "%+d s der Aufzeichnung:%s\n", t - b, $0 }' | cut -c1-220 | tee "$D/zeiten_einparken.txt"
```

## Bericht

Datei `~/handkartierung_bericht_k6q.md`, ohne Kartenbilder, Scans,
Koordinaten und Adressen, Pfade mit `~`, nur Zahlen und Texte der
Werkzeuge:

1. Stand (HEAD), Schritte 0 bis 4 (Ausgaben, auch STAMP, Build-Dauer,
   Testzahlen von 4a und 4b; bei Fehlschlägen die Ausgabe ganz);
   Christophers Antwort auf A wörtlich mit Datum und Uhrzeit.
2. Schritt 6 (ohne Antrieb), je für `ohne` und `ohne_ep`: `vor_start.txt`,
   die letzten Zeilen von `start.txt`, `zustand.txt` ganz, `traceback.txt`
   ganz; dazu **`einparken_probe.txt` ganz**, die Zeilen „Baum nicht
   ladbar“ und „Etappe bis zum Parkpunkt …“, die Fehlerzeilen nach Art und
   Christophers Antworten auf T und P0 wörtlich; ob und warum EP-AUS gilt.
3. Schritt 7 (mit Antrieb), **je Durchgang**: `vor_start.txt`, die letzten
   Zeilen von `start.txt`, Fehlerzeilen, **`zustand1*.txt` und
   `zustand2*.txt` ganz**; bei Neustarts je Start die Dateien aus `start1`,
   `lauf1` … und der Grund.
4. Je Lauf `aufz.txt` (ohne Zeilen, die mit `[` beginnen), alle Nachrichten
   von Christopher wörtlich mit der Uhrzeit (auch seine Beobachtungen an
   den Türen, Frage 6), aus jeder Lesung die Zeilen des Leseblocks, je
   Beobachtung die Zeilen ohne die Sekundenzeilen.
5. Schritte 10c und 11: SIGINT-Zeilen, `--laeuft`, SIGTERM/SIGKILL, ERROR
   nach Art gezählt, **`traceback.txt` ganz**, Ende von Aufzeichnung und
   Schleife.
6. **`messung.txt` ganz, je Lauf** (mit dem Schalter des Laufs),
   **`zaehler.txt` ganz**, `zeiten.txt` und `zeiten_einparken.txt` je Lauf,
   die Größe der Aufzeichnungen.
7. Antworten auf die Fragen 1 bis 7, **jeweils nur mit den Zahlen der
   Werkzeuge** und getrennt nach Durchgang (keine eigene Deutung der
   Ursache, kein Vorschlag für Werte); alles, was nicht lief oder abwich,
   und welche Nachrichten F, V, N, N2, K, K2, T, P0, W1, W2, C2, X1, X2, M
   (und welche Rückfragen) gesendet wurden und warum; je Durchgang die Zahl
   der Neustarts.

Die Aufzeichnungen bleiben am Jetson liegen; nicht löschen, nicht kopieren.

## Ende

Kein Commit, kein Push. An Christopher zuletzt nur: „K-6q fertig, Bericht
unter ~/handkartierung_bericht_k6q.md.“

# Aktueller Auftrag der Handkartierung: K-6d – Raumfahrt mit 100 ms und erste Fahrt in einen anderen Raum (mit Antrieb, freigegeben am 10.12.2026) – ausgeführt am 10.12.2026, archiviert

**Festgehalten am 10.12.2026** im Rahmen der Entscheidungen vom 07.12.2026
(KONZEPT 10.6, wörtlich: „Die Nahbereichssensoren bleiben erstmal deaktiviert. Wir befinden uns im abgesicherten Labormodus. Das heißt, ich muss auch nicht mit Nothalten mitgehen, sondern der Roboter kann sich frei in der Wohnung bewegen, da sie speziell präpariert wurde für den Roboter.“),
08.12.2026 (KONZEPT 10.7, wörtlich: „nein Amadeus soll bei Verbindungsabriss nicht anhalten!“)
und 10.12.2026 (KONZEPT 10.8, wörtlich: „Setze die Grenze nur auf 50cm und gut ist!“; dazu: „Ich möchte im nächsten Auftrag schon in einen anderen Raum fahren als Fahrziel.“).
Er wird aktiv, sobald der Projektinhaber ihn übergibt. **Freigegeben ist
die Fahrt erst mit Christophers ausdrücklicher Antwort „Fahrt freigegeben“
auf Nachricht A** (wörtlich mit Datum und Uhrzeit in den Bericht); ohne
sie startet nichts mit Antrieb. Er läuft auf dem **Jetson**, **mit
Antrieb**, mit dem vorhandenen Release `k6b-20261208_1826` (kein Build).
**Amadeus fährt selbst** – im Labor, durch die Labortür in **einen** anderen
Raum (Flur oder Wohnzimmer, Christopher wählt) und zurück ins Labor, und nur,
wenn Christopher in der App „Hinfahren“ tippt.

**Warum es ihn gibt:** In K-6c (10.12.2026,
[Archiv](archiv/20261210-k6c-erste-raumfahrt/)) fuhr Amadeus dreimal im
Labor, ohne Berührung, aber im Kriechtempo (etwa 1 cm/s): Die Raumfahrt
startete den Antrieb mit 2000 ms Anfahrzeit. Seit `3a58f16` gibt das
Startskript 100 ms weiter, und `raumfahrt_pruefen.py --zustand` verlangt die
Bestätigung des Antriebs. Seit `19f04d0` gilt für Fahrziele 0,50 m Freiraum.
Neu sind damit **zwei** Dinge, nacheinander geprüft: zuerst eine Fahrt im
Labor mit 100 ms (Tempo und NOT-AUS aus voller Fahrt), erst danach die
Fahrt durch die Labortür (78 cm) in einen anderen Raum – auf ausdrücklichen
Wunsch des Projektinhabers schon in diesem Auftrag (MASTERPLAN §9.1 sieht
sonst eine Neuerung je Realtest vor). Produktcode unter `src/` ist seit dem
Build unverändert.

**Wie Amadeus anhält:** Der NOT-AUS der App wirkt über das Fahrtor (es gibt
dann nur noch Nullbefehle weiter, der Glätter bremst mit 0,3 m/s², der
Antrieb in 0,4 s) und beendet die Raumfahrt. Auf Glätter, Kollisionsmonitor
und Antrieb selbst wirkt er nicht, und ohne Verbindung zur App gar nicht
(10.7). Unabhängig davon halten der **Funk-Not-Halt** bzw. der **Not-Halt
am Roboter** (Strom des Antriebs) und ein SIGINT an den Start (der Antrieb
schreibt beim Beenden Stillstand; ohne neue Befehle hält er nach 0,25 s).
Der Kollisionsmonitor hält nur **vorn** (Laser auf etwa 75 cm Höhe);
seitlich und hinten gibt es keinen Halt – an der Türzarge zählt Christophers
Blick.

**Fragen dieses Auftrags:**
1. Fährt Amadeus mit 100 ms Anfahrzeit im erwarteten Tempo (gerade etwa
   0,10 m/s), und steht er nach dem NOT-AUS der App aus voller Fahrt sofort
   (Nachlauf laut Odometrie)? Setzt das Lösen nichts fort?
2. Fährt Amadeus selbst durch die Labortür in den gewählten Raum und meldet
   die Mission „erfolgreich“ – ohne Berührung?
3. Kommt er von dort selbst zurück ins Labor?
4. Bleibt die Prüfung mit Antrieb vor und zwischen den Fahrten BEREIT, und
   hält der Kollisionsmonitor unterwegs nicht ohne Grund?

| | |
|---|---|
| Plan | [KONZEPT.md](KONZEPT.md) Stufe K-6 (Abschnitte 2.14, 9, 10.6–10.8), MASTERPLAN §11 mit Nachtrag 07.12.2026 |
| Istbasis | Branch `claude/blissful-pasteur-s1eivj`, mindestens der Commit, der diesen Auftrag enthält (darin `3a58f16`: 100 ms, `19f04d0`: 50 cm); **kein Build**: Release `k6b-20261208_1826` über `~/roboter_worktrees/k6b.env` (gebaut aus `593f095`; `src/` seither unverändert, Schritt 1 prüft das); Karte `wohnung/20261207T140133130753Z-2a35c5c2672e`; Fahrziel „Labor“ (zuletzt 0,74 m frei); Zielraum: Flur (noch ohne Fahrziel) oder Wohnzimmer (seit 10.12.2026 nicht mehr in der Raumliste, neu anzulegen); App mit 50 cm, wenn neu gebaut (sonst gilt in der App noch 60 cm, strenger, ebenfalls zulässig) |
| Erwartetes Ergebnis | Bericht `~/handkartierung_bericht_k6d.md` |
| Nicht-Ziele | keine Küche (68,5-cm-Tür; in der Simulation nur gerade angefahren), kein Bad, kein Schlafzimmer, kein dritter Raum; Räume und Fahrziele nur wie in Nachricht Z; kein Kollisionstest mit Antrieb; kein `ros2 topic pub`, kein `ros2 param set`, kein `ros2 action send_goal`; kein Build, keine Änderung an Code, Releases oder Umgebungsdateien |
| Rückfall | Neu am Jetson: `$SH_PR/k6d/` und der Bericht; in der App neu: das Fahrziel des Zielraums (und ggf. der Raum Wohnzimmer), entfernbar. Release, `k6b.env` und die Ordner früherer Aufträge bleiben unverändert. Halt jederzeit: Funk-Not-Halt, Not-Halt am Roboter, NOT-AUS der App |
| Bereich und Freigabe | **Mit Antrieb, im Labor, durch die Labortür und im gewählten Zielraum (Flur oder Wohnzimmer, mit dem Weg dorthin):** Fahrt 1 im Labor zum Fahrziel „Labor“ mit NOT-AUS (einmal wiederholbar, wenn der NOT-AUS zu früh kam), Fahrt 2 zum Fahrziel des Zielraums, Fahrt 3 zurück zum Fahrziel „Labor“ – höchstens vier, Start in der Labormitte, ausgelöst nur von Christopher in der App. Rahmen: Entscheidungen 07.12., 08.12. und 10.12.2026 (oben, wörtlich). LAB-1 deckt diese Fahrt nicht; freigegeben wird sie durch Christophers Antwort „Fahrt freigegeben“ auf Nachricht A. Bedingungen: außer Christopher niemand in Labor, Flur und Zielraum, auch kein Tier; Labortür (und Wohnzimmertür) ganz offen bis an die Wand, Türblatt gesichert, die übrigen Türen am Flur zu; der Weg geräumt; Christopher mindestens einen Meter von Amadeus und von seinem Weg, nie zwischen ihm und der Tür bzw. dem Fahrziel, nie in der Tür; NOT-AUS der App und Funk-Not-Halt (sonst der Not-Halt am Roboter in zwei, drei Schritten) griffbereit; „Hinfahren“ tippt er nur auf Bitte des Agenten und je Fahrt nur einmal |

## Regeln

- **Nur die Befehle unten.** Kein `ros2 topic pub` (mit Antrieb führe jeder
  Befehl auf `/cmd_vel*` den Antrieb), kein `ros2 param set`, kein
  `ros2 action send_goal`, kein `raumauftrag.py --raum` und kein
  `--abbrechen` (die Fahrten löst nur Christopher in der App aus), kein
  App-Betrieb, kein `systemctl start/stop`, kein `colcon`.
- **Blöcke mit Warteschleife** (4b, Lösen, Schritt 6 und 6b) mit einem
  Zeitlimit von 600000 ms ausführen; die Vorgabe von 120 s reicht nicht.
- **Jeder Befehlsblock läuft in einer neuen Shell** und beginnt darum mit
  `cd`, `source ~/roboter_worktrees/k6b.env` und `D="$SH_PR/k6d"` – so wie
  unten abgedruckt, nichts weglassen.
- Keine eigene Code- oder Parameteränderung, kein Commit oder Push.
- **Keine Kartenbilder, Scans, Koordinaten, Adressen im Chat oder im
  Bericht.** Raumnamen, Zustände, Zeiten, Abstände und Zählwerte dürfen
  hinein (die Werkzeuge geben nur solche aus). Aus dem Protokoll des Starts
  nur die Zeilen unten (Fehlerzeilen mit `#` statt Kommazahlen).
- Signale nur als **genau ein** SIGINT an den geprüften Start (Schritt 8);
  kein `pkill -f`, kein `killall`, kein `kill -9`, nie an die
  Prozessgruppe, kein Signal an eine Beobachtung (sie endet von selbst).
- Starts und Beobachtungen während einer Fahrt nur im Hintergrund ohne
  Terminal (`nohup … < /dev/null &`), wie unten. **Höchstens eine
  Beobachtung zugleich:** eine neue erst, wenn die vorige beendet ist.
- **Am Roboter läuft nur dieser eine Agent.** Taucht ein anderer Start, ein
  anderer Agent oder eine fremde Datei im eigenen Prüfordner auf: nichts
  beenden, nichts starten, Christopher fragen, die Antwort in den Bericht.
- **Nachrichten an Christopher** nur diese, im Wortlaut: A, Z, B1, B2, C,
  R, D, E (unten), V (Verschieben) und N (Neustart) aus Schritt 4, F (nicht
  frei, Schritt 4), W („Danke – bitte schreib mir, sobald die Leiste das
  Ende zeigt.“, Schritt 6), die Abbruch-Nachrichten X1 und X2, und Rückfragen in
  den Fällen dieser Regeln (Schritt 0, fremder Start, Not-Halt bei
  „HWT-Prüfung“, Leiste bei einer Fahrt, die nicht zustande kam, Fahrziel in
  Schritt 4b, StopVorne-Halt in Schritt 6). **Nach A, Z, B1, B2, C, R, D und V auf seine Antwort
  warten** (nach W ebenso); nach N, F, X1, X2 und E nicht. Seine Antworten
  wörtlich in den Bericht.
- **Keine unbeobachtete Fahrt:** Meldet Christopher eine Fahrt, um die der
  Agent nicht gebeten hat, oder zeigt die erste Missionszeile einer neuen
  Beobachtung bzw. ein `--zustand` eine Mission, die keine Beobachtung
  gesehen hat: Läuft diese Mission noch (laut Beobachtung oder
  `--zustand`): **X2**, Schritt 8; sonst keine weitere Fahrt, Schritt 7 ohne
  Nachricht D, Schritt 8, berichten.
- **StopVorne zählen:** unmittelbar vor jeder Beobachtung einer Fahrt
  (im Block, der sie startet) und nach ihr; bewertet werden nur neue Halte
  dazwischen.
- **Tempo einer Fahrt:** das höchste „jetzt … m/s“ der Sekundenzeilen
  (Befehl unten); **Kriechtempo** heißt: höchstens 0,05 m/s über die ganze
  Fahrt. Langsamer an der Tür und in Kurven (bis 0,04 m/s) ist normal.
- **Abbruch-Nachrichten** (danach sofort, ohne auf Antwort zu warten,
  Schritt 8):
  - **X1:** „Bitte sofort den Funk-Not-Halt oder den Not-Halt am Roboter
    drücken.“ – wenn sich Amadeus ohne Mission bewegt hat (die Zeile „Vor
    der Mission: …“ bzw. „Ohne Mission (ganze Beobachtung): …“ am Ende einer
    Beobachtung zeigt Befehle ≠0 auf `/cmd_vel` über 0 oder einen Weg über
    0,02 m; das Ausrollen nach dem NOT-AUS bewertet nur die Nachlauf-Zeile),
    wenn er nach dem NOT-AUS nicht steht („NOCH NICHT“, Nachlauf über
    0,15 m, „Nachlauf unbekannt“), wenn Christopher meldet, dass er sich
    ohne „Hinfahren“ bewegt oder nach dem NOT-AUS weiterfährt, oder wenn die
    App „keine Verbindung“ zeigt und laut Beobachtung noch eine Mission läuft.
  - **X2:** „Bitte sofort den NOT-AUS in der App drücken.“ – wenn laut
    Beobachtung eine Mission läuft, die laut diesem Auftrag nicht laufen
    soll, oder ein Werkzeug etwas Unerwartetes zum Antrieb meldet und
    Amadeus fährt.
  - **Schreibt Christopher „Stopp“** (er hat einen Halt gedrückt): keine
    Nachricht, sofort Schritt 8.
  - Im Abbruch beginnt Schritt 8 **sofort mit dem SIGINT-Block** (es hält
    auch eine laufende Fahrt an: der Antrieb schreibt beim Beenden
    Stillstand); das Lesen für den Bericht entfällt.
- **Während des Starts und der Fahrten hält nur Christopher Amadeus an**
  (NOT-AUS, Funk-Not-Halt, Not-Halt). Die Prüfungen des Agenten sind
  Sperren vor dem nächsten Schritt; der Agent sieht eine Bewegung erst,
  wenn er die Beobachtung liest.
- Eine Fahrt, die nicht wie erwartet endet, wird **nicht wiederholt**
  (einzige Ausnahme: die erste Fahrt einmal, wenn der NOT-AUS zu früh kam,
  Schritt 5); höchstens vier Fahrten insgesamt. **Jede Fahrt erst, wenn die
  vorige wie erwartet endete** (Fahrt 2 nur nach bestandener Fahrt 1 mit
  NOT-AUS, Fahrt 3 nur nach erfolgreicher Fahrt 2).

## Schritt 0 – Bestand

```bash
date -Iseconds
cd ~/roboter_worktrees/selbstheilung-v2
python3 tools/kartierung/roboterknoten.py; echo "exit=$?"
ls -d ~/.local/share/amadeus/releases/k6b-20261208_1826 ~/roboter_worktrees/k6b.env
source ~/roboter_worktrees/k6b.env; ls -d "$SH_PR/k6d" 2>/dev/null && echo "K6D GIBT ES SCHON"
```

Läuft ein Robotik-Stack: nichts beenden, berichten, Ende. Fehlt der Release
oder `k6b.env`, oder gibt es `$SH_PR/k6d` schon (anderer Lauf dieses
Auftrags): berichten, Christopher fragen, ohne seine Antwort nichts starten.

## Schritt 1 – Stand holen, ohne Build

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git status --short && git pull --ff-only && git rev-parse HEAD
git diff --stat 593f095 HEAD -- src/ | tail -3; echo "(leer erwartet)"
head -n 1 docs/handkartierung/AUFTRAG.md
source ~/roboter_worktrees/k6b.env; echo "rc=$?"; echo "$SH_SRC $SH_REL $SH_PR" | sed "s|$HOME|~|g"
mkdir -p "$SH_PR/k6d"
```

Erwartet: `git status` leer, `pull` ohne Fehler, die `diff`-Zeile **leer**
(sonst: nichts starten, berichten, Ende – dann braucht es einen Build), die
Überschrift dieses Auftrags mit „(mit Antrieb, freigegeben am 10.12.2026)“,
`rc=0`, `SH_REL` zeigt auf `k6b-20261208_1826`.

## Schritt 2 – Tests unter Humble

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6b.env; D="$SH_PR/k6d"
cd "$SH_SRC" && env -u CYCLONEDDS_URI ROS_DOMAIN_ID=227 ROS_LOCALHOST_ONLY=1 python3 -m pytest -q -p no:cacheprovider \
  src/robot_navigation/test/test_raumfahrt_ohne_nahbereich_tor.py \
  src/mission_manager/test/test_notaus_beendet_raumfahrt.py \
  src/robot_bringup/test/test_raumfahrt_launch_contract.py \
  src/robot_bringup/test/test_raumfahrt_kollisionsmonitor.py \
  src/robot_bringup/test/test_handkartierung_launch_contract.py \
  tools/kartierung/test_raumfahrt_pruefen.py tools/kartierung/test_raumauftrag.py \
  2>&1 | tail -5 | tee "$D/tests.txt"
```

Erwartet: keine Fehlschläge (in der Cloud unter Jazzy: 686 bestanden,
11 übersprungen; übersprungen sind Werkzeugtests mit eigenem DDS-Verkehr,
die nur auf Wunsch laufen). Schlägt etwas fehl: Ausgabe ganz in den
Bericht, nichts starten, Ende.

## Schritt 3 – Vorbereitung und Freigabe (Nachricht A)

**A:** „Heute fährt Amadeus wieder selbst, diesmal zügiger (bis 12 cm je
Sekunde): zuerst im Labor mit dem NOT-AUS, dann durch die Labortür in
**einen** anderen Raum – Flur oder Wohnzimmer, das entscheidest du gleich –
und zurück ins Labor. Die Küche noch nicht (ihre Tür ist zu eng für den
ersten Versuch). Bitte:
1. Amadeus in die **Mitte des Labors** schieben (dort findet er sich
   eindeutig wieder), Blick in den Raum, rundum mindestens 60 cm frei.
2. Den Weg vom Labor durch die Labortür in den Zielraum und zurück
   freiräumen. Labortür (und Wohnzimmertür) **ganz** öffnen, bis an die
   Wand, und das Türblatt sichern (Keil oder Stopper hinter bzw. unter dem
   Blatt, nicht im Durchgang). Die übrigen Türen am Flur bitte zu. Der Laser
   sieht nur in einer Ebene auf etwa 75 cm Höhe; alles, was niedriger ist
   (Kabel, Kisten, Schuhe, Hocker, Stuhlbeine), sieht Amadeus nicht.
3. Außer dir ist niemand in Labor, Flur und Zielraum, auch kein Tier.
4. Den Not-Halt am Roboter **lösen** (die Radsensoren antworten nur dann).
   Den **Funk-Not-Halt** in die Hand nehmen; hast du ihn nicht, so stehen,
   dass du den Not-Halt am Roboter mit zwei, drei Schritten erreichst.
5. Die App öffnen (Reiter ‚Karte‘), das iPhone mit dem NOT-AUS in der
   anderen Hand. Dich **seitlich** stellen, mindestens einen Meter von
   Amadeus und vom Weg. Amadeus ab jetzt nicht mehr von Hand bewegen.
6. Bitte nur diesen einen Agenten am Jetson laufen lassen.
7. ‚Hinfahren‘ bitte nur, wenn ich dich darum bitte, und je Fahrt nur
   einmal.
Wenn sich Amadeus bewegt, ohne dass du ‚Hinfahren‘ getippt hast, oder nach
dem NOT-AUS weiterfährt: sofort Funk-Not-Halt oder Not-Halt am Roboter,
dann mir ‚Stopp‘ schreiben. Streift er die Türzarge oder etwas anderes, oder
kommt dir sonst etwas komisch vor: NOT-AUS in der App. Bleibt Amadeus
stehen, bevor die Leiste das Ende zeigt (vor, in oder hinter der Tür):
nicht hingehen, nichts wegräumen, die Tür nicht anfassen – NOT-AUS in der
App drücken, gedrückt lassen und mir schreiben; angefasst wird er erst nach
meiner letzten Nachricht. Verliert die App die
Verbindung, fährt Amadeus weiter (so entschieden am 08.12.); dann hilft nur
der Funk-Not-Halt oder der Not-Halt am Roboter.
Wenn du die Fahrten so freigibst, schreib bitte **‚Fahrt freigegeben‘** und
**‚bereit‘**, sobald Amadeus steht.“

Ohne die ausdrückliche Antwort „Fahrt freigegeben“ (oder gleichbedeutend,
etwa „freigegeben“, „ja, fahren“): nichts mit Antrieb starten, einmal
nachfragen; bleibt sie aus, Schritt 8 entfällt (es läuft nichts), berichten,
Ende. Schritt 4 erst, wenn Christopher „Fahrt freigegeben“ **und**
„bereit“ geschrieben hat; fehlt „bereit“, darauf warten.

## Schritt 4 – Start mit Antrieb

Vor einem **wiederholten** Start (nach V oder N) zuerst die Dateien des
vorigen Starts beiseitelegen:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6b.env; D="$SH_PR/k6d"
N=$(ls -d "$D"/start[0-9] 2>/dev/null | wc -l); mkdir "$D/start$((N+1))" && \
  mv "$D"/vor_start.txt "$D"/start.txt "$D"/raumfahrt.log "$D"/raumfahrt.pid "$D"/zustand1*.txt "$D"/ende.txt "$D/start$((N+1))/"; ls "$D/start$((N+1))"
```

Dann (auch beim ersten Start):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6b.env; D="$SH_PR/k6d"
K=wohnung/20261207T140133130753Z-2a35c5c2672e
python3 tools/kartierung/raumfahrt_pruefen.py --vor-start | tee "$D/vor_start.txt"; echo "rc=${PIPESTATUS[0]}"
nohup env --default-signal=INT bash tools/kartierung/start_raumfahrt.sh --steht-still --antrieb \
  --fassung "$K" --log "$D/raumfahrt.log" > "$D/start.txt" 2>&1 < /dev/null &
echo $! > "$D/raumfahrt.pid"; cat "$D/raumfahrt.pid"; sleep 60
sed "s|$HOME|~|g" "$D/start.txt" | tail -n 20
grep -E "\[ERROR\]|Traceback" "$D/raumfahrt.log" | sed -E "s|$HOME|~|g; s/-?[0-9]+\.[0-9]+/#/g" | cut -c1-200 | head -n 10
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --antrieb | tee "$D/zustand1.txt"; echo "rc=${PIPESTATUS[0]}"
echo "StopVorne vorher: $(grep -c 'Robot to stop due to StopVorne' "$D/raumfahrt.log")"
```

Erwartet: `vor_start.txt` endet mit „VOR DEM START: frei“; `start.txt`
zeigt die Vorprüfung mit Antrieb („VOR DEM START: frei“), „Start Raumfahrt
MIT Antrieb …“ und „PID … (ros2 launch).“; keine Fehlerzeile;
`zustand1.txt` enthält „Anfahrverhalten des Antriebs: Beschleunigen 100 ms,
Bremsen 400 ms – wie für Raumfahrten vorgesehen“ und endet mit „BEREIT (mit
Antrieb)“; StopVorne vorher 0 (nur für den Bericht).

- **`start.txt` endet mit „VOR DEM START: NICHT FREI – …“** (etwa Auftrag,
  Terminal, Uhr): Es läuft nichts. Gründe in den Bericht, an Christopher
  **F:** „Heute fährt Amadeus nicht: Die Prüfung vor dem Start war nicht
  frei (Gründe im Bericht). Bitte den Not-Halt am Roboter drücken.“, Ende.
- **„NICHT BEREIT“:** nach 30 s einmal wiederholen (dieselbe Zeile mit
  `zustand1b.txt`). Enthält der erste Grund „kurz warten und noch einmal
  prüfen“ (Abgleich läuft noch, oder ein erster Treffer wartet auf einen
  zweiten): alle 20 s wiederholen (`zustand1c.txt`, `zustand1d.txt` …),
  höchstens 2 Minuten. Dann nach dem **ersten Grund** der letzten Datei:
  - **Er beginnt mit „Wiederfinden:“ und enthält „aufgegeben – Start mit
    einem SIGINT beenden, Amadeus an eine Stelle schieben“:** Die Stelle
    taugt nicht; „Nav2 wartet auf das Wiederfinden“ ist dann die Folge, kein
    eigener Fehler. Schritt 8 ohne Nachricht E, danach **V:** „Amadeus
    findet sich an dieser Stelle nicht eindeutig wieder. Bitte den Not-Halt
    drücken, Amadeus etwas näher an die Mitte des Labors schieben (Blick in
    den Raum), den Not-Halt wieder lösen, zurück an deinen Platz und
    ‚bereit‘ schreiben.“ Nach seinem „bereit“ Schritt 4 wiederholen.
  - **Er nennt die TF des Lasers oder die Karte:** nicht schieben; Gründe in
    den Bericht, Schritt 8, Ende.
  - **„HWT-Prüfung nicht bereit (…)“** (Kreisel-Wächter nach einem Halt
    oder Radsensoren gesperrt; hilft nur ein Neustart) **oder Wiederfinden
    bestätigt, aber ein Knoten nicht aktiv:** Grund wörtlich in den
    Bericht. Beim ersten Mal mit „HWT-Prüfung“ zuerst fragen: „Ist der
    Not-Halt am Roboter gelöst?“ (auf Antwort warten; war er gedrückt: bitte
    lösen lassen). Dann Schritt 8 ohne Nachricht E, dann **N:** „Ich starte
    neu, Amadeus bitte nicht bewegen.“, dann Schritt 4 wiederholen.
  - **Höchstens zwei Neustarts insgesamt.** Danach oder bei jedem anderen
    Grund: Gründe in den Bericht, Schritt 8, Ende.

## Schritt 4b – Zielraum und Fahrziel (Nachricht Z)

Zuerst eine Beobachtung im Hintergrund (sie zeigt, dass während der
Vorbereitung nichts fährt):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6b.env; D="$SH_PR/k6d"
nohup python3 tools/kartierung/raumauftrag.py --beobachten 420 > "$D/ziel_beob.txt" 2>&1 < /dev/null &
echo $! > "$D/ziel_beob.pid"; sleep 10; head -n 1 "$D/ziel_beob.txt"
```

**Z:** „Bereit, Amadeus steht noch. Bitte jetzt in der App (Reiter ‚Karte‘)
den Zielraum vorbereiten – Amadeus fährt dabei nicht; bitte dabei **nicht**
‚Hinfahren‘ tippen:
1. Wähle **Wohnzimmer** oder **Flur**. Das Wohnzimmer nur, wenn seine Tür
   mindestens so breit ist wie die Labortür (78 cm lichte Breite; bitte mit
   dem Zollstock messen und mir schreiben). Für das Wohnzimmer: ‚Raum
   hinzufügen‘, die Fläche neu zeichnen, ‚Wohnzimmer‘ nennen und ‚Nur Fläche
   speichern‘ tippen. Der Flur hat nur eine Tür, ist aber schmal (Regale,
   Jacken); dort kann die Rückfahrt an der Platzprüfung scheitern.
2. Beim gewählten Raum ‚Fahrziel setzen‘ → ‚Auf der Karte wählen‘ und eine
   freie Stelle mit möglichst viel Platz **mitten im Raum** antippen, nicht
   direkt hinter der Tür; die App verlangt mindestens 50 cm Platz ringsum
   (eine ältere App 60 cm). Blickrichtung einstellen, ‚Fahrziel speichern‘,
   warten auf ‚gespeichert‘.
3. Nichts an anderen Räumen ändern, nichts löschen.
Schreib mir, welchen Raum du gewählt hast (beim Wohnzimmer die gemessene
Türbreite) und was die Leiste zeigte.“

Nach seiner Antwort warten, bis die Beobachtung endet (sie läuft 420 s ab
ihrem Start; ist sie schon vorbei, sofort weiter), dann prüfen:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6b.env; D="$SH_PR/k6d"
P=$(cat "$D/ziel_beob.pid"); for i in $(seq 220); do kill -0 "$P" 2>/dev/null || break; sleep 2; done
kill -0 "$P" 2>/dev/null && echo "BEOBACHTUNG LÄUFT NOCH" || echo "Beobachtung beendet"
grep -v "Fahrbefehle je s" "$D/ziel_beob.txt" | tail -n 8
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --antrieb | tee "$D/zustand_ziel.txt"; echo "rc=${PIPESTATUS[0]}"
```

Erwartet in `ziel_beob.txt`: keine Zeile „Mission: läuft“, „Ohne Mission
(ganze Beobachtung): Befehle ≠0 auf /cmd_vel 0, Weg 0,00 m“ (Weg höchstens
0,02 m); sonst X1 bzw. die Regel „Keine unbeobachtete Fahrt“. Kam seine
Antwort erst nach dem Ende der Beobachtung, belegt die Missionszeile in
`zustand_ziel.txt` (unverändert gegenüber `zustand1.txt`) die Zeit danach.

Erwartet in `zustand_ziel.txt`: beim gewählten Raum „Fahrziel da, im
eigenen Raum, Freiraum … m – genug“, die Zeile „Raumfahrt möglich nach: …“
nennt ihn und „Labor“, die Missionszeile wie in `zustand1.txt` (keine
Mission), letzte Zeile „BEREIT (mit Antrieb)“.
- Wohnzimmer mit einer Türbreite unter 78 cm: nicht dorthin; Christopher
  bitten, stattdessen den Flur zu nehmen (Z, Punkt 2), dann prüfen wie im
  nächsten Punkt (`zustand_ziel_b.txt`); das ist der eine zweite Versuch.
- Fehlt das Fahrziel oder ist es zu eng: einmal nachfragen (was zeigte die
  Leiste?), Christopher bitten, es neu zu setzen – findet er im gewählten
  Raum keine Stelle, darf er einmal den anderen Raum nehmen –, dann noch
  einmal prüfen (`zustand_ziel_b.txt`). Klappt es dann nicht: nur Fahrt 1
  (Schritt 5) und das Lösen, danach Schritt 7 ohne Nachricht D, Schritt 8.
- Jeder andere Grund in `zustand_ziel*.txt` (wie in Schritt 4: bei „kurz
  warten und noch einmal prüfen“ alle 20 s, höchstens 2 Minuten): keine
  Fahrt, Schritt 7 ohne Nachricht D, Schritt 8, berichten.
Den Namen des Zielraums im Bericht und in Nachricht C genau so schreiben,
wie er in `zustand_ziel.txt` steht.

## Schritt 5 – Erste Fahrt mit NOT-AUS (Nachrichten B1, B2)

Die Beobachtung im Hintergrund starten (nur lesen; sie endet, sobald eine
laufende Mission endet, und wartet dann noch auf die Nachlauf-Zeile;
ohne Mission nach 600 s):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6b.env; D="$SH_PR/k6d"
echo "StopVorne vor Fahrt 1: $(grep -c 'Robot to stop due to StopVorne' "$D/raumfahrt.log")"
nohup python3 tools/kartierung/raumauftrag.py --beobachten 600 > "$D/fahrt1.txt" 2>&1 < /dev/null &
echo $! > "$D/fahrt1.pid"; sleep 10; head -n 1 "$D/fahrt1.txt"; grep "Fahrbefehle je s" "$D/fahrt1.txt" | tail -n 1
```

Erwartet: „Beobachten (nur lesen) …“, dann die letzte Sekundenzeile mit
`…/0` auf allen vier Themen, „Empfänger /cmd_vel: 1 (base_hardware)“ und
„Odometrie: Weg 0,00 m …“. Fehlt sie: nach 10 s die beiden Befehle `head`
und `grep` noch einmal, kein zweiter Start. Dann:

**B1:** „Danke. **Diese Fahrt ist nur ein Bremstest im Labor: Sie endet mit
deinem NOT-AUS, nicht am Ziel.** Nur wenn er klappt, kommt danach die Fahrt
in den anderen Raum; fährt Amadeus ohne NOT-AUS bis zum Ziel, gibt es heute
keine weitere Fahrt. Bitte nur diese eine Fahrt auslösen und danach nichts
mehr antippen (auch nicht ‚Hinfahren‘), bis ich mich melde:
1. Im Reiter ‚Karte‘ den Raum **Labor** antippen und unter der Karte auf
   ‚Hinfahren‘ tippen, dann bestätigen. Amadeus dreht sich vielleicht erst
   auf der Stelle und fährt dann langsam los.
2. **Sobald er sichtbar geradeaus fährt, etwa 2 Sekunden warten, dann den
   NOT-AUS in der App drücken.** Amadeus muss sofort stehen.
3. **Den NOT-AUS gedrückt lassen**, bis ich mich melde.
Schreib mir, was du gesehen hast, ob er schon geradeaus fuhr, als du
gedrückt hast, was die Leiste unter der Karte zeigte und ob die App
zwischendurch ‚keine Verbindung‘ zeigte.“

Nach seiner Antwort warten, bis die Beobachtung von selbst endet (höchstens
60 s), dann lesen:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6b.env; D="$SH_PR/k6d"
P=$(cat "$D/fahrt1.pid"); for i in $(seq 30); do kill -0 "$P" 2>/dev/null || break; sleep 2; done
kill -0 "$P" 2>/dev/null && echo "BEOBACHTUNG LÄUFT NOCH" || echo "Beobachtung beendet"
grep -v "Fahrbefehle je s" "$D/fahrt1.txt"
grep "Fahrbefehle je s" "$D/fahrt1.txt" | grep -B1 -A1 -m1 "/cmd_vel [0-9]*/[1-9]"
echo "höchstes Tempo: $(grep -o 'jetzt [0-9],[0-9][0-9] m/s' "$D/fahrt1.txt" | sort | tail -n 1)"
echo "StopVorne nach Fahrt 1: $(grep -c 'Robot to stop due to StopVorne' "$D/raumfahrt.log")"
```

(Die erste `grep`-Zeile zeigt alles außer den Sekundenzeilen, die zweite
die Sekundenzeilen um den ersten Befehl ≠0 auf `/cmd_vel`.)

**Zuerst X1:** Trifft der erste Punkt unter „Sonst“ zu (X1), gilt er vor
allem anderen.

**Dann das Tempo:** Lief eine Mission, fuhr Amadeus laut Christopher vor
dem NOT-AUS schon geradeaus, und ist das höchste Tempo trotzdem höchstens
0,05 m/s (Kriechtempo wie in K-6c, obwohl `zustand1.txt` 100 ms
bestätigt): das Lösen wie unten (Beobachtung `nach_loesen`, B2), dann keine
weitere Fahrt, Schritt 7 ohne Nachricht D, Schritt 8, berichten. Drehte er
beim NOT-AUS laut Christopher noch auf der Stelle, gilt „NOT-AUS zu früh“
(unten); über das Tempo entscheidet dann die Wiederholung. Kam die Fahrt
gar nicht zustande, gilt der letzte Punkt unter „Sonst“.

**Weiter zu B2 nur, wenn alles zutrifft:**
- „Beobachtung beendet“;
- „Mission: läuft (running)“, dann Sekundenzeilen mit Befehlen ungleich
  null auf allen vier Themen und „Empfänger /cmd_vel: 1 (base_hardware)“;
- „NOT-AUS: AKTIV (Halt)“, dann „NOT-AUS: Amadeus steht laut Odometrie nach
  … s; Nachlauf … m, …° (beim NOT-AUS … m/s, Weg bis dahin … m)“ mit
  **höchstens 1,5 s, Nachlauf höchstens 0,10 m und beim NOT-AUS mindestens
  0,08 m/s**;
- „Mission: abgebrochen (canceled)“ mit „NOT-AUS: Raumfahrt beendet.“ und
  „ERGEBNIS: Mission abgebrochen – NOT-AUS: Raumfahrt beendet.“;
- „Vor der Mission: Befehle ≠0 auf /cmd_vel 0, Weg 0,00 m“ (Weg höchstens
  0,02 m);
- StopVorne nach Fahrt 1 gleich dem Wert vor Fahrt 1; die App zeigte nie
  „keine Verbindung“.

Sonst:
- „NOCH NICHT“, Nachlauf über 0,15 m, „Nachlauf unbekannt“, Bewegung vor
  der Mission (Zeile „Vor der Mission: …“ wie bei X1), oder „BEOBACHTUNG
  LÄUFT NOCH“ mit „Mission: läuft (running)“ als letzter Missionszeile:
  **X1**, Schritt 8.
- **NOT-AUS zu früh** (beim NOT-AUS unter 0,08 m/s, etwa während Amadeus
  noch auf der Stelle drehte; „stand schon … kein Nachlauf“), sonst alles
  wie oben: das Lösen wie unten (Beobachtung `nach_loesen`, B2, Prüfung,
  `zustand2.txt`), dann **einmal** die erste Fahrt wiederholen: denselben
  Schritt 5 von vorn, alle Dateien mit angehängtem `b` (`fahrt1b.txt`,
  `fahrt1b.pid`, `nach_loesen_b.txt`, `nach_loesen_b.pid`,
  `zustand2b.txt`), Nachricht B1 mit dem Zusatz „Diesmal bitte erst
  drücken, wenn er schon geradeaus fährt.“ Ist es wieder zu früh: keine
  weitere Fahrt (nächster Punkt).
- Kein NOT-AUS während der Fahrt („Nachlauf offen“, die Mission endete
  „erfolgreich“ oder „fehlgeschlagen“), Nachlauf zwischen 0,10 und 0,15 m
  oder Stillstand nach mehr als 1,5 s, eine neue StopVorne-Zeile, „keine
  Verbindung“ (ohne laufende Mission), ein zweites Mal zu früh, oder
  „BEOBACHTUNG LÄUFT NOCH“ ohne laufende Mission bzw. eine Zeile
  „mission_manager lehnt ab: …“ (die Fahrt kam nicht zustande; Christopher
  fragen, was die Leiste zeigte): **keine weitere Fahrt** – Schritt 7 ohne
  Nachricht D, dann Schritt 8, berichten. (Den NOT-AUS lässt Christopher
  gedrückt.)
- Das höchste Tempo (erwartet etwa 0,08 bis 0,12 m/s) kommt in den
  Bericht (Frage 1).

Zum Lösen des NOT-AUS erst eine neue Beobachtung starten (die vorige ist
beendet):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6b.env; D="$SH_PR/k6d"
nohup python3 tools/kartierung/raumauftrag.py --beobachten 180 > "$D/nach_loesen.txt" 2>&1 < /dev/null &
echo $! > "$D/nach_loesen.pid"; sleep 10; head -n 1 "$D/nach_loesen.txt"; grep "Fahrbefehle je s" "$D/nach_loesen.txt" | tail -n 1
```

**B2:** „Danke, Amadeus hat angehalten. Jetzt bitte den NOT-AUS lösen
(zweimal tippen, Rückfrage bestätigen). Amadeus darf dabei **nicht**
losfahren. Fährt er los: sofort Funk-Not-Halt oder Not-Halt am Roboter.
Schreib mir, ob er stehen blieb.“

Nach seiner Antwort warten, bis die Beobachtung endet (sie läuft 180 s ab
ihrem Start):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6b.env; D="$SH_PR/k6d"
P=$(cat "$D/nach_loesen.pid"); for i in $(seq 100); do kill -0 "$P" 2>/dev/null || break; sleep 2; done
kill -0 "$P" 2>/dev/null && echo "BEOBACHTUNG LÄUFT NOCH" || echo "Beobachtung beendet"
grep -v "Fahrbefehle je s" "$D/nach_loesen.txt"
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --antrieb | tee "$D/zustand2.txt"; echo "rc=${PIPESTATUS[0]}"
echo "StopVorne: $(grep -c 'Robot to stop due to StopVorne' "$D/raumfahrt.log")"
```

Erwartet in `nach_loesen.txt`: „NOT-AUS: AKTIV (Halt)“, dann „NOT-AUS:
frei“; die Missionszeile bleibt „Mission: abgebrochen (canceled) … NOT-AUS:
Raumfahrt beendet.“ (kein „Mission: läuft“); „Ohne Mission (ganze
Beobachtung): Befehle ≠0 auf /cmd_vel 0, Weg 0,00 m“ (Weg höchstens
0,02 m); letzte Zeile „ZEIT ABGELAUFEN nach 180 s: keine laufende Mission
beendet (Rückgabe 3)“ – hier ist Rückgabe 3 richtig. `zustand2.txt` endet
mit „BEREIT (mit Antrieb)“.
Fährt Amadeus nach dem Lösen los (Zeile „Ohne Mission …“ wie bei X1, ein
„Mission: läuft“, oder Christopher sagt es): **X1**, Schritt 8. Fehlt
„NOT-AUS: frei“ (das Lösen fiel nicht in die Beobachtung) oder ist
`zustand2.txt` nicht BEREIT: keine weitere Fahrt, Schritt 7 ohne Nachricht
D, dann Schritt 8, berichten.

## Schritt 6 – Fahrt in den anderen Raum (Nachricht C)

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6b.env; D="$SH_PR/k6d"
echo "StopVorne vor Fahrt 2: $(grep -c 'Robot to stop due to StopVorne' "$D/raumfahrt.log")"
nohup python3 tools/kartierung/raumauftrag.py --beobachten 900 > "$D/fahrt2.txt" 2>&1 < /dev/null &
echo $! > "$D/fahrt2.pid"; sleep 10; head -n 1 "$D/fahrt2.txt"; grep "Fahrbefehle je s" "$D/fahrt2.txt" | tail -n 1
```

Erwartet wie in Schritt 5 (alle `…/0`, „Empfänger /cmd_vel: 1
(base_hardware)“, Weg 0,00 m). Dann:

**C:** „Danke, der NOT-AUS hat gewirkt. Jetzt die Fahrt in den anderen
Raum: Raum **‹ZIELRAUM›** antippen → ‚Hinfahren‘ → bestätigen – nur
**einmal**; danach nichts mehr tippen außer dem NOT-AUS, bis ich mich
melde, auch nicht, wenn die Fahrt scheitert. Amadeus dreht sich zuerst zur
Tür und fährt dann durch die Labortür (beim Wohnzimmer auch durch die
Wohnzimmertür) dorthin. Bitte **mindestens einen Meter Abstand zu ihm und zu
seinem Weg halten, nie zwischen ihm und der Tür oder dem Fahrziel, nie in
der Tür.** Durch eine Tür folgst du ihm erst, wenn er ganz hindurch und
mindestens einen Meter weiter ist; hast du den Funk-Not-Halt nicht, bleib so
nah, dass du den Not-Halt am Roboter in zwei, drei Schritten erreichst. Auf
die Türzargen achten: Streift er eine, sofort NOT-AUS. Bleibt er stehen,
bevor die Leiste das Ende zeigt: nicht hingehen, NOT-AUS drücken, gedrückt
lassen, mir schreiben. Auch nach der Ankunft nicht vor ihn treten. Schreib
mir erst, wenn die Leiste das Ende zeigt: was sie zeigt, ob er irgendwo
angestoßen ist, wo er unterwegs kurz angehalten hat, ob er dort steht, wo
du das Fahrziel gesetzt hast, ob du den Funk-Not-Halt in der Hand hattest
und ob die App zwischendurch ‚keine Verbindung‘ zeigte.“ (‹ZIELRAUM› = der
Name aus `zustand_ziel.txt`.)

Nach seiner Antwort warten und lesen:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6b.env; D="$SH_PR/k6d"
P=$(cat "$D/fahrt2.pid"); for i in $(seq 30); do kill -0 "$P" 2>/dev/null || break; sleep 2; done
kill -0 "$P" 2>/dev/null && echo "BEOBACHTUNG LÄUFT NOCH" || echo "Beobachtung beendet"
grep -v "Fahrbefehle je s" "$D/fahrt2.txt"
echo "höchstes Tempo: $(grep -o 'jetzt [0-9],[0-9][0-9] m/s' "$D/fahrt2.txt" | sort | tail -n 1)"
echo "StopVorne nach Fahrt 2: $(grep -c 'Robot to stop due to StopVorne' "$D/raumfahrt.log")"
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --antrieb | tee "$D/zustand_dort.txt"; echo "rc=${PIPESTATUS[0]}"
```

**Schrieb Christopher vor dem Ende der Fahrt** („BEOBACHTUNG LÄUFT NOCH“
mit „Mission: läuft (running)“ als letzter Missionszeile) und meldet weder
das Ende noch eine Berührung oder Gefahr: **W** senden, nach seiner Antwort
den Leseblock oben ganz wiederholen (er wartet je bis 60 s und schreibt
`zustand_dort.txt` neu), bis er „Beobachtung beendet“ zeigt, höchstens bis
900 s nach dem Start der Beobachtung; erst dann bewerten.

Erwartet: „Mission: läuft (running)“; „Noch … m bis zum Raumziel“ wird
kleiner; dann „ERGEBNIS: Mission erfolgreich beendet – Raumziel erreicht.“
(Rückgabe 0); „Vor der Mission: Befehle ≠0 auf /cmd_vel 0, Weg 0,00 m“;
„Odometrie gesamt: Weg …“ mindestens etwa so groß wie der erste
Restabstand; Christopher meldet keine Berührung; die App zeigte nie
„keine Verbindung“. Ein neuer StopVorne-Halt an der Tür bei einer sonst
erfolgreichen Fahrt ist berichtenswert, aber kein Abbruch (Christopher
sagt, wo er hielt); einer ohne Mission oder vor Amadeus durch Christopher:
nachfragen, berichten. `zustand_dort.txt`: „BEREIT (mit Antrieb)“; sind „Startplatz zu
eng (…)“ oder „Laserpunkte im Drehbereich“ die einzigen Gründe, ist das am
Ziel möglich (Nav2 hält bis 0,15 m daneben) – dann keine Rückfahrt (Schritt
6b entfällt), Schritt 7.

Sonst:
- **Berührung** (laut Christopher, auch vor dem Ende der Fahrt): das Lesen
  entfällt; meldet er, dass Amadeus noch fährt: **X1**; sonst ohne weitere
  Nachricht sofort Schritt 8 (SIGINT-Block), dann E. Das geht allen anderen
  Punkten vor.
- „ZEIT ABGELAUFEN … die Mission läuft weiter“ (nach W und dem ganzen
  Warten): **X2**, Schritt 8.
- Läuft laut Beobachtung noch eine Mission, obwohl Christopher den NOT-AUS
  gedrückt hat: **X1**, Schritt 8. (Ein gedrückter NOT-AUS mit beendeter
  Mission – „abgebrochen“ – gehört zum nächsten Punkt.)
- Fahrt endet anders („fehlgeschlagen“, „abgebrochen“), Kriechtempo oder
  „keine Verbindung“: nicht wiederholen, keine Rückfahrt, Schritt 7,
  berichten (wo er stehen blieb – vor, in oder hinter der Tür – laut
  Christopher).
- „BEOBACHTUNG LÄUFT NOCH“ ohne laufende Mission oder „mission_manager lehnt
  ab: …“ (die Fahrt kam nicht zustande): Christopher fragen, was die Leiste
  zeigte, nicht wiederholen, Schritt 7 ohne Nachricht D, dann Schritt 8.
- Zeigt „Vor der Mission: …“ Bewegung wie bei X1: X1, Schritt 8.

## Schritt 6b – Rückfahrt ins Labor (Nachricht R)

Nur nach einer erfolgreichen Fahrt 2 ohne Berührung, ohne „keine
Verbindung“ und mit `zustand_dort.txt` BEREIT:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6b.env; D="$SH_PR/k6d"
echo "StopVorne vor Fahrt 3: $(grep -c 'Robot to stop due to StopVorne' "$D/raumfahrt.log")"
nohup python3 tools/kartierung/raumauftrag.py --beobachten 900 > "$D/fahrt3.txt" 2>&1 < /dev/null &
echo $! > "$D/fahrt3.pid"; sleep 10; head -n 1 "$D/fahrt3.txt"; grep "Fahrbefehle je s" "$D/fahrt3.txt" | tail -n 1
```

**R:** „Danke! Jetzt bitte zurück. Amadeus dreht sich zuerst zur Tür und
fährt dann zur Labortür (vom Wohnzimmer zuerst durch die Wohnzimmertür und
den Flur). **Bevor du tippst:** stell dich so, dass du nirgends auf diesem
Weg stehst, mindestens einen Meter daneben; ist dafür kein Platz (etwa im
Flur), geh zuerst ins Labor und stell dich dort seitlich, mindestens einen
Meter von der Tür – vorausgehen bitte nur mit dem Funk-Not-Halt in der
Hand; ohne ihn und ohne Platz neben dem Weg: nicht tippen, mir schreiben
(dann keine Rückfahrt). Nie in einer Tür. Dann Raum **Labor** antippen → ‚Hinfahren‘ → bestätigen – nur
**einmal**, danach nichts mehr tippen außer dem NOT-AUS, bis ich mich
melde. Streift er etwas: NOT-AUS. Bleibt er vor dem Ende stehen: nicht
hingehen, NOT-AUS drücken, gedrückt lassen, mir schreiben. Schreib mir,
wenn die Leiste das Ende zeigt: was sie zeigt, ob er angestoßen ist, wo er
unterwegs kurz angehalten hat und ob die App zwischendurch ‚keine
Verbindung‘ zeigte.“

Danach lesen wie in Schritt 6 (mit `fahrt3.pid`, `fahrt3.txt`, „StopVorne
nach Fahrt 3“; die Zustandsprüfung entfällt hier, sie kommt in Schritt 7).
Erwartet, W und Abbruch wie in Schritt 6.

## Schritt 7 – Zustand nach den Fahrten (Nachricht D)

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6b.env; D="$SH_PR/k6d"
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --antrieb | tee "$D/zustand3.txt"; echo "rc=${PIPESTATUS[0]}"
echo "StopVorne: $(grep -c 'Robot to stop due to StopVorne' "$D/raumfahrt.log")"
echo "ERROR: $(grep -c '\[ERROR\]' "$D/raumfahrt.log")  Traceback: $(grep -c Traceback "$D/raumfahrt.log")"
```

Erwartet: `zustand3.txt` endet mit „BEREIT (mit Antrieb)“. Nach einer
gelungenen Ankunft können „Startplatz zu eng (…)“ oder „Laserpunkte im
Drehbereich“ die einzigen Gründe sein (Nav2 hält bis 0,15 m neben dem
Ziel). Das ist kein Fehler und kein Grund für einen Neustart, nur
berichten. Jeder andere Grund (HWT-Prüfung, Fahrbefehle, Kollisionsmonitor,
NOT-AUS, Wiederfinden, Nav2) gehört als Abweichung in den Bericht – außer
„NOT-AUS aktiv“ im Weg „keine weitere Fahrt“ (dort ist der NOT-AUS
absichtlich gedrückt). StopVorne: bewertet sind nur die Zählungen vor und
nach jeder Fahrt (Regel „StopVorne zählen“); dieser Wert nur in den Bericht.

Nur nach einer gelungenen letzten Fahrt (2 oder 3):

**D:** „Danke! Bitte tipp in der App noch einmal auf den Raum, in dem
Amadeus jetzt steht: Zeigt die Leiste ‚Amadeus steht schon am Fahrziel‘?
(Nur ansehen, nicht ‚Hinfahren‘ tippen.)“

## Schritt 8 – Ende (Nachricht E)

**Nach X1, X2 oder „Stopp“: sofort den zweiten Block (SIGINT), den ersten
weglassen.** Beim regulären Ende (nach Schritt 7) erst lesen, ob noch eine
Mission läuft (nur für den Bericht; das SIGINT kommt in jedem Fall):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6b.env; D="$SH_PR/k6d"
L=""; for f in ziel_beob fahrt1 fahrt1b nach_loesen nach_loesen_b fahrt2 fahrt3; do [ -f "$D/$f.pid" ] && kill -0 "$(cat "$D/$f.pid")" 2>/dev/null && L="$f"; done
if [ -n "$L" ]; then echo "Beobachtung $L läuft noch"; tail -n 3 "$D/$L.txt"
else python3 tools/kartierung/raumauftrag.py --beobachten 5 > "$D/ende_mission.txt" 2>&1; tail -n 3 "$D/ende_mission.txt"; fi
```

Läuft noch eine Beobachtung, liest dieser Block nur deren Datei (höchstens
eine Beobachtung zugleich); sie endet von selbst nach ihrer Dauer, auch
nach dem SIGINT; kein Signal an sie. Dann:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6b.env; D="$SH_PR/k6d"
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
bleibt etwas übrig: berichten. (Ist „PID … ist nicht der Start“, läuft kein
Start; dann nur `--laeuft`.)

**E:** „Fertig, danke. Bitte jetzt den Not-Halt am Roboter drücken. Die
Fahrziele bleiben gespeichert.“

## Bericht

Datei `~/handkartierung_bericht_k6d.md`, ohne Kartenbilder, Scans,
Koordinaten und Adressen, Pfade mit `~`:

1. Stand (HEAD), Schritte 0 bis 2, `tests.txt`, die Überschrift von
   `AUFTRAG.md`.
2. **Christophers Freigabe wörtlich mit Datum und Uhrzeit**, seine Antworten
   auf alle Nachrichten (A, Z, B1, B2, C, R, D, V, W) wörtlich, jede Meldung außer
   der Reihe; welche Nachrichten N, F, X1, X2 gesendet wurden und warum.
3. `vor_start.txt`, die letzten Zeilen von `start.txt`, Fehlerzeilen,
   **`zustand1*.txt`, `zustand_ziel*.txt`, `zustand2*.txt`,
   `zustand_dort.txt`, `zustand3.txt` ganz**; bei Neustarts
   je Start die Dateien aus `start1`, `start2`.
4. **`fahrt1.txt` (und `fahrt1b.txt`), `nach_loesen*.txt`, `fahrt2.txt`,
   `fahrt3.txt` ganz**; der Nachlauf (Zeit, Weg, Drehung, Tempo beim
   NOT-AUS), Weg, Dauer und typisches Tempo („jetzt … m/s“ bei
   Geradeausfahrt) je Fahrt, die Zeilen „Vor der Mission“/„Ohne Mission“;
   StopVorne vorher und nach jeder Zählung; `ende_mission.txt`, `ende.txt`;
   der Zielraum (beim Wohnzimmer die gemessene Türbreite), laut Christopher
   jede Berührung, jeder kurze Halt und ob er bei Fahrt 2 und 3 den
   Funk-Not-Halt in der Hand hatte; `ziel_beob.txt` (letzte Zeilen).
5. Schritt 7 (ERROR, Traceback) und Schritt 8: SIGINT-Zeile, `--laeuft`,
   SIGTERM/SIGKILL, Traceback, ERROR.
6. Antworten auf die vier Fragen des Auftrags, je mit Beleg; alles, was
   nicht lief oder abwich.

## Ende

Kein Commit, kein Push. Bericht an Christopher.

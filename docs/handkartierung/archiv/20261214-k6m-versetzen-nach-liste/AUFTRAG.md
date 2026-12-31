# Aktueller Auftrag der Handkartierung: K-6m – Versetzen nach fester Liste mit Wiederfinden `suchen` und `bewegung_scharf` – ausgeführt am 14.12.2026, archiviert

**Festgehalten am 14.12.2026.** Er wird aktiv, sobald Christopher ihn
übergibt. Er läuft auf dem **Jetson**, **ohne Antrieb**: Der Start läuft nie
mit `--antrieb`, `base_hardware` läuft nie, niemand nimmt `/cmd_vel` ab.
**Amadeus fährt nicht.** Bewegt wird er nur von Christopher, von Hand: leicht
angehoben und auf den Stützrädern geschoben oder getragen. **Kein neuer
Build:** Der Code ist seit dem Build von K-6l (`da15e53`, Release
`k6l-20261213_1930`, `k6l.env`) unverändert; Schritt 1 prüft das.

**Warum es ihn gibt:**
1. **K-6l hat das Versetzen kaum gemessen** (Archiv
   [archiv/20261213-k6l-wiederfinden-ohne-antrieb/](archiv/20261213-k6l-wiederfinden-ohne-antrieb/)):
   Christopher wusste nicht, was er tun sollte; bewegt wurde Amadeus nur mit
   Drehen auf der Stelle. Gerades Schieben und Tragen in einen anderen Raum
   (der Fall aus K-6j) sind nicht gemessen. Diesmal führt der Agent
   Christopher **Handgriff für Handgriff** durch eine feste Liste.
2. **`bewegung_scharf` kommt an den Roboter, ohne Antrieb.** Die verlangte
   Nachrechnung an echten Missionen ist bestanden (K-6l: bei befohlener
   Fahrt nie ausgelöst; STATUS, Block 13.12.2026). Mit dem Zusatz entzieht
   der Wächter die Freigabe, sobald Amadeus ohne Fahrbefehl gedreht wird,
   und sucht im Stand neu (Stufe `suchen`). Gerades Schieben ohne Drehen
   bemerkt der Zusatz nicht; das muss die Lageprüfung leisten.

**Versetzen bei laufendem Start ist hier der Zweck der Messung.** Ohne
Antrieb kann Amadeus mit einer falschen Lage nicht fahren. Für jeden Start
mit Antrieb gilt unverändert: Amadeus bei laufendem Start nicht von Hand
versetzen, außer bei „braucht Hilfe“ in einem Stand mit `suchen` (AGENTS.md,
KONZEPT 10.17). Dieser Auftrag ändert daran nichts.

**Fragen dieses Auftrags** (beantworten die Werkzeuge mit Zahlen; je
Handgriff H1 bis H5):
1. Entzog der Wächter die Freigabe (Zeile „Wiederfinden: Freigabe entzogen“)
   und wie lange nach dem Beginn des Handgriffs?
2. Gab es einen Suchauftrag, wurde Amadeus wiedergefunden („Wiederfinden:
   Standort wiedergefunden“) oder brauchte er Hilfe, und wie lange dauerte
   es?
3. Stimmte der Punkt in der App danach (Christophers Antwort „ja“/„nein“)?
4. Beim geraden Schieben (H2) und beim Tragen (H3): Bemerkte es die
   Lageprüfung (widerlegte Proben, Verlust) oder blieb die Freigabe?
5. Rechenzeit der Lageprüfung am Roboter (Median, höchstens).

| | |
|---|---|
| Plan | [KONZEPT.md](KONZEPT.md) Stufe K-6 (Abschnitte 2.24, 10.13, 10.14, 10.17, 10.20); [STATUS.md](STATUS.md) Reihenfolge am Roboter (`suchen`, dann `bewegung_scharf`, beide zuerst ohne Antrieb); MASTERPLAN §11 |
| Istbasis | Branch `claude/blissful-pasteur-s1eivj`, mindestens der Commit, der diesen Auftrag enthält; unter `src/` und in den Werkzeugen (`tools/kartierung/*.py`, `*.sh`) unverändert seit `da15e53` (Schritt 1 prüft das). Am Jetson: Release `k6l-20261213_1930` mit `~/roboter_worktrees/k6l.env` aus K-6l; Karte `wohnung/20261207T140133130753Z-2a35c5c2672e` |
| Erwartetes Ergebnis | Bericht `~/handkartierung_bericht_k6m.md` mit den Zahlen je Handgriff und den Antworten auf die Fragen 1 bis 5 |
| Nicht-Ziele | kein `--antrieb`, kein `base_hardware`, keine Fahrt, kein Build, kein `colcon`; nur Stufe `suchen` mit `--bewegung-scharf`, kein `--heck-bestaetigt`, kein `--freikommen`; keine Änderung an Code, Parametern, env-Dateien, vorhandenen Dateien der Releases, Räumen oder Fahrzielen; kein `ros2 topic pub`, kein `ros2 topic echo`, kein `ros2 param set`, kein `ros2 action send_goal`, kein `ros2 bag`; die Aufzeichnung nie öffnen, kopieren, anzeigen, ändern oder löschen (nur `auswerten`); keine Bewertung „bestanden“ |
| Rückfall | Neu am Jetson nur der Ordner `$SH_PR/k6m/` im Prüfordner von `k6l.env` (darin die neue Aufzeichnung) und der Bericht; löschen genügt |
| Bereich und Freigabe | **Ohne Aktoren** (LAB-1 §3, rein lesender Vorlauf): Der Not-Halt am Roboter ist gelöst, damit die Radsensoren antworten; kein Prozess steuert den Antrieb (Start ohne `--antrieb`, es läuft nur der Leser der Radsensoren). Keine Fahrfreigabe, keine Fahrt. Amadeus bewegt nur Christopher von Hand, nach der Liste in Schritt 4 |

## Regeln

- **Nur die Befehle unten.** `start_raumfahrt.sh` nur wie in Schritt 3, nie
  mit `--antrieb`. Kein `ros2 topic pub`, kein `ros2 topic echo`, kein
  `ros2 param set`, kein `ros2 action send_goal`, kein `ros2 bag`, kein
  `raumauftrag.py --raum` und kein `--abbrechen`, kein App-Betrieb, kein
  `systemctl start/stop`, kein `colcon`.
- **Alle Blöcke** mit einem Zeitlimit von 600000 ms ausführen. **Jeder Block
  läuft in einer neuen Shell** und beginnt so, wie er abgedruckt ist (`cd`,
  `source …env`, `D=…`); nichts weglassen.
- Keine eigene Code- oder Parameteränderung, kein Commit, kein Push.
- **Keine Kartenbilder, Scans, Koordinaten, Adressen im Chat oder im
  Bericht.** Raumnamen, Zustände, Zeiten, Abstände und Zählwerte dürfen
  hinein. Die Aufzeichnung (`aufz/`) wird nie geöffnet, kopiert oder
  angezeigt; aus ihr kommt nur, was `auswerten` ausgibt. Die Datei
  `messung.json` bleibt am Jetson und kommt nicht in den Bericht.
- **Keine Auswertung, solange der Start läuft** (die Rechenzeit der
  Lageprüfung ist ein Messwert); die Aufzeichnung erst auswerten, wenn sie
  beendet ist.
- **Signale nur als genau ein SIGINT an den geprüften Start** (Schritt 5;
  bei einem Neustart in Schritt 3 an den jeweiligen Start). Kein `pkill -f`,
  kein `killall`, kein `kill -9`, nie an die Prozessgruppe, kein Signal an
  Aufzeichnung, Beobachtung oder Auswertung (sie enden von selbst).
- **Am Roboter läuft nur dieser eine Agent.** Taucht ein anderer Start, ein
  anderer Agent oder eine fremde Datei im eigenen Prüfordner auf: nichts
  beenden, nichts starten, Christopher fragen, die Antwort in den Bericht.
- **Nachrichten an Christopher** nur die dieses Auftrags (A, H1 bis H5, P,
  HILFE, V, N, F, M, X, E und die Ende-Nachricht), im Wortlaut, dazu
  Rückfragen in den Fällen dieser Regeln. **Jede Nachricht von Christopher**
  wörtlich in den Bericht, mit der Uhrzeit, zu der der Agent sie liest
  (`date +%T`).
- **Ohne Antrieb heißt ohne Antrieb:** Zeigt ein Werkzeug `base_hardware` im
  Netz oder einen Empfänger von `/cmd_vel` (außer dem mitlesenden
  Aufzeichner), oder meldet Christopher, dass sich ein Rad von selbst dreht:
  sofort **X**, dann Schritt 5.
- **„NICHT BEREIT“ während der Handgriffe ist erwartet** (Amadeus ist
  versetzt, der Wächter sucht) und kein Abbruch.
- **Tippt Christopher doch „Hinfahren“:** kein Abbruch (ohne Antrieb fährt
  nichts); in den Bericht.

## Schritt 0 – Bestand

```bash
date -Iseconds
cd ~/roboter_worktrees/selbstheilung-v2
python3 tools/kartierung/roboterknoten.py; echo "exit=$?"
ls -d ~/.local/share/amadeus/releases/k6l-20261213_1930 ~/roboter_worktrees/k6l.env 2>&1 | sed "s|$HOME|~|g"
(source ~/roboter_worktrees/k6l.env; [ -e "$SH_PR/k6m" ] && echo "GIBT ES SCHON: k6m" || echo "k6m frei")
df -B1G --output=avail ~ | tail -n 1; free -m | sed -n 2p
git status --short
```

Erwartet: „Keine Amadeus-Knoten aktiv.“ (exit=0); beide Pfade aus `ls`
vorhanden; „k6m frei“; mindestens **5** GB frei; `git status` gibt nichts
aus.

- Läuft ein Robotik-Stack: nichts beenden, berichten, Ende.
- Fehlt das Release oder `k6l.env`, steht „GIBT ES SCHON: k6m“ da (anderer
  Lauf dieses Auftrags) oder zeigt `git status` etwas: berichten,
  Christopher fragen, ohne seine Antwort nichts starten.
- Weniger als 5 GB frei: berichten, Ende.

## Schritt 1 – Stand holen

**Woher dieser Auftrag gelesen wird:** Bis zum `git pull` liegt in der
Arbeitskopie ein älterer Stand. Darum diesen Auftrag zuerst aus dem geholten
Stand lesen, ohne die Arbeitskopie zu ändern:

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git fetch origin claude/blissful-pasteur-s1eivj && git show origin/claude/blissful-pasteur-s1eivj:docs/handkartierung/AUFTRAG.md > /tmp/auftrag_k6m.md && head -n 1 /tmp/auftrag_k6m.md
```

Erwartet: die Überschrift dieses Auftrags (K-6m). Scheitert `git fetch` an
der Namensauflösung (wie in K-6l), den Block einmal nach 30 s wiederholen;
dann weiter mit dem nächsten Block. Dann:

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git status --short && git pull --ff-only && git rev-parse HEAD
head -n 1 docs/handkartierung/AUFTRAG.md
echo "src und Werkzeuge seit da15e53: $(git diff --stat da15e53 HEAD -- src/ 'tools/kartierung/*.py' 'tools/kartierung/*.sh' | wc -l) Zeilen"
grep -cF "UNBIDDEN_DETECTED_LOG = 'Bewegung ohne Befehl erkannt (Zusatz bewegung_scharf)'" src/robot_navigation/robot_navigation/localization_guard.py
grep -cF "UNBIDDEN_LOSS_REASON = 'Amadeus wurde ohne Fahrbefehl bewegt: Standort verloren'" src/robot_navigation/robot_navigation/localization_guard.py
grep -cF "RELOCALIZATION_ORDER_LOG = 'Wiederfinden: Suchauftrag'" src/robot_navigation/robot_navigation/localization_guard.py
grep -cF 'echo "Wiederfinden: Zusatz bewegung_scharf (wiederfinden_bewegung_scharf:=true) – Bewegung"' tools/kartierung/start_raumfahrt.sh
```

Erwartet: `git status` leer, `pull` ohne Fehler, die Überschrift dieses
Auftrags, „src und Werkzeuge seit da15e53: 0 Zeilen“ (dann passt der Build
von K-6l zu diesem Stand) und viermal `1`. Jede Abweichung: nichts starten,
berichten, Ende.

## Schritt 2 – Vorbereitung bei Christopher (Nachricht A)

**A:** „Heute fährt Amadeus nicht, der Antrieb bleibt aus. Wir prüfen, ob er
merkt, dass du ihn versetzt, und ob er sich danach selbst wiederfindet. Ich
sage dir jeden Handgriff einzeln; du machst nur, was ich schreibe. Jetzt
bitte:
1. Amadeus in die Mitte des Labors schieben, Blick in den Raum, rundum
   mindestens 60 cm frei.
2. Den Not-Halt am Roboter lösen (die Radsensoren antworten nur dann; kein
   Programm steuert den Antrieb).
3. Mindestens einen Meter zur Seite gehen, nicht direkt vor oder hinter
   Amadeus, und ihn nicht berühren, bis ich dir den ersten Handgriff
   schreibe. Der Start dauert einige Minuten.
4. Die App öffnen (Reiter ‚Karte‘); ‚Hinfahren‘ heute bitte nicht tippen.
5. Bitte nur diesen einen Agenten am Jetson laufen lassen.
Schreib ‚bereit‘, wenn Amadeus steht.“

Schritt 3 erst nach „bereit“.

## Schritt 3 – Start ohne Antrieb mit `--wiederfinden suchen --bewegung-scharf`

Vor einem **wiederholten** Start (nach V oder N) zuerst die Dateien des
vorigen Starts beiseitelegen:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6l.env; D="$SH_PR/k6m"
N=$(ls -d "$D"/start[0-9] 2>/dev/null | wc -l); mkdir "$D/start$((N+1))" && \
  mv "$D"/vor_start.txt "$D"/start.txt "$D"/raumfahrt.log "$D"/raumfahrt.pid "$D"/zustand1*.txt "$D"/ende.txt "$D/start$((N+1))/" 2>/dev/null; ls "$D/start$((N+1))"
```

Dann (auch beim ersten Start):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6l.env; D="$SH_PR/k6m"; mkdir -p "$D"
K=wohnung/20261207T140133130753Z-2a35c5c2672e
python3 tools/kartierung/raumfahrt_pruefen.py --vor-start --wiederfinden suchen --bewegung-scharf | tee "$D/vor_start.txt"; echo "rc=${PIPESTATUS[0]}"
nohup env --default-signal=INT bash tools/kartierung/start_raumfahrt.sh --steht-still --wiederfinden suchen --bewegung-scharf \
  --fassung "$K" --log "$D/raumfahrt.log" > "$D/start.txt" 2>&1 < /dev/null &
echo $! > "$D/raumfahrt.pid"; cat "$D/raumfahrt.pid"; sleep 60
sed "s|$HOME|~|g" "$D/start.txt" | tail -n 20
grep -E "\[ERROR\]|Traceback" "$D/raumfahrt.log" | sed -E "s|$HOME|~|g; s/-?[0-9]+\.[0-9]+/#/g" | cut -c1-200 | head -n 10
echo "Meldung Stufe suchen: $(grep -c 'Wiederfinden: Stufe suchen – wie pruefen' "$D/raumfahrt.log")"
echo "Meldung bewegung_scharf: $(grep -c 'Wiederfinden: Zusatz bewegung_scharf – Bewegung ohne Fahrbefehl' "$D/raumfahrt.log")"
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --ohne-antrieb --wiederfinden suchen --bewegung-scharf | tee "$D/zustand1.txt"; echo "rc=${PIPESTATUS[0]}"
```

Erwartet:
- `vor_start.txt`: eine Zeile „Wiederfinden: verlangt Zusatz bewegung_scharf
  (…)“; „Geladene Umgebung gegen diesen Stand: gleich …“ nennt auch
  „Wächter“, „Lageprüfung“ und „Wiederfinden-Ablauf“; keine Zeile „ANDERS
  als in diesem Stand: …“; die letzte Zeile ist „VOR DEM START: frei“.
- `start.txt`: „Start Raumfahrt OHNE Antrieb (niemand nimmt /cmd_vel ab);
  Karte: …“, „Wiederfinden: Stufe suchen (wiederfinden:=suchen)“,
  „Wiederfinden: Zusatz bewegung_scharf (wiederfinden_bewegung_scharf:=true)
  – Bewegung“ und „PID … (ros2 launch).“; **keine** Zeile „WARNUNG:
  --antrieb …“.
- keine Fehlerzeile; „Meldung Stufe suchen: 1“ und „Meldung
  bewegung_scharf: 1“.
- `zustand1.txt`: „Wiederfinden-Stufe: suchen wie verlangt (…)“,
  „Wiederfinden-Zusatz bewegung_scharf wie verlangt (…)“, „Wächter (Stufe
  suchen): Phase …“ mit „Bewegung ohne Befehl (entzieht die Freigabe, Zusatz
  bewegung_scharf; dann neue Suche nach Stillstand)“, „Fahrbefehle /cmd_vel:
  Sender …; Empfänger keiner“; die letzte Zeile ist „BEREIT (ohne Antrieb)“.
  Hinweise („HINWEIS: …“) sperren ohne Antrieb nicht; in den Bericht.

Sonst:
- **`start.txt` endet mit „VOR DEM START: NICHT FREI – …“:** Es läuft nichts.
  Gründe in den Bericht, an Christopher **F:** „Heute geht es nicht weiter:
  Die Prüfung vor dem Start war nicht frei (Gründe im Bericht). Du kannst den
  Not-Halt am Roboter wieder drücken.“, Ende.
- **„NICHT BEREIT“:** nach 30 s einmal wiederholen (dieselbe Zeile mit
  `zustand1b.txt`). Enthält der erste Grund „kurz warten und noch einmal
  prüfen“: alle 20 s wiederholen (`zustand1c.txt` …), höchstens 2 Minuten.
  Dann nach dem **ersten Grund** der letzten Datei:
  - **„… Start mit einem SIGINT beenden, Amadeus an eine Stelle schieben …“,
    „der Wächter braucht Hilfe (Stufe suchen): …“ oder „Startplatz zu eng
    (…)“:** Schritt 5 ohne Nachricht E und ohne Auswertung, danach **V:**
    „Amadeus findet sich an dieser Stelle nicht eindeutig wieder oder steht
    zu eng. Bitte Amadeus etwas näher an die Mitte des Raums schieben (Blick
    in den Raum, rundum 60 cm frei), wieder mindestens einen Meter zur Seite
    gehen und ‚bereit‘ schreiben.“ Nach seinem „bereit“ Schritt 3
    wiederholen.
  - **„HWT-Prüfung nicht bereit (…)“ oder Wiederfinden bestätigt, aber ein
    Knoten nicht aktiv:** Grund wörtlich in den Bericht. Beim ersten Mal mit
    „HWT-Prüfung“ zuerst fragen: „Ist der Not-Halt am Roboter gelöst?“ (auf
    Antwort warten). Dann Schritt 5 ohne Nachricht E und ohne Auswertung,
    dann **N:** „Ich starte neu, Amadeus bitte nicht bewegen.“, dann
    Schritt 3 wiederholen.
  - **Ein Grund zu `/cmd_vel` oder `base_hardware`:** sofort **X**
    (Regel „Ohne Antrieb heißt ohne Antrieb“), Schritt 5, Ende.
  - **Höchstens zwei Neustarts insgesamt.** Danach oder bei jedem anderen
    Grund: Gründe in den Bericht, Schritt 5, Ende.

## Schritt 4 – Aufzeichnung und die Handgriffe H1 bis H5

Aufzeichnung und Beobachtung laufen ab jetzt im Hintergrund, bis der Start
endet (die Aufzeichnung höchstens 2400 s, die Beobachtung höchstens 16-mal
300 s):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6l.env; D="$SH_PR/k6m"
P="$(cat "$D/raumfahrt.pid")"
if tr '\0' ' ' < "/proc/$P/cmdline" 2>/dev/null | grep -q 'launch .*raumfahrt.launch.py'; then
  nohup python3 tools/kartierung/raumfahrt_messung.py aufzeichnen --ausgabe "$D/aufz" \
    --hoechstens 2400 --solange-pid "$P" > "$D/aufz.txt" 2>&1 < /dev/null &
  echo $! > "$D/aufz.pid"; echo "Aufzeichnung PID $(cat "$D/aufz.pid")"
else
  echo "PID $P ist nicht der Start – keine Aufzeichnung"
fi
for i in $(seq 40); do grep -q "^Nach 10 s:" "$D/aufz.txt" 2>/dev/null && break; sleep 2; done
grep -v "^\[" "$D/aufz.txt" | sed "s|$HOME|~|g"
export D P
nohup bash -c 'for i in $(seq 1 16); do [ -d "/proc/$P" ] || break; python3 tools/kartierung/raumauftrag.py --beobachten 300 > "$D/beob$i.txt" 2>&1 < /dev/null; done' > "$D/beob_schleife.txt" 2>&1 < /dev/null &
echo $! > "$D/beob.pid"; sleep 10
grep -v "Fahrbefehle je s" "$D/beob1.txt"; grep "Fahrbefehle je s" "$D/beob1.txt" | tail -n 1
A0=$(sed -n 's/^ *"beginn": \([0-9]*\).*/\1/p' "$D/aufz-aufzeichnung.json" 2>/dev/null | head -n 1)
{ [ -n "$A0" ] && printf 'Vor H1: %s = %+d s der Aufzeichnung\n' "$(date +%T)" $(( $(date +%s) - A0 ))
  L="$D/raumfahrt.log"
  echo "Bis H1 laut Protokoll: erkannt $(grep -c 'Bewegung ohne Befehl erkannt' "$L"), Freigabe entzogen $(grep -c 'Wiederfinden: Freigabe entzogen' "$L"), Suchaufträge $(grep -c 'Wiederfinden: Suchauftrag' "$L")"; } | tee "$D/vor_h1.txt"
```

Erwartet: „Aufzeichnung gestartet: … 19 Themen, höchstens 2400 s“, „Nach
10 s: N von 19 Themen mit Sender“; ohne Sender sein dürfen nur die
Fahrt-Themen in der Klammer „(erst bei einer Fahrt: …)“ und
`/base_hardware/state_json`; „Beobachten (nur lesen), höchstens 300 s …“ und
eine Sekundenzeile mit „Empfänger /cmd_vel: 0; mitlesend:
raumfahrt_messung_aufzeichnung“; dann „Vor H1: … = +… s der Aufzeichnung“
und „Bis H1 laut Protokoll: erkannt …, Freigabe entzogen …, Suchaufträge …“.
Bis hier hat niemand Amadeus berührt: Jede Zahl über 0 ist ein Fehlalarm,
so in den Bericht.

- Keine Zeile „Aufzeichnung gestartet“, „PID … ist nicht der Start“, nach
  80 s keine Zeile „Nach 10 s: …“ oder ein Traceback: keine Handgriffe (ohne
  Aufzeichnung ist es sinnlos), Gründe in den Bericht, Schritt 5.
- Steht hinter „Empfänger /cmd_vel:“ eine andere Zahl als 0: **X**,
  Schritt 5.

### Ablauf je Handgriff

Für **jeden** Handgriff H1 bis H5 genau so:
1. Den **Markierungsblock** mit `M=H1` (dann `H2` …) und `T=an` ausführen,
   dann sofort die Nachricht des Handgriffs (unten, wörtlich) an Christopher.
2. Auf seine Antwort warten („steht“). Sobald sie da ist: Markierungsblock
   mit `T=steht`.
3. **Lesen** (Leseblock) mit `Z=${M}_1`; danach alle 20 s erneut (`Z=${M}_2`
   …), bis eine der Bedingungen gilt:
   - die Wächterzeile („Wächter (Stufe suchen): Phase …“) zeigt Phase
     `localized` und „Wiederfinden (/localization/ready): bestätigt“, oder
   - die Zählerzeile zeigt „braucht Hilfe“ höher als vor dem Handgriff, oder
   - 3 Minuten nach „steht“ (höchstens 9 Lesungen).
4. Dann **P:** „Zeigt die App den Punkt an der richtigen Stelle? Bitte ‚ja‘
   oder ‚nein‘.“ Seine Antwort mit Markierungsblock `T=p_ja` bzw. `T=p_nein`
   festhalten.
5. Kam „braucht Hilfe“: **HILFE:** „Amadeus braucht Hilfe. Bitte schieb ihn
   ein Stück an eine freiere Stelle im selben Raum und dreh ihn dabei etwas,
   dann einen Meter zur Seite gehen und ‚steht‘ schreiben.“ Danach weiter bei
   Punkt 2 (Markierung `T=hilfe_steht`), höchstens einmal je Handgriff.
6. Erst dann den nächsten Handgriff.

**Markierungsblock** (`M` und `T` je Aufruf setzen):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6l.env; D="$SH_PR/k6m"; M=H1; T=an
A0=$(sed -n 's/^ *"beginn": \([0-9]*\).*/\1/p' "$D/aufz-aufzeichnung.json" 2>/dev/null | head -n 1)
L="$D/raumfahrt.log"
printf '%s %s: %s = %+d s der Aufzeichnung; erkannt %s, Freigabe entzogen %s, Suchaufträge %s, wiedergefunden %s, braucht Hilfe %s\n' \
  "$M" "$T" "$(date +%T)" $(( $(date +%s) - A0 )) \
  "$(grep -c 'Bewegung ohne Befehl erkannt' "$L")" "$(grep -c 'Wiederfinden: Freigabe entzogen' "$L")" \
  "$(grep -c 'Wiederfinden: Suchauftrag' "$L")" "$(grep -c 'Wiederfinden: Standort wiedergefunden' "$L")" \
  "$(grep -c 'Wiederfinden: braucht Hilfe' "$L")" | tee -a "$D/marken.txt"
```

**Leseblock** (`Z` je Lesung neu):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6l.env; D="$SH_PR/k6m"; Z=H1_1
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --ohne-antrieb --wiederfinden suchen --bewegung-scharf > "$D/$Z.txt" 2>&1; echo "rc=$?"
grep -E "^Wiederfinden \(|^Lageprüfung \(Stufe suchen|^Wächter \(Stufe suchen\)|^Wiederfinden laut Ausgabe des Starts \(Zeilen|^Fahrbefehle /cmd_vel|^Unbekannte Knoten|^NICHT BEREIT|^BEREIT" "$D/$Z.txt" | cut -c1-500
Q=$(cat "$D/aufz.pid"); [ -d "/proc/$Q" ] && echo "Aufzeichnung läuft (PID $Q)" || echo "AUFZEICHNUNG LÄUFT NICHT"
L="$D/raumfahrt.log"
echo "erkannt $(grep -c 'Bewegung ohne Befehl erkannt' "$L"), Freigabe entzogen $(grep -c 'Wiederfinden: Freigabe entzogen' "$L"), Suchaufträge $(grep -c 'Wiederfinden: Suchauftrag' "$L"), wiedergefunden $(grep -c 'Wiederfinden: Standort wiedergefunden' "$L"), braucht Hilfe $(grep -c 'Wiederfinden: braucht Hilfe' "$L")"
A0=$(sed -n 's/^ *"beginn": \([0-9]*\).*/\1/p' "$D/aufz-aufzeichnung.json" 2>/dev/null | head -n 1)
[ -n "$A0" ] && printf 'Ende der Lesung %s: %s = %+d s der Aufzeichnung\n' "$Z" "$(date +%T)" $(( $(date +%s) - A0 ))
```

### Die Handgriffe (Nachrichten wörtlich)

**H1:** „Handgriff 1 von 5 – Drehen: Bitte Amadeus leicht anheben und auf
der Stelle etwa eine Vierteldrehung drehen (wie du willst, links oder
rechts), absetzen, einen Meter zur Seite gehen und ‚steht‘ schreiben.“

**H2:** „Handgriff 2 von 5 – Gerade schieben: Bitte Amadeus leicht anheben
und etwa einen Meter geradeaus schieben, **ohne** ihn zu drehen, absetzen,
einen Meter zur Seite gehen und ‚steht‘ schreiben.“

**H3:** „Handgriff 3 von 5 – Tragen: Bitte Amadeus in einen anderen Raum
bringen (etwa in den Flur), möglichst ohne ihn zu drehen, dort mitten im
Raum mit Blick in den Raum absetzen, rundum 60 cm frei, einen Meter zur
Seite gehen und ‚steht‘ schreiben.“

**H4:** „Handgriff 4 von 5 – Drehen im anderen Raum: Bitte Amadeus dort auf
der Stelle etwa eine halbe Drehung drehen, absetzen, einen Meter zur Seite
gehen und ‚steht‘ schreiben.“

**H5:** „Handgriff 5 von 5 – Zurück: Bitte Amadeus zurück ins Labor an die
Startstelle bringen, absetzen, einen Meter zur Seite gehen und ‚steht‘
schreiben. Danach sind wir fertig.“

Regeln in diesem Schritt:
- **„NICHT BEREIT“** mit einem Grund zum Wiederfinden, zur Lageprüfung oder
  zur HWT-Prüfung ist erwartet: weiter lesen, kein Neustart.
- **„AUFZEICHNUNG LÄUFT NICHT“:** an Christopher **M:** „Die Aufzeichnung
  ist zu Ende. Ich beende jetzt den Start; Amadeus bitte nicht mehr
  versetzen.“, dann Schritt 5.
- **„Fahrbefehle /cmd_vel: …; Empfänger“ nicht „keiner“ oder
  `base_hardware` im Netz:** **X:** „Bitte sofort den Not-Halt am Roboter
  drücken.“, sofort Schritt 5.
- **Christopher schreibt „fertig“ oder „Stopp“:** gleich Schritt 5 (die
  übrigen Handgriffe entfallen; in den Bericht).
- Nach H5 (und seiner Antwort auf P): Schritt 5.

## Schritt 5 – Ende des Starts (Nachricht E)

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6l.env; D="$SH_PR/k6m"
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
den Fällen „ohne Nachricht E“ aus Schritt 3 und nach X):

**E:** „Fertig, danke. Amadeus kann stehen bleiben; den Not-Halt am Roboter
kannst du wieder drücken.“

Aufzeichnung und Beobachtung enden von selbst; kein Signal an sie:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6l.env; D="$SH_PR/k6m"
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

## Schritt 6 – Auswertung

Im Hintergrund starten, höchstens vier Abfragen, kein zweiter Start:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6l.env; D="$SH_PR/k6m"
nohup python3 tools/kartierung/raumfahrt_messung.py auswerten "$D/aufz" --json "$D/messung.json" \
  > "$D/messung_roh.txt" 2>&1 < /dev/null &
echo $! > "$D/messung.pid"; echo "Auswertung PID $(cat "$D/messung.pid")"
du -sh "$D/aufz" | sed "s|$HOME|~|g"
```

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6l.env; D="$SH_PR/k6m"
Q=$(cat "$D/messung.pid"); for i in $(seq 270); do [ -d "/proc/$Q" ] || break; sleep 2; done
if [ -d "/proc/$Q" ]; then echo "AUSWERTUNG LÄUFT NOCH"; else
  grep -v "^\[" "$D/messung_roh.txt" | sed "s|$HOME|~|g" | tee "$D/messung.txt" | \
    sed -n '1p; /^Fahrten erkannt aus/p; /^Wandtrefferquote, ganze Aufzeichnung/p; /^Wächter (localization_guard) im Log/,/^$/p; /^Lageprüfung und Bewegung ohne Befehl/,/^$/p'; fi
```

Erwartet: Die erste Zeile endet mit „Stand der Auswertung raumfahrt_messung
7“; „Fahrten erkannt aus: Bewegung (ohne Baumlog)“ (ohne Raumauftrag bildet
die Auswertung „Fahrten“ aus der Bewegung laut Odometrie, also aus dem
Drehen von Hand); „Wächter (localization_guard) im Log: N Zeile(n)“; der
Abschnitt zu Auswertung 5 mit „Lageprüfung des Lokalisierers aufgezeichnet:
… Proben: …“ (mit „Rechenzeit am Roboter Median … ms, höchstens … ms“) und
je Bewegung ohne Befehl einer Zeile „…, ab … s der Aufzeichnung, … s:
Drehung …°, Weg … m; …“. Die Zeilen „Nachgerechnet mit pose_check …“ setzen
im Stand oft aus („Odometrie zum Stempel der AMCL-Pose fehlt“, bekannt aus
K-6l); maßgeblich ist die aufgezeichnete Lageprüfung. Läuft die Auswertung
nach vier Abfragen noch: kein Signal; im Bericht vermerken, dass
`messung_roh.txt` erst später fertig wird; dann den Block unten trotzdem.

**Zeiten der Wächterzeilen** (nur aus dem Protokoll des Starts; Zeit als
Sekunden seit dem Beginn der Aufzeichnung, dieselbe Zeitbasis wie in
`marken.txt`):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6l.env; D="$SH_PR/k6m"
B=$(sed -n 's/^ *"beginn": \([0-9]*\).*/\1/p' "$D/aufz-aufzeichnung.json" | head -n 1); echo "Beginn der Aufzeichnung: $(date -d "@$B" +%T)"
grep -E '\] \[localization_guard\]: (Wiederfinden: |Bewegung ohne Befehl erkannt|Lokalisierung (FREIGEGEBEN|GESPERRT)|Lokale Kostenkarte|AMCL hat den eindeutigen|Kartenfeste Vollscan)' "$D/raumfahrt.log" \
  | sed -E 's/^.*\] \[([0-9]{10})\.[0-9]+\] \[localization_guard\]: ([^0-9(;:]*(: [A-Za-z_ ]*[A-Za-z_])?).*$/\1 \2/' \
  | awk -v b="$B" '$1 ~ /^[0-9]+$/ { t = $1; $1 = ""; printf "%+d s der Aufzeichnung:%s\n", t - b, $0 }' | tee "$D/waechter_zeiten.txt"
for t in 'Bewegung ohne Befehl erkannt' 'Wiederfinden: Freigabe entzogen' 'Wiederfinden: Suchauftrag' \
    'Wiederfinden: Standort wiedergefunden' 'Wiederfinden: braucht Hilfe' 'Lokale Kostenkarte geleert' 'Lokale Kostenkarte nicht geleert'; do
  echo "$(grep -cF "$t" "$D/raumfahrt.log") $t"; done | tee "$D/waechter_zaehler.txt"
cat "$D/vor_h1.txt" "$D/marken.txt"
```

Daraus je Handgriff (Fenster von „Hn an“ bis zur Markierung vor „H(n+1)
an“), nur durch Zählen und Vergleichen der Zeiten:
- **Freigabe entzogen:** ja/nein, Zeit der ersten Zeile „Wiederfinden:
  Freigabe entzogen“ im Fenster minus „Hn an“ (eine obere Schranke für die
  Zeit bis zum Bemerken, denn Christopher hob Amadeus erst nach der
  Nachricht an) und minus „Hn steht“.
- **Suchaufträge, wiedergefunden, braucht Hilfe:** Zahl im Fenster; Zeit von
  „Hn steht“ bis „Wiederfinden: Standort wiedergefunden“.
- **Punkt in der App:** „p_ja“ oder „p_nein“ aus `marken.txt`.
- **Bewegung ohne Befehl** (Auswertung 5): die Bewegungen, deren „ab … s“ im
  Fenster liegt, mit Drehung und Weg.
- **Lageprüfung:** aus den Lesungen des Handgriffs die Zeilen
  „Lageprüfung (Stufe suchen, …): zuletzt …“.

## Bericht

Datei `~/handkartierung_bericht_k6m.md`, ohne Kartenbilder, Scans,
Koordinaten und Adressen, Pfade mit `~`, nur Zahlen und Texte der
Werkzeuge:

1. Stand (HEAD), Schritte 0 und 1 (Ausgaben).
2. `vor_start.txt`, die letzten Zeilen von `start.txt`, Fehlerzeilen,
   **`zustand1*.txt` ganz**; bei Neustarts je Start die Dateien aus
   `start1`, `start2` und der Grund.
3. `aufz.txt` (ohne Zeilen, die mit `[` beginnen), `vor_h1.txt`,
   **`marken.txt` ganz**, alle Nachrichten von Christopher wörtlich mit der
   Uhrzeit, aus jeder Lesung die Zeilen des Leseblocks samt „Ende der Lesung
   …“, je Beobachtung die Zeilen ohne die Sekundenzeilen.
4. Schritt 5: SIGINT-Zeile, `--laeuft`, SIGTERM/SIGKILL, ERROR nach Art
   gezählt, Traceback, Ende von Aufzeichnung und Schleife.
5. **`messung.txt` ganz**, `waechter_zeiten.txt`, `waechter_zaehler.txt`,
   die Größe der Aufzeichnung.
6. **Eine Tabelle je Handgriff H1 bis H5** (Spalten: Handgriff; Freigabe
   entzogen ja/nein und nach wie vielen s; Suchaufträge; wiedergefunden nach
   wie vielen s; braucht Hilfe; Punkt in der App; Bewegung ohne Befehl laut
   Auswertung 5) und die Antworten auf die Fragen 1 bis 5, **jeweils nur mit
   den Zahlen der Werkzeuge**; alles, was nicht lief oder abwich, und welche
   Nachrichten F, V, N, M, X, HILFE gesendet wurden und warum.

Die Aufzeichnung (`$SH_PR/k6m/aufz/`) bleibt am Jetson liegen; nicht
löschen, nicht kopieren.

## Ende

Kein Commit, kein Push. An Christopher zuletzt nur: „K-6m fertig, Bericht
unter ~/handkartierung_bericht_k6m.md.“

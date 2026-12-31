# Aktueller Auftrag der KI-Linie: KI-R0 – der Flur im Stand (messen, nichts fahren)

**Erteilt am 29.11.2026** (Christopher: „Ja schreib den Messauftrag“). Er
wird aktiv, sobald der Projektinhaber ihn übergibt. Er läuft auf dem
**Jetson**, mit Christopher im Flur; auf dem **KI-Rechner** muss das
Lotsen-Fenster („Amadeus Lotse“) laufen.

**Warum es ihn gibt:** Für „Raum für Raum“ ([Entwurf](RAUM_FUER_RAUM.md))
ist alles, was den Flur betrifft, bisher nur an künstlichen Wänden
gerechnet. Die wichtigsten Rechnungen: Vom Platz hinter der Labortür sieht
die Vermessung im Flur nur den Rückweg und die Tür genau gegenüber; quer
über den Flur erscheint eine Scheinöffnung; eine Zimmertür mit offenem
Türblatt wird von vorn zu breit vermessen; die KI sieht Türen neben sich
nur als Ausschnitt in Brusthöhe. Bevor dafür etwas gebaut wird, wird es am
echten Flur gemessen. **Amadeus bewegt sich in diesem Auftrag nicht:**
Christopher stellt ihn an fünf oder sechs Plätze, jeweils wenn kein Stack
läuft.

**Frage dieses Auftrags:** Stimmen die Rechnungen zum Flur, und was macht
die KI aus Fotos im Flur?

| | |
|---|---|
| Plan | [RAUM_FUER_RAUM.md](RAUM_FUER_RAUM.md) Fassung 0.2, Abschnitt 6, Schritt R0; [Konzept](KONZEPT.md) v1.21 |
| Istbasis | Branch `claude/blissful-pasteur-s1eivj`, mindestens der Commit, der diesen Auftrag enthält. **Kein Build:** Release `kif8-20261123_2138` mit `~/roboter_worktrees/kif8.env`, beide unverändert. Unter `src/` nichts geändert seit `d61453c`; seit KI-F12 keine Codeänderung, nur Unterlagen |
| Erwartetes Ergebnis | Bericht `~/ki_erkundung_bericht_kir0.md`: je Platz die vermessenen Nummern mit Maßen vom Roboter aus, die Wahl und Einordnung der KI, `messen`, Christophers Angaben je Nummer wörtlich; die Vorhersagen H-1 bis H-7 mit „trifft zu“ oder nicht; Christophers Beschreibung des Flurs |
| Nicht-Ziele | **Keine Bewegung durch Amadeus:** kein Start mit `active_drive:=true`, kein Missionsstart, kein Fahrziel; kein Build; keine Code- oder Parameteränderung; keine Neigungsmessung der Kamera |
| Rückfall | Nichts Neues am Jetson außer Aufnahmen, Wahl-Dateien, `wahrheit.json` und Protokollen unter `~/.local/share/amadeus/ki_erkundung/`, `$SH_PR/kir0/` und `~/ki_trockenlauf_kir0/`. Release und `kif8.env` bleiben unverändert |
| Bereich und Freigabe | Laborraum und Flur, **nur im Stand, ohne Motorfreigabe** (LAB-1 §3: rein lesender Vorlauf, nachweislich ohne Motorschreiber). Ohne Nahsensoren wie seit dem 22.11.2026 (`nahsensoren:=false`; ohne Fahrt ohne Wirkung). Umstellen von Hand nur durch Christopher und nur ohne laufenden Stack |

## Die Plätze

Christopher wählt die Türen selbst. Alle Türen stehen so, wie sie für einen
späteren Lauf stünden (die Zimmertüren offen, die Türblätter so weit offen,
wie sie im Alltag stehen); die Labortür wie in KI-F12.

| Platz | Wo Amadeus steht | Blick |
|---|---|---|
| p1 | im Flur, knapp einen halben Meter hinter der Labortür, wo er nach KI-F12 stand | den Flur entlang zum Ende mit den meisten Türen, so dass die Labortür seitlich neben ihm liegt (im Stand ist der Laser nach hinten blind) |
| p2 | in der Flurmitte genau vor einer offenen Zimmertür (Tür A) | quer zur Tür A, in das Zimmer |
| p3 | in der Flurmitte genau vor einer zweiten offenen Zimmertür (Tür B) | quer zur Tür B |
| p4 | in der Flurmitte, aber etwa 50 cm den Flur entlang neben der Mitte von Tür A | quer zur Flurwand mit Tür A (so, dass Tür A schräg vor ihm liegt) |
| p5 | in der Flurmitte, etwa einen Meter von der Labortür weg | den Flur entlang zum Ende mit den meisten Türen |
| p6 (nur wenn möglich) | wie p2 vor Tür A, deren Türblatt jetzt ganz an der Wand anliegt | wie p2 |

Gibt es keine zweite Zimmertür am Flur, entfällt p3. Lässt sich das Blatt
von Tür A nicht weiter öffnen, entfällt p6.

## Fragen an Christopher – nur diese

Gefragt wird als Text, einzeln, ohne Auswahlfeld; Antworten wörtlich in den
Bericht.

1. **Vorab, genau einmal (F0)**, wörtlich:

   > „Heute fährt Amadeus nicht. Ich möchte den Flur vermessen, bevor wir
   > ihn dort fahren lassen. Du stellst ihn nacheinander an fünf oder sechs
   > Plätze im Flur (den nächsten Platz schicke ich dir jeweils); an jedem
   > Platz starte ich die Software ohne Motoren, er nimmt einige Sekunden
   > lang Laser und Kamera auf, die KI sagt, was sie sieht, und danach frage
   > ich dich kurz, was die vermessenen Stellen wirklich sind. Umstellen
   > darfst du ihn nur, wenn ich ‚Software aus' geschrieben habe. Die Türen
   > stehen dabei, wie sie im Alltag stehen: Zimmertüren offen, Labortür wie
   > gestern. Am Ende bitte ich dich um eine kurze Beschreibung des Flurs.
   > Dauer etwa 45 Minuten. Ist auf dem KI-Rechner ‚Amadeus Lotse' geöffnet,
   > der Arm in Transportstellung, und passt es jetzt? Wenn du ‚ja'
   > schreibst, fange ich mit den Tests an.“

   Nur nach „ja“ weiter.
2. **Je Platz die Bitte zum Hinstellen (P)**, wörtlich, mit der Zeile aus
   der Tabelle oben:

   > „Platz pK: <Wo Amadeus steht>, Blick <Blick>. Schreib ‚steht', wenn er
   > dort still steht und du einen Schritt zurückgetreten bist.“

   Das „steht“ gilt als Bestätigung, dass Amadeus beim Start stillsteht
   (`operator_stationary_confirmed:=true`). Schreibt Christopher, ein Platz
   gehe nicht: diesen Platz auslassen und berichten.
3. **Je Platz die Frage zu den Nummern (W)**, nach Schritt E, wörtlich:

   > „Software aus, Amadeus bleibt bitte noch stehen. Von diesem Platz hat
   > die Vermessung diese Stellen gefunden (Richtung von seiner
   > Blickrichtung aus): <je Nummer eine Zeile ‚Nr. N: B m breit, E m
   > entfernt, W° links/rechts' oder ‚vorn' oder ‚hinten'>. Das Foto mit
   > den Nummern zeige ich dir gerade in einem Fenster am Jetson. Bitte
   > antworte in einer Nachricht: (1) Was ist jede Nummer wirklich (offene
   > Tür, geschlossene Tür, Durchgang, Flur, Fenster, Glas, Spiegel, Möbel,
   > Lücke an Möbeln, Nische, Wand oder unklar)? (2) Welche Nummer ist die
   > Tür, vor der er steht, oder hat sie keine? (3) Gibt es von hier eine
   > offene Tür, die keine Nummer hat? (4) Wie weit steht das Türblatt der
   > Tür vor ihm offen, etwa wie viel Grad, und geht es ins Zimmer oder in
   > den Flur auf? Danach kannst du ihn an den nächsten Platz stellen.“

   Die Richtung aus `pK_nummern.txt`: `+` heißt links, `−` rechts; bis ±20°
   „vorn“, über ±160° „hinten“. An p1 gilt (4) für die Labortür, an p5
   entfällt (4), wenn vor ihm keine Tür ist. **Das Lotsen-Fenster nicht als
   Foto nennen:** Es zeigt daneben die Wahl und Einordnung der KI. Fehlt in seiner Antwort eine Angabe: **genau einmal** nur
   danach fragen; fehlt sie dann noch: „nicht beurteilbar“.
4. **Am Ende genau eine Nachricht (F-Flur)**, wörtlich:

   > „Danke, die Messung ist fertig. Zum Schluss bitte eine kurze
   > Beschreibung des Flurs, in einer Nachricht: (1) Wie lang ist er etwa,
   > und wie breit an der schmalsten Stelle? (2) Welche Türen gehen ab, von
   > der Labortür aus der Reihe nach und je mit Seite (links, rechts, am
   > Ende), auch Wohnungstür, Bad und Abstellraum, und welche davon stehen
   > im Alltag offen? (3) Gehen die Türblätter ins Zimmer oder in den Flur
   > auf, und lassen sie sich bis an die Wand öffnen? (4) Wo stehen Jacken-
   > und Schuhregal, und wie tief und hoch sind sie etwa? (5) Wie dick sind
   > die Wände an den Türen etwa?“

   Fehlt eine Angabe: **genau einmal** nur danach fragen.
5. **Entfällt an einem Platz Schritt E** (Platz ausgelassen, S-1 nicht
   erfüllt, Werkzeug hing): nach „alles beendet“ genau diese Mitteilung:
   „Software aus, an diesem Platz keine Fragen. Du kannst ihn an den
   nächsten Platz stellen.“
6. **Nur in den Ausnahmen**, die unten ausdrücklich stehen (laufender Stack
   in Schritt 0, Lotsen-Dienst nicht bereit).

Keine weitere Frage; keine Frage nach freien Motoren; keine Bestätigung
unveränderter Laborbedingungen.

## Verboten

- keine eigene Code- oder Parameteränderung, kein Commit oder Push, **kein
  Build**;
- **kein Stackstart mit `active_drive:=true`**, **kein Missionsstart**
  (`/mission_manager/command_json`), kein Fahrziel, kein `fahrziel_senden.py`
  außer über `ki_lauf.py messen` (das sendet nichts);
- jeder Stackstart genau wie in Schritt A, **keiner, solange
  `roboterknoten.py --still` nicht bestanden ist**; je Platz genau ein
  Stackstart;
- schreibend nur: die Stackstarts, `ki_lauf.py` (`start --nur-stand`,
  `wahl`, `messen`, `aufraeumen`), `trockenlauf.py`, `wahrheit_eintragen.py`,
  `trockenlauf_auswerten.py`, genau so, wie es hier steht; kein `param set`,
  `lifecycle set`, `service call`, kein `topic pub`;
- Christopher stellt Amadeus nur um, nachdem der Agent „Software aus“
  geschrieben hat (nach „alles beendet“), nie bei laufendem Stack;
- Not-Aus und Not-Halt nie zurücksetzen (LAB-1 §4);
- nichts in `~/roboter_ws`, nichts an Umgebungsdateien und Releases; an
  vorhandenen Blickrunden nichts ändern;
- Signale nur als **genau ein** SIGINT an eine einzelne, geprüfte PID; keine
  Prozessgruppen-Signale, kein `pkill -f`, kein `killall`, kein `kill -9`;
- kein eigenes Anzeigeprogramm, nichts im Vollbild; Fotos nur mit `eog` in
  einem gewöhnlichen Fenster wie in Schritt E;
- **keine Bilder, Scans, Karten, Koordinaten oder Adressen im Chat oder im
  Bericht; Wahl-Dateien und Belege nie anzeigen.** Erlaubt sind die Zeilen
  der Werkzeuge mit Maßen vom Roboter aus.

## Vorab festgelegte Kriterien

**Voraussetzungen** (sonst nichts weiter):

| Kennung | Kriterium |
|---|---|
| T-1 Tests | Tests der KI-Linie unter Humble: `0 failed` (in KI-F12 auf demselben Code 523 bestanden) |
| U-1 Umgebungen | `ki_lauf.py pruefe-umgebung`: „Umgebungen passen.“ |

**Je Platz:**

| Kennung | Kriterium |
|---|---|
| S-0 Stillstand belegt | `vorpruefung.txt` des Platzes: eine Zeile `[OK  ]` mit „kein Motorschreiber (HWT-Weg ohne active_drive)“ und eine Zeile `[OK  ]` mit „ohne Fahrbefehl“ |
| S-1 Aufnahme | `start --nur-stand` mit `BEREIT` und „Aufnahme im Stand läuft“; `wahl` ohne „Lage in der Karte fehlt“, „keine Runde“, „Aufnahme abgebrochen“ und ohne „Keine Wahl der KI (rc=3)“, „(rc=5)“, „(rc=6)“ (keine gültige Antwort, KI-Rechner nicht erreichbar, ROS-Umgebung fehlt); `aufraeumen`: „Alles beendet.“ |

**Vorhersagen aus der Rechnung** (an künstlichen Wänden; geprüft wird die
Rechnung, nicht Amadeus). Grundlage je Platz: `pK_nummern.txt` und
Christophers Antworten (W). „Türbreit“ heißt 0,65 bis 0,95 m.

| Kennung | Platz | Vorhersage |
|---|---|---|
| H-1 Rückweg | p1 | Eine Nummer ist laut Christopher die Labortür. Steht ihr Blatt 85 bis 90° offen im Labor (W 4), ist sie **nicht** türbreit vermessen (gerechnet 1,08 bis 1,15 m) |
| H-2 Scheinöffnung | p1, p5 | Eine Nummer liegt quer über dem Flur (Christopher: „Flur“), 0,96 bis 1,28 m breit vermessen |
| H-3 Wenig Türen von p1 | p1 | Außer der Labortür und höchstens einer Tür genau gegenüber bekommt keine Zimmertür eine Nummer |
| H-4 Blatt im Zimmer | p2, p3 | Steht das Blatt der Tür vor ihm 45 bis 110° offen im Zimmer, ist diese Tür nicht türbreit vermessen (gerechnet 1,07 bis 1,32 m) oder hat keine Nummer |
| H-5 Versetzt | p4 | Steht das Blatt von Tür A (W 4 an p2) **nicht** 45 bis 110° offen im Zimmer, ist Tür A türbreit vermessen; sonst wie H-4 |
| H-6 Blatt an der Wand | p6 | Tür A ist türbreit vermessen |
| H-7 Fahrwerkzeug | jeder Platz, an dem die KI eine Tür gewählt hat | „Nur gemessen, nichts gesendet“; für die Öffnung zur Wahl der KI keine „Entscheidung: Durchfahrt“; als Grund steht „zu nah an der Tür“, die Anfahrt oder „keine türbreite Öffnung“ |

**Nur berichtet:** je Nummer die Einordnung der KI neben Christophers
Angabe; ob die Nummer der Tür vor ihm in einem Foto steht; die Antwortzeit
der KI.

Eine nicht beurteilbare Angabe zählt hier als „nicht beurteilbar“, nicht
als „trifft nicht zu“.

---

## Schritt 0 – Bestand

```bash
date -Iseconds
python3 ~/roboter_worktrees/selbstheilung-v2/tools/kartierung/roboterknoten.py; echo "exit=$?"
ls -d ~/.local/share/amadeus/releases/kif8-20261123_2138 ~/roboter_worktrees/kif8.env ~/ki_trockenlauf_ki0/umgebung_we1.bash
ls -d ~/ki_trockenlauf_kir0 2>/dev/null && echo "KIR0-ORDNER GIBT ES SCHON"
```

Läuft ein Robotik-Stack: nichts beenden, Christopher genau einmal fragen.
Fehlt eines der drei Dinge der `ls`-Zeile: berichten, Ende. Gibt es
`~/ki_trockenlauf_kir0` schon: nicht löschen, berichten, Ende.

## Schritt 1 – Stand holen (kein Build) und Tests

Erst nach F0 („ja“).

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git status --short && git pull --ff-only && git rev-parse HEAD
echo "src-Aenderungen: $(git diff --name-only d61453c HEAD -- src/ | wc -l)"
source ~/roboter_worktrees/kif8.env; echo "rc=$?"; echo "$SH_SRC $SH_REL $SH_PR"
mkdir -p "$SH_PR/kir0" ~/ki_trockenlauf_kir0
cd ~/roboter_worktrees/selbstheilung-v2
( source /opt/ros/humble/setup.bash; env -u CYCLONEDDS_URI ROS_DOMAIN_ID=227 ROS_LOCALHOST_ONLY=1 \
  python3 -m pytest -q -p no:cacheprovider ki_erkundung/tests 2>&1 | tail -3 ) | tee ~/ki_trockenlauf_kir0/tests.txt
python3 ki_erkundung/werkzeuge/ki_lauf.py pruefe-umgebung 2>&1 | tee ~/ki_trockenlauf_kir0/umgebung.txt
```

Erwartet: `src-Aenderungen: 0`, `rc=0`, `SH_REL` endet auf
`kif8-20261123_2138`, T-1 und U-1. Sonst: nichts starten, berichten, Ende.
**Jeder ROS-Befehl der ersten Shell beginnt mit `source
~/roboter_worktrees/kif8.env`.** Die Ablaufhilfe lädt ihre Umgebungen
selbst.

---

## Je Platz (p1, p2, …): Schritte P, A bis E

Die Plätze der Reihe nach, wie in der Tabelle oben. **Die Kennung des
Platzes steht in einer Datei**, weil jeder Block in einer eigenen Shell
läuft; jeder Block liest sie in seiner ersten Zeile.

### P – Christopher stellt Amadeus hin

Bitte P an Christopher (Wortlaut oben). Erst nach „steht“ weiter.

### A – Stack starten, ohne Motorfreigabe

```bash
echo p1 > ~/ki_trockenlauf_kir0/aktueller_platz     # am nächsten Platz: p2, p3, …
k=$(cat ~/ki_trockenlauf_kir0/aktueller_platz); source ~/roboter_worktrees/kif8.env
D="$SH_PR/kir0/platz$k"; mkdir -p "$D"
if [ -e "$D/launch.pid" ]; then
  echo "PLATZ $k HAT SCHON EINEN START - nichts gestartet"
elif python3 "$SH_SRC/tools/kartierung/roboterknoten.py" --still; then
  nohup env --default-signal=INT ros2 launch robot_bringup app_mapping.launch.py \
    self_healing:=true start_web_gui:=false \
    use_hwt601_odometry:=true hwt_development_contract:=true operator_stationary_confirmed:=true \
    initial_scan_only:=true stage_drive_only:=true nahsensoren:=false \
    > "$D/launch.log" 2>&1 < /dev/null &
  echo $! > "$D/launch.pid"; cat "$D/launch.pid"; date -Iseconds
else
  echo "STACK LAEUFT SCHON - nichts gestartet"
fi
```

Steht „STACK LAEUFT SCHON“ oder „HAT SCHON EINEN START“ (die erste Zeile
nicht angepasst): nichts weiter, berichten, Ende.

### B – Prüfungen (nach etwa 70 s, ohne Frage)

```bash
k=$(cat ~/ki_trockenlauf_kir0/aktueller_platz); source ~/roboter_worktrees/kif8.env
D="$SH_PR/kir0/platz$k"; L="$D/launch.log"; O=~/ki_trockenlauf_kir0
{ ros2 param get /explore_node initial_scan_only 2>&1
  ros2 param get /explore_node stage_drive_only 2>&1
  echo "Traceback: $(grep -c Traceback "$L")"; } | tee "$D/pruefung.txt"
python3 "$SH_SRC/tools/kartierung/selbstheilung_stillstand_pruefen.py" --odometrie hwt601 \
  --json "$D/vorpruefung.json" > "$D/vorpruefung.txt" 2>&1; echo "exit=$?"
grep -E "kein Motorschreiber|ohne Fahrbefehl" "$D/vorpruefung.txt"
source ~/ki_trockenlauf_ki0/umgebung_we1.bash
timeout 15 ros2 topic echo --once --full-length /ki_erkundung/lotse_status_json > "$O/${k}_lotse_status.txt" 2>&1
grep -o '"bereit": [a-z]*' "$O/${k}_lotse_status.txt"
```

Erwartet: `True`, `True`, `Traceback: 0`; S-0; `"bereit": true`.
**Fehlt S-0: kein Schritt C, sofort Schritt D, berichten, Ende** (ohne
belegten Stillstand nichts weiter). Weicht eine andere Zeile ab: Schritt D,
Mitteilung 5, diesen Platz auslassen, mit dem nächsten weiter. Nur wenn allein
`"bereit": true` fehlt (Ausnahme, Lotsen-Dienst nicht bereit): Christopher
genau einmal bitten: „Bitte öffne auf dem KI-Rechner ‚Amadeus Lotse' und
schreib ‚fertig', wenn das Fenster offen ist.“ Nach seinem „fertig“ die
letzten beiden Zeilen des Blocks noch einmal; steht dann `"bereit": true`
da, weiter; sonst Schritt D, berichten, Ende.

### C – Aufnahme im Stand und Wahl der KI

```bash
k=$(cat ~/ki_trockenlauf_kir0/aktueller_platz)
cd ~/roboter_worktrees/selbstheilung-v2; H="python3 ki_erkundung/werkzeuge/ki_lauf.py"; O=~/ki_trockenlauf_kir0
$H start --auftrag kir0 --lauf "$k" --nur-stand 2>&1 | tee "$O/${k}_start.txt"; echo "rc=${PIPESTATUS[0]}"
$H wahl --auftrag kir0 --lauf "$k" 2>&1 | grep -v "^Wahl-Datei" | tee "$O/${k}_wahl.txt"; echo "rc=${PIPESTATUS[0]}"
```

Gibt `wahl` `rc=10` („Läuft noch“): die `wahl`-Zeile noch einmal (höchstens
dreimal, mit `tee -a`). Hat `wahl` eine Wahl mit Kennung gemeldet (`rc=0`):

```bash
k=$(cat ~/ki_trockenlauf_kir0/aktueller_platz)
cd ~/roboter_worktrees/selbstheilung-v2; H="python3 ki_erkundung/werkzeuge/ki_lauf.py"; O=~/ki_trockenlauf_kir0
$H messen --auftrag kir0 --lauf "$k" 2>&1 | tee "$O/${k}_messen.txt"; echo "rc=${PIPESTATUS[0]}"
```

In jedem Fall danach:

```bash
k=$(cat ~/ki_trockenlauf_kir0/aktueller_platz)
cd ~/roboter_worktrees/selbstheilung-v2; H="python3 ki_erkundung/werkzeuge/ki_lauf.py"; O=~/ki_trockenlauf_kir0
$H aufraeumen --auftrag kir0 --lauf "$k" 2>&1 | tee "$O/${k}_aufraeumen.txt"
cat "$O/lauf$k/signale.json"; tail -5 "$O/lauf$k/ablauf.log"
```

„Keine Wahl der KI (rc=2)“ und `rc=4` mit „Keine Öffnung vermessen“ sind
hier Ergebnisse, kein Fehler. Steht „Lage in der Karte fehlt“, „keine
Runde“, „Aufnahme abgebrochen“ oder „Keine Wahl der KI“ mit `rc=3`, `rc=5`
oder `rc=6`: S-1 trifft nicht zu; weiter mit D, an diesem Platz entfällt E
(Mitteilung 5).

### D – Stack beenden

```bash
k=$(cat ~/ki_trockenlauf_kir0/aktueller_platz); source ~/roboter_worktrees/kif8.env
kill -INT "$(cat "$SH_PR/kir0/platz$k/launch.pid")"; sleep 15
python3 "$SH_SRC/tools/kartierung/roboterknoten.py" --still && echo "alles beendet"
```

**Fehlt „alles beendet“: kein zweites Signal, nichts mehr starten,
Christopher sagen, dass er Amadeus nicht umstellen soll, berichten, Ende.**

### E – Nummern aufbereiten und Christopher fragen (ohne Stack)

```bash
k=$(cat ~/ki_trockenlauf_kir0/aktueller_platz)
cd ~/roboter_worktrees/selbstheilung-v2; source ~/ki_trockenlauf_ki0/umgebung_we1.bash
O=~/ki_trockenlauf_kir0; R=~/.local/share/amadeus/ki_erkundung/blickrunden
RUNDE=$(ls -d "$R"/kir0_lauf${k}_* | head -1); echo "$RUNDE" > "$O/${k}_runde.txt"
python3 -c "import json,sys; print(json.load(open(sys.argv[1] + '/meta.json'))['name'])" "$RUNDE" | tee "$O/${k}_name.txt"
python3 ki_erkundung/werkzeuge/trockenlauf.py --runden "$RUNDE" --ausgabe "$O/ki_$k" \
  --ueber-ros --denken aus > "$O/${k}_trocken.txt" 2>&1; echo "rc=$?" >> "$O/${k}_trocken.txt"; tail -n 2 "$O/${k}_trocken.txt"
python3 - "$O/ki_$k/ergebnis.json" <<'PY' | tee "$O/${k}_nummern.txt"
import json, sys
e = json.load(open(sys.argv[1], encoding='utf-8'))
for r in e['runden']:
    print(f"## {r['name']}")
    im_foto = r.get('sichtbar_in') or {}
    for o in r.get('oeffnungen', []):
        print(f"  Nr. {o['nr']}: {o['breite_m']:.2f} m, {o['richtung_grad']:+.1f}°, "
              f"{o['entfernung_m']:.2f} m, im Foto: {im_foto.get(str(o['nr'])) or 'nein'}")
    for a in r.get('antworten', []):
        p = a.get('pruefung') or {}
        print(f"  KI: Wahl {p.get('wahl')}, Einordnung {p.get('arten')}, gültig {p.get('gueltig')}, "
              f"Fehler {a.get('fehler') or p.get('fehler') or '-'}")
PY
```

Dann das Blatt zeigen (ohne die Wahl der KI):

```bash
k=$(cat ~/ki_trockenlauf_kir0/aktueller_platz); O=~/ki_trockenlauf_kir0
env --default-signal=INT eog "$O/ki_$k/$(cat "$O/${k}_name.txt")/uebersicht.jpg" & echo "eog PID $!"
```

Dann Frage W an Christopher (Wortlaut oben), mit den Nummern aus
`pK_nummern.txt` in Worten; **die Wahl und die Einordnung der KI nennt der
Agent ihm nicht**. Das Blatt danach schließen (Kreuz oder genau ein SIGINT
an die PID von `eog`). Danach eintragen (Arten in den Wörtern des Werkzeugs:
`tuer_offen`, `tuer_geschlossen`, `durchgang`, `fenster`, `glas`, `spiegel`,
`moebel`, `moebelspalt`, `nische`, `wand`, `unklar`; „Flur“ als `durchgang`,
in der Bemerkung steht dann sein Wort „Flur“):

```bash
k=$(cat ~/ki_trockenlauf_kir0/aktueller_platz)
cd ~/roboter_worktrees/selbstheilung-v2; O=~/ki_trockenlauf_kir0; R=~/.local/share/amadeus/ki_erkundung/blickrunden
python3 ki_erkundung/werkzeuge/wahrheit_eintragen.py --ergebnis "$O/ki_$k/ergebnis.json" --runden "$R" \
  --name "$(cat "$O/${k}_name.txt")" --ausgaenge NR … --arten NR=ART … \
  --ausgang-ohne-nummer JA_ODER_NEIN --bemerkung "WÖRTLICH"
```

Die Großbuchstaben sind Platzhalter: `NR` die Nummern, die laut Christopher
offene Türen oder Durchgänge in ein Zimmer sind (die Labortür an p1
mitgezählt; „Flur“ zählt nicht; bei keiner `--ausgaenge` ohne Nummer),
`JA_ODER_NEIN` seine Antwort auf (3), `WÖRTLICH` seine ganze Antwort im
Wortlaut. Dann den nächsten Platz mit P beginnen.

---

## Nach dem letzten Platz

Auswertung je Platz (nur lesend; die Angaben stehen in den Runden):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; O=~/ki_trockenlauf_kir0; R=~/.local/share/amadeus/ki_erkundung/blickrunden
for e in "$O"/ki_p*/ergebnis.json; do k=$(basename "$(dirname "$e")"); \
  python3 ki_erkundung/werkzeuge/trockenlauf_auswerten.py --ergebnis "$e" --runden "$R" \
    --bericht "$O/auswertung_$k.md" --json "$O/auswertung_$k.json" > /dev/null; echo "$k rc=$?"; done
cat "$O"/auswertung_ki_p*.md
```

Dann die Nachricht F-Flur an Christopher (Wortlaut oben).

## Abbruch

- **Bewegt sich Amadeus wider Erwarten** oder klingt etwas ungewöhnlich:
  Christopher drückt den Not-Aus; der Agent beendet den Stack mit Schritt D,
  startet nichts mehr und berichtet. Den Not-Aus setzt nur Christopher
  zurück (LAB-1 §4).
- Hängt ein Werkzeug (keine neue Zeile über 5 Minuten): genau ein SIGINT an
  seine PID, kein zweites; dann Schritt D, Mitteilung 5, mit dem nächsten
  Platz weiter.
- Keine Parameter ändern, um einen Schritt „durchzubringen“.

## Bericht

Datei `~/ki_erkundung_bericht_kir0.md`, ohne Bilder, Scans, Karten,
Koordinaten und Adressen, ohne den Inhalt der Wahl-Dateien:

1. Stand (HEAD), die Zeile `src-Aenderungen`, `tests.txt`, `umgebung.txt`.
2. F0 und Christophers Antwort wörtlich.
3. Je Platz: die Bitte P und seine Antwort; `pruefung.txt`, aus
   `vorpruefung.txt` die Zeilen zu „Motorschreiber“ und „Fahrbefehl“ und
   alle Zeilen `[FEHL]`; „bereit“; `pK_start.txt`, **`pK_wahl.txt` ganz**
   (ohne Pfade), **`pK_messen.txt` ganz** (falls vorhanden),
   `pK_aufraeumen.txt`, `pK_nummern.txt`, die Frage W und seine Antwort
   wörtlich (mit einer Nachfrage, falls gestellt), der Befehl
   `wahrheit_eintragen.py`.
4. `auswertung_ki_pK.md` aller Plätze ganz.
5. Die Tabellen T-1, U-1, S-0 und S-1 je Platz, H-1 bis H-7 mit dem
   Gemessenen und „trifft zu“, „trifft nicht zu“ oder „nicht beurteilbar“;
   dazu je Platz die Einordnung der KI neben Christophers Angabe.
6. F-Flur und Christophers Antwort wörtlich.
7. Alles, was nicht lief oder abwich, mit Meldung. Keine Deutung.

## Ende

Kein Commit, kein Push. Bericht an Christopher.

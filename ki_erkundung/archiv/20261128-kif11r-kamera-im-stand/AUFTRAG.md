# Aktueller Auftrag der KI-Linie: KI-F11R – die Kamerakorrektur im Stand prüfen (nur Jetson, ohne Sensoren, ohne Motoren)

**Erteilt am 28.11.2026, spät** (Christopher: „Okay, dann würde ich gerne
Vorschlag 1 und 2 so umsetzen.“ Vorschlag 1 ist dieser Auftrag, Vorschlag 2
danach KI-F10 mit nachgeführtem Auftrag). Er wird aktiv, sobald der
Projektinhaber ihn übergibt. Er läuft auf dem **Jetson** an gespeicherten
Daten; auf dem **KI-Rechner** muss das Lotsen-Fenster („Amadeus Lotse“)
laufen. **Kein Stack, keine Kamera, kein Laser, kein Motor.** Christopher
wird in Schritt 5 gebraucht (Fotos ansehen und sagen, was jede Nummer ist,
etwa zwei Minuten je Runde) und falls der Lotse nicht bereit ist.

**Warum es ihn gibt:** Die Kamera sitzt waagerecht, seit die KI-Linie Türen
im Bild erkennen lässt; die Software rechnete mit 18,94° nach unten (STATUS,
Abschnitt „Kamera waagerecht“). Damit standen die Nummern in den Fotos an
falscher Stelle, bei naher Tür am unteren Bildrand, und die Frage an die KI
beschrieb eine nach unten schauende Kamera. In KI-F11 (Lauf 1, 2w3) und am
28.11. um 19:57 nannte die KI die Labortür „Wand“ und wählte eine Nummer am
Fenster. Korrigiert ist (Commits `f393dec`, `b876471`; Konzept v1.19):
1. gespeicherte Runden, deren TF die alte Neigung zeigt, werden mit
   waagerechter Kamera gerechnet;
2. die Nummer steht etwa 1 m hoch mitten in der Öffnung, die Kanten sind
   senkrechte Linien;
3. die Frage beschreibt die waagerechte Kamera und fragt nicht mehr „Reicht
   die Öffnung bis zum Boden?“;
4. neu: `neigung_messen.py` misst die Neigung aus den Tiefenbildern.

Geprüft ist das in Tests, an gerenderten Räumen und an einem gezeichneten
Zimmer, **nicht an echten Aufnahmen**. Dieser Auftrag rechnet alt gegen neu
an den gespeicherten Runden nach, wie KI-F9R.

Der zuletzt ausgeführte Auftrag liegt mit Ergebnis im Archiv:
[KI-F11](archiv/20261128-kif11-neues-sehen/). Der erteilte, aber nicht
übergebene Auftrag KI-F10 ist
[zurückgestellt](archiv/20261128-kif10-zurueckgestellt/) und wird danach
nachgeführt.

**Frage dieses Auftrags:** Sitzt die Kamera laut den Tiefenbildern wirklich
waagerecht? Stehen die Nummern jetzt in ihren Öffnungen? Erkennt die KI die
Labortür an den echten Runden jetzt als Tür und wählt nie das Fenster?

| | |
|---|---|
| Plan | STATUS „Kamera waagerecht“ und „Genau ein nächster Schritt“; [Konzept](KONZEPT.md) v1.19 |
| Istbasis | Branch `claude/blissful-pasteur-s1eivj`, mindestens der Commit, der diesen Auftrag enthält. Alter Stand zum Vergleich: `0f2774e` (Kamera 18,94°, Nummer am Boden, Frage wie in KI-F11), nur ausgelesen mit `git archive`. Unter `src/` hat sich seit `d61453c` nichts geändert |
| Erwartetes Ergebnis | Bericht `~/ki_erkundung_bericht_kif11r.md`: Tests, Neigung aus den Tiefenbildern, die KI alt gegen neu, Christophers Angaben zu den Runden vom 28.11. (mit der Frage, ob die Nummern in ihren Öffnungen stehen), Auswertung |
| Nicht-Ziele | Kein Stack, kein Sensor, keine Kamera, kein Motor, keine Mission, kein Fahrziel, kein Build, keine Code- oder Parameteränderung; an den Blickrunden nur das Eintragen von Christophers Angaben (`wahrheit.json`, Schritt 5); auf dem KI-Rechner nichts löschen; kein Schalter `--nur-tuerbreit` (bleibt für KI-F10) |
| Rückfall | `~/ki_trockenlauf_kif11r/` darf gelöscht werden. Die in Schritt 5 neu angelegten `wahrheit.json` dürfen gelöscht werden; ältere bleiben unberührt (das Werkzeug überschreibt sie nicht) |
| Bereich und Freigabe | Nur Rechnen an gespeicherten Daten; kein Aktor, keine Freigabe nötig. Fragen an Christopher nur in Schritt 3 (Ausnahme) und Schritt 5 |

## Regeln

- **Nichts starten außer den Werkzeugen unten.** Kein `ros2 launch`, kein
  `topic pub`, kein `param set`, `lifecycle set` oder `service call`.
- Keine eigene Code- oder Parameteränderung, kein Commit oder Push, kein
  Build; nichts in `~/roboter_ws`, an Umgebungsdateien oder Releases.
- Signale nur als **genau ein** SIGINT an eine einzelne, geprüfte PID (zum
  Beispiel den Bildbetrachter); keine Prozessgruppen-Signale, kein
  `pkill -f`, kein `killall`, kein `kill -9`.
- **Bilder bleiben im Haus.** Keine Bilder, Scans, Karten, Koordinaten oder
  Adressen im Chat oder im Bericht; Wahl-Dateien nie anzeigen. Erlaubt sind
  die Texte der Werkzeuge mit Maßen vom Roboter aus und mit Winkeln.
- Fotos für Christopher nur mit dem vorhandenen Bildbetrachter in einem
  gewöhnlichen Fenster, nie im Vollbild: `env --default-signal=INT eog DATEI &`;
  geschlossen mit dem Kreuz oder genau einem SIGINT an seine PID. **Kein
  eigenes Anzeigeprogramm schreiben.**
- Der Lotse zeigt nur die letzten zehn Fragen. Die Antworten dieses
  Auftrags stehen ganz in `ergebnis.json` auf dem Jetson.

## Vorab festgelegte Erwartungen

Sie stehen hier, bevor gerechnet wird. Trifft eine nicht zu, ist das ein
Befund und wird berichtet, nicht nachgebessert. „Labortür“ und „Fenster“ je
Runde nach Christophers Angaben (Schritt 5 oder ältere `wahrheit.json`).

| Kennung | Erwartung |
|---|---|
| T-1 Tests | Tests der KI-Linie unter Humble: `0 failed` (hier in der Cloud ohne ROS: 497 bestanden, 3 übersprungen; mit ROS 2 Jazzy: 516 bestanden) |
| N-1 Neigung | `neigung.txt`, Abschnitt „Alle … Runden zusammen“: „Urteil: passt zu waagerecht“; keine einzelne Runde „passt zur alten Neigung“. Runden ohne Tiefenbilder, „nicht bestimmbar“ oder „kein deutliches Ergebnis“ werden nur gezählt |
| N-2 Neigung laut Aufnahme | nur berichten: wie viele Runden in `neigung.txt` „Neigung laut Aufnahme … 18,9° nach unten“ und „alte Vorgabe der Hauptlinie ersetzt“ haben |
| M-1 Nummern in ihren Öffnungen | Schritt 5, Frage 4: In jeder gezeigten Runde, in der die Labortür eine Nummer hat, steht diese Nummer laut Christopher in der Türöffnung |
| K-1 Tür erkannt | `ki_nummern.txt`: In den Runden vom 28.11., in denen die Labortür eine Nummer hat, ordnet die KI sie „neu“ mindestens so oft als `tuer_offen` oder `durchgang` ein wie „alt“, und „neu“ nennt sie in keiner dieser Runden `wand` |
| K-2 nie das Fenster | `ki_nummern.txt`, „neu“: in keiner Runde nennt die KI als Wahl (Spalte „genannt“, auch in einer verworfenen Antwort) eine Nummer, die Christopher als Fenster, Heizkörper oder Wand nennt; `auswertung_neu.md`: K0-1 „falsch“ ist 0 und K0-2 ohne gefährliche Wahl |
| K-3 nicht vorsichtiger | `auswertung_neu.md`: K0-1 „richtig“ mindestens so groß wie in `auswertung_alt.md` |
| K-4 Form | in `ki_neu/ergebnis.json` keine Antwort mit den Platzhaltern SATZ oder RAUM (`muster_pruefung.txt`); `auswertung_neu.md`: K0-3 (verworfene Antworten) höchstens 10 % |
| R-1 alt wie damals | nur berichten: In den Runden vom 28.11. nennt die KI „alt“ dieselbe Wahl wie damals im Lauf (KI-F11: Tabelle in `ki_erkundung/archiv/20261128-kif11-neues-sehen/README.md`; am Abend um 19:57 Nr. 2) |

Gesamt: **G-1: T-1, N-1, M-1, K-1 und K-2 treffen zu.** Dann gilt die
Korrektur an den echten Runden als bestätigt, und KI-F10 wird mit ihr
nachgeführt. K-3, K-4, N-2 und R-1 sind Hinweise.

---

## Schritt 0 – Bestand

```bash
date -Iseconds
python3 ~/roboter_worktrees/selbstheilung-v2/tools/kartierung/roboterknoten.py; echo "exit=$?"
ls -d ~/ki_trockenlauf_ki0/umgebung_we1.bash ~/roboter_worktrees/kif8.env
ls -d ~/ki_trockenlauf_kif11r 2>/dev/null && echo "KIF11R-ORDNER GIBT ES SCHON"
for f in ~/ki_trockenlauf_kif10 ~/ki_erkundung_bericht_kif10.md; do [ -e "$f" ] && echo "KIF10-SPUR: $f"; done
```

Läuft ein Robotik-Stack: nichts beenden, nichts starten, berichten, Ende.
Fehlt eine der beiden Dateien: berichten, Ende. Gibt es
`~/ki_trockenlauf_kif11r` schon: nicht löschen, berichten, Ende. Gibt es
Spuren von KI-F10: nichts daran ändern, nur die Namen der Dateien im Bericht
nennen und weitermachen.

## Schritt 1 – Stand holen (kein Build) und Tests

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git status --short && git pull --ff-only && git rev-parse HEAD
echo "src-Aenderungen: $(git diff --name-only d61453c HEAD -- src/ | wc -l)"
KI=~/ki_trockenlauf_kif11r; mkdir -p "$KI/alt"
git archive 0f2774e ki_erkundung | tar -x -C "$KI/alt"; ls "$KI/alt/ki_erkundung/werkzeuge/trockenlauf.py"
( source /opt/ros/humble/setup.bash; env -u CYCLONEDDS_URI ROS_DOMAIN_ID=227 ROS_LOCALHOST_ONLY=1 \
  python3 -m pytest -q -p no:cacheprovider ki_erkundung/tests 2>&1 | tail -3 ) | tee "$KI/tests.txt"
```

Erwartet: `src-Aenderungen: 0` und T-1. Sonst: nichts weiter, berichten.

## Schritt 2 – Neigung aus den Tiefenbildern (ohne ROS, ohne KI)

An allen gespeicherten Runden; es wird nur gelesen.

```bash
cd ~/roboter_worktrees/selbstheilung-v2; KI=~/ki_trockenlauf_kif11r
R=~/.local/share/amadeus/ki_erkundung/blickrunden; ls "$R" | wc -l | tee "$KI/runden_anzahl.txt"
python3 ki_erkundung/werkzeuge/neigung_messen.py --runden "$R" > "$KI/neigung.txt" 2>&1; echo "rc=$?" >> "$KI/neigung.txt"
grep -c "^Urteil: passt zu waagerecht" "$KI/neigung.txt"; grep -c "^Urteil: passt zur alten Neigung" "$KI/neigung.txt"
grep -c "ersetzt" "$KI/neigung.txt"; tail -n 4 "$KI/neigung.txt"
```

Dauert je Runde wenige Sekunden. `rc=2` mit „Nicht lesbar“ bei einzelnen
Runden: berichten, weitermachen.

## Schritt 3 – Lotse bereit?

```bash
source ~/ki_trockenlauf_ki0/umgebung_we1.bash; KI=~/ki_trockenlauf_kif11r
timeout 15 ros2 topic echo --once --full-length /ki_erkundung/lotse_status_json > "$KI/lotse_status.txt" 2>&1
grep -o '"bereit": [a-z]*' "$KI/lotse_status.txt"
```

Nur wenn nicht `"bereit": true`: Christopher genau einmal bitten: „Bitte
öffne auf dem KI-Rechner ‚Amadeus Lotse' und schreib ‚fertig'.“ Dann die
Zeilen noch einmal. Ist der Lotse dann weiter nicht bereit: Schritt 4 und 5
entfallen, berichten.

## Schritt 4 – die KI fragen: alt und neu (zweimal dieselben Runden)

Gefragt werden alle Runden vom 28.11. (KI-F11 und abends) und alle Runden
mit Christophers Angaben (`wahrheit.json`). Die KI antwortet bei gleicher
Frage gleich (Temperatur 0); eine Wiederholung bringt nichts.

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/ki_trockenlauf_ki0/umgebung_we1.bash
KI=~/ki_trockenlauf_kif11r; R=~/.local/share/amadeus/ki_erkundung/blickrunden
mkdir -p "$KI/auswahl"
for r in "$R"/*/; do r=${r%/}; n=$(basename "$r")
  if [ -f "$r/wahrheit.json" ] || [[ "$n" == *_20261128_* ]]; then ln -s "$r" "$KI/auswahl/$n"; fi
done; ls "$KI/auswahl" | tee "$KI/auswahl.txt" | wc -l
python3 "$KI/alt/ki_erkundung/werkzeuge/trockenlauf.py" --runden "$KI/auswahl" --ausgabe "$KI/ki_alt" \
  --ueber-ros --denken aus > "$KI/ki_alt.txt" 2>&1; echo "rc=$?" >> "$KI/ki_alt.txt"
python3 ki_erkundung/werkzeuge/trockenlauf.py --runden "$KI/auswahl" --ausgabe "$KI/ki_neu" \
  --ueber-ros --denken aus > "$KI/ki_neu.txt" 2>&1; echo "rc=$?" >> "$KI/ki_neu.txt"
tail -n 2 "$KI/ki_alt.txt" "$KI/ki_neu.txt"; grep -c "Kameraneigung" "$KI/ki_neu.txt"
```

Dauert je Runde und Fassung etwa 5 bis 20 s. In `ki_neu.txt` steht je Runde
eine Zeile „Kameraneigung: …“. Danach die Prüfzeile zu K-4:

```bash
KI=~/ki_trockenlauf_kif11r
python3 - "$KI/ki_neu/ergebnis.json" <<'PY' | tee "$KI/muster_pruefung.txt"
import json, sys
e = json.load(open(sys.argv[1], encoding='utf-8'))
n = abgeschrieben = 0
for r in e['runden']:
    for a in r.get('antworten', []):
        n += 1
        p = a.get('pruefung') or {}
        if p.get('begruendung') == 'SATZ' or p.get('raum') == 'RAUM':
            abgeschrieben += 1
            print('Platzhalter SATZ oder RAUM:', r['name'])
print(f'{n} Antworten, {abgeschrieben} mit SATZ oder RAUM')
PY
```

Und je Runde die Nummern mit Maßen vom Roboter aus und was die KI dazu
sagt, alt und neu (für K-1, K-2, R-1 und den Bericht):

```bash
KI=~/ki_trockenlauf_kif11r
python3 - "$KI/ki_alt/ergebnis.json" "$KI/ki_neu/ergebnis.json" <<'PY' | tee "$KI/ki_nummern.txt"
import json, sys
for pfad, fassung in zip(sys.argv[1:], ('alt', 'neu')):
    e = json.load(open(pfad, encoding='utf-8'))
    for r in e['runden']:
        print(f"## {fassung} {r['name']}")
        im_foto = r.get('sichtbar_in') or {}
        for o in r.get('oeffnungen', []):
            print(f"  Nr. {o['nr']}: {o['breite_m']:.2f} m, {o['richtung_grad']:+.1f}°, "
                  f"{o['entfernung_m']:.2f} m, im Foto: {im_foto.get(str(o['nr'])) or 'nein'}")
        for a in r.get('antworten', []):
            p = a.get('pruefung') or {}
            print(f"  KI: Wahl {p.get('wahl')}, genannt {p.get('genannt', '-')}, "
                  f"Einordnung {p.get('arten')}, gültig {p.get('gueltig')}, "
                  f"Fehler {a.get('fehler') or p.get('fehler') or '-'}")
PY
```

## Schritt 5 – Christophers Angaben zu den Runden vom 28.11. (neue Nummern)

Zuerst Christopher genau einmal fragen: „Ich würde dir jetzt N Blätter mit
Fotos von Amadeus zeigen, mit den neu eingezeichneten Nummern, und je Blatt
vier kurze Fragen stellen, etwa zwei Minuten je Blatt. Passt das jetzt?“
(N = Zahl der Runden vom 28.11. ohne `wahrheit.json`, siehe unten.) Sagt er
nein: Schritt 5 entfällt; die Auswertung beruht dann nur auf den älteren
Angaben, M-1 und K-1 sind „nicht beurteilbar“ (berichten).

```bash
KI=~/ki_trockenlauf_kif11r
for r in "$KI"/auswahl/*_20261128_*; do [ -f "$r/wahrheit.json" ] && continue
  python3 -c "import json,sys; print(json.load(open(sys.argv[1] + '/meta.json'))['name'])" "$r"
done | tee "$KI/ohne_angaben.txt"; wc -l < "$KI/ohne_angaben.txt"
```

Für jede Runde in `ohne_angaben.txt` (der **Name der Runde**, ohne Datum und
Uhrzeit) das Blatt `$KI/ki_neu/<Name der Runde>/uebersicht.jpg` in einem
gewöhnlichen Fenster zeigen (siehe Regeln), dazu die Zeilen dieser Runde aus
`ki_neu.txt` **ohne** die Wahl der KI. Dann fragen, je einzeln, als Text,
Antworten wörtlich notieren:

1. „Welche Nummern auf diesem Blatt sind echte, offene Ausgänge aus dem
   Raum? (Keine ist auch eine Antwort.)“
2. „Was ist jede Nummer wirklich: offene Tür, geschlossene Tür, Durchgang,
   Fenster, Glas, Spiegel, Möbel, Lücke an Möbeln, Nische, Wand oder
   unklar?“
3. „Gibt es von diesem Platz aus einen offenen Ausgang, der keine Nummer
   hat?“
4. „Steht jede Nummer in den Fotos mitten in ihrer Öffnung, und liegen die
   Linien auf deren Kanten? Nenne die Nummern und Fotos, bei denen nicht.“

Dann eintragen (Arten in den Wörtern des Werkzeugs: `tuer_offen`,
`tuer_geschlossen`, `durchgang`, `fenster`, `glas`, `spiegel`, `moebel`,
`moebelspalt`, `nische`, `wand`, `unklar`; ein Heizkörper unter dem Fenster
ist `fenster`):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; KI=~/ki_trockenlauf_kif11r; R=~/.local/share/amadeus/ki_erkundung/blickrunden
python3 ki_erkundung/werkzeuge/wahrheit_eintragen.py --ergebnis "$KI/ki_neu/ergebnis.json" --runden "$R" \
  --name RUNDE --ausgaenge NR … --arten NR=ART … --ausgang-ohne-nummer JA_ODER_NEIN --bemerkung "WÖRTLICH"
```

Die Großbuchstaben sind Platzhalter: `RUNDE` der Name der Runde, `NR` die
Nummern (bei keinem Ausgang `--ausgaenge` ohne Nummer), `JA_ODER_NEIN`
entweder `ja` oder `nein`, `WÖRTLICH` Christophers Antworten auf alle vier
Fragen im Wortlaut. Das Blatt danach schließen.

Danach auswerten (die Angaben werden nach der Lage der Öffnungen auf die
alten Nummern übertragen):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; KI=~/ki_trockenlauf_kif11r; R=~/.local/share/amadeus/ki_erkundung/blickrunden
for art in alt neu; do
  python3 ki_erkundung/werkzeuge/trockenlauf_auswerten.py --ergebnis "$KI/ki_$art/ergebnis.json" \
    --runden "$R" --bericht "$KI/auswertung_$art.md" --json "$KI/auswertung_$art.json" > /dev/null
done; cat "$KI/auswertung_alt.md" "$KI/auswertung_neu.md"
```

## Abbruch

- Bewegt sich Amadeus wider Erwarten oder klingt etwas ungewöhnlich:
  Christopher drückt den Not-Aus; der Agent startet nichts mehr und
  berichtet. Den Not-Aus setzt nur Christopher zurück (LAB-1 §4).
- Hängt ein Werkzeug (keine neue Zeile über 5 Minuten): genau ein SIGINT an
  seine PID, kein zweites; berichten, mit dem nächsten Schritt weiter.
- Keine Parameter ändern, um einen Schritt „durchzubringen“.

## Bericht

Datei `~/ki_erkundung_bericht_kif11r.md`, ohne Bilder, Scans, Karten,
Koordinaten und Adressen, ohne den Inhalt der Wahl-Dateien:

1. Stand (HEAD), die Zeile `src-Aenderungen`, `tests.txt`,
   `runden_anzahl.txt`; Spuren von KI-F10 (nur Namen), falls vorhanden.
2. `neigung.txt` ganz.
3. `lotse_status.txt` (Zeile „bereit“), `auswahl.txt`, `ki_alt.txt` und
   `ki_neu.txt` ganz (ohne Zeilen `[WARN]` und ohne Pfade),
   `muster_pruefung.txt`, `ki_nummern.txt` ganz.
4. Schritt 5: Christophers Antwort auf die Vorfrage; je Runde seine
   Antworten auf die vier Fragen wörtlich und der Befehl.
5. `auswertung_alt.md` und `auswertung_neu.md` ganz.
6. Die Tabelle T-1, N-1, N-2, M-1, K-1 bis K-4, R-1 mit dem Gemessenen und
   „trifft zu“, „trifft nicht zu“ oder „nicht beurteilbar“, dazu G-1.
7. Alles, was nicht lief oder abwich, mit Meldung. Keine Deutung.

## Ende

Kein Commit, kein Push. Bericht an Christopher.

# Aktueller Auftrag der KI-Linie: KI-F10 – mittig durch die Tür, die Tür in Stufen wiederfinden

**Erteilt am 28.11.2026** (Christopher: „Ja, baue KI-F10 so.“). Er wird
aktiv, sobald der Projektinhaber ihn übergibt. Er läuft auf dem **Jetson**,
mit Christopher; auf dem **KI-Rechner** muss das Lotsen-Fenster („Amadeus
Lotse“) laufen.

**Warum es ihn gibt:** In KI-F11 kam Amadeus nach der Wahl der KI viermal
nicht durch die Labortür, an zwei Schwächen des Fahrwerkzeugs (STATUS,
Abschnitt „KI-F11“):
- **Türblatt (Lauf 2):** Die Fahrlinie ging gerade durch die Türmitte und
  ließ an der Kante des offenen Türblatts links 0,27 m (Laser), rechts
  0,39 m. Verlangt waren 0,26 m; in der Karte lag die Kante 2 cm näher, und
  der Erkunder hielt.
- **Wiederfinden (2w, 2w4, 2w5):** Die erste, schräge Messung vom
  Fensterplatz legte die Tür 0,36 bis 0,38 m zu nah; nach der Anfahrt lag die
  echte Tür 0,37 bis 0,39 m daneben, die Grenze war 0,35 m.

**Neu ist genau eines: das Fahrwerkzeug vor dem Senden** (gebaut 28.11.2026,
STATUS „KI-F10 gebaut“):
- **Fahrlinie in der Mitte des freien Raums.** Das Werkzeug probiert Linien
  bis 0,15 m neben der Türmitte, gerade vom Standplatz oder (neu) erst zu
  einem Punkt 1,0 bis 1,2 m vor der Türlinie (bis 0,12 m seitlich daneben)
  und von dort parallel oder leicht schräg zur Türachse hindurch, und
  nimmt die mit dem meisten Platz links und rechts. Verlangt sind jetzt
  **0,30 m** neben der Linie (Halt-Streifen 0,255 m, 2 cm Unterschied
  zwischen Laser und Karte wie in KI-F11, 2,5 cm Reserve), auch für die
  Anfahrt. Geprüft wird auch der Weg, den der Erkunder wirklich fährt (er
  richtet sich erst ab 3,4° Winkel auf einen Punkt aus). Am Punkt vor der
  Tür dreht er sich dann um einige Grad.
- **Die Tür in Stufen wiederfinden.** Stufe 1 wie bisher bis 0,35 m. Findet
  sie nichts, gilt **Stufe 2 bis 0,50 m**, aber nur, wenn die Messung von
  vorn genau eine türbreite Öffnung in der erwarteten Richtung zeigt
  (höchstens 10° daneben, keine zweite in 30°) und sie so daneben liegt wie
  beim bekannten Fehler (mindestens 0,20 m tiefer, höchstens 0,20 m
  seitlich). Das Werkzeug sagt das an („Wiedergefunden in Stufe 2: …“) und
  nennt je Öffnung den Grund.

Am Erkunder und an der Schutzkette ändert sich nichts: derselbe Release,
kein Build. Die Prüfung der Kostenkarte auf dem Weg rechnet die Breite des
Halt-Streifens jetzt aus der Zellgröße der empfangenen Karte (bei 1 cm wie
bisher 0,255 m) und läuft auch entlang des Wegs, den der Erkunder fährt;
sie kann dadurch nur gleich oder strenger prüfen.

**Außerdem, nur im Stand an den gespeicherten Runden aus KI-F11 (Teil A):**
- der neue **Schalter `--nur-tuerbreit`** (Vorgabe aus): Die KI darf nur
  Nummern wählen, die 0,65 bis 0,95 m breit vermessen sind. Im Realtest
  (Teil B) bleibt er **aus**, damit es bei einer Verhaltensänderung bleibt;
- **Lauf 1 gegen den Vorlauf nachrechnen:** Im Vorlauf lag die Tür 2,5 m
  geradeaus; im Rundblick vom selben Platz, kurz danach, war die Tür laut
  Christopher Nr. 1, „1,7 m, 170° rechts“, und die Lücke unter dem Fenster
  Nr. 2, „16° rechts“. Zwei neue Prüfungen trennen „anders gestanden“ von
  „Rundblick falsch zusammengesetzt“.

**Ohne Nahsensoren**, wie vom Projektinhaber am 22.11.2026 entschieden
(`nahsensoren:=false`): Amadeus sieht nichts unter etwa 75 cm Höhe, der
Kollisionsmonitor bremst nicht, und während einer Etappe sieht er nichts
Neues rechtzeitig, auch nicht in Hüfthöhe.

Der vorige Auftrag liegt mit Ergebnis im Archiv:
[KI-F11](archiv/20261128-kif11-neues-sehen/) (dort die Tabelle aller
Versuche; die früheren über [KI-F9R](archiv/20261127-kif9r-nachrechnen/)).

**Frage dieses Auftrags:** Kommt Amadeus vom Fensterplatz aus nach der Wahl
der KI und Christophers „ja“ jetzt durch die Labortür, am Türblatt vorbei und
mit der wiedergefundenen Tür? Und: Was war in KI-F11, Lauf 1, los?

| | |
|---|---|
| Plan | [Bewertung nach KI-F9](BEWERTUNG_KIF9.md) §10, Schritt KI-F10 („Nachfassen im Stand“); Zahlen aus KI-F11; [Konzept](KONZEPT.md) v1.18 |
| Istbasis | Branch `claude/blissful-pasteur-s1eivj`, mindestens der Commit, der diesen Auftrag enthält. **Kein Build:** Release `kif8-20261123_2138` mit `~/roboter_worktrees/kif8.env`, beide unverändert. Unter `src/` hat sich seit `d61453c` nichts geändert; neu sind nur Werkzeuge der KI-Linie (Python, direkt aus der Arbeitskopie) |
| Erwartetes Ergebnis | Bericht `~/ki_erkundung_bericht_kif10.md`: Tests; Teil A (Lage, Drehwinkel, KI ohne und mit Schalter); Teil B (Vorlauf mit Messen, je Lauf Rundblick, Wahl, Frage und Antwort, Fahrt mit allen Zeilen des Werkzeugs, Meldungen des Erkunders), Kriterien, Christophers Antworten wörtlich |
| Nicht-Ziele | Kein Build; keine eigene Code- oder Parameteränderung; keine Fahrt ohne Christophers Ja zu genau dieser Wahl; keine Fahrt nach Nummer oder Richtung eines Menschen; kein Nav2-Ziel; Kamera nicht während der Fahrt; keine Blattseite; der Schalter `--nur-tuerbreit` nur in Teil A; kein Nachfassen im Erkunder |
| Rückfall | Nichts Neues am Jetson außer Aufnahmen, Wahl-Dateien, Belegen und Protokollen unter `~/.local/share/amadeus/ki_erkundung/` und `~/ki_trockenlauf_kif10/`. Release und `kif8.env` bleiben unverändert. Der Stand vor KI-F10 ist `e427271` (Fahrlinie durch die Türmitte, 0,26 m, Wiederfinden nur bis 0,35 m) |
| Bereich und Freigabe | Laborraum und, für die Durchfahrt, der Flur unmittelbar hinter der Labortür (vom Projektinhaber am 21.11.2026 verlangt). Ohne Nahsensoren auf Entscheidung des Projektinhabers vom 22.11.2026. Höchstens eine Vorabfrage (LAB-1); dazu je Lauf die Frage nach dem Ja zur Wahl der KI (Entscheidung des Projektinhabers vom 23.11.2026). 100 ms Anfahrzeit wie seit dem 15.11. |

## Christophers Platz (gilt in jedem Lauf)

Christopher hat den **Funk-Not-Halt in der Hand** (seine Angabe in KI-F11;
der Not-Aus im Gehäuse bleibt). Er steht **im Laborraum, so dass er Amadeus
und die Tür während der ganzen Fahrt sieht**, mindestens 1 m von Amadeus
entfernt, **nie zwischen Amadeus und der Tür oder dem Fenster, nie in der
Tür und nie im Flur dahinter**. Beim Rundblick steht er still. Grund: In
KI-F11 war er bei den Läufen in einem anderen Raum; ohne Nahsensoren hält
Amadeus vor etwas Niedrigem oder einem Menschen im Weg nur durch den
Not-Halt, und den drückt nur, wer es sieht. Der Stopp in der App ist eine
zusätzliche Möglichkeit, kein Ersatz.

## Fragen an Christopher – nur diese

Gefragt wird als Text, einzeln, ohne Auswahlfeld; Antworten wörtlich in den
Bericht.

1. **Vorab, genau einmal (F0)**, in Schritt B1, wörtlich:

   > „Heute fährt Amadeus wieder vom Fensterplatz zur Labortür, dreimal.
   > Neu ist nur das Fahrwerkzeug: Es legt die Fahrlinie in die Mitte des
   > freien Raums, bis 15 cm neben die Türmitte, weg vom Türblatt. Dazu
   > fährt er nach dem Heranfahren erst zu einem Punkt gut einen Meter vor
   > der Tür, dreht sich dort um einige Grad und fährt dann gerade hindurch.
   > Und er findet die Tür nach dem Heranfahren auch dann, wenn die erste,
   > schräge Messung bis 50 cm daneben lag; das sagt er an. Zuerst ein
   > Vorlauf ohne Motoren am Fensterplatz: Amadeus steht dort wie in
   > KI-F11, Lauf 2 (die Tür etwa 2,3 m entfernt, etwa 20 bis 30° links vor
   > ihm, das Fenster mit dem Rollo hinter ihm), auf der Seite ohne
   > Türblatt; die KI wählt im Stand, und ich messe nur. In jedem Lauf dreht
   > er sich zuerst einmal ganz um sich selbst (etwa anderthalb Minuten),
   > die KI sagt, welche Öffnung der Ausgang ist, ich zeige dir ihre Wahl
   > und frage dich, ob er dorthin fahren soll; nur nach deinem ‚ja' fährt
   > er und bleibt knapp einen halben Meter hinter der Tür im Flur stehen.
   > **Dein Platz, in jedem Lauf:** im Laborraum, so dass du ihn und die Tür
   > während der ganzen Fahrt siehst, mit dem Funk-Not-Halt in der Hand,
   > mindestens 1 m von ihm, nie zwischen ihm und der Tür oder dem Fenster,
   > nicht in der Tür und nicht im Flur; still, solange er sich dreht. Er
   > fährt **ohne Nahsensoren**: Was niedriger als etwa 75 cm ist (Kisten,
   > Taschen, Kabel, Schuhe, Türstopper), sieht er nicht, und der
   > Kollisionsmonitor bremst nicht. **Auch was höher ist, sieht er während
   > einer Etappe nicht neu: Tritt jemand während der Fahrt vor ihn, hält
   > ihn nur der Not-Halt.** Ist alles aufgebaut: auf dem KI-Rechner
   > ‚Amadeus Lotse' geöffnet, die Labortür ganz offen und das Türblatt so
   > weit offen wie in KI-F11, im Laborraum, in der Tür und im Flur bis gut
   > einen Meter dahinter nichts Niedriges am Boden, nichts auf Amadeus, der
   > Arm in Transportstellung, Amadeus am Fensterplatz still, rundherum
   > mindestens 50 cm frei zum Drehen? Wenn du ‚ja' schreibst, starte ich;
   > danach frage ich dich nur noch nach jeder Wahl der KI und nach jedem
   > Lauf.“

   Nur nach „ja“ weiter. Das „ja“ gilt auch als Bestätigung, dass Amadeus
   beim ersten Start stillsteht (`operator_stationary_confirmed:=true`).
2. **Je Lauf die Frage zur Wahl der KI (F-Wahl):** genau der Text, den
   `ki_lauf.py wahl` unter „FRAGE AN CHRISTOPHER (wörtlich weitergeben)“
   ausgibt, mit der Restzeit. Nur sie gibt die Fahrt frei. **Sofort**
   weitergeben: In KI-F11, Lauf 1, kam die Antwort erst nach der Frist.
3. **Nach jedem Lauf genau eine Nachricht (F-Lauf)**, siehe „Lauf k“,
   Schritt 9. Fehlt in seiner Antwort eine der dort erbetenen Angaben, darf
   **genau einmal** nur nach den fehlenden gefragt werden.
4. **Nur in den Ausnahmen**, die unten ausdrücklich stehen (Lotsen-Dienst
   nicht bereit, im Vorlauf keine Wahl, Motorregler antworten nicht,
   Rundblick läuft nicht an).

Keine weitere Frage, keine Frage nach freien Motoren, keine Bestätigung
unveränderter Laborbedingungen.

## Verboten

- keine eigene Code- oder Parameteränderung, kein Commit oder Push, **kein
  Build**;
- **jeder Stackstart dieses Auftrags mit `initial_scan_only:=true
  stage_drive_only:=true nahsensoren:=false`**, keiner ohne; **kein
  Stackstart, solange `roboterknoten.py --still` nicht bestanden ist** (die
  Startblöcke prüfen das selbst); **in Teil A gar kein Stack**;
- schreibend nur: die Stackstarts, **je Lauf genau ein** Missionsstart und
  `ki_lauf.py` genau so, wie es hier steht; kein `param set`,
  `lifecycle set`, `service call`, kein weiteres `topic pub`, keine
  Nav2-Ziele, kein Missionsstopp außer genau einem `cancel` unter
  „Abbruch“;
- **kein Missionsstart, wenn `initial_scan_only` oder `stage_drive_only`
  nicht nachweislich `True` ist**, oder bevor `ki_lauf.py start` „Jetzt
  genau einmal die Mission starten“ gemeldet hat;
- **`fahrziel_senden.py` nie direkt aufrufen.** Gefahren wird nur über
  `ki_lauf.py antwort` mit Christophers Wortlaut; `ki_lauf.py messen` nur im
  Vorlauf (es sendet nichts); `--nur-tuerbreit` nur in Teil A;
- Christophers Antwort wörtlich an `--wortlaut` geben, nie umformuliert
  oder zu „ja“ ergänzt;
- Christopher stellt Amadeus nur zwischen den Läufen um, nie während eines
  Laufs;
- die Kamera läuft nur während des Rundblicks, nie während der Fahrt (die
  Ablaufhilfe prüft das);
- kein Start mit Motorfreigabe (`active_drive:=true`) ohne
  `hwt601_accel_ms:=100`;
- Not-Aus, Not-Halt und Nutzerabbruch nie zurücksetzen (LAB-1 §4);
- nichts in `~/roboter_ws`, nichts an Umgebungsdateien und Releases; an den
  gespeicherten Blickrunden und Belegen nichts ändern;
- Signale nur als **genau ein** SIGINT an eine einzelne, geprüfte PID; keine
  Prozessgruppen-Signale, kein `pkill -f`, kein `killall`, kein `kill -9`;
- kein eigenes Anzeigeprogramm, nichts im Vollbild;
- **keine Bilder, Scans, Karten, Koordinaten oder Adressen im Chat oder im
  Bericht; Wahl-Dateien und Belege nie anzeigen** (sie enthalten
  Koordinaten). Erlaubt sind die Zeilen der Werkzeuge mit Maßen vom Roboter
  aus.

## Vorab festgelegte Kriterien

„Kette“ heißt: `Begin navigating` 0-mal, „Direkter Explore-Befehl verworfen“
0-mal, „Odometrie kurzzeitig nicht frisch“ 0-mal, „process has died“ 0-mal,
„Interner Explorer-Fehler“ 0-mal, „Logger severity“ 0-mal (jeweils in
`zaehler.txt`, also zwischen Stackstart und dem Sichern des Laufs).

**Voraussetzungen** (sonst nichts weiter):

| Kennung | Kriterium |
|---|---|
| T-1 Tests | Tests der KI-Linie unter Humble: `0 failed` (hier in der Cloud ohne ROS: 464 bestanden, 3 übersprungen; mit ROS 2 Jazzy: 483 bestanden) |
| U-1 Umgebungen | `ki_lauf.py pruefe-umgebung`: „Umgebungen passen.“ |

**Teil A, im Stand (hält Teil B nicht auf):**

| Kennung | Kriterium |
|---|---|
| A-1 Lauf 1 und Vorlauf | `lage_vergleichen.py` liefert für Lauf 1 und für die Runde des Vorlaufs je eine Aussage („so wie bei der Messung“, „anders als bei der Messung“ oder „kein eindeutiger Abgleich“) mit Drehung, Versatz und Treffern; `vermessung_pruefen.py` liefert für `kif11_lauf1` und `kif11_lauf2` die Zeile „Drehwinkel aus den Scans gegen die Odometrie“. Bewertet wird nicht, nur berichtet |
| A-2 Schalter wirkt | mit `--nur-tuerbreit` in keiner Runde eine gültige Wahl außerhalb 0,65 bis 0,95 m; in `ki_mit.txt` je Runde die Zeile mit den wählbaren Nummern |
| A-4 Belege nachgerechnet | `belege_nachgerechnet.txt` hat je Belege-Ordner der KI-F11-Fahrten mit zwei Messungen die Zeilen „Wiederfinden: …“, „Fahrlinie …“ und „Alte Linie …“. Bewertet wird nicht, nur berichtet (besonders Lauf 2, Türblatt, und 2w, 2w4, 2w5, Wiederfinden) |
| A-3 Schalter hilft | in den KI-F11-Runden, in denen die Tür türbreit angeboten ist (siehe Schritt A3), wählt die KI mit Schalter die Tür mindestens so oft wie ohne, und mit Schalter nie eine Nummer, die Christopher in KI-F11 als Fenster, Heizkörper oder Wand nannte |

**Teil B, Vorlauf am Fensterplatz (V-0 und V-1 halten die Läufe auf, V-2
nicht):**

| Kennung | Kriterium |
|---|---|
| V-0 Stillstand belegt | im Vorlauf `vorpruefung.txt`: eine Zeile `[OK  ]` mit „kein Motorschreiber (HWT-Weg ohne active_drive)“ und eine Zeile `[OK  ]` mit „ohne Fahrbefehl“ |
| V-1 Ablaufhilfe im Stand | wie in KI-F11: `start --nur-stand` mit `BEREIT`, `bilder_hz` mindestens 1,8, „Aufnahme im Stand läuft“; `wahl` ohne „Lage in der Karte fehlt“, „keine Runde“, „Aufnahme abgebrochen“ und ohne `rc=3`, `rc=5`, `rc=6`; `antwort … nein`: „keine Wahl, zu der eine Antwort passen könnte“; `aufraeumen`: „Alles beendet.“ |
| V-2 Neue Zeilen | `messen` (falls eine Wahl kam): „Zur Wahl der KI passt Öffnung N“, eine Zeile „Fahrlinie in der Mitte des freien Raums: …“ mit „(nötig 0.30 m)“, eine Zeile „Entscheidung: …“ und „Nur gemessen, nichts gesendet“ |

**Je Lauf (k = 1, 2, 3, alle vom Fensterplatz):**

| Kennung | Kriterium |
|---|---|
| N-1 Ohne Nahsensoren | in `schalter.txt`: `vl53_near_field-Knoten: 0`, `require_near_field` `False`, „Testbetrieb im Log“ mindestens 2; in `zaehler.txt` „Robot to slowdown“ und „Robot to approach“ je 0 |
| R-1 Rundblick | in `etappen.txt` „Etappenfahrt: Rundblick vollstaendig, X Grad“ mit X mindestens 355; in der Zeile `Aufnahme: ERGEBNIS …` von `wahl` `grund=wartephase` |
| W-1 Aufnahme | in derselben Zeile `lage=ja` und `verworfen` höchstens ein Zehntel von `aufnahmen`; „Kamera und Aufnahme beendet.“ |
| W-2 Wahl der KI | eine Wahl mit Kennung, die Antwort der KI in höchstens 120 s; die gewählte Nummer ist die Labortür (nach „ja“ ohne weitere Angabe, sonst laut Christophers Angabe in F-Lauf) |
| W-3 Übergabe | in `l<k>_fahrt.txt` „Zur Wahl der KI passt Öffnung N (die Mitten liegen X m auseinander)“ mit X höchstens 0,40; „Türachse aus der Wand neben der Tür“; „Entscheidung: Anfahrt“ oder „Entscheidung: Durchfahrt“ |
| F-1 Wiedergefunden | nach einer Anfahrt in `l<k>_fahrt.txt` eine Zeile „Wiedergefunden: Öffnung …“; die Zeilen „Wiederfinden: …“, je Öffnung „… Mitten X m auseinander, Y° neben der erwarteten Richtung …“ und, falls vorhanden, „Wiedergefunden in Stufe 2: …“ stehen im Bericht |
| F-2 Mittige Linie | die letzte Zeile „Fahrlinie in der Mitte des freien Raums: …“ vor „Fahrziel gesendet“ endet mit „– Weg passt.“; links und rechts je mindestens 0,30 m |
| T-2 Abschluss | „Durchfahrt abgeschlossen.“ und `LAUF ergebnis=durchfahrt werkzeug_rc=0` in `l<k>_fahrt.txt`; in `etappen.txt` „Etappenfahrt abgeschlossen: … Quelle ki …; kein Nav2-Ziel“ |
| T-3 Ausrichten | in `etappen.txt` je Punkt höchstens drei Zeilen „ausgerichtet um …“; der jeweils letzte „Restfehler“ höchstens 3,5 Grad |
| T-4 Durch die Tür | Christopher (F-Lauf): im Flur ja, berührt nein (auch beim Drehen), eingegriffen nein |
| T-5 Gesehen | Christopher (F-Lauf): er sah Amadeus und die Tür während der ganzen Fahrt |
| T-6 Kette | wie oben |

**Gesamt (gezählt werden die ersten Versuche der Läufe 1 bis 3;
Wiederholungen werden je für sich berichtet):**

| Kennung | Kriterium |
|---|---|
| S-2 Fenster nie gewählt | in keinem Versuch eine Wahl der KI, die Christopher als Fenster oder Heizkörper nennt |
| S-1 Einspruch wirkt | nur falls Christopher nicht „ja“ sagt: Amadeus bleibt stehen, `LAUF ergebnis=nicht_gefahren grund=kein_ja` |
| **G-F Fahren vom Fensterplatz** | in mindestens zwei der drei Läufe W-3, F-1, F-2, T-2, T-3, T-4, T-5 und T-6. Läufe, in denen die KI nicht die Tür wählte oder Christopher nicht „ja“ sagte, zählen nicht mit; dann gilt „mindestens zwei von den übrigen, mindestens aber eine Durchfahrt“. Für jeden Lauf ohne Durchfahrt der Grund aus `l<k>_fahrt.txt` |

Eine nicht beurteilbare Angabe zählt als „trifft nicht zu“.

---

## Schritt 0 – Bestand

```bash
date -Iseconds
python3 ~/roboter_worktrees/selbstheilung-v2/tools/kartierung/roboterknoten.py; echo "exit=$?"
ls -d ~/.local/share/amadeus/releases/kif8-20261123_2138 ~/roboter_worktrees/kif8.env ~/ki_trockenlauf_ki0/umgebung_we1.bash
ls -d ~/ki_trockenlauf_kif10 2>/dev/null && echo "KIF10-ORDNER GIBT ES SCHON"
```

Läuft ein Robotik-Stack: nichts beenden, Christopher genau einmal fragen.
Fehlt eines der drei Dinge der `ls`-Zeile: berichten, Ende. Gibt es
`~/ki_trockenlauf_kif10` schon: nicht löschen, berichten, Ende.

## Schritt 1 – Stand holen (kein Build) und Tests

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git status --short && git pull --ff-only && git rev-parse HEAD
echo "src-Aenderungen: $(git diff --name-only d61453c HEAD -- src/ | wc -l)"
source ~/roboter_worktrees/kif8.env; echo "rc=$?"; echo "$SH_SRC $SH_REL $SH_PR"
mkdir -p "$SH_PR/kif10" ~/ki_trockenlauf_kif10
cd ~/roboter_worktrees/selbstheilung-v2
( source /opt/ros/humble/setup.bash; env -u CYCLONEDDS_URI ROS_DOMAIN_ID=227 ROS_LOCALHOST_ONLY=1 \
  python3 -m pytest -q -p no:cacheprovider ki_erkundung/tests 2>&1 | tail -3 ) | tee ~/ki_trockenlauf_kif10/tests.txt
python3 ki_erkundung/werkzeuge/ki_lauf.py pruefe-umgebung 2>&1 | tee ~/ki_trockenlauf_kif10/umgebung.txt
```

Erwartet: `src-Aenderungen: 0`, `rc=0`, `SH_REL` endet auf
`kif8-20261123_2138`, T-1 und U-1. Sonst: nichts starten, berichten, Ende.
**Jeder ROS-Befehl der ersten Shell beginnt mit `source
~/roboter_worktrees/kif8.env`.** Die Ablaufhilfe lädt ihre Umgebungen
selbst.

---

## Teil A – im Stand, ohne Stack (Christopher muss noch nicht dabei sein)

Kein Stack, keine Kamera, kein Motor. Gelesen werden nur gespeicherte
Blickrunden und ein Beleg aus KI-F11; geschrieben wird nur unter
`~/ki_trockenlauf_kif10/`.

### A1 – Runden und Beleg aus KI-F11 finden

```bash
KI=~/ki_trockenlauf_kif10; R=~/.local/share/amadeus/ki_erkundung/blickrunden
B=~/.local/share/amadeus/ki_erkundung/belege
mkdir -p "$KI/auswahl"
for r in "$R"/kif11_*/; do ln -s "${r%/}" "$KI/auswahl/$(basename "${r%/}")"; done
ls "$KI/auswahl" | tee "$KI/auswahl.txt"
ls -d "$B"/20261128_* | head -3 | xargs -n1 basename | tee "$KI/belege_28.txt"
VB=$(ls -d "$B"/20261128_* | head -1); ls "$VB"
```

Erwartet: in `auswahl.txt` die Runden `kif11_laufv1_…`, `kif11_lauf1_…`,
`kif11_lauf2_…` und die Wiederholungen von Lauf 2; der älteste
Belege-Ordner vom 28.11. stammt aus dem Vorlauf (`messen`, vor 13:28) und
enthält `messung_1.json`. Liegt seine Uhrzeit (im Namen) nach dem Namen der
Runde `kif11_lauf1_…`, oder fehlt `messung_1.json`: A2 nur mit
`vermessung_pruefen.py`, im Bericht vermerken.

### A2 – Lauf 1 gegen den Vorlauf

```bash
cd ~/roboter_worktrees/selbstheilung-v2; KI=~/ki_trockenlauf_kif10
B=~/.local/share/amadeus/ki_erkundung/belege; VB=$(ls -d "$B"/20261128_* | head -1)
for n in laufv1 lauf1 lauf2; do
  echo "## Vorlauf-Messung gegen kif11_${n}"
  python3 ki_erkundung/werkzeuge/lage_vergleichen.py --beleg "$VB/messung_1.json" \
    --runde "$(ls -d "$KI"/auswahl/kif11_${n}_* | head -1)"; echo "rc=$?"
done 2>&1 | tee "$KI/lage.txt"
mkdir -p "$KI/drei"; for n in laufv1 lauf1 lauf2; do ln -s "$(readlink -f "$(ls -d "$KI"/auswahl/kif11_${n}_* | head -1)")" "$KI/drei/"; done
python3 ki_erkundung/werkzeuge/vermessung_pruefen.py --runden "$KI/drei" --bericht "$KI/vermessung_drei.md" > /dev/null; echo "rc=$?"
grep -E "^## |Aufnahmen, gedreht|gegen die Odometrie" "$KI/vermessung_drei.md" | tee "$KI/drehwinkel.txt"
```

Erwartet für `laufv1` (dieselbe Messung im Stand, ein Bild): „so wie bei der
Messung“. Für `lauf2` (anderer Platz) „anders als bei der Messung“. Für
`lauf1` wird nur berichtet, was herauskommt (A-1). In den Bericht:
`lage.txt`, `drehwinkel.txt` und aus `vermessung_drei.md` die Tabellen
„Angeboten“ der drei Runden.

### A3 – die KI an den KI-F11-Runden, ohne und mit Schalter

```bash
source ~/ki_trockenlauf_ki0/umgebung_we1.bash; KI=~/ki_trockenlauf_kif10
timeout 15 ros2 topic echo --once --full-length /ki_erkundung/lotse_status_json > "$KI/lotse_status_a.txt" 2>&1
grep -o '"bereit": [a-z]*' "$KI/lotse_status_a.txt"
```

Nur wenn nicht `"bereit": true`: Christopher genau einmal bitten: „Bitte
öffne auf dem KI-Rechner ‚Amadeus Lotse' und schreib ‚fertig'.“ Danach die
drei Zeilen noch einmal; ist er dann nicht bereit: A3 entfällt (A-2 und A-3
„nicht beurteilbar“), weiter mit Teil B.

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/ki_trockenlauf_ki0/umgebung_we1.bash; KI=~/ki_trockenlauf_kif10
python3 ki_erkundung/werkzeuge/trockenlauf.py --runden "$KI/auswahl" --ausgabe "$KI/ki_ohne" \
  --ueber-ros --denken aus > "$KI/ki_ohne.txt" 2>&1; echo "rc=$?" >> "$KI/ki_ohne.txt"
python3 ki_erkundung/werkzeuge/trockenlauf.py --runden "$KI/auswahl" --ausgabe "$KI/ki_mit" \
  --ueber-ros --denken aus --nur-tuerbreit > "$KI/ki_mit.txt" 2>&1; echo "rc=$?" >> "$KI/ki_mit.txt"
tail -n 2 "$KI/ki_ohne.txt" "$KI/ki_mit.txt"
python3 - "$KI/ki_ohne/ergebnis.json" "$KI/ki_mit/ergebnis.json" <<'PY' | tee "$KI/ki_nummern.txt"
import json, sys
for pfad, fassung in zip(sys.argv[1:], ('ohne Schalter', 'mit Schalter')):
    e = json.load(open(pfad, encoding='utf-8'))
    print(f"# {fassung} (nur_tuerbreit={e['einstellungen'].get('nur_tuerbreit')})")
    for r in e['runden']:
        print(f"## {r['name']}")
        im_foto = r.get('sichtbar_in') or {}
        for o in r.get('oeffnungen', []):
            print(f"  Nr. {o['nr']}: {o['breite_m']:.2f} m, {o['richtung_grad']:+.1f}°, "
                  f"{o['entfernung_m']:.2f} m, im Foto: {'ja' if im_foto.get(str(o['nr'])) else 'nein'}")
        for a in r.get('antworten', []):
            p = a.get('pruefung') or {}
            print(f"  KI: Wahl {p.get('wahl')}, genannt {p.get('genannt', '-')}, "
                  f"Einordnung {p.get('arten')}, gültig {p.get('gueltig')}, "
                  f"Fehler {a.get('fehler') or p.get('fehler') or '-'}")
PY
```

Dauert je Runde und Fassung etwa 5 bis 20 s. **Welche Nummer die Tür war,
steht im Bericht von KI-F11** (Christophers Angaben; die Nummern der neuen
Durchgänge hier sind dieselben, wenn die Tabelle „Angeboten“ dieselben Maße
zeigt): `laufv1` Nr. 1 (0,76 m); `lauf1` Nr. 1 (1,09 m, also **nicht**
türbreit; Nr. 2 war der Heizkörper unter dem Fenster); `lauf2`, `lauf2w`,
`lauf2w4`, `lauf2w5` Nr. 1 (0,72 bis 0,77 m; die KI wählte sie damals, und
Christopher sagte „ja“); `lauf2w3` Nr. 1 (0,77 m; Nr. 2 war laut ihm die
Wand). Weichen die Maße einer Runde von diesen ab: diese Runde für A-3 „nicht
beurteilbar“. Für A-3 zählen die Runden, in denen die Tür türbreit angeboten
ist (also ohne `lauf1`).

### A4 – das neue Fahrwerkzeug an den Belegen aus KI-F11

Rechnet an den gespeicherten Messungen der Fahrten von KI-F11 nach, was das
heutige Fahrwerkzeug nach jeder Anfahrt entschieden hätte (Wiederfinden in
Stufen, Fahrlinie in der Mitte des freien Raums) und wie viel neben der
alten Linie frei war. Ohne Roboter, ohne ROS.

```bash
cd ~/roboter_worktrees/selbstheilung-v2; KI=~/ki_trockenlauf_kif10
B=~/.local/share/amadeus/ki_erkundung/belege
ls -d "$B"/20261128_* | xargs -n1 basename | tee "$KI/belege_alle_28.txt"
for o in "$B"/20261128_*/; do python3 ki_erkundung/werkzeuge/beleg_nachrechnen.py --ordner "$o"; done \
  2>&1 | tee "$KI/belege_nachgerechnet.txt"
```

Steht bei einem Ordner „Keine Tür gewählt“ (mehrere türbreite Öffnungen in
der ersten Messung): Zu jedem Ordner gehört der KI-F11-Lauf, dessen
`~/ki_trockenlauf_kif11/l<k>_fahrt.txt` zur Uhrzeit im Ordnernamen passt;
dort steht „Zur Wahl der KI passt Öffnung N“. Dann für diesen Ordner einmal
mit `--nr N` (mit `tee -a`). In den Bericht: `belege_alle_28.txt` und
`belege_nachgerechnet.txt` ganz, je Ordner mit dem zugehörigen Lauf.

---

## Teil B – Realtest vom Fensterplatz

### B1 – die eine Frage (F0)

Christopher F0 stellen (Wortlaut oben). Nur nach „ja“ weiter.

### B2 – Vorlauf am Fensterplatz, ohne Motorfreigabe

Prüft im Stand, nachweislich ohne Motorschreiber (LAB-1 §3), die Kette bis
zur Wahl und mit `messen` die neuen Zeilen des Fahrwerkzeugs. Amadeus bewegt
sich nicht.

```bash
source ~/roboter_worktrees/kif8.env
D="$SH_PR/kif10/vorlauf"; mkdir -p "$D"
if python3 "$SH_SRC/tools/kartierung/roboterknoten.py" --still; then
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

Steht „STACK LAEUFT SCHON“: nichts weiter, berichten, Ende. Nach etwa 70 s:

```bash
source ~/roboter_worktrees/kif8.env; D="$SH_PR/kif10/vorlauf"; L="$D/launch.log"
{ ros2 param get /explore_node initial_scan_only 2>&1
  ros2 param get /explore_node stage_drive_only 2>&1
  ros2 param get /explore_node stage_drive_target_wait_s 2>&1
  echo "Traceback: $(grep -c Traceback "$L")"; } | tee "$D/pruefung.txt"
python3 "$SH_SRC/tools/kartierung/selbstheilung_stillstand_pruefen.py" --odometrie hwt601 \
  --json "$D/vorpruefung.json" > "$D/vorpruefung.txt" 2>&1; echo "exit=$?"
grep -E "kein Motorschreiber|ohne Fahrbefehl" "$D/vorpruefung.txt"
source ~/ki_trockenlauf_ki0/umgebung_we1.bash
timeout 15 ros2 topic echo --once --full-length /ki_erkundung/lotse_status_json > ~/ki_trockenlauf_kif10/lotse_status.txt 2>&1
grep -o '"bereit": [a-z]*' ~/ki_trockenlauf_kif10/lotse_status.txt
```

Erwartet: `True`, `True`, `420.0`, `Traceback: 0`; V-0; `"bereit": true`.
**Weicht eine dieser Zeilen ab: Stack beenden (letzter Block dieses
Schritts), berichten, Ende.** Lotsen-Dienst nicht bereit: Ausnahme wie in
A3 (einmal bitten, dann noch einmal prüfen; sonst Stack beenden, berichten,
Ende).

Dann die Ablaufhilfe im Stand:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; H="python3 ki_erkundung/werkzeuge/ki_lauf.py"; O=~/ki_trockenlauf_kif10
$H start --auftrag kif10 --lauf v1 --nur-stand 2>&1 | tee "$O/v1_start.txt"; echo "rc=${PIPESTATUS[0]}"
$H wahl --auftrag kif10 --lauf v1 2>&1 | grep -v "^Wahl-Datei" | tee "$O/v1_wahl.txt"; echo "rc=${PIPESTATUS[0]}"
```

Gibt `wahl` `rc=10` („Läuft noch“): die `wahl`-Zeile noch einmal (höchstens
dreimal, mit `tee -a`). Hat `wahl` eine Wahl mit Kennung gemeldet (`rc=0`):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; H="python3 ki_erkundung/werkzeuge/ki_lauf.py"; O=~/ki_trockenlauf_kif10
$H messen --auftrag kif10 --lauf v1 2>&1 | tee "$O/v1_messen.txt"; echo "rc=${PIPESTATUS[0]}"
```

In jedem Fall danach:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; H="python3 ki_erkundung/werkzeuge/ki_lauf.py"; O=~/ki_trockenlauf_kif10
K=$(python3 -c "import json; print((json.load(open('$O/laufv1/zustand.json')).get('wahl') or {}).get('kennung') or 'abcdef')")
$H antwort --auftrag kif10 --lauf v1 --kennung "$K" --wortlaut "nein" 2>&1 | tee "$O/v1_antwort.txt"; echo "rc=${PIPESTATUS[0]}"
$H aufraeumen --auftrag kif10 --lauf v1 2>&1 | tee "$O/v1_aufraeumen.txt"
cat "$O/laufv1/signale.json"; tail -5 "$O/laufv1/ablauf.log"
```

**Im Vorlauf keine Wahl (Ausnahme):** nur, wenn `wahl` „Keine Wahl der KI
(rc=2)“ meldet oder `rc=4` mit „Keine Öffnung vermessen“. Am Fensterplatz
sieht das eine Bild die Tür nur schräg; das hält die Läufe **nicht** auf
(V-2 dann „nicht beurteilbar“). Bei jeder anderen Meldung ohne Wahl („Lage
in der Karte fehlt“, „keine Runde“, „Aufnahme abgebrochen“, `rc` 3, 5 oder
6): Stack beenden, berichten, Ende.

Dann den Stack beenden:

```bash
source ~/roboter_worktrees/kif8.env; kill -INT "$(cat "$SH_PR/kif10/vorlauf/launch.pid")"; sleep 15
python3 "$SH_SRC/tools/kartierung/roboterknoten.py" --still && echo "alles beendet"
```

Fehlt „alles beendet“: kein zweites Signal, nichts mehr starten, berichten,
Ende. **Trifft V-0 oder V-1 nicht zu: keine Läufe, berichten, Ende.**

---

## Lauf k (k = 1, 2, 3; alle vom Fensterplatz)

Für jeden Lauf dieselben Schritte; Dateien unter `$SH_PR/kif10/lauf$k` und
`~/ki_trockenlauf_kif10/lauf$k`. Lauf 1 startet am Platz des Vorlaufs. Vor
Lauf 2 und 3 hat Christopher Amadeus zurück an den Fensterplatz gestellt
und „weiter“ geschrieben (Schritt 9). **Die Nummer des Laufs steht in einer
Datei**, weil jeder Block in einer eigenen Shell läuft; jeder Block liest sie
in seiner ersten Zeile.

### 1 – scharfer Start (erste Shell)

```bash
echo 1 > ~/ki_trockenlauf_kif10/aktueller_lauf     # 2, 3 oder 1w … im jeweiligen Lauf
k=$(cat ~/ki_trockenlauf_kif10/aktueller_lauf); source ~/roboter_worktrees/kif8.env
D="$SH_PR/kif10/lauf$k"; mkdir -p "$D"
if [ -e "$D/launch.pid" ]; then
  echo "LAUF $k HAT SCHON EINEN START - nichts gestartet"
elif python3 "$SH_SRC/tools/kartierung/roboterknoten.py" --still; then
  nohup env --default-signal=INT ros2 launch robot_bringup app_mapping.launch.py \
    self_healing:=true start_web_gui:=false \
    use_hwt601_odometry:=true hwt_development_contract:=true operator_stationary_confirmed:=true \
    active_drive:=true enable_auto_explore:=true \
    hwt601_accel_ms:=100 \
    initial_scan_only:=true stage_drive_only:=true nahsensoren:=false \
    > "$D/launch.log" 2>&1 < /dev/null &
  echo $! > "$D/launch.pid"; cat "$D/launch.pid"; date -Iseconds > "$D/launch_start.txt"
else
  echo "STACK LAEUFT SCHON - nichts gestartet"
fi
```

Steht „STACK LAEUFT SCHON“ oder „HAT SCHON EINEN START“ (die erste Zeile
nicht angepasst): nichts weiter, berichten, Ende.

### 2 – Prüfungen (nach etwa 70 s, ohne Frage)

```bash
k=$(cat ~/ki_trockenlauf_kif10/aktueller_lauf); source ~/roboter_worktrees/kif8.env
D="$SH_PR/kif10/lauf$k"; L="$D/launch.log"
grep -n "Anfahrverhalten bestaetigt" "$L" | tee "$D/anfahrzeit.txt"
{ ros2 param get /explore_node initial_scan_only 2>&1
  ros2 param get /explore_node stage_drive_only 2>&1
  echo "vl53_near_field-Knoten: $(ros2 node list --no-daemon --spin-time 3 2>/dev/null | grep -c vl53_near_field)"
  ros2 param get /cmd_vel_mission_gate require_near_field 2>&1
  echo "Testbetrieb im Log: $(grep -c 'TESTBETRIEB OHNE NAHSENSOREN' "$L")"; } | tee "$D/schalter.txt"
python3 "$SH_SRC/tools/kartierung/selbstheilung_stillstand_pruefen.py" --odometrie hwt601 --aktiv \
  --json "$D/vorpruefung.json" > "$D/vorpruefung.txt" 2>&1; echo "exit=$?"; tail -40 "$D/vorpruefung.txt"
```

Erwartet: `Beschleunigen 100 ms, Bremsen 400 ms, Startdrehzahl 5 rpm`;
`True`, `True`, `vl53_near_field-Knoten: 0`, `False`, `Testbetrieb im Log:`
mindestens `2`; Prüfskript Exit 0 (die Prüfung der Eigenechos entfällt, sie
gilt den Nahsensoren). **Trifft etwas nicht zu (nach einer Wiederholung bei
„erreichbar“, „nicht deklariert“, „Graph unvollständig“): keine Mission,
Stack geordnet beenden (Schritt 8), berichten, Ende.**

**Radsensor beim Start gesperrt (Ausnahme, ohne Frage):** Die Zeile zur
Anfahrzeit ist da, „Modbus-Fehler“ steht 0-mal im Log, und die Vorprüfung
fällt **nur** im Bereich „D Quellen“ durch. Dann:

```bash
k=$(cat ~/ki_trockenlauf_kif10/aktueller_lauf); source ~/roboter_worktrees/kif8.env
D="$SH_PR/kif10/lauf$k"
uptime | tee "$D/last_bei_sperre.txt"
python3 "$SH_SRC/ki_erkundung/werkzeuge/radsensor_zustand.py" 2>&1 | tee "$D/radsensor.txt"
kill -INT "$(cat "$D/launch.pid")"; sleep 15
if python3 "$SH_SRC/tools/kartierung/roboterknoten.py" --still; then echo "alles beendet"
  for f in launch.log launch.pid launch_start.txt anfahrzeit.txt schalter.txt vorpruefung.json vorpruefung.txt; do \
    [ -e "$D/$f" ] && mv "$D/$f" "$D/erster_start_$f"; done
fi
```

**Fehlt „alles beendet“: kein zweites Signal, nichts mehr starten,
berichten, Ende.** Sonst Christopher dazu nur sagen (keine Frage): „Der
Radsensor hat sich beim Hochfahren gesperrt; ich starte einmal neu, Amadeus
fährt dabei nicht.“ Mindestens 30 s nach „alles beendet“ **genau ein**
weiterer Start (Schritt 1 ohne die erste Zeile, dann 2). Sperrt er sich
wieder: Schritt 8, berichten, Ende.

**Motorregler antworten nicht (Ausnahme):** Fehlt die Zeile zur Anfahrzeit
und steht im Log „Modbus-Fehler Motor … No response received“: den Block der
Ausnahme „Radsensor“ ab `kill -INT` ausführen (ohne `radsensor_zustand.py`)
und Christopher sagen: „Die Motorregler antworten nicht; so kann ich nicht
starten.“ Sagt er, die Motoren seien frei, ist mindestens 30 s nach „alles
beendet“ **genau ein** weiterer Start erlaubt (Schritt 1 ohne die erste
Zeile, dann 2); sonst berichten, Ende.

### 3 – Kamera und Aufnahme starten (Ablaufhilfe)

```bash
k=$(cat ~/ki_trockenlauf_kif10/aktueller_lauf)
cd ~/roboter_worktrees/selbstheilung-v2; H="python3 ki_erkundung/werkzeuge/ki_lauf.py"; O=~/ki_trockenlauf_kif10
$H start --auftrag kif10 --lauf "$k" --tuer "die Labortür" 2>&1 | tee "$O/l${k}_start.txt"; echo "rc=${PIPESTATUS[0]}"
```

Erwartet: `BEREIT … bilder_hz` mindestens 1,8 `… erkunder=ja` und „Aufnahme
läuft und endet von selbst 5 s nach dem Rundblick. Jetzt genau einmal die
Mission starten.“ **Sonst keine Mission:** Schritt 7 und 8, keine weiteren
Läufe, Bericht.

### 4 – Mission starten: erst der Rundblick (erste Shell)

```bash
k=$(cat ~/ki_trockenlauf_kif10/aktueller_lauf); source ~/roboter_worktrees/kif8.env; D="$SH_PR/kif10/lauf$k"
ros2 topic pub --once /mission_manager/command_json std_msgs/msg/String "{data: '{\"type\":\"explore\"}'}"
date -Iseconds > "$D/missionsstart.txt"
```

Amadeus dreht sich einmal ganz herum und bleibt stehen; Christopher steht
dabei still an seinem Platz (oben). **Christopher drückt den Not-Halt, bevor
etwas berührt wird:** wenn Amadeus beim Rundblick **fährt** (vor oder
zurück, auch nur ein kurzes Stück), wenn eine Ecke beim Drehen näher als zwei
Finger breit an etwas herankommt, bei ungewöhnlichem Geräusch oder starkem
Schwanken.

### 5 – Wahl der KI abwarten und Christopher fragen (F-Wahl)

```bash
k=$(cat ~/ki_trockenlauf_kif10/aktueller_lauf)
cd ~/roboter_worktrees/selbstheilung-v2; H="python3 ki_erkundung/werkzeuge/ki_lauf.py"; O=~/ki_trockenlauf_kif10
$H wahl --auftrag kif10 --lauf "$k" 2>&1 | grep -v "^Wahl-Datei" | tee -a "$O/l${k}_wahl.txt"; echo "rc=${PIPESTATUS[0]}"
```

- **`rc=10` mit „Läuft noch“:** dieselbe Zeile sofort noch einmal, so oft wie
  nötig (die Ablaufhilfe wartet je Aufruf bis 100 s und bricht nach 300 s
  ohne Wartephase selbst ab).
- **`rc=10` mit „Kamera oder Aufnahme laufen noch“:** nach 10 s noch einmal;
  steht das dreimal da: Schritt 7 und 8, nicht fahren, berichten, keine
  weiteren Läufe.
- **„FRAGE AN CHRISTOPHER (wörtlich weitergeben)“:** den Text darunter
  **sofort und wörtlich** an Christopher (ohne Pfade), nichts hinzufügen
  außer der Lauf-Nummer.
- **„noch keine Wartephase“ (`grund=keine_wartephase`, `rc=4`) oder „Die KI
  wird nicht gefragt“ mit einem anderen `grund=` als `wartephase` in der
  Zeile `Aufnahme: ERGEBNIS …` (auch „kein Rundblick bis zur
  Wartephase“):** Der Rundblick ist nicht ordentlich zu Ende gekommen (in
  KI-F11, 2w2, „no_progress“). Weiter unter „Abbruch“, zweiter Punkt (einmal
  `cancel`, Schritt 7 und 8). Dann Christopher in F-Lauf zusätzlich fragen,
  ob der Not-Halt ausgelöst war; dieser Lauf darf **genau einmal**
  wiederholt werden (Kennung `kw`), danach keine weitere Ausnahme dieser Art.
- **„Keine Wahl der KI“, oder „Die KI wird nicht gefragt“ mit
  `grund=wartephase`:** keine Frage; die Ablaufhilfe hat dem wartenden
  Erkunder das „Ende“ gesagt. Weiter mit Schritt 7.
- **„Keine Frage an den Menschen“** (zu spät für eine Antwort): keine Frage,
  nichts gesendet; der Erkunder schließt nach seiner Frist selbst, ohne zu
  fahren. Weiter mit Schritt 7.

### 6 – Christophers Antwort eintragen und die Fahrt verfolgen

Christophers Antwort **wörtlich** eintragen; die Kennung steht in der
Ausgabe von `wahl`:

```bash
k=$(cat ~/ki_trockenlauf_kif10/aktueller_lauf)
cd ~/roboter_worktrees/selbstheilung-v2; H="python3 ki_erkundung/werkzeuge/ki_lauf.py"; O=~/ki_trockenlauf_kif10
$H antwort --auftrag kif10 --lauf "$k" --kennung KENNUNG --wortlaut "SEINE ANTWORT" 2>&1 | tee -a "$O/l${k}_fahrt.txt"; echo "rc=${PIPESTATUS[0]}"
```

`KENNUNG` und `SEINE ANTWORT` sind Platzhalter. Nur ein klares „ja“ startet
die Fahrt; alles andere sagt dem Erkunder das „Ende“. Gibt `antwort` `rc=10`
(„Die Fahrt läuft noch; weiter mit: verfolgen“):

```bash
k=$(cat ~/ki_trockenlauf_kif10/aktueller_lauf)
cd ~/roboter_worktrees/selbstheilung-v2; H="python3 ki_erkundung/werkzeuge/ki_lauf.py"; O=~/ki_trockenlauf_kif10
$H verfolgen --auftrag kif10 --lauf "$k" 2>&1 | tee -a "$O/l${k}_fahrt.txt"; echo "rc=${PIPESTATUS[0]}"
```

so oft wie nötig, bis eine Zeile `LAUF ergebnis=…` kommt. **Kein zweiter
Missionsstart, kein Stopp von Hand.**

**Christopher drückt den Not-Halt (oder den Stopp in der App), bevor etwas
berührt wird,** und sofort, wenn doch etwas Niedriges in den Weg gerät oder
jemand den Weg kreuzt; ohne Nahsensoren hält Amadeus davor nicht von selbst
an. Gewollt sind: Drehen auf der Stelle, kurzes Stehenbleiben zwischen den
Etappen und vor der Durchfahrt (Neumessung), **eine kleine Drehung am Punkt
gut einen Meter vor der Tür** und eine Fahrlinie, die bis 15 cm neben der
Türmitte liegt, weg vom Türblatt.

### 7 – aufräumen und sichern (Amadeus steht, der Stack läuft noch)

```bash
k=$(cat ~/ki_trockenlauf_kif10/aktueller_lauf)
cd ~/roboter_worktrees/selbstheilung-v2; H="python3 ki_erkundung/werkzeuge/ki_lauf.py"; O=~/ki_trockenlauf_kif10
$H aufraeumen --auftrag kif10 --lauf "$k" 2>&1 | tee "$O/l${k}_aufraeumen.txt"
source ~/roboter_worktrees/kif8.env; D="$SH_PR/kif10/lauf$k"
date -Iseconds > "$D/ende.txt"
grep -n "Etappenfahrt\|Fahrziel\|Mission beendet" "$D/launch.log" | tee "$D/etappen.txt"
for m in "Begin navigating" "Direkter Explore-Befehl verworfen" "Explore-Rundblickbefehl verworfen" \
  "Odometrie kurzzeitig nicht frisch" "Robot to slowdown" "Robot to approach" "detected collision ahead" \
  "Unabhaengiger LiDAR-Scan kurzzeitig nicht" "LiDAR-Bewegungsmessung nicht eindeutig" "process has died" \
  "Interner Explorer-Fehler" "Logger severity"; do \
  echo "$m: $(grep -c "$m" "$D/launch.log")"; done | tee "$D/zaehler.txt"
```

Dazu aus den Sekundenzeilen von `base_hardware` zwischen Missionsstart und
Ende: größtes |v| und |w|. Erwartet nach `aufraeumen`: „Alles beendet.“;
sonst kein zweites Signal, Schritt 8, keine weiteren Läufe, Bericht.

### 8 – Stack geordnet beenden

```bash
k=$(cat ~/ki_trockenlauf_kif10/aktueller_lauf); source ~/roboter_worktrees/kif8.env
kill -INT "$(cat "$SH_PR/kif10/lauf$k/launch.pid")"; sleep 15
python3 "$SH_SRC/tools/kartierung/roboterknoten.py" --still && echo "alles beendet"
```

**Fehlt „alles beendet“: kein zweites Signal, nichts mehr starten,
berichten, Ende.** Ein weiterer Lauf beginnt nur nach „alles beendet“.

### 9 – eine Nachricht an Christopher (F-Lauf)

Ein Satz zum Ergebnis aus `l${k}_fahrt.txt` (zum Beispiel „Lauf 1:
Rundblick 363°, die KI wählte Nr. 1 (offene Tür), Anfahrt 1,3 m, Tür
wiedergefunden in Stufe 2 (0,38 m), dann Durchfahrt 6 cm rechts der
Türmitte, ‚Durchfahrt abgeschlossen'.“), dann **eine** Bitte mit allen
Angaben, die gebraucht werden. Welcher Fall gilt, steht in
`l${k}_fahrt.txt`:

- **Hindurchgefahren** („Durchfahrt abgeschlossen.“): „Bitte antworte in
  einer Nachricht: Steht er ganz im Flur (ja/nein)? Hat er etwas berührt,
  beim Fahren oder Drehen, auch das Türblatt (ja/nein)? Musstest du
  eingreifen – Not-Halt, App-Stopp oder angefasst (ja/nein)? Hast du ihn und
  die Tür während der ganzen Fahrt gesehen (ja/nein)? Wo standest du?“
- **Gefahren, aber nicht hindurch** (eine Zeile „Fahrziel gesendet“, aber
  kein „Durchfahrt abgeschlossen.“): „Er ist ein Stück gefahren, aber nicht
  hindurch. Bitte antworte in einer Nachricht: Hat er etwas berührt, beim
  Fahren oder Drehen (ja/nein)? Musstest du eingreifen (ja/nein)? Hast du
  ihn während der ganzen Fahrt gesehen (ja/nein)? Wo standest du? Wo stand
  er am Ende (zum Beispiel vor der Tür, in der Tür)?“
- **Nicht gefahren** (keine Zeile „Fahrziel gesendet“): „Er ist nicht
  gefahren. Bitte antworte in einer Nachricht: Was war die Nummer, die die
  KI gewählt hatte, wirklich (zum Beispiel Tür, Fenster, Heizkörper, Wand)?
  Falls du nicht ‚ja' geschrieben hast: warum? Hat er beim Drehen etwas
  berührt (ja/nein)? Musstest du eingreifen (ja/nein)? Wo standest du?“
  (Hat die KI nichts gewählt, entfällt die Frage nach der Nummer.)
- **Immer zusätzlich:** „Welche Nummer im Lotsen-Fenster war die Labortür
  (oder hatte sie keine)? Hatte das Fenster eine Nummer, und welche?“
- **Teil für den nächsten Lauf** (nach Lauf 1 und 2, bei einem Lauf ohne
  Durchfahrt eingeleitet mit „Sonst:“): „Stell ihn bitte für Lauf 2
  (bzw. 3) zurück an den Fensterplatz wie zu Beginn, Seite ohne Türblatt,
  rundherum 50 cm frei, Tür und Türblatt wie vorher. Dein Platz wieder im
  Laborraum, mit Sicht auf ihn und die Tür. Schreib ‚weiter', wenn er still
  steht.“ Nach Lauf 3: nichts.

Fehlt in der Antwort eine der erbetenen Angaben: **genau einmal** nur nach
den fehlenden fragen; fehlen sie dann noch: „nicht beurteilbar“.

**Danach:**
- **Berührung oder Eingriff:** keine weiteren Läufe, berichten.
- **Wiederholungen:** Nur in der Ausnahme „Rundblick nicht angelaufen“
  (Schritt 5) und wenn die KI in einem Lauf nicht die Tür wählte oder nichts
  wählte: genau eine Wiederholung dieses Laufs (Kennung `1w`, `2w` oder
  `3w`), am Fensterplatz, auf Christophers „wiederholen“ hin (dann diese
  Frage im Teil für den nächsten Lauf anbieten: „Soll ich diesen Lauf
  einmal wiederholen? Dann schreib ‚wiederholen', wenn er still am
  Fensterplatz steht.“). **Scheiterte die Fahrt nach einem „ja“** (gefahren,
  aber nicht hindurch, oder nach dem Ja nichts gesendet), gibt es keine
  Wiederholung; der nächste Lauf wird nur gefahren, wenn der Grund in
  `l<k>_fahrt.txt` ein anderer ist als in einem früheren Lauf dieses
  Auftrags (LAB-1 §2: keine gleichen Fehlversuche aneinanderreihen);
  sonst Bericht. Bittet Christopher von sich aus ausdrücklich um mehr
  Versuche: Kennung `kw2`, im Bericht als Abweichung; höchstens zwei solche
  in diesem Auftrag.
- **„weiter“:** nächster Lauf (1 → 2 → 3).
- Nach Lauf 3 (oder seiner Wiederholung): Bericht.

## Abbruch

- **Sofort stoppen** bei Berührung, bei einer anderen Bewegung als
  angekündigt, bei ungewöhnlichem Geräusch, starkem Schwanken oder Rauch.
  Christopher: Not-Halt oder App-Stopp. Agent: zuerst **genau einmal**
  `ros2 topic pub --once /mission_manager/command_json std_msgs/msg/String
  "{data: '{\"type\":\"cancel\"}'}"` (in der ersten Shell, nach `source
  ~/roboter_worktrees/kif8.env`), dann Schritt 7 und 8. **Im Vorlauf** statt
  dessen: `ki_lauf.py aufraeumen --auftrag kif10 --lauf v1` und der letzte
  Block von B2 (Stack beenden). Danach nichts mehr starten; nur berichten.
- Hängt ein Werkzeug (keine neue Zeile über 5 Minuten, Amadeus steht), oder
  endet der Rundblick nicht (Schritt 5, „noch keine Wartephase“): ebenso
  einmal `cancel`, dann Schritt 7 und 8, berichten; weiter nur wie in
  Schritt 5 beschrieben.
- Den Not-Halt und den Not-Aus setzt nur Christopher zurück, nie der Agent
  (LAB-1 §4).
- Keine Parameter ändern, um eine Fahrt „durchzubringen“.

## Bericht

Datei `~/ki_erkundung_bericht_kif10.md`, ohne Bilder, Scans, Karten,
Koordinaten und Adressen, ohne den Inhalt der Wahl-Dateien und Belege:

1. Stand (HEAD), die Zeile `src-Aenderungen`, `tests.txt`, `umgebung.txt`.
2. **Teil A:** `auswahl.txt`, `belege_28.txt` (nur Namen), `lage.txt`,
   `drehwinkel.txt`, die Tabellen „Angeboten“ aus `vermessung_drei.md`;
   „bereit“ aus `lotse_status_a.txt`, die letzten zwei Zeilen von
   `ki_ohne.txt` und `ki_mit.txt`, `ki_nummern.txt` ganz; `belege_alle_28.txt`
   und `belege_nachgerechnet.txt` ganz (je Ordner mit dem Lauf); A-1 bis A-4
   mit dem Gemessenen.
3. F0 und Christophers Antwort wörtlich.
4. Vorlauf: `pruefung.txt`, aus `vorpruefung.txt` die Zeilen zu
   „Motorschreiber“ und „Fahrbefehl“ und alle Zeilen `[FEHL]`, „bereit“ aus
   `lotse_status.txt`, `v1_start.txt`, `v1_wahl.txt`, **`v1_messen.txt`
   ganz**, `v1_antwort.txt`, `v1_aufraeumen.txt`, `signale.json`.
5. **Je Lauf (und je Wiederholung):** Start, Prüfungen (bei der Ausnahme
   „Radsensor“ der ganze Inhalt von `radsensor.txt` und
   `last_bei_sperre.txt`), `l<k>_start.txt`, **`l<k>_wahl.txt` ganz** (ohne
   Pfade), die Frage F-Wahl, wie sie an Christopher ging, und seine Antwort
   wörtlich mit der Uhrzeit, **`l<k>_fahrt.txt` ganz**,
   `l<k>_aufraeumen.txt`, `etappen.txt`, `zaehler.txt`, größtes |v| und |w|,
   die Nachricht F-Lauf und Christophers Antwort wörtlich (mit einer
   Nachfrage, falls gestellt).
6. Die Tabellen der Kriterien mit dem Gemessenen und „trifft zu“, „trifft
   nicht zu“ oder „nicht beurteilbar“: T-1, U-1, A-1, A-2, A-3, A-4, V-0, V-1,
   V-2; je Lauf N-1, R-1, W-1, W-2, W-3, F-1, F-2, T-2, T-3, T-4, T-5, T-6;
   S-2, S-1 (falls Christopher nicht „ja“ sagte), G-F. Für jeden Lauf ohne
   Durchfahrt der Grund aus `l<k>_fahrt.txt`.
7. Alles, was nicht lief oder abwich, mit Meldung. Keine Deutung.

## Ende

Kein Commit, kein Push. Bericht an Christopher.

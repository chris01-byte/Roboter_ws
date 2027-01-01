# Auftrag S-3 am KI-Rechner: Der Sucher schaut mit, während Amadeus fährt

Für den lokalen KI-Agenten auf dem KI-Rechner. Festgehalten am 01.01.2027. Er hat zwei
Teile: **Teil 1 vor den Fahrten** (etwa 15 Minuten), **Teil 2 danach** (etwa 10 Minuten).
Dazwischen laufen nur zwei Programme, und du hast nichts zu tun.

Gefahren wird mit einem eigenen Auftrag auf dem Jetson (K-6z in
`docs/handkartierung/AUFTRAG.md`), den ein anderer Agent dort ausführt. **Du startest und
beendest auf dem Jetson nichts, sobald Christopher diesen anderen Auftrag begonnen hat.**
Vorher nur die kurze Kameraprobe in Schritt 3. Die Fahrsoftware startest du nie.

## Warum

In S-3a fand der Sucher im Stand eine Tasse. Neu sind zwei Dinge. Das **Fundbuch** (README, „Funde
auf der Karte“): Er merkt sich, in welchem Raum sie steht. Und **Bilder auf Abruf**: Ein kleines
Programm auf dem Jetson reicht ihm ein Bildpaar nach dem anderen, statt dass die Kamera dauernd
sendet. So staut sich im langsamen WLAN nichts mehr. Amadeus fährt zweimal durch Küche,
Wohnzimmer und Labor. In Küche und Wohnzimmer steht je eine Tasse, im Labor keine. Der
Sucher schreibt zu jedem Halt auf, was er sieht.

## Regeln

Wie in S-2 und S-3a: keine Bilder ansehen, auch keine Ausschnitte; nichts ins Repository;
`amadeus-ki` und `~/roboter_ws` bleiben, wie sie sind; nichts installieren; beende nur, was
du selbst gestartet hast. Orte auf der Karte gehören nicht in den Bericht; die Werkzeuge
geben keine aus.

## Teil 1: Vor den Fahrten

### Schritt 1: Neuer Stand, Bau, Tests

Arbeitskopie holen und Umgebung laden wie in [S-2](AUFTRAG_S2.md), Schritt 1, Punkte 1, 2
und 6. **Der Sucher muss neu gebaut werden.**

```bash
cd ~/roboter_ws_sehen && colcon build --packages-select robot_interfaces semantic_perception \
  --cmake-args -DPython_EXECUTABLE=$(which python3) 2>&1 | tail -n 2
source ~/roboter_ws_sehen/install/setup.bash
for t in test_mitlesen test_abruf test_funde test_auftrag; do python3 -m unittest discover -s ki_sehen/tests -p "$t.py" 2>&1 | tail -n 1; done
for t in test_fundbuch test_zuhoeren test_knoten_s2; do python3 -m unittest discover -s src/semantic_perception/test -t src/semantic_perception -p "$t.py" 2>&1 | tail -n 1; done
```

Erwartet: zwei Pakete fertig, siebenmal `OK`. Sonst anhalten und die Ausgabe berichten.

### Schritt 2: Wie schnell ist das WLAN?

```bash
for i in 1 2 3; do ssh <jetson> 'head -c 10000000 /dev/urandom' | dd of=/dev/null bs=64k 2>&1 | tail -n 1; done
```

Der Sucher holt sich die Bilder jetzt einzeln ab; 1 Mbit/s (125 kB/s) genügt ihm. Schafft das WLAN
in zwei von drei Messungen weniger, Christopher fragen: „Dein WLAN ist gerade sehr langsam (… Mbit/s).
Willst du den Router neu starten, oder verschieben wir die Suche?“ Die Zahlen gehören in den
Bericht.

### Schritt 3: Kameraprobe auf dem Jetson

Nur wenn dort nichts läuft: `ssh <jetson> 'pgrep -af "[r]os2 launch" | cut -c1-120'` muss leer
sein. Sonst Christopher fragen.

```bash
ssh <jetson> mkdir -p amadeus_suche
scp ~/roboter_ws_sehen/ki_sehen/werkzeuge/{kamera_jetson.sh,bilder_auf_abruf.py,suche_mitlesen.py,s3_suche.sh} \
  ~/roboter_ws_sehen/ki_sehen/kamera/oak_sehen.yaml <jetson>:amadeus_suche/
```

Dann die Probe. Die Netzangaben holt sich das Skript selbst aus der `~/.bashrc` des Jetson:

```bash
ssh <jetson> 'bash ~/amadeus_suche/kamera_jetson.sh start; sleep 5; bash ~/amadeus_suche/kamera_jetson.sh ende'
```

Erwartet: „Die Kamera ist bereit (Fehlerzeilen: 0).“ und „Die Kamera ist beendet.“ Geht es beim
zweiten Versuch auch nicht: die letzten Zeilen aus `~/amadeus_suche/kamera.log` berichten und
Christopher sagen, dass er den Auftrag am Jetson noch nicht starten soll.

### Schritt 4: Sucher und Mitschrift starten

**Block 1, der Sucher:**

```bash
mkdir -p ~/amadeus_bilder; P=~/roboter_ws_sehen/src/semantic_perception/config
nohup env --default-signal=INT "$(ros2 pkg prefix semantic_perception)/lib/semantic_perception/semantic_perception" \
  --ros-args -r __node:=ki_sehen_sucher --params-file $P/semantic_perception_s2_params.yaml \
  --params-file $P/semantic_perception_karte_params.yaml \
  >> ~/amadeus_bilder/s3_sucher.log 2>&1 < /dev/null & echo $! > ~/amadeus_bilder/s3_sucher.pid
```

Nach 30 Sekunden prüfen:

```bash
grep -E "Grounding-Modell|nicht ladbar" ~/amadeus_bilder/s3_sucher.log | tail -n 2
cd ~/roboter_ws_sehen && python3 ki_sehen/werkzeuge/funde.py
```

Erwartet: „Grounding-Modell geladen: iSEE-Laboratory/llmdet_base auf cuda“ und „Noch keine Funde“.

**Block 2, die Mitschrift.** Sie fragt jede Sekunde nach der Tasse. Ohne sie sucht niemand:

```bash
cd ~/roboter_ws_sehen && nohup python3 ki_sehen/werkzeuge/suche_mitlesen.py mitlesen --fragen Tasse \
  --datei ~/amadeus_bilder/s3_halte.txt >> ~/amadeus_bilder/s3_mitlesen.log 2>&1 < /dev/null & echo $! > ~/amadeus_bilder/s3_mitlesen.pid
```

**Läuft beides?** Auch später so nachsehen:

```bash
sleep 6; for w in sucher mitlesen; do ps -p "$(cat ~/amadeus_bilder/s3_$w.pid)" > /dev/null && echo "$w läuft" || echo "$w FEHLT"; done; tail -n 5 ~/amadeus_bilder/s3_halte.txt
```

Erwartet: beide laufen, „Mitschreiben beginnt, gesucht: Tasse“ und „gerade kein Fund möglich: keine
Meldung zum Standort“. Das ist richtig so, die Fahrsoftware läuft ja noch nicht.

### Schritt 5: Christopher Bescheid geben

> „**Der Sucher läuft.** Gib jetzt dem Agenten am Jetson seinen Auftrag. Lass diesen Rechner an,
> er darf nicht in den Ruhezustand gehen. Wenn der Agent am Jetson ‚Fertig für heute‘ schreibt,
> schreib mir ‚Fahrten fertig‘.“

Dann aufhören und warten. Die zwei Programme laufen weiter. Fragt Christopher zwischendurch, ob
der Sucher noch läuft, mit dem letzten Block nachsehen. Fehlt eins, genau dieses mit seinem Block
neu starten, es Christopher sagen und aufschreiben.

## Teil 2: Nach den Fahrten

Erst nach „Fahrten fertig“.

### Schritt 6: Beenden und auflisten

```bash
kill -INT "$(cat ~/amadeus_bilder/s3_mitlesen.pid)"; sleep 13      # erst dann schließt der Sucher seine Zählung ab
kill -INT "$(cat ~/amadeus_bilder/s3_sucher.pid)"; sleep 5
for w in mitlesen sucher; do ps -p "$(cat ~/amadeus_bilder/s3_$w.pid)" > /dev/null && echo "$w läuft noch"; done
cat ~/amadeus_bilder/s3_halte.txt
grep "Suche beendet" ~/amadeus_bilder/s3_sucher.log | cut -c1-250
cd ~/roboter_ws_sehen && python3 ki_sehen/werkzeuge/funde.py
```

### Schritt 7: Christopher sieht sich die Bilder an

Zu jedem Fund liegt ein kleiner Ausschnitt auf diesem Rechner; die Liste nennt die Datei. **Du
öffnest sie nicht.** Auf Wunsch öffnest du ihm den Ordner: `xdg-open ~/.local/share/amadeus/funde/bilder`.

> „Sieh dir bitte die Bilder an. Die Zahl am Ende des Namens ist die Nummer des Funds. Schreib mir
> zu jeder Nummer: die Tasse, die du hingestellt hast, eine andere Tasse oder ein Glas, oder etwas
> ganz anderes?“

### Schritt 8: Bericht

`~/amadeus_bilder/s3_bericht.md`: die drei Zeilen zum WLAN, Bau und Tests, die Kameraprobe,
`s3_halte.txt` ganz, „Suche beendet“, die Liste der Funde, Christophers Antworten wörtlich und was
auffiel. Keine Bilder. Nicht selbst bewerten.

> „Der Bericht liegt unter ~/amadeus_bilder/s3_bericht.md. Bitte lade ihn zusammen mit dem vom
> Jetson in der Session ‚OAK – Gegenstände finden und anfahren‘ hoch.“

Das Fundbuch bleibt liegen.

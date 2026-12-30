# Auftrag S-3a, Teil 3: Findet der Sucher die Tasse fünf Minuten lang ohne Aussetzer?

> **Ausgeführt am 30./31.12.2026, bestanden** ([STATUS.md](STATUS.md)). Nicht noch einmal
> ausführen.

Für den lokalen KI-Agenten auf dem KI-Rechner, wie [Teil 2](AUFTRAG_S3A2.md). Festgehalten
am 27.12.2026 nach dem Bericht zu Teil 2.

**Freigabe:** Derselbe Umfang wie in Teil 2: die Fahrsoftware im Stand K-6x **ohne
Antrieb**, zusammen mit der Kamera, keine Fahrt. Jeder Durchgang braucht eine eigene
Freigabe. Darum gilt dieser Teil erst, wenn Christopher selbst dem Agenten schreibt:
„Freigegeben ist die Fahrsoftware ohne Antrieb, ein drittes Mal zusammen mit der Kamera.“
Der Satz gehört wörtlich in den Bericht. Ohne ihn nichts starten.

## Warum

Dein Verdacht aus Teil 2 stimmt: Der Verzug entsteht im Kameratreiber. Der Auslöser ist
aber das WLAN ([STATUS.md](STATUS.md), 27.12.2026, Teil 2). Der Treiber verschickt jedes
Bild in dem Faden, der die Kamera ausliest. Braucht ein Tiefenbild übers WLAN länger als
0,2 s, stauen sich davor bis zu 28 Bilder. Nachgestellt mit 5,5 Mbit/s: genau dein Bild,
Farbe pünktlich, Tiefe bis 10 s zu spät, kein Fund mehr. Neu ist:

- **Kameraprofil:** 2 statt 5 Tiefenbilder je Sekunde.
- **Sucher:** Er hört nur zu, solange jemand nach etwas fragt. Kommen die Bilder zu spät,
  hört er 2 s weg; dann ist der Stau leer. Er hebt Farbbilder auf, bis die Tiefe da ist,
  und fordert verlorene Pakete nach. **Er muss neu gebaut werden.**
- **Prüfung:** `bilder_zaehlen.py` gibt es nicht mehr, dein Einwand war richtig. Gezählt
  werden jetzt die Funde selbst.

## Regeln

Die Regeln aus [AUFTRAG_S3A.md](AUFTRAG_S3A.md) und Teil 2 gelten alle: Kamera aus dem
Release `we1-10e1858074e7-r1`; über SSH in jeder Shell `ROS_DOMAIN_ID`,
`RMW_IMPLEMENTATION` und `CYCLONEDDS_URI` wie in Teil 2; keine Bilder ansehen; nichts
verstellen; läuft schon eine Kamera, erst Christopher fragen.

## Schritt 1: Vorbereiten

1. KI-Rechner: Arbeitskopie auf den neuen Stand bringen und Umgebung laden (S-2, Schritt
   1, Punkte 1, 2 und 6). Dann neu bauen und prüfen:

   ```bash
   cd ~/roboter_ws_sehen && colcon build --packages-select robot_interfaces semantic_perception \
     --cmake-args -DPython_EXECUTABLE=$(which python3) 2>&1 | tail -n 2
   source ~/roboter_ws_sehen/install/setup.bash
   for t in test_last test_s3a test_auftrag test_ort; do python3 -m unittest discover -s ki_sehen/tests -p "$t.py" 2>&1 | tail -n 1; done
   for t in test_zuhoeren test_knoten_s2; do python3 -m unittest discover -s src/semantic_perception/test -t src/semantic_perception -p "$t.py" 2>&1 | tail -n 1; done
   ```

   Erwartet: zwei Pakete fertig, sechsmal `OK`.
2. Drei Dateien zum Jetson kopieren, sie ersetzen die aus Teil 2:

   ```bash
   scp ~/roboter_ws_sehen/ki_sehen/werkzeuge/{last_messen.py,s3a_fahrsoftware.sh} \
     ~/roboter_ws_sehen/ki_sehen/kamera/oak_sehen.yaml <jetson>:amadeus_kamera_s3/
   ```

3. Wie schnell ist das WLAN? 10 MB vom Jetson holen, dreimal:

   ```bash
   for i in 1 2 3; do ssh <jetson> 'head -c 10000000 /dev/urandom' | dd of=/dev/null bs=64k 2>&1 | tail -n 1; done
   ```

4. Jetson, frische Shell: `bash ~/amadeus_kamera_s3/s3a_fahrsoftware.sh vorher`.
   Erwartet: „Stand K-6x, nichts läuft, alle Dateien da.“

## Schritt 2: Aufstellen

Christopher bitten:

> „Steht Amadeus noch in der Mitte des Labors, Not-Halt gelöst, und die Tasse gut sichtbar
> 1,5 bis 3 m vor ihm? Dann lass alles, wie es ist, sonst stell es bitte so hin. Danach
> nicht mehr anfassen, bis ich ‚fertig‘ schreibe, etwa 15 Minuten. Die App brauchen wir
> diesmal nicht.“

## Schritt 3: Fahrsoftware ohne Kamera (Phase F)

Jetson, frische Shell:

```bash
S3A_PAUSE=5 bash ~/amadeus_kamera_s3/s3a_fahrsoftware.sh start wohnung/20261207T140133130753Z-2a35c5c2672e
S3A_SEKUNDEN=60 bash ~/amadeus_kamera_s3/s3a_fahrsoftware.sh messen F "steht, ohne Kamera"
```

„NICHT BEREIT“ ist hier kein Hindernis, wenn als Grund nur das Wiederfinden („Stelle nicht
eindeutig“) oder die App dasteht. Dann nicht neu starten und niemanden schieben lassen,
einfach weitermachen. Bei jedem anderen Grund: Schritt 6, berichten.

## Schritt 4: Kamera und Sucher starten

1. Jetson, Shell mit der Umgebung der Kamera, wie in Teil 2:

   ```bash
   nohup env --default-signal=INT ros2 launch robot_bringup oak.launch.py pointcloud:=false \
     semantic_relay:=false external_rectifier:=false \
     params_file:=$HOME/amadeus_kamera_s3/oak_sehen.yaml cam_pitch:=0.3142 cam_roll:=0.0365 \
     > ~/amadeus_kamera_s3/oak3.log 2>&1 < /dev/null & echo $! > ~/amadeus_kamera_s3/oak.pid
   ```

2. KI-Rechner: Sucher starten und prüfen wie in S-2, Schritt 4. Das Modell lädt er
   gleich beim Start. Bilder holt er erst, wenn Schritt 5 ihn fragt.

## Schritt 5: Fünf Minuten suchen (Phase G)

Beides gleichzeitig. Dabei nichts anderes starten, das Bilder der Kamera liest.

KI-Rechner:

```bash
cd ~/roboter_ws_sehen && python3 ki_sehen/werkzeuge/ort_pruefen.py --dauer 300
```

Jetson, frische Shell:

```bash
S3A_SEKUNDEN=300 bash ~/amadeus_kamera_s3/s3a_fahrsoftware.sh messen G "steht, Sucher sucht"
```

15 Sekunden nach dem Ende auf dem KI-Rechner:

```bash
grep "Suche beendet" ~/amadeus_bilder/s2_sucher.log | cut -c1-250
```

**Nur wenn `--dauer` mit „Das genügt NICHT“ endet:** Fahrsoftware beenden (`… ende`),
dieselbe Suche noch einmal mit `--dauer 120`, wieder die Zeile „Suche beendet“ holen. So
sehen wir, ob es am WLAN allein liegt.

## Schritt 6: Beenden und Bericht

1. Sucher und Kamera mit `kill -INT` beenden, 10 Sekunden warten, mit `ps -p` prüfen.
   Dann auf dem Jetson, frische Shell:

   ```bash
   bash ~/amadeus_kamera_s3/s3a_fahrsoftware.sh ende
   bash ~/amadeus_kamera_s3/s3a_fahrsoftware.sh bericht
   grep -c "raw_reconnected" ~/amadeus_kamera_s3/raumfahrt.log
   grep -iE "error|warn" ~/amadeus_kamera_s3/oak3.log | cut -c1-200 | sort | uniq -c | sort -rn | head -n 8
   ```

2. Christopher „fertig“ schreiben und den Bericht geben: Christophers Freigabesatz, die
   drei Zeilen zum WLAN, die Phasen F und G samt den Zeilen „Netz …“, die Ausgabe von
   `--dauer`, die Zeile „Suche beendet“, die zwei letzten Ausgaben oben und was auffiel.

## Wann es bestanden ist

- `ort_pruefen.py --dauer 300` endet mit „Das genügt.“ (mindestens 20 Funde je Minute,
  keine Lücke über 10 s), und neun von zehn Funden liegen höchstens 6 cm auseinander.
- In G sind alle Fristen eingehalten, unter 85 °C.

„BEREIT“ gehört nicht dazu: Ob er sich auf der Karte eindeutig findet, hängt vom Standort
ab und nicht von der Kamera. In Teil 2 stand derselbe Grund schon vor dem Start der
Kamera da.

# Auftrag S-3a, Teil 2: Kommen die Bilder jetzt neben der Fahrsoftware an?

> **Ausgeführt am 27.12.2026, nicht bestanden.** Nicht noch einmal ausführen; weiter geht
> es mit [Teil 3](AUFTRAG_S3A3.md). Es gingen keine Bilder mehr verloren, aber die Tiefe
> kam zu spät. `bilder_zaehlen.py` gibt es nicht mehr.

Für den lokalen KI-Agenten auf dem KI-Rechner, wie [S-3a](AUFTRAG_S3A.md). Festgehalten
am 27.12.2026 nach dem Bericht zu S-3a.

**Freigabe:** Es ist derselbe Umfang wie in S-3a: die Fahrsoftware im Stand K-6x **ohne
Antrieb**, zusammen mit der Kamera, vor K-7, keine Fahrt. S-3a war für einmal
freigegeben. Darum gilt dieser Teil erst, wenn Christopher selbst dem Agenten schreibt:
„Freigegeben ist die Fahrsoftware ohne Antrieb, noch einmal zusammen mit der Kamera.“
Der Satz gehört wörtlich in den Bericht. Ohne ihn nichts starten.

## Warum

In S-3a fiel die Bildweitergabe neben der Fahrsoftware bei jedem Start aus. Die Ursache
ist in der Cloud nachgestellt ([STATUS.md](STATUS.md), 27.12.2026): Die Weitergabe holt
sich rohe Bilder von 691 kB, der Empfangspuffer des Jetson fasst 212 kB. **Neuer Weg:**
Der Kameratreiber verkleinert die Bilder selbst und schickt sie direkt zum KI-Rechner,
und nur, wenn dort jemand zuhört. Die Weitergabe entfällt. Dafür gibt es ein neues
Kameraprofil; gebaut oder installiert wird nichts.

A, B und C aus S-3a gelten und werden nicht wiederholt.

## Regeln

Die Regeln aus [AUFTRAG_S3A.md](AUFTRAG_S3A.md) gelten alle. Dazu, aus deinem Bericht:

- **Umgebung der Kamera** ist die aus S-2 und S-3a, also das Release
  `we1-10e1858074e7-r1`, nicht `~/roboter_ws`.
- **Über SSH** in jeder Shell `ROS_DOMAIN_ID`, `RMW_IMPLEMENTATION` und
  `CYCLONEDDS_URI` ausdrücklich setzen, für Kamera und Fahrsoftware mit denselben
  Werten wie in S-3a. Das Skript lehnt jetzt ab, wenn einer fehlt.
- Läuft auf dem Jetson schon eine Kamera, nicht beenden, sondern Christopher fragen.

## Schritt 1: Vorbereiten

1. KI-Rechner: Arbeitskopie auf den neuen Stand bringen (S-2, Schritt 1, Punkt 1) und
   Umgebung laden. Neu bauen ist nicht nötig. Prüfen:

   ```bash
   cd ~/roboter_ws_sehen && for t in test_last test_s3a test_bilder test_auftrag test_ort; do python3 -m unittest discover -s ki_sehen/tests -p "$t.py" 2>&1 | tail -n 1; done
   ```

   Erwartet: fünfmal `OK`.
2. Drei Dateien zum Jetson kopieren:

   ```bash
   scp ~/roboter_ws_sehen/ki_sehen/werkzeuge/{last_messen.py,s3a_fahrsoftware.sh} \
     ~/roboter_ws_sehen/ki_sehen/kamera/oak_sehen.yaml <jetson>:amadeus_kamera_s3/
   ```

3. Jetson, Shell mit der Umgebung der Kamera: Ist der Baustein zum Verkleinern da? Er
   gehört zum Kameratreiber.

   ```bash
   ros2 pkg prefix compressed_image_transport
   ```

   Kommt „Package not found“: anhalten und berichten.
4. Jetson, frische Shell: `bash ~/amadeus_kamera_s3/s3a_fahrsoftware.sh vorher`.
   Erwartet: „Stand K-6x, nichts läuft, alle Dateien da.“

## Schritt 2: Aufstellen

Christopher bitten:

> „Stell Amadeus bitte in die Mitte des Labors, wie zuletzt, rundum möglichst 1 m frei,
> Not-Halt gelöst. Stell eine Tasse gut sichtbar 1,5 bis 3 m vor ihn, zum Beispiel auf
> einen Stuhl oder Karton. Messen musst du nichts. Lass die App im Reiter ‚Karte‘ offen.
> Danach bitte nicht mehr anfassen, bis ich ‚fertig‘ schreibe, etwa 20 Minuten.“

## Schritt 3: Fahrsoftware und Kamera starten

1. Jetson, frische Shell:

   ```bash
   bash ~/amadeus_kamera_s3/s3a_fahrsoftware.sh start wohnung/20261207T140133130753Z-2a35c5c2672e
   ```

   Erwartet: „BEREIT (ohne Antrieb)“. Sonst wie in S-3a, Schritt 3.
2. Jetson, Shell mit der Umgebung der Kamera:

   ```bash
   nohup env --default-signal=INT ros2 launch robot_bringup oak.launch.py pointcloud:=false \
     semantic_relay:=false external_rectifier:=false \
     params_file:=$HOME/amadeus_kamera_s3/oak_sehen.yaml cam_pitch:=0.3142 cam_roll:=0.0365 \
     > ~/amadeus_kamera_s3/oak2.log 2>&1 < /dev/null & echo $! > ~/amadeus_kamera_s3/oak.pid
   ```

   **Keine** Bildweitergabe starten.

## Schritt 4: Zehn Minuten zählen

Nach 30 Sekunden beides gleichzeitig.

KI-Rechner, im Ordner `~/roboter_ws_sehen`:

```bash
python3 ki_sehen/werkzeuge/bilder_zaehlen.py --sekunden 600
```

Jetson, frische Shell:

```bash
S3A_SEKUNDEN=600 bash ~/amadeus_kamera_s3/s3a_fahrsoftware.sh messen E "steht, Bilder direkt vom Treiber"
bash ~/amadeus_kamera_s3/s3a_fahrsoftware.sh zustand e
```

Dabei nichts anderes starten, das Bilder der Kamera liest; jeder Zuhörer verdoppelt die
Last im WLAN.

## Schritt 5: Findet der Sucher die Tasse?

KI-Rechner: Sucher starten und prüfen wie in S-2, Schritt 4. Nach etwa einer Minute
dreimal:

```bash
cd ~/roboter_ws_sehen && python3 ki_sehen/werkzeuge/ort_pruefen.py --einmal
```

Erwartet: „Tasse gefunden, … m“, dreimal fast dieselbe Zahl.

## Schritt 6: Beenden und Bericht

1. Sucher und Kamera mit `kill -INT` beenden, 10 Sekunden warten, mit `ps -p` prüfen.
   Dann auf dem Jetson, frische Shell:

   ```bash
   bash ~/amadeus_kamera_s3/s3a_fahrsoftware.sh ende
   bash ~/amadeus_kamera_s3/s3a_fahrsoftware.sh bericht
   grep -c "raw_reconnected" ~/amadeus_kamera_s3/raumfahrt.log
   grep -iE "error|warn" ~/amadeus_kamera_s3/oak2.log | cut -c1-200 | sort | uniq -c | sort -rn | head -n 8
   ```

2. Christopher „fertig“ schreiben und den Bericht geben: Christophers Freigabesatz, die
   Ausgabe von `bilder_zaehlen.py`, Phase E, die Zeile `zustand_e`, die drei Zeilen zur
   Tasse, die zwei letzten Ausgaben oben und was auffiel.

## Wann es bestanden ist

- `bilder_zaehlen.py` endet mit „Das genügt dem Sucher.“ (im Mittel mindestens ein Paar
  je Sekunde, keine Lücke über 5 s, über zehn Minuten).
- In E sind alle Fristen eingehalten, danach steht „BEREIT (ohne Antrieb)“, unter 85 °C.
- Der Sucher findet die Tasse dreimal.

Kommen die Bilder auch so nicht an: nichts verstellen, berichten. Der nächste Schritt
wäre dann ein größerer Empfangspuffer. Das ist eine Einstellung des Systems und braucht
Christophers Ja.

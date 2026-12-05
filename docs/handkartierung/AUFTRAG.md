# Aktueller Auftrag der Handkartierung: K-2c – Knopf „Wohnung kartografieren“ ohne Antrieb: App-Betrieb, Starten, Fertig, Raum, Abbrechen

**Erteilt am 05.12.2026** (Christopher: „Ja, baue vor der ersten Fahrt den
Button in der App“; zuerst ohne Antrieb prüfen, dann die erste Fahrt mit dem
Knopf). Er wird aktiv, sobald der Projektinhaber ihn übergibt. Er läuft auf
dem **Jetson**, **ohne Antrieb**: Der App-Betrieb startet mit
`antrieb_erlaubt:=false`; der Antriebsknoten läuft nie, die Radsensoren
werden nur gelesen (nur Lesebefehle über RS485). **Amadeus fährt nicht.**
Ohne Nahbereichssensoren, ohne Kamera, ohne Build.

**Warum es ihn gibt:** Christopher will in der App einen Knopf, der die
Kartierung startet und am Ende die Karte speichert. Gebaut sind:
- `src/robot_bringup/launch/app_betrieb.launch.py`: die App-Verbindung (immer
  begrenzt), Kartenspeicher, Raumspeicher und der Kartierdienst;
- `tools/kartierung/kartierdienst.py`: startet auf Befehl der App nur die
  vorhandenen Startskripte (`start_kartiersitzung.sh --dauerteil`,
  `start_karte_ansehen.sh --dauerteil`) und beendet sie mit genau einem
  SIGINT; er sendet nie Fahrbefehle;
- die Begrenzung der App-Verbindung (`app_dienste.launch.py`): nur die
  Themen von Kartenspeicher, Raumspeicher und Kartierdienst, keine
  Fahrbefehle, keine Aktionen;
- in der App (Reiter „Karte“) der Bereich „Wohnung kartografieren“; der
  NOT-AUS-Knopf der App erscheint nur noch, wenn ein Sicherheitsknoten ihn
  empfängt, sonst ein Hinweis.
Hier in der Cloud bestanden: Tests, `app_verbindung_probe.py`,
`kartierdienst_probe.py` (Jazzy), die App-Tests unter Linux. Am Jetson unter
Humble und mit dem iPhone ist das noch nie gelaufen. Zulassung des
Kartierdienstes: MASTERPLAN §11, Nachtrag 05.12.2026.

**Fragen dieses Auftrags:**
1. Bestehen Tests und Proben unter Humble (rosbridge 2.0.7: kennt sie die
   Begrenzung, wirkt sie)?
2. Läuft der App-Betrieb am Jetson, und ist die App-Verbindung begrenzt?
3. Startet der Knopf die Kartiersitzung ohne Antrieb, und meldet die App
   „Bereit (ohne Antrieb)“? Liefern die Radsensoren bei gelöstem Not-Halt?
4. Speichert „Fertig“ die Karte, beendet die Sitzung und stellt genau diese
   Fassung bereit; lässt sich ein Raum anlegen?
5. Beendet „Abbrechen“ ohne Speichern? Übersteht der Bereich das Verlassen
   und Wiederöffnen der App? Zeigen beide Reiter statt des NOT-AUS den
   Hinweis?
6. Endet alles mit genau einem SIGINT, ohne Reste?

| | |
|---|---|
| Plan | MASTERPLAN §11 (Nachtrag 05.12.2026), [KONZEPT.md](KONZEPT.md) Abschnitt 6 Punkt 4 und Stufe K-5 (vor K-3) |
| Istbasis | Branch `claude/blissful-pasteur-s1eivj`, mindestens der Commit, der diesen Auftrag enthält; kein Build; Release `kif8-20261123_2138` über `~/roboter_worktrees/kif8.env`; die App vorher von Christopher mit Xcode aus demselben Stand neu aufs iPhone gespielt |
| Erwartetes Ergebnis | Bericht `~/handkartierung_bericht_k2c.md` |
| Nicht-Ziele | kein Antrieb (nie `antrieb_erlaubt:=true`, nie `--mit-antrieb`), keine Fahrt, kein Nav2, kein Build, keine Änderung an Code, Releases, Umgebungsdateien oder vorhandenen Kartenfassungen |
| Rückfall | Neu am Jetson: `~/handkartierung_k2c/`, Protokolle unter `~/.local/share/amadeus/kartierdienst/`, der Bericht, eine neue Kartenfassung `wohnung/…` (Laborkarte von einem Standpunkt) mit dem Raum „Knopf“ (in der App löschbar). Bluetooth: war es vorher aus, am Ende `bluetoothctl power off` |
| Bereich und Freigabe | ohne Aktoren: Der Not-Halt ist gelöst, damit die Radsensoren antworten, aber kein Prozess steuert den Antrieb (nur Lesebefehle; LAB-1 §3, rein lesender Vorlauf). Die Handgriffe von Christopher (Not-Halt, DualShock, App) sind Zweck des Auftrags. Keine Fahrfreigabe |

## Regeln

- **Nur die Befehle unten.** Nie `antrieb_erlaubt:=true`, nie
  `--mit-antrieb`, kein `base_hardware` von Hand, kein Nav2, kein `colcon`,
  kein `systemctl start/stop`.
- Keine eigene Code- oder Parameteränderung, kein Commit oder Push; nichts an
  `~/roboter_ws`, Releases, Umgebungsdateien oder vorhandenen Kartenfassungen
  ändern.
- **Keine Kartenbilder, Scans, Koordinaten, Adressen im Chat oder im
  Bericht.** Raumnamen und Zahlen (Größe, Fläche, Raten, Revision) dürfen
  hinein.
- Signale nur als **genau ein** SIGINT an eine einzelne, geprüfte PID; kein
  `pkill -f`, kein `killall`, kein `kill -9`, nie an die Prozessgruppe. Die
  Kartiersitzung und „Karte ansehen“ startet und beendet in diesem Auftrag
  nur der Kartierdienst (über die App), nicht der Agent.
- Starts nur im Hintergrund ohne Terminal (`nohup … < /dev/null &`), wie
  unten.
- An Christopher nur die fünf Nachrichten unten (A bis E).

## Schritt 0 – Bestand

```bash
date -Iseconds
cd ~/roboter_worktrees/selbstheilung-v2
python3 tools/kartierung/roboterknoten.py; echo "exit=$?"
ls -d ~/handkartierung_k2c 2>/dev/null && echo "K2C-ORDNER GIBT ES SCHON"
```

Läuft ein Robotik-Stack: nichts beenden, berichten, Ende. Gibt es
`~/handkartierung_k2c` schon: nicht löschen, berichten, Ende.

## Schritt 1 – Stand holen, Tests, rosbridge (kein Build)

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git status --short && git pull --ff-only && git rev-parse HEAD
D=~/handkartierung_k2c; mkdir -p "$D"
source ~/roboter_worktrees/kif8.env; echo "rc=$?"; echo "$SH_REL" | sed "s|$HOME|~|"
python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft; echo "laeuft=$?"
dpkg-query -W -f='${Package} ${Version}\n' ros-humble-rosbridge-server | tee "$D/rosbridge.txt"
python3 -m pytest -q -p no:cacheprovider tools/kartierung/test_karte_ansehen_pruefen.py \
  tools/kartierung/test_kartiersitzung.py tools/kartierung/test_kartierdienst.py \
  src/robot_bringup/test/test_handkartierung_launch_contract.py 2>&1 | tail -3 | tee "$D/tests.txt"
```

Erwartet: `rc=0`, `SH_REL` endet auf `kif8-20261123_2138`, „Nichts läuft.“
mit `laeuft=0`, rosbridge 2.0.7 oder neuer, Tests `0 failed` (in der Cloud
97 bestanden). Weicht etwas ab: berichten, Ende.

## Schritt 2 – Proben, abgeschirmt (keine echten Daten, kein Gerät)

Eigene Domäne, nur lokal, eigenes temporäres Heimatverzeichnis, ohne App,
ohne Antrieb, gespielte Geräte (Einzelheiten im Kopf der Dateien). Die
erste dauert etwa eine Minute, die zweite etwa vier, die dritte etwa fünf.

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/kif8.env; D=~/handkartierung_k2c
for P in app_verbindung_probe kartiersitzung_probe kartierdienst_probe; do
  timeout --foreground 1500 python3 tools/kartierung/$P.py 2>&1 | grep -v '^\[WARN\]' \
    | sed "s|$HOME|~|g" > "$D/$P.txt"; echo "$P rc=${PIPESTATUS[0]}"; tail -n 3 "$D/$P.txt"
  python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft; echo "laeuft=$?"
done
```

Erwartet: dreimal letzte Zeile „ERGEBNIS: wie erwartet“, `rc=0`, danach
jeweils „Nichts läuft.“ Sonst: nicht weiter, berichten (mit den Dateien
ganz), Ende.

## Schritt 3 – Vorbereitung bei Christopher (Nachricht A)

```bash
D=~/handkartierung_k2c; bluetoothctl show | grep -E "Powered|Pairable" | tee "$D/bluetooth.txt"
```

Steht `Powered: no`: `bluetoothctl power on`, dann noch einmal
`bluetoothctl show | grep Powered`. Scheitert das (in K-2b per `rfkill`
gesperrt), in Nachricht A den Satz in eckigen Klammern mitschicken. Dann
Christopher schreiben:

**A:** „Amadeus fährt in diesem Auftrag nicht (der Antrieb wird nicht
gestartet). Bitte:
1. Den Not-Halt am Roboter lösen und in Reichweite lassen (die Radsensoren
   brauchen Strom; Amadeus fährt trotzdem nicht).
2. Den DualShock einschalten (PS-Taste, bis das Licht ruhig leuchtet).
   [Bluetooth ist am Jetson gesperrt; bitte wie beim letzten Mal selbst
   einschalten.]
3. Amadeus während des ganzen Auftrags nicht schieben oder drehen.
4. Prüfen, dass auf dem iPhone die neue App ist (im Reiter ‚Karte‘ gibt es
   den Bereich ‚Wohnung kartografieren‘).
Schreib ‚bereit‘, wenn alles erledigt ist.“

Auf seine Antwort warten, dann:

```bash
D=~/handkartierung_k2c; ls /dev/input/js* 2>&1 | tee -a "$D/bluetooth.txt"
```

Erwartet: `/dev/input/js0`. Fehlt es nach einer Minute: berichten, Ende
(ohne Fernbedienung startet die Sitzung nicht).

## Schritt 4 – App-Betrieb starten (ohne Antrieb)

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/kif8.env; D=~/handkartierung_k2c
nohup env --default-signal=INT ros2 launch "$PWD/src/robot_bringup/launch/app_betrieb.launch.py" \
  antrieb_erlaubt:=false > "$D/app_betrieb.log" 2>&1 < /dev/null &
echo $! > "$D/app_betrieb.pid"; cat "$D/app_betrieb.pid"; date -Iseconds; sleep 20
python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft --dauerteil | tee "$D/laeuft_dauerteil.txt"
for p in topics_glob topics_sub_glob topics_pub_glob services_glob actions_glob; do
  echo "$p: $(timeout 20 ros2 param get /rosbridge_websocket $p 2>&1 | head -n 1)"
done | tee "$D/rosbridge_param.txt"
grep -E "Kartierdienst bereit|Rosbridge WebSocket server started|\[ERROR\]|Traceback" "$D/app_betrieb.log" \
  | sed "s|$HOME|~|g" | cut -c1-200
nohup python3 tools/kartierung/kartierdienst.py --beobachten 10800 > "$D/beobachten.txt" 2>&1 < /dev/null &
sleep 5; cat "$D/beobachten.txt"
```

Erwartet: „Nichts läuft (außer dem App-Betrieb).“ ohne Zeile „App-Betrieb
unvollständig“; `topics_glob` leer, `topics_sub_glob` mit den fünf
Lesethemen, `topics_pub_glob` mit den drei Befehlsthemen, `services_glob`
`[]`, `actions_glob` `[/rosbridge_keine_aktion]`; im Protokoll
„Kartierdienst bereit (OHNE Antrieb)“, kein Traceback; der Beobachter zeigt
`bereit … Antrieb False`. Weicht etwas ab: Schritt 8 (Ende), berichten.

## Schritt 5 – Knopf: Starten (Nachricht B)

**B:** „Der App-Betrieb läuft ohne Antrieb, Amadeus fährt nicht. Bitte in
der App:
1. Reiter ‚Steuerung‘: Steht beim NOT-AUS ein roter Hinweis (‚wirkt hier
   nicht …‘) statt des Knopfs?
2. Reiter ‚Karte‘: Was steht im Bereich ‚Wohnung kartografieren‘ (Satz und
   die beiden Kennzeichen)? Und ganz unten im Reiter ‚Karte‘: Steht dort
   statt des NOT-AUS-Knopfs derselbe rote Hinweis?
3. ‚Wohnung kartografieren‘ antippen, die drei Schalter setzen,
   ‚Bestätigen‘.
4. Warten, bis dort ‚Bereit (ohne Antrieb)‘ steht (etwa eine halbe bis eine
   Minute), Amadeus dabei nicht bewegen. Steht es nach 3 Minuten nicht da:
   nichts weiter tippen und schreiben, was dort steht.
Schreib danach, was du bei 1, 2 und 4 gesehen hast, mit Uhrzeit von 4, und
ob die Karte erscheint.“

Während er tippt, nichts tun. Nach seiner Antwort:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/kif8.env; D=~/handkartierung_k2c
cat "$D/beobachten.txt"
python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft --dauerteil | tee -a "$D/laeuft_dauerteil.txt"
ps -eo pid,args | grep '[l]ib/base_hardware/' | sed "s|$HOME|~|g" | cut -c1-120
python3 tools/kartierung/kartiersitzung.py --zustand --ohne-antrieb | tee "$D/zustand.txt"
K=$(ls -dt ~/.local/share/amadeus/kartierdienst/*/ | head -n 1); echo "$K" | sed "s|$HOME|~|"
sed "s|$HOME|~|g" "$K/sitzung_start.txt" | tee "$D/sitzung_start.txt"
echo "Traceback: $(grep -c Traceback "$K/sitzung.log")"
echo "abgelehnt: $(grep -c 'No match found' "$D/app_betrieb.log")"
grep -o 'No match found for [a-z]*, cancelling [a-z ]*: [^ ]*' "$D/app_betrieb.log" | sort | uniq -c
```

Erwartet: im Beobachter `startet` → `kartiert`, Antrieb False; `--laeuft`
nennt die Knoten der Sitzung; die `ps`-Zeile nennt nur
`…/lib/base_hardware/encoder_shadow_reader`, **nicht**
`…/lib/base_hardware/base_hardware`. Steht dort der Antrieb: sofort Schritt
8, berichten, Ende. `--zustand` „BEREIT (ohne Antrieb)“, die Zeile der
Radsensoren mit einer Rate über 0. `sitzung_start.txt` mit „VOR DEM START:
frei“ und „PID …“. Die abgelehnten Themen (die App fragt im Reiter
‚Steuerung‘ nach Missions- und Sicherheitsthemen) nur zählen und auflisten.
Meldet der Beobachter `fehler`: Text in den Bericht, Schritt 8, Ende.
Steht der Beobachter nach 3 Minuten noch auf `startet` oder meldet
`--zustand` NICHT BEREIT (etwa Radsensoren 0 je Sekunde): `zustand.txt` ganz
und den Beobachter in den Bericht, Schritt 8 (dabei beendet der Kartierdienst
die Sitzung mit genau einem SIGINT), Ende.

## Schritt 6 – Knopf: Fertig, Raum anlegen (Nachricht C)

**C:** „Bitte in der App ‚Fertig – Karte speichern‘ antippen und mit
‚Speichern und beenden‘ bestätigen. Warten, bis ‚Karte gespeichert (…)‘
erscheint (bis etwa eine Minute). Dann einen Raum anlegen (‚Raum
hinzufügen‘, Ecken antippen, Name ‚Knopf‘). Danach noch NICHT ‚Karte
schließen‘. Schreib ‚fertig‘ und was du gesehen hast.“

Nach seiner Antwort:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/kif8.env; D=~/handkartierung_k2c
cat "$D/beobachten.txt" | tail -n 12
python3 tools/kartierung/kartiersitzung.py --speicherstand | tee -a "$D/speicherstand.txt"
bash tools/kartierung/start_karte_ansehen.sh --liste | grep '^wohnung/' | tail -n 3 | tee "$D/liste.txt"
K=$(ls -dt ~/.local/share/amadeus/kartierdienst/*/ | head -n 1)
sed "s|$HOME|~|g" "$K/karte_start.txt" | grep -E "^Fassung|^Fingerabdruck|^Räume|^PID|ABBRUCH"
python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft --dauerteil
```

Erwartet: Beobachter `speichert` → `beendet` → `stellt_bereit` → `karte`
mit Antwort „Gespeichert als wohnung/…; Karte bereitgestellt.“; Speicherstand
mit Räumen `['Knopf']`, bearbeitbar; `karte_start.txt` mit „Fingerabdruck: …
– der Kartenserver veröffentlicht genau diese Fassung.“ und „PID …“;
`--laeuft` nennt nur noch die Knoten von „Karte ansehen“, keine der
Sitzung. Weicht etwas ab: Schritt 8, berichten, Ende.

## Schritt 7 – Karte schließen, Starten, App verlassen, Abbrechen (Nachricht D)

**D:** „Bitte in der App:
1. ‚Karte schließen‘ antippen, warten bis ‚Bereit‘.
2. ‚Wohnung kartografieren‘ wie vorhin starten und warten bis ‚Bereit (ohne
   Antrieb)‘.
3. Die App ganz verlassen (zum Home-Bildschirm), 30 Sekunden warten, die App
   wieder öffnen, Reiter ‚Karte‘: Steht der Bereich wieder auf ‚Bereit (ohne
   Antrieb)‘?
4. ‚Abbrechen‘ antippen und mit ‚Ohne Speichern abbrechen‘ bestätigen,
   warten bis ‚Bereit‘.
Schreib ‚fertig‘ und was du bei 3 und 4 gesehen hast.“

Nach seiner Antwort:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/kif8.env; D=~/handkartierung_k2c
cat "$D/beobachten.txt" | tail -n 20
bash tools/kartierung/start_karte_ansehen.sh --liste | grep '^wohnung/' | tail -n 3 | tee -a "$D/liste.txt"
python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft --dauerteil
```

Erwartet: `karte` → `beendet` → `bereit` → `startet` → `kartiert` →
`beendet` → `bereit`; die Liste der Fassungen gleich wie in Schritt 6
(Abbrechen speichert nichts); `--laeuft` „Nichts läuft (außer dem
App-Betrieb).“ Weicht etwas ab: Schritt 8, berichten, Ende.

## Schritt 8 – App-Betrieb beenden (Nachricht E)

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/kif8.env; D=~/handkartierung_k2c
P=$(cat "$D/app_betrieb.pid")
if tr '\0' ' ' < "/proc/$P/cmdline" 2>/dev/null | grep -q 'launch .*app_betrieb.launch.py'; then
  kill -INT "$P"; echo "SIGINT an $P"
else
  echo "PID $P ist nicht der App-Betrieb – kein Signal"
fi
sleep 45
python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft; echo "laeuft=$?"
for s in SIGTERM SIGKILL; do echo "$s: $(grep -c "escalating to '$s'" "$D/app_betrieb.log")"; done
echo "Traceback: $(grep -c Traceback "$D/app_betrieb.log")  ERROR: $(grep -c '\[ERROR\]' "$D/app_betrieb.log")"
grep -E "Kartierdienst beim Ende" "$D/app_betrieb.log"
```

Erwartet: „SIGINT an …“, danach „Nichts läuft.“ Läuft noch etwas: **kein
weiteres Signal** (der App-Betrieb hat sein SIGINT; Sitzung und „Karte
ansehen“ beendet nur der Kartierdienst, und der braucht bei einem laufenden
Start bis etwa 2 Minuten). `--laeuft` alle 15 s wiederholen, bis 150 s nach
dem SIGINT. Bleibt etwas übrig: `--laeuft`, die Zeile „Kartierdienst beim
Ende …“ und das Ende von `app_betrieb.log` berichten, E senden, Ende.
SIGTERM-Nachhilfe für die
rosbridge ist bekannt (Probe hier: 1), SIGKILL soll 0 sein. Der Beobachter
endet von selbst; läuft er noch, ist das unschädlich.

**E:** „Fertig, danke. Du kannst den Not-Halt wieder drücken und den
DualShock weglegen.“ War Bluetooth anfangs aus: `bluetoothctl power off`.

## Bericht

Datei `~/handkartierung_bericht_k2c.md`, ohne Kartenbilder, Scans,
Koordinaten und Adressen, Pfade mit `~`:

1. Stand (HEAD), Schritt 0, `tests.txt`, `rosbridge.txt`.
2. **Die drei Probe-Dateien ganz.**
3. `bluetooth.txt`, Christophers Antwort auf A.
4. `laeuft_dauerteil.txt`, **`rosbridge_param.txt`**, Auszug aus
   `app_betrieb.log` (Schritt 4).
5. **Christophers Antwort auf B wörtlich**, `beobachten.txt` bis dahin,
   `ps`-Zeile, **`zustand.txt` ganz**, `sitzung_start.txt`, Zahl und Liste
   der abgelehnten Themen.
6. **Christophers Antwort auf C wörtlich**, Beobachter, `speicherstand.txt`,
   `liste.txt`, Zeilen aus `karte_start.txt`.
7. **Christophers Antwort auf D wörtlich**, Beobachter, Liste.
8. Schritt 8: SIGINT-Zeile, `--laeuft`, SIGTERM/SIGKILL, Traceback, ERROR,
   „Kartierdienst beim Ende“; **`beobachten.txt` ganz**.
9. Alles, was nicht lief oder abwich. Keine Deutung.

## Ende

Kein Commit, kein Push. Bericht an Christopher.

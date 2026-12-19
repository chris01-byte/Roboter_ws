# Aktueller Auftrag der Handkartierung: K-3 – Erste Handfahrt mit dem Knopf: die Wohnung kartieren (mit Antrieb)

**Erteilt am 05.12.2026.** Er wird aktiv, sobald der Projektinhaber ihn
übergibt. Er läuft auf dem **Jetson**, **mit Antrieb**: Christopher fährt
Amadeus mit dem DualShock durch die Wohnung, zuerst im Laborraum, Küche und
Bad zuletzt. Der Agent startet nur den App-Betrieb, prüft, liest, speichert
Zwischenstände und beendet; **er sendet nie selbst Fahrbefehle**. Ohne
Nahbereichssensoren, ohne Kollisionsmonitor, ohne Kamera, ohne Nav2, ohne
Build.

**Fahrfreigabe (wörtlich, 05.12.2026).** Auf den Vorschlag „Ort: nur der
Laborraum; wer fährt: nur Christopher mit dem DualShock, Amadeus die ganze
Zeit im Blick; anhalten: Steuerkreuz loslassen, der Not-Halt am Roboter in
Reichweite; ohne Nahbereichssensoren (Amadeus bremst nicht von selbst, der
Laser sieht nur auf 75 cm Höhe und nach hinten gar nicht); außer Christopher
niemand im Raum, keine Kabel am Boden; erst fahren, wenn ‚Bereit zum Fahren‘
erscheint; zuerst kurz anfahren und loslassen; dann eine langsame Runde,
‚Fertig‘, Karte ansehen, Raum benennen“ antwortete Christopher:
„Ja, wir haben wieder die allgemeine Laborbedingung. Wir können auch gleich
die ganze Wohnung anfahren und es ist alles safe und abgesichert.“

Damit gilt für diesen Auftrag:
- **Bereich:** die ganze Wohnung (Erweiterung durch den Projektinhaber
  gegenüber dem Vorschlag; KONZEPT K-3 und K-4 in einem Auftrag).
- **Bedingungen:** die oben vorgeschlagenen, ausgenommen der Ort, dazu die
  allgemeinen Laborbedingungen (LAB-1: kontrollierte Umgebung, Not-Halt in
  Reichweite, laut Projektinhaber abgesichert). Ergänzt aus dem KONZEPT
  (Abschnitte 7 und 8): Christopher geht mit und hat Amadeus immer im Blick,
  fährt nicht um Ecken oder durch Wände, die er nicht einsieht (ein
  Funkabriss durch Entfernung ist nicht geprüft); rückwärts nur kurz; Küche
  und Bad zuletzt, vorher ein Zwischenstand.
- Diese Freigabe gilt **nur für diesen Auftrag** und wird nicht in das
  Dauerregime von LAB-1 aufgenommen (MASTERPLAN §11 Grenze 5).

**Warum es ihn gibt:** Der Knopf „Wohnung kartografieren“ läuft am Jetson und
auf dem iPhone ohne Antrieb (K-2c). Jetzt soll die Wohnung neu kartiert
werden, zum ersten Mal mit dem Kreisel und mit dem heutigen Softwarestand
(Entscheidung des Projektinhabers: Die Augustkarte taugt nicht). Neu in
diesem Realtest ist genau eins: die Fahrt mit der Kartiersitzung (MASTERPLAN
§9.1). Code und Startdateien sind seit K-2c unverändert.

**Fragen dieses Auftrags:**
1. Startet der Knopf die Kartiersitzung mit Antrieb, und meldet die App
   „Bereit zum Fahren“ erst, wenn die Prüfung BEREIT sagt?
2. Hält Amadeus beim Loslassen sofort (Anfahrprobe)?
3. Wie sieht die Karte nach dem Laborraum, nach den übrigen Räumen und am
   Ende aus (Christopher sieht sie in der App an; Zahlen vom Agenten)?
4. Bleiben Küche und Bad (Fliesen) sauber?
5. Speichert „Fertig“ die ganze Wohnung und stellt sie bereit; lassen sich
   die Räume benennen?
6. Wie hoch ist die Last von `slam_toolbox`, und bleibt die Prüfung während
   der Fahrt BEREIT?

| | |
|---|---|
| Plan | MASTERPLAN §11 (Grenze 5, Nachtrag 05.12.2026), [KONZEPT.md](KONZEPT.md) Stufen K-3 und K-4, Abschnitte 7 und 8 |
| Istbasis | Branch `claude/blissful-pasteur-s1eivj`, mindestens der Commit, der diesen Auftrag enthält; Code wie in K-2c (`9a91fea`); kein Build; Release `kif8-20261123_2138` über `~/roboter_worktrees/kif8.env`; die App auf dem iPhone wie in K-2c |
| Erwartetes Ergebnis | eine gespeicherte Karte der Wohnung (3 cm) mit benannten Räumen; Bericht `~/handkartierung_bericht_k3.md` |
| Nicht-Ziele | keine Fahrbefehle durch den Agenten, kein Nav2, keine autonome Fahrt, keine Raumfahrt, kein Build, keine Änderung an Code, Parametern, Releases, Umgebungsdateien oder vorhandenen Kartenfassungen |
| Rückfall | Halt: Steuerkreuz loslassen, im Notfall Not-Halt. Software: „Abbrechen“ in der App oder ein SIGINT an den App-Betrieb (Schritt 9). Neu am Jetson: `~/handkartierung_k3/`, Protokolle unter `~/.local/share/amadeus/kartierdienst/`, Kartenfassungen `wohnung/…` (Zwischenstände und Ergebnis) mit Räumen, der Bericht; alles löschbar, ältere Fassungen bleiben unverändert |
| Bereich und Freigabe | Handfahrt mit Antrieb in der ganzen Wohnung, nur durch Christopher, Freigabe oben (wörtlich) |

## Regeln

- **Der Agent sendet nie Fahrbefehle** (kein `ros2 topic pub`, kein
  `/cmd_vel`, kein `/joy`), startet kein `base_hardware` von Hand, kein Nav2,
  kein `colcon`, kein `systemctl start/stop`. Den Antrieb startet nur der
  Kartierdienst über den Knopf in der App.
- `antrieb_erlaubt:=true` **nur** in Schritt 3 und nur, wenn Schritt 1 und 2
  in Ordnung sind.
- Keine eigene Code- oder Parameteränderung, kein Commit oder Push; nichts an
  `~/roboter_ws`, Releases, Umgebungsdateien oder vorhandenen Kartenfassungen
  ändern.
- **Keine Kartenbilder, Scans, Koordinaten, Adressen im Chat oder im
  Bericht.** Raumnamen und Zahlen (Größe, Fläche, Raten, Last) dürfen hinein.
- Signale nur als **genau ein** SIGINT an eine einzelne, geprüfte PID; kein
  `pkill -f`, kein `killall`, kein `kill -9`, nie an die Prozessgruppe. Die
  Kartiersitzung und „Karte ansehen“ startet und beendet nur der
  Kartierdienst (über die App oder beim Ende des App-Betriebs).
- Starts nur im Hintergrund ohne Terminal (`nohup … < /dev/null &`), wie
  unten.
- An Christopher nur die Nachrichten A bis H unten und die beiden kurzen
  Haltenachrichten („Bitte nicht fahren.“, „Bitte anhalten …“). **Schreibt
  Christopher „Stopp“, meldet er etwas Unerwartetes (Amadeus fährt von
  selbst, hält nicht, stößt an) oder drückt er den Not-Halt:** sofort
  Schritt 9, dann berichten, Ende. Nicht erneut starten.
- Steht in der App oder im Beobachter „Achtung: NICHT BEREIT“ oder `fehler`:
  Nachricht „Bitte anhalten (Steuerkreuz loslassen) und nicht weiterfahren.“,
  dann Schritt 9, berichten, Ende.

## Schritt 0 – Bestand

```bash
date -Iseconds
cd ~/roboter_worktrees/selbstheilung-v2
python3 tools/kartierung/roboterknoten.py; echo "exit=$?"
ls -d ~/handkartierung_k3 2>/dev/null && echo "K3-ORDNER GIBT ES SCHON"
MY=$$; ps -eo pid,args | grep '[k]artierdienst.py --beobachten' | grep -v "^ *$MY "
```

Läuft ein Robotik-Stack: nichts beenden, berichten, Ende. Gibt es
`~/handkartierung_k3` schon: nicht löschen, berichten, Ende. Ein alter
Beobachter aus K-2c (`kartierdienst.py --beobachten`) ist unschädlich: genau
ein SIGINT an seine PID, wenn seine Kommandozeile `kartierdienst.py
--beobachten` enthält.

## Schritt 1 – Stand holen, Tests (kein Build)

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git status --short && git pull --ff-only && git rev-parse HEAD
git diff --stat 9a91fea HEAD -- src tools ios | tail -n 1
D=~/handkartierung_k3; mkdir -p "$D"
source ~/roboter_worktrees/kif8.env; echo "rc=$?"; echo "$SH_REL" | sed "s|$HOME|~|"
python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft; echo "laeuft=$?"
python3 -m pytest -q -p no:cacheprovider tools/kartierung/test_karte_ansehen_pruefen.py \
  tools/kartierung/test_kartiersitzung.py tools/kartierung/test_kartierdienst.py \
  src/robot_bringup/test/test_handkartierung_launch_contract.py 2>&1 | tail -3 | tee "$D/tests.txt"
bash tools/kartierung/start_karte_ansehen.sh --liste | grep '^wohnung/' | tee "$D/liste_vorher.txt"
```

Erwartet: `git diff --stat` ohne Änderungen an `src`, `tools`, `ios` (leere
Ausgabe; die Proben aus K-2c gelten dann weiter), `rc=0`, `SH_REL` endet auf
`kif8-20261123_2138`, „Nichts läuft.“ mit `laeuft=0`, Tests `97 passed`.
Weicht etwas ab: berichten, Ende.

## Schritt 2 – Vorbereitung bei Christopher (Nachricht A)

```bash
D=~/handkartierung_k3; bluetoothctl show | grep -E "Powered|Pairable" | tee "$D/bluetooth.txt"
```

Steht `Powered: no`: `bluetoothctl power on`, dann noch einmal
`bluetoothctl show | grep Powered`. Scheitert das (in K-2b und K-2c per
`rfkill` gesperrt), in Nachricht A den Satz in eckigen Klammern mitschicken.

**A:** „Heute fährst du Amadeus mit dem DualShock durch die Wohnung (deine
Freigabe vom 05.12.). Bitte vorbereiten:
1. Amadeus in den Laborraum stellen, freie Fläche davor.
2. Wohnung: niemand sonst unterwegs, keine Kabel oder Kleinteile am Boden,
   die Türen offen, durch die du fahren willst.
3. Den Not-Halt am Roboter lösen und in Reichweite lassen.
4. Den DualShock einschalten (PS-Taste, bis das Licht ruhig leuchtet).
   [Bluetooth ist am Jetson gesperrt; bitte wie beim letzten Mal selbst
   einschalten.]
5. Amadeus ab jetzt nicht mehr schieben oder drehen.
Schreib ‚bereit‘, wenn alles erledigt ist.“

Nach seiner Antwort:

```bash
D=~/handkartierung_k3; ls /dev/input/js* 2>&1 | tee -a "$D/bluetooth.txt"
bluetoothctl show | grep Powered | tee -a "$D/bluetooth.txt"
```

Erwartet: `/dev/input/js0`. Fehlt es nach einer Minute: berichten, Ende
(mit Antrieb startet die Sitzung ohne Fernbedienung nicht).

## Schritt 3 – App-Betrieb MIT Antrieb starten

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/kif8.env; D=~/handkartierung_k3
nohup env --default-signal=INT ros2 launch "$PWD/src/robot_bringup/launch/app_betrieb.launch.py" \
  antrieb_erlaubt:=true > "$D/app_betrieb.log" 2>&1 < /dev/null &
echo $! > "$D/app_betrieb.pid"; cat "$D/app_betrieb.pid"; date -Iseconds; sleep 20
python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft --dauerteil | tee "$D/laeuft_dauerteil.txt"
ps -eo pid,args | grep '[l]ib/base_hardware/' | grep -v bash | sed "s|$HOME|~|g" | cut -c1-140
for p in topics_glob topics_sub_glob topics_pub_glob services_glob actions_glob; do
  echo "$p: $(timeout 20 ros2 param get /rosbridge_websocket $p 2>&1 | head -n 1)"
done | tee "$D/rosbridge_param.txt"
grep -E "Kartierdienst bereit|Rosbridge WebSocket server started|\[ERROR\]|Traceback" "$D/app_betrieb.log" \
  | sed "s|$HOME|~|g" | cut -c1-200
nohup python3 tools/kartierung/kartierdienst.py --beobachten 10800 > "$D/beobachten.txt" 2>&1 < /dev/null &
echo $! > "$D/beobachten.pid"; sleep 5; cat "$D/beobachten.txt"
```

Erwartet: „Nichts läuft (außer dem App-Betrieb).“ ohne „unvollständig“;
**keine** `ps`-Zeile mit `lib/base_hardware/` (der Antrieb startet erst mit
dem Knopf); die fünf rosbridge-Parameter wie in K-2c (`topics_glob` leer,
`topics_sub_glob` fünf Lesethemen, `topics_pub_glob` drei Befehlsthemen,
`services_glob` `[]`, `actions_glob` `[/rosbridge_keine_aktion]`); im
Protokoll „Kartierdienst bereit (MIT Antrieb)“, keine `[ERROR]`- und keine
Traceback-Zeile; der Beobachter zeigt `bereit … Antrieb True`.
**Ist eine der Listen `topics_sub_glob`, `topics_pub_glob`, `services_glob`
leer, oder läuft schon ein `base_hardware`:** sofort Schritt 9, berichten,
Ende (mit Antrieb nur mit begrenzter App-Verbindung).

## Schritt 4 – Knopf: Starten bis „Bereit zum Fahren“ (Nachricht B)

**B:** „Der App-Betrieb läuft, diesmal MIT Antrieb. Bitte in der App, Reiter
‚Karte‘:
1. Im Bereich ‚Wohnung kartografieren‘ steht das Kennzeichen ‚mit Antrieb‘?
2. ‚Wohnung kartografieren‘ antippen, die drei Schalter setzen, ‚Bestätigen‘.
3. Amadeus NICHT bewegen und noch NICHT fahren, bis ‚Bereit zum Fahren‘
   erscheint (etwa eine halbe bis eine Minute).
Schreib ‚bereit zum fahren‘, sobald es da steht, und fahr noch nicht los.
Steht es nach 3 Minuten nicht da: nichts tun und schreiben, was dort steht.“

Nach seiner Antwort:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/kif8.env; D=~/handkartierung_k3
cat "$D/beobachten.txt"
python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft --dauerteil | tee -a "$D/laeuft_dauerteil.txt"
ps -eo pid,args | grep '[l]ib/base_hardware/' | grep -v bash | sed "s|$HOME|~|g" | cut -c1-140
python3 tools/kartierung/kartiersitzung.py --zustand --mit-antrieb | tee "$D/zustand_start.txt"
K=$(ls -dt ~/.local/share/amadeus/kartierdienst/*/ | head -n 1); echo "$K" | sed "s|$HOME|~|"; echo "$K" > "$D/kartierdienst_ordner.txt"
sed "s|$HOME|~|g" "$K/sitzung_start.txt" | tee "$D/sitzung_start.txt"
grep -E "\[ERROR\]|Traceback" "$K/sitzung.log" | sed "s|$HOME|~|g" | cut -c1-200 | head -n 20
```

Erwartet: Beobachter `startet` → `kartiert`, Antrieb True, Text „Bereit zum
Fahren: …“; jetzt **eine** `ps`-Zeile `…/lib/base_hardware/base_hardware`
(der Antrieb) und keine `encoder_shadow_reader`; `--zustand` „BEREIT (mit
Antrieb: Halt in Reichweite, dann fahren)“ mit `/cmd_vel: Sender
teleop_twist_joy_node; Empfänger base_hardware`, Kreisel bereit, Radsensoren
über 5 je Sekunde, Karte 3 cm von `slam_toolbox`; `sitzung_start.txt` mit
„Start Kartiersitzung MIT Antrieb“, „VOR DEM START: frei“ und „PID …“.
Weicht etwas ab (NICHT BEREIT, `fehler`, Fehlerzeilen des Antriebs, kein
„Bereit zum Fahren“ nach 3 Minuten): Nachricht „Bitte nicht fahren.“,
Schritt 9, berichten, Ende.

## Schritt 5 – Anfahrprobe (Nachricht C)

Zuerst die Beobachtung der Fahrbefehle starten (nur lesen), dann sofort
Christopher schreiben:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/kif8.env; D=~/handkartierung_k3
nohup python3 tools/kartierung/kartiersitzung.py --fahrbefehle 240 > "$D/fahrbefehle.txt" 2>&1 < /dev/null &
```

**C:** „Jetzt gleich die Anfahrprobe, Not-Halt in Reichweite:
1. Steuerkreuz ‚hoch‘ etwa 2 Sekunden halten, dann loslassen. Amadeus soll
   langsam anfahren (sanfte Anfahrrampe) und beim Loslassen nach wenigen
   Zentimetern stehen.
2. Einmal kurz ‚links‘ und einmal kurz ‚rechts‘ drehen, jeweils loslassen.
Wichtig für die ganze Fahrt: immer nur eine Richtung drücken; zum Wechseln
das Steuerkreuz ganz loslassen (gehst du von schräg nur auf ‚hoch‘ zurück,
dreht Amadeus weiter). Macht Amadeus etwas anderes als gedrückt: ganz
loslassen; hält er dann nicht: Not-Halt drücken und ‚Stopp‘ schreiben.
Schreib, was Amadeus gemacht hat (fährt an? steht beim Loslassen?).“

Nach seiner Antwort warten, bis die Beobachtung nach 240 s endet, dann:

```bash
D=~/handkartierung_k3; cat "$D/fahrbefehle.txt"
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/kif8.env
python3 tools/kartierung/kartiersitzung.py --zustand --mit-antrieb | tail -n 1
```

Erwartet: Christopher bestätigt Anfahren und Stehen beim Loslassen; in der
Tabelle „davon ≠ 0“ größer 0 nur in den Sekunden mit hoch/links/rechts,
sonst 0 mit letztem Befehl +0,00 m/s, +0,00 rad/s. „Fahrbefehle“ und „/joy“
laufen dabei durchgehend mit etwa 10 bis 22 je Sekunde weiter (die
Fernbedienung wiederholt ihren Zustand, so gewollt); fallen beide auf 0, ist
die Fernbedienung weg. Weiter BEREIT. Sonst: Schritt 9, berichten, Ende.

## Schritt 6 – Laborraum, Zwischenstand 1 (Nachricht D)

**D:** „Die Probe ist gut. Jetzt bitte den Laborraum kartieren:
- langsam an den Wänden entlang und einmal durch die Mitte; an Ecken kurz
  anhalten und drehen; rückwärts nur kurz;
- du gehst mit und hast Amadeus immer im Blick; aufs iPhone nur schauen,
  wenn Amadeus steht (Steuerkreuz losgelassen);
- immer nur eine Richtung, zum Wechseln ganz loslassen;
- schau bei jedem Halt kurz in die App: steht dort rot ‚Achtung …‘, nicht
  weiterfahren und mir schreiben.
Wenn der Laborraum fertig ist: Amadeus anhalten, stehen lassen, die Karte in
der App ansehen und schreiben ‚Labor fertig‘ und ob die Wände gerade und
einfach aussehen (keine doppelten oder schiefen Wände).“

Nach seiner Antwort (Amadeus steht):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/kif8.env; D=~/handkartierung_k3
python3 tools/kartierung/kartiersitzung.py --zustand --mit-antrieb | tee "$D/zustand_labor.txt"
python3 tools/kartierung/kartiersitzung.py --speichern | tee "$D/zwischenstand1.txt"
ps -eo pid,pcpu,rss,etimes,args | grep '[a]sync_slam_toolbox_node' | sed "s|$HOME|~|g" | cut -c1-80 | tee -a "$D/last.txt"
tail -n 6 "$D/beobachten.txt"
```

Erwartet: BEREIT; „GESPEICHERT wohnung/…“ und „Die gespeicherte Fassung ist
die Karte, die gerade gezeigt wird.“ (Zwischenstand 1; nur ein
Sicherheitsnetz, Kartierdienst und Sitzung laufen weiter). **Die Zeile
„Weiter: Sitzung mit genau einem SIGINT beenden …“ gilt hier nicht: nichts
beenden, nichts starten.** Steht dort „Hinweis: Die Karte hat sich um das
Speichern herum verändert“ oder „NICHT GESPEICHERT …“: Amadeus stehen
lassen, nach 10 s einmal wiederholen. Fehlt dann weiter „GESPEICHERT“ mit
dem Satz oben: Nachricht „Bitte nicht fahren.“, Schritt 9, berichten, Ende
(weiter nur nach gelungenem Zwischenstand). Meldet
Christopher schiefe oder doppelte Wände: Nachricht „Bitte in der App
‚Abbrechen‘ (ohne Speichern) antippen.“, Schritt 9, berichten, Ende.

## Schritt 7 – Übrige Räume ohne Küche und Bad, Zwischenstand 2 (Nachricht E)

**E:** „Zwischenstand gespeichert. Jetzt bitte weiter durch die übrigen Räume
und den Flur, **Küche und Bad noch nicht**:
- Türen langsam und mittig durchfahren, du gehst mit;
- jeden Raum wie das Labor: an den Wänden entlang, einmal durch die Mitte;
- zwischendurch anhalten (Steuerkreuz loslassen) und erst dann kurz in der
  App auf die Karte schauen; Amadeus immer im Blick;
- in der App erscheint vielleicht ‚Raum hinzufügen‘: bitte noch keine Räume
  anlegen, das kommt erst nach ‚Fertig‘.
Wenn alles außer Küche und Bad erfasst ist: anhalten, stehen lassen, Karte
ansehen und schreiben ‚ohne Küche und Bad fertig‘ und wie sie aussieht.“

Nach seiner Antwort (Amadeus steht):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/kif8.env; D=~/handkartierung_k3
python3 tools/kartierung/kartiersitzung.py --zustand --mit-antrieb | tee "$D/zustand_raeume.txt"
python3 tools/kartierung/kartiersitzung.py --speichern | tee "$D/zwischenstand2.txt"
ps -eo pid,pcpu,rss,etimes,args | grep '[a]sync_slam_toolbox_node' | sed "s|$HOME|~|g" | cut -c1-80 | tee -a "$D/last.txt"
tail -n 6 "$D/beobachten.txt"
```

Erwartet wie in Schritt 6 (Zwischenstand 2). Meldet Christopher, dass die
Karte kaputt aussieht: Nachricht „Bitte in der App ‚Abbrechen‘ antippen.“,
Schritt 9, berichten, Ende (die Zwischenstände bleiben erhalten).

## Schritt 8 – Küche und Bad, Fertig, Räume benennen (Nachricht F)

**F:** „Zwischenstand gespeichert. Jetzt bitte Küche und Bad (zuletzt wegen
der Fliesen), langsam. Danach Amadeus anhalten und stehen lassen, in der App
‚Fertig – Karte speichern‘ antippen und mit ‚Speichern und beenden‘
bestätigen; warten, bis ‚Karte gespeichert (…)‘ erscheint (bis etwa eine
Minute; der Antrieb ist danach aus). Dann die Karte ansehen und die Räume
anlegen und benennen (‚Raum hinzufügen‘, Ecken antippen, Name), so viele du
magst. Schreib ‚fertig‘, wie die Karte aussieht (besonders Küche und Bad) und
welche Räume du angelegt hast.“

Nach seiner Antwort:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/kif8.env; D=~/handkartierung_k3
tail -n 14 "$D/beobachten.txt"
python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft --dauerteil | tee -a "$D/laeuft_dauerteil.txt"
ps -eo pid,args | grep '[l]ib/base_hardware/' | grep -v bash | sed "s|$HOME|~|g" | cut -c1-140
python3 tools/kartierung/kartiersitzung.py --speicherstand | tee "$D/speicherstand.txt"
bash tools/kartierung/start_karte_ansehen.sh --liste | grep '^wohnung/' | tee "$D/liste_nachher.txt"
K=$(cat "$D/kartierdienst_ordner.txt")
sed "s|$HOME|~|g" "$K/karte_start.txt" | grep -E "^Fassung|^Größe|^Fingerabdruck|^Räume|^PID|ABBRUCH"
grep -E "\[ERROR\]|Traceback" "$K/sitzung.log" | sed "s|$HOME|~|g" | cut -c1-200 | head -n 20
```

Erwartet: Beobachter `speichert` → `beendet` → `stellt_bereit` → `karte`
mit „Gespeichert als wohnung/…; Karte bereitgestellt.“; danach **keine**
`ps`-Zeile mit `lib/base_hardware/` (Antrieb aus) und in `--laeuft` nur die
Teile von „Karte ansehen“; Speicherstand mit den angelegten Räumen,
bearbeitbar; in der Liste die neue Fassung mit Größe und freier Fläche.
Meldet der Beobachter beim „Fertig“ „Speichern fehlgeschlagen“ (die Sitzung
läuft dann weiter): Christopher bitten, Amadeus stehen zu lassen und
„Fertig“ noch einmal zu drücken (nur einmal), sonst Schritt 9.

## Schritt 9 – Ende (Nachricht G), auch bei jedem Abbruch

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/kif8.env; D=~/handkartierung_k3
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
B=$(cat "$D/beobachten.pid")
if tr '\0' ' ' < "/proc/$B/cmdline" 2>/dev/null | grep -q 'kartierdienst.py --beobachten'; then
  kill -INT "$B"; echo "SIGINT an Beobachter $B"
fi
```

Erwartet: „SIGINT an …“, danach „Nichts läuft.“ Läuft noch etwas: **kein
weiteres Signal** (der App-Betrieb hat sein SIGINT; die Sitzung beendet nur
der Kartierdienst, bei laufender Sitzung bis etwa 2 Minuten). `--laeuft`
alle 15 s wiederholen, bis 150 s nach dem SIGINT. Bleibt etwas übrig:
`--laeuft`, „Kartierdienst beim Ende …“ und das Ende von `app_betrieb.log`
berichten und Christopher „Bitte den Not-Halt drücken.“ schreiben.

**G:** „Fertig, danke. Du kannst den Not-Halt wieder drücken und den
DualShock weglegen.“ War Bluetooth anfangs aus: `bluetoothctl power off`
(die Ausgabe mit Geräteadressen nicht aufbewahren).

## Schritt 10 – Räume später benennen (Nachricht H, nur bei Bedarf)

Nur wenn Christopher die Räume in Schritt 8 nicht fertig benennen konnte:
„Karte ansehen“ mit der neuen Fassung von Hand starten wie in K-2b
(`nohup env --default-signal=INT bash tools/kartierung/start_karte_ansehen.sh
wohnung/VERSION "$D/ansehen.log" > "$D/ansehen.txt" 2>&1 < /dev/null &`,
ohne Antrieb), **H:** „Die Karte ist wieder bereit, du kannst die Räume in
Ruhe benennen; schreib ‚fertig‘.“, danach genau ein SIGINT an diesen Start
(PID prüfen wie oben, Muster `karte_ansehen.launch.py`) und `--laeuft`.

## Bericht

Datei `~/handkartierung_bericht_k3.md`, ohne Kartenbilder, Scans,
Koordinaten und Adressen, Pfade mit `~`:

1. Stand (HEAD), Schritt 0 und 1 (`git diff --stat`, Tests, `liste_vorher.txt`).
2. `bluetooth.txt`, Christophers Antwort auf A.
3. Schritt 3: `laeuft_dauerteil.txt`, `ps`-Zeilen, **`rosbridge_param.txt`**,
   Auszug aus `app_betrieb.log`.
4. **Christophers Antwort auf B wörtlich**, Beobachter, `ps`-Zeilen,
   **`zustand_start.txt` ganz**, `sitzung_start.txt`, Fehlerzeilen.
5. **Christophers Antwort auf C wörtlich**, **`fahrbefehle.txt` ganz**.
6. **Antworten auf D, E, F wörtlich**, `zustand_labor.txt`,
   `zustand_raeume.txt`, `zwischenstand1.txt`, `zwischenstand2.txt`,
   **`last.txt` ganz**.
7. Schritt 8: Beobachter, `--laeuft`, `ps`, `speicherstand.txt`,
   `liste_nachher.txt`, Zeilen aus `karte_start.txt`, Fehlerzeilen.
8. Schritt 9: SIGINT-Zeilen, `--laeuft`, SIGTERM/SIGKILL, Traceback, ERROR;
   **`beobachten.txt` ganz**.
9. Uhrzeiten: Start, „Bereit zum Fahren“, Labor fertig, ohne Küche und Bad
   fertig, „Fertig“.
10. Alles, was nicht lief oder abwich, und jede Meldung Christophers außer
    der Reihe. Keine Deutung.

## Ende

Kein Commit, kein Push. Bericht an Christopher.

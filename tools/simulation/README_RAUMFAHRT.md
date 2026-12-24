# Simulation der Raumfahrt K-6b (`raumfahrt_sim.py`)

Geschlossene Simulation der Raumfahrt (`go_to_room`) auf der gespeicherten
Handkarte **ohne Nahbereichssensoren** (Entscheidung des Projektinhabers vom
07.12.2026, MASTERPLAN §11, Nachtrag 07.12.2026;
[KONZEPT](../../docs/handkartierung/KONZEPT.md), Stufe K-6b).

**Einordnung:** nur Cloud, ROS 2 Jazzy (Nav2 1.3), gespielte Wohnung. Das ist
keine Abnahme, keine Fahrfreigabe und kein Ersatz für die Prüfung am Jetson
(Humble, Nav2 1.1.20). Gestartet wird aber der **echte** Kern
`src/robot_bringup/launch/raumfahrt_kern.launch.py`, damit dessen Verdrahtung
mitgeprüft wird.

Dateien:

| Datei | Inhalt |
|---|---|
| `raumfahrt_sim.py` | Simulation: Welt, Karte, Anlage, Beobachter, Störungen, Auswertung |
| `raumfahrt_szenarien.json` | Wohnung, Fahrziele, Szenarien mit vorab festgelegten Erwartungen und deren Begründung (`schwellen`) |
| `test_raumfahrt_sim.py` | Tests der reinen Teile (ohne ROS) |
| `raumfahrt_grundlinie.py` | „Aus bleibt wie heute“: Grundlinie des Bestands ablegen und vergleichen, Befehlsprofil gegen die Referenz (ohne ROS) |
| `raumfahrt_grundlinie/` | `befehlsprofil_referenz.npz` (aus dem unveränderten Stand 3149d3d), später `bestand_<HEAD>.json` |
| `test_raumfahrt_grundlinie.py` | Tests von `raumfahrt_grundlinie.py` (ohne ROS) |
| `raumfahrt_stoerungen.py` | schaltbare Störungen, reine Teile ohne ROS (bisher: getrennte Odometrie; Aufträge, Ereignisplan, Versetzen von Hand), Vorgabe aus |
| `test_raumfahrt_stoerungen.py` | Tests der Störungen und ihrer Anbindung (ohne ROS) |
| `README_RAUMFAHRT.md` | diese Beschreibung |

## Was echt ist und was gespielt ist

**Echt (Produkt, unverändert):**

- `raumfahrt_kern.launch.py` mit `karte:=<map.yaml der Fassung>`,
  `antrieb:=true`, `rosbridge:=false`, `zusatz_parameter:=<Jazzy-Datei>`:
  Kartenserver, Kartenspeicher, Raumspeicher (App-Dienste im `app_modus`
  raumfahrt, ohne rosbridge), AMCL, `localization_guard`,
  `global_scan_localizer`, Nav2 (`nav2_params_real.yaml` +
  `nav2_raumfahrt.yaml`, Baum ohne Recovery), Kollisionsmonitor
  (`kollisionsmonitor_raumfahrt.yaml`), Fahrtor, `safety_monitor`,
  `mission_manager` (echte Raumfahrt, NOT-AUS beendet sie).
- Woher die Dateien kommen: Der Kern und seine beiden Dateien
  (`nav2_raumfahrt.yaml`, `kollisionsmonitor_raumfahrt.yaml`) aus `src/`;
  alle Knoten und `nav2_params_real.yaml`, `mission_catalog.yaml`, der Baum
  und `safety_monitor_params.yaml` aus dem **installierten** Arbeitsbereich.
  Deshalb prüft jeder Lauf, ob die Installation `src/` entspricht (Abschnitt
  „Stand des Laufs“).
- `scan_vereinheitlichen` (`/scan` → `/scan_normiert`, `strahlen:=2160`); am
  Roboter startet ihn die Basis, der Kern bringt ihn nicht mit.
- Die Fassung speichert der echte Kartenspeicher-Code
  (`robot_map_manager.map_core.MapRepository`) in einem eigenen `HOME` je Lauf.
- Bindung: genau **ein** `{"command":"list"}` an
  `/robot_map_manager/command_json` (wie die App beim Öffnen); ein zweites
  nur, wenn der Raumspeicher nach 15 s nicht gebunden hat (gezählt in
  `ergebnis.json`, `list_gesendet`).
- Räume mit Fahrziel über `/semantic_map/command_json` (`upsert_room` mit
  Fingerabdruck und Revision, wie die App).
- Der Auftrag geht über `tools/kartierung/raumauftrag.py --raum NAME`
  (alle Prüfungen des Werkzeugs, auch die Freiraum-Regel für das Fahrziel;
  seit 10.12.2026 0,50 m, die Läufe unten liefen mit 0,60 m).
- NOT-AUS wie die App: `/safety/estop_request` (`std_msgs/Bool`).

**Gespielt (`raumfahrt_sim.py`):**

- Wohnung aus `sh_robustheit_welt.GrundrissWelt` (Wände 5 cm, Türöffnungen,
  raumhohe Möbel), erweitert um eine **starre** Berührung: Ein
  Integrationsschritt, nach dem das echte Gehäuse (ohne 2-cm-Polster) ein
  Hindernis überlappen würde, findet nicht statt; die Geschwindigkeit fällt
  auf null (Antrieb blockiert, Radgeber stehen). Jeder solche Schritt zählt
  als Kontakt. „Kontakt“ heißt in dieser Simulation: Berührung des echten
  Gehäuses. Zusätzlich steht in `ergebnis.json`, ob die gepolsterte Kontur
  (2 cm) je berührt wurde (`unter_2cm_gepolstert`, Regel KM-1).
- 3-cm-Karte aus der Welt: Zellen, die eine Wand oder ein raumhohes Möbel
  überlappen, belegt; Zellmitten in Räumen und Türöffnungen frei; sonst
  unbekannt. Niedrige Hindernisse und Kisten, die erst während der Fahrt
  erscheinen, stehen **nicht** in der Karte. Kartenrahmen = Weltrahmen.
- Anlage: Fahrmodell des ESS23-RS-Antriebs (`Ess23Antrieb`: Beschleunigen
  nach der gemessenen Regel aus AT-1b, Bremsen nach einer Annahme aus K-6c;
  im Auftrag 100 ms Anfahrzeit wie am Roboter; Abschnitt „Antriebsmodell“)
  aus `/cmd_vel` (Ausgang des Kollisionsmonitors), 0,25-s-Befehlswächter
  wie `base_hardware`
  (`cmd_timeout_s`); ideale `/odom` und TF `odom → base_link` (50 Hz);
  statischer TF `base_link → laser_frame` (0,245 / 0 / 0,660 m, Gier +90°);
  `/scan` (Frame `laser_frame`, 2160 Strahlen, 10 Hz, Mastmaske 56..124° im
  Laserrahmen = 146..214° in `base_link`, 1 cm Rauschen, kein Treffer = inf)
  aus `ap06_world.World.laser`. Der Laser sieht nur Wände, Möbel und hohe
  Kisten; niedrige Kisten liegen unter seiner Ebene. Er rechnet mit
  achsparallelen Hindernissen; deshalb sind auch die Kisten achsparallel.
- Störungen je Szenario: hohe Kiste voraus, hohe Kiste mitten im
  Haltebereich, niedrige Kiste, NOT-AUS, Laserpause.

## Antriebsmodell (seit 10.12.2026)

**Warum:** In K-6c (10.12.2026) fuhr Amadeus mit 2000 ms Anfahrzeit im
Kriechtempo: 1,79 m in etwa 169 s (0,011 m/s), Drehungen etwa viermal
langsamer als befohlen. Die Simulation hatte das nicht gezeigt (0,096 m/s),
weil ihre Anlage eine Verzögerung erster Ordnung war
(`sh_robustheit_welt.antrieb_schritt`, 1,3 s Anfahren, 0,15 s Bremsen),
nicht das gemessene Verhalten des ESS23-RS (AT-1b, 15.11.2026;
`docs/PROJECT_MEMORY.md`). Ein Modell, das den bekannten Befund nicht
nachbildet, kann ihn nicht finden. Seit 3a58f16 startet die Raumfahrt mit
`hwt601_accel_ms:=100`.

**Modell (`raumfahrt_sim.Ess23Antrieb`, Manifest
`ess23_at1b_bremsen_k6c`):** Größen und Beschleunigungsregel wie
`tools/kartierung/antriebsmodell.py` (von dort eingebunden), die Bremsregel
eine Annahme aus K-6c; Schritt für Schritt im Takt der Anlage, je Rad:

| Größe | Wert | Herkunft |
|---|---|---|
| Anfahrzeit `anfahr_ms` | 100 im Auftrag; 2000 nur im Zusatz `gleicher_raum_2000ms` | `start_raumfahrt.sh` (`hwt601_accel_ms:=100`), `raumfahrt_pruefen.ANFAHREN_MS`; K-6c |
| Bremszeit `brems_ms` | 100 ms seit K-6j (vorher 400; die Endläufe unten liefen mit 400) | `raumfahrt_basis.launch.py` (`BREMSEN_MS`); die anderen Starts 400 aus `base_hardware_params.yaml` |
| Schreibtakt | 0,07 s seit K-7 (vorher 0,05 s) | Sperre `modbus_write_period_s` 0,05 s; die Schleife von `base_hardware` lief in K-6n bis K-6x mit 41 bis 45 statt 50 Durchgängen je Sekunde (`/base_hardware/state_json` je Aufzeichnung), erst der dritte schreibt: 66 bis 73 ms (`antriebsmodell.wirklicher_schreibtakt`, KONZEPT 10.48) |
| Laufzeit Befehl → Motor | 0,13 s | aus AT-1b Phase A angepasst (`LAUFZEIT_S`) |
| Sollwert | ganzzahlige Motordrehzahl je Rad, Rad = v ∓ w · 0,3845 m / 2, Radius 0,0624 m, Getriebe 10 | `_quantize_motor_rpm` |

- **Beschleunigen** (Betrag des Sollwerts steigt; **gemessen**, AT-1b mit
  2000 ms, AT-2 mit 100 ms): Der Antrieb verteilt die Sollwertänderung auf
  `anfahr_ms`, gerechnet ab dem **vorigen Sollwert**, nicht ab dem
  tatsächlichen Tempo. Nach einer feinen 20-Hz-Rampe bestimmt deshalb der
  letzte kleine Schritt die Beschleunigung.
- **Bremsen** (Betrag sinkt, auch auf null; **Annahme aus K-6c, nicht
  gemessen**): Rate = max(|neu − voriger Sollwert|, |neu − tatsächliches
  Tempo|) / `brems_ms`. Aus gleichmäßiger Fahrt (Rad auf seinem Sollwert,
  AT-1b Phase F) ist das dieselbe Rate wie nach AT-1b.

**Seit K-7 (24.12.2026):** Mit dem gemessenen Schreibtakt von 0,07 s dauert ein
Richtungswechsel am Rad im Median 0,60 s (vorher 1,12 s; Roboter in K-6x 0,45 s),
der Verzug der Drehung 0,32 s (vorher 0,53 s; Roboter 0,25 s). Reihen vor K-7
fuhren also mit einem zu trägen Antrieb (KONZEPT 2.53).

`schritt` liefert das mittlere Tempo über den Schritt, die Welt integriert
damit genau den Weg der Räder. Bei einer starren Berührung steht das Tempo
im Modell auf null, der Sollwert im Antrieb bleibt. Gemessen sind nur 2000
ms und 100 ms; andere Anfahrzeiten lehnt das Manifest ab
(`ANFAHRZEITEN_GEMESSEN_MS`). Nur ein Zusatz darf `antrieb` und `budgets`
überschreiben (`antrieb_fuer`, `budgets_fuer`). Das Verzögerungsmodell nimmt
die Raumfahrt-Simulation nicht mehr an; die anderen Simulationen
(`sh_robustheit*`, Experimente) behalten es unverändert.

**Woher die Bremsannahme kommt (10.12.2026).** Zuerst war die reine
AT-1b-Regel auch beim Bremsen eingebaut (wie `antriebsmodell.simuliere`).
Zwei geschlossene Läufe damit (Jazzy, Domäne 211, je ein Stapel; Stand
damals: diese Änderung mit der reinen Regel):

| | `gleicher_raum` (100 ms) | `gleicher_raum_2000ms` | endlauf3 (Verzögerung) | K-6c (Roboter, 2000 ms) |
|---|---|---|---|---|
| Mission | `success` nach 69,4 s | läuft nach 390 s noch, 2,14 m vom Ziel | `success` nach 29,3 s | „Raumziel erreicht“, etwa 169 s |
| Weg, Drehung | 2,32 m, etwa 500° | 6,29 m, etwa 1500° (Schleifen um den Start) | 1,73 m, etwa 75° | 1,79 m, 248° |
| mittleres Tempo | 0,033 m/s | 0,016 m/s | 0,059 m/s | 0,011 m/s |

Das Tempo von K-6c gab die reine Regel wieder, den Weg nicht. Ursache war
das Bremsen: Nach dem Abschnitt geradeaus will der Regler (RPP) auf der
Stelle drehen und begrenzt die Drehrate um die gemessene herum
(`max_angular_accel` 2,0 rad/s², ±0,1 rad/s je Takt). Der Glätter bremst in
Schritten herunter, der letzte Schritt je Rad ist nur 1 bis 2 U/min groß,
und nach der reinen Regel bremst das Rad danach nur mit 1 U/min / 0,4 s =
2,5 U/min je Sekunde, obwohl es noch mit 50 bis 105 U/min läuft. Im Lauf mit
100 ms fuhr Amadeus so etwa 12 s lang bei einem Befehl von (0,0 m/s, −0,007
rad/s) mit 0,05 bis 0,03 m/s weiter und drehte sich in die falsche Richtung.
Gemessen ist das langsame **Beschleunigen** nach einem kleinen letzten
Schritt (AT-1b, Rampe C mit 2000 ms); für das **Bremsen** prüften AT-1b und
AT-2 nur Sprünge, Stufen und Rampen mit mehreren U/min je Schritt. Mit der
Bremsannahme liefen dieselben beiden Szenarien (Kopie, Domäne 212): mit 100
ms `success` nach 30,7 s, 1,77 m, 0,058 m/s, Drehung etwa 120°; mit 2000 ms
`success` nach 75,7 s, 1,83 m, 0,024 m/s, Drehung etwa 380°. Der Weg passt
damit zu K-6c, das Tempo ist etwa doppelt so hoch wie am Roboter.
Die Annahme ist am 10.12.2026 in der Simulationsarbeit als Modell
übernommen und als Annahme gekennzeichnet (keine Entscheidung des
Projektinhabers, keine Messung).

**Was die Annahme nicht trifft:** Sinkt der Sollwert eines Rads, das noch
weit darunter läuft (Anfahren mit 2000 ms), läuft es nach der Annahme mit
|neu − Tempo| / 0,4 s auf den neuen Sollwert; nach der reinen Regel kröche es
weiter. In nachgeführten Kurven (RPP, Sollwerte sinken je Rad um 1 bis
2 U/min) folgt die Simulation mit 2000 ms deshalb schneller als der Roboter.
Die Befehle von Nav2 aus `gleicher_raum` (`raumfahrt_nav2_befehle_gleicher_raum.json`,
Lauf endlauf3, 29,3 s, Befehl zusammen 1,83 m) ohne Rückwirkung nachgefahren:

| Antrieb | Weg | Anteil des Befehls | Tempo |
|---|---|---|---|
| Verzögerung (bis 10.12.2026, im Lauf) | 1,73 m | – | 0,059 m/s |
| reine AT-1b-Regel, 2000 ms | 0,29 m | 16 % (AT-1b: 11–22 %) | 0,010 m/s (K-6c: 0,011) |
| Annahme, 2000 ms | 1,54 m | 85 % | 0,053 m/s |
| Annahme (= reine Regel), 100 ms | 1,71 m | 94 % (AT-2: 96–103 % je Abschnitt; hier mit dem Anlauf) | 0,058 m/s |

Eine zweite Variante (ab dem Tempo bremsen nur, wenn das Rad wirklich
langsamer werden muss) kröche ohne Rückwirkung wie K-6c (22 %, 0,014 m/s),
kam aber in einer vereinfachten geschlossenen Rechnung (eigener RPP-Nachbau,
nicht Nav2) mit 2000 ms in 360 s nicht an; sie ist nicht übernommen und
nicht im Stapel geprüft. Kein einfaches Modell trifft also Kriechtempo,
geraden Weg und Ankunft von K-6c zugleich.

**Messung, die entscheidet (am Roboter, mit
`tools/kartierung/antriebsprobe.py` als neue Phasen, eigene Freigabe):** (1)
Sprung auf 0,10 m/s, nach 2 s Stufe auf 0,05 m/s und im nächsten Takt (50
ms) 0,0493 m/s (2 U/min weniger): Nach der reinen Regel liefe Amadeus 1 s
danach noch mit etwa 0,08 m/s, nach der Annahme nach 0,4 s mit 0,049 m/s.
(2) Mit 2000 ms Rampe wie Nav2 auf 0,10 m/s, nach 3 s 0,0993 m/s (1 U/min
weniger): Nach der reinen Regel kröche er weiter (unter 0,015 m/s), nach der
Annahme stünde er 0,4 s später auf 0,099 m/s. Bis dahin ist jede Zahl der
Simulation, die am Bremsen oder an nachgeführten Kurven hängt, eine
Vorhersage mit dieser Annahme.

**K-6i (11.12.2026): Die Annahme passt nicht; `bremsen_ist_anteil` 0,12, seit K-6j `brems_ms` 100.**
Die Messfahrt K-6i zeichnete Soll und Ist je Rad und die Fahrbefehle auf
(`docs/handkartierung/archiv/20261211-k6i-befehlskette/`). Beim
Richtungswechsel auf der Stelle lag der Befehl des Reglers 0,10 rad/s neben
der gemessenen Drehrate (seine Grenze `max_angular_accel` 2,0), und die
Drehrate sank nur langsam. **Abgeschätzt aus den Phasenmedianen** (die
Auswertung gibt keine Verzögerung aus): 0,015 bis 0,04 rad/s² zwischen 0,19
und 0,11 rad/s, je nach den Lücken zwischen den Phasen. Dieselbe Rechnung (RPP-Grenze, Glätter 0,30/0,60 rad/s², Modell) ergibt mit
der Annahme 0,18 rad/s² und mit der reinen AT-1b-Regel 0,009. Die Wahrheit
liegt dazwischen, viel näher an der reinen Regel. Genau diesen Mechanismus
hatte der Lauf mit der reinen Regel am 10.12. gezeigt (oben: 100 ms, etwa
500°, „drehte sich in die falsche Richtung“); die Annahme hat ihn aus der
Simulation genommen, und der Lauf mit 121° galt als Vergleich, während
Amadeus kreiselte.

Das Modell hat darum einen Anteil (`bremsen_ist_anteil`, 0 bis 1): Rate =
max(|neu − voriger Sollwert|, Anteil · |neu − tatsächliches Tempo|) /
`brems_ms`. 1,0 ist die Annahme aus K-6c (Vorgabe der Klasse, damit die
Tests zur Annahme gelten), 0,0 die reine Regel. **Das Manifest setzt seit
11.12.2026 0,12:** Das gibt 0,029 rad/s² in der Rechnung oben und ohne die
Grenze des Reglers etwa 2 s, bis die Drehung steht (K-6h: Das Rad läuft
noch etwa 2 s in der alten Richtung; R gerechnet 2,95 s, gemessen
2,6–3,05 s). Der Anteil ist an eine Größe angepasst, keine Messung der
Regel selbst. Test:
`test_bremsen_ist_anteil_regler_bremse_haelt_die_alte_drehrichtung`.

Läufe mit 0,12 (11.12.2026, Jazzy, je ein frischer Stapel mit Aufzeichnung;
„mit Grenze“ ist `FollowPath.max_angular_accel` 2,0 wie in K-6e bis K-6i,
„ohne“ 20,0 wie seit 11.12. in `nav2_raumfahrt.yaml`):

| Szenario | mit Grenze 2,0 | ohne Grenze (20,0) |
|---|---|---|
| `gleicher_raum` | `success` nach 132 / 116 / 124 s; 879° / 747° / 813°; 2,5–2,7 m | `success` nach 50 / 49 / 56 s; 378° / 375° / 499°; 1,8 m |
| `gleicher_raum`, Start in Fahrtrichtung (Zusatz, nur im Lauf) | `success` nach 30 s; 49° | `success` nach 25 s; 72° |
| `wohnzimmer` | zweimal `failed` nach 160 / 154 s, 3,4 m; 974° / 999° | einmal `success` (140 s, 8,1 m, 715°); zweimal `failed` an der Labortür („collision ahead“, 67 / 66 s, 2,4 m) |
| `gleicher_raum_2000ms` | `failed` (127 s, „Failed to make progress“) | `failed` (192 s, „Failed to make progress“) |

Am Roboter: K-6e 1165° auf 2,24 m, K-6f 1253° auf 2,19 m in 114,9 s, K-6i
1939° auf 3,30 m (`failed` nach 188,9 s).

- Mit 0,12 dreht die Simulation in der Größenordnung des Roboters, aber
  mit anderem Bild: Sie pendelt um die Wegrichtung (Zielpunkt hinter
  Amadeus 6 %), der Roboter dreht ganze Runden (47 %). 0,12 liegt am oberen
  Rand der Abschätzung (0,06 gäbe 0,015 rad/s²). Die Zahlen aller Szenarien
  aus den Endläufen (Annahme) gelten nicht mehr als Vorhersage für den
  Roboter; ein Endlauf aller Szenarien mit dem jetzigen Manifest steht aus.
  **Das gilt auch für das Halten** (`notaus`, `notaus_nur_tor`,
  `laserausfall`): Nachlauf und Stillstandszeit aus den Endläufen stammen
  aus der Annahme und sind nicht neu gefahren.
- **Seit K-6j steht im Manifest `brems_ms` 100** wie in der Raumfahrt
  (`raumfahrt_basis.launch.py`, `BREMSEN_MS`). Angepasst ist der Anteil nur
  bei 400 ms; für 100 ms ist das Modell eine Vorhersage. Die Tabelle oben
  lief noch mit 400 ms. `tempo_mittel_m_s` von `gleicher_raum` (0,04 bis 0,12) verfehlen
  beide Spalten (0,02 und 0,032 bis 0,037 m/s).
- `gleicher_raum_2000ms` trifft K-6c mit 0,12 nicht: Amadeus fährt im
  Modell Schleifen wie mit der reinen Regel (am Roboter kam er fast gerade
  an) und scheitert dann an der Frist ohne Fortschritt (10 s seit K-6e;
  K-6c fuhr mit 30 s). Kein Modell hier trifft K-6c und K-6i zugleich; der
  Zusatz ist bis dahin kein gültiger Vergleich.
- Im Modell befiehlt der Regler seltener „vom Zielpunkt weg“ als am Roboter
  (0–2 % statt 35 %); dort zeigt sich die Grenze eher als „kein
  Drehbefehl“. Einzelne Läufe streuen; je Fall mehrere fahren.
- Zwei weitere Stellschrauben, jeweils zusätzlich zur Drehgrenze 20,0 (nur
  in einer Kopie des Arbeitsstands, nicht im Repository):
  - Glätter beim Drehen ohne feine Rampe (3,2 rad/s² statt 0,30/0,60):
    `gleicher_raum` 414° / 483°, 55 s; `wohnzimmer` einmal `failed` an der
    Labortür (65 s), einmal `success` nach 206 s mit 1645°. Bringt nichts.
  - Bremszeit des Antriebs 100 statt 400 ms (nur Modell; `brems_ms` im
    Manifest): `gleicher_raum` 257° / 114°, 37 / 30 s; `wohnzimmer` zweimal
    `success` nach 103 / 104 s mit 258° / 275°. Der zweite, größere Hebel;
    eine Vorhersage (angepasst ist das Modell nur bei 400 ms), und eine
    Änderung der Motorsteuerung (Amadeus hält auch härter an). Seit K-6j
    so gebaut (Entscheidung 11.12.2026, KONZEPT 10.12).
- **Gibt es bessere Werte für den Regler? (11.12.2026, Frage des
  Projektinhabers.)** Drei Kandidaten, jeweils auf dem Stand von K-6j
  (Drehgrenze 20,0, Bremszeit 100 ms, Anteil 0,12), je zwei Läufe
  `gleicher_raum` und zwei `wohnzimmer`, in einer Kopie des Arbeitsstands;
  alle zwölf Läufe `success`:

  | Stand | `gleicher_raum` Drehung, Dauer | `wohnzimmer` Drehung, Dauer |
  |---|---|---|
  | K-6j (Vergleich) | 257° / 114°, 37 / 30 s | 258° / 275°, 103 / 104 s |
  | langsamer drehen (`rotate_to_heading_angular_vel` 0,12 statt 0,20) | 148° / 156°, 33 / 33 s | 301° / 250°, 106 / 104 s |
  | später auf der Stelle drehen (`rotate_to_heading_min_angle` 0,6 statt 0,35) | 130° / 135°, 30 / 30 s | 258° / 287°, 103 / 107 s |
  | weiter vorausschauen (`lookahead_dist` und `min_lookahead_dist` 0,6 statt 0,4) | 280° / 253°, 40 / 38 s | 448° / 266°, 117 / 104 s |

  Lesart: Weiter vorausschauen ist schlechter. Die beiden anderen liegen
  auf der langen Strecke gleichauf mit K-6j und im Labor im Bereich der
  Streuung von K-6j (114° bis 257° bei zwei Läufen); zwei Läufe je Fall
  tragen keinen Unterschied von 20 bis 100°. Kein Kandidat ist belegt
  besser. Dazu kommt: Das Modell ist nur bei 400 ms Bremszeit an eine
  Messung angepasst; für 100 ms ist es eine Hochrechnung und taugt nicht
  zum Feinabstimmen. Abgestimmt wird an der Aufzeichnung von K-6j (wie
  schnell folgt der Antrieb mit 100 ms wirklich; dreht Amadeus noch über
  die Wegrichtung hinaus). Dreht er dann noch zu weit, ist „langsamer
  drehen“ der erste Kandidat (weniger Schwung am Ende der Drehung), dann
  „später auf der Stelle drehen“; jeweils eine Änderung je Fahrt.
- **Die Simulation liest `nav2_raumfahrt.yaml` aus dem Arbeitsstand**
  (`src/`, über `raumfahrt_kern.launch.py`), nicht aus der Installation.
  Welche Datei galt, steht je Lauf in `ergebnis.json` unter
  `stand.sha256_benutzt`. Vor einem Vergleich prüfen.

**Prüfung ohne Stapel (Tests):** gleiche Rechnung wie
`antriebsmodell.simuliere` für alle Befehlsformen der Antriebsprobe, in
denen sich die Bremsregeln nicht unterscheiden (alle außer G), mit 2000 und
100 ms (je Sekunde auf 0,3 mm/s); AT-1b je Sekunde auf 5 % des Vollwerts; G
(AT-2, Rampe ab während das Rad nachläuft) an der Messung: Ist/Soll oben,
unten, wieder 0,985 / 0,997 / 0,997 (gemessen 1,00/0,99, 0,98/1,00,
0,99/0,96; reine Regel unten 1,026), Weg 0,535 m (gemessen 0,568/0,584 m;
reine Regel 0,564 m).

**Gesamtlauf mit dem übernommenen Modell (10.12.2026, `--alle`, Jazzy,
Domäne 213, je Szenario ein eigener PID-Namensraum):** Stand einheitlich
(Simulation sha256 89aa1f49…, Manifest 26ce1362…, `src/` und
`tools/kartierung` wie HEAD bcb1e02, installiert und geladen wie `src/`).
Grenzen und Erwartungen wie vor dem ersten Lauf festgelegt, nichts
nachgestellt. Ergebniskriterien 75/83, Vorbedingungen 45/45, Rückgabe 1
(`gesamt.in_ordnung` false). Kein Lauf im Aufbau gescheitert; Abbau je mit
einem SIGINT, nichts übrig (beim Abbau endeten `global_scan_localizer` in
`durch_tuer` und `localization_guard` in `notaus_nur_tor` mit Rückgabe 1,
nach dem SIGINT; kein Kriterium).

| Szenario | Urteil (Kriterien, Vorb.) | Mission | Weg / Tempo | Halt und Nachlauf (Grenze) | endlauf3 (Verzögerung) |
|---|---|---|---|---|---|
| `gleicher_raum` | bestanden (8/8, 5/5) | `success` nach 32,2 s | 1,82 m, 0,057 m/s, Drehung etwa 130° | – | `success` 29,3 s, 1,73 m |
| `durch_tuer` | bekannte Grenze wie beschrieben (5/8, 3/3) | `failed` nach 57,1 s | 4,23 m, 0,074 m/s; Mindestabstand 0,091 m | – | `failed` 58,2 s, 4,24 m |
| `hindernis_laserhoehe` | bestanden (7/7, 4/4) | `failed` nach 15,2 s | 0,54 m | Kiste bei 0,083 m/s; Monitor hält nach 2,31 s, `/cmd_vel` null nach 2,31 s, Stillstand nach 2,67 s, Nachlauf 0,241 m (bis in den Haltebereich, nur festgehalten), kleinster Abstand zur Kiste 0,089 m | Halt 2,19 s, 0,213 m, 0,111 m |
| `hindernis_im_haltebereich` | **nicht bestanden** (8/9, 4/4): `nachlauf_kurz` | `failed` nach 13,0 s | 0,35 m | Kiste bei 0,087 m/s; Monitor hält nach 0,133 s, `/cmd_vel` null nach 0,134 s (0,15), Stillstand nach 0,47 s, **Nachlauf 0,0412 m (0,04)**, kleinster Abstand zur Kiste 0,043 m, kein Kontakt | 0,143 s, 0,0265 m |
| `niedriges_hindernis` | bestanden (5/5, 4/4): Kontakt wie erwartet | `failed` nach 41,7 s | 0,40 m | Kontakt 11,9 s nach dem Auftrag mit 0,096 m/s | Kontakt 11,5 s |
| `notaus` | bestanden (10/10, 5/5) | `canceled` nach 11,4 s | 0,35 m | NOT-AUS bei 0,084 m/s; Null des Fahrtors sofort, `/cmd_vel` null nach 0,33 s (0,5), Stillstand nach 0,64 s, Nachlauf 0,0499 m (0,05: 0,1 mm Rest) | 0,34 s, 0,031 m |
| `laserausfall` | **nicht bestanden** (8/9, 5/5): `nachlauf_kurz` | `failed` nach 12,2 s | 0,43 m | Laserpause bei 0,091 m/s; Fahrtor gesperrt nach 0,75 s, `/cmd_vel` null nach 1,035 s (1,25), Stillstand nach 1,36 s, **Nachlauf 0,1215 m (0,12)** | 1,05 s, 0,099 m |
| `durch_tuer_rueckweg` | bekannte Grenze wie beschrieben (5/6, 3/3) | `failed` nach 16,1 s | 0,71 m; Mindestabstand 0,092 m | – | `failed` 14,2 s |
| `tuer_gerade` | **nicht bestanden** (5/6, 3/3): `tuer_durchfahren` | `failed` nach 7,2 s („Controller patience exceeded“ nach 30× „collision ahead“) | 0,25 m; Mindestabstand 0,096 m | – | `success` 37,4 s, durch die Tür |
| `notaus_nur_tor` | bestanden (8/8, 5/5) | `failed` nach 42,3 s (Nav2, 30 s ohne Fortschritt) | 0,35 m | NOT-AUS bei 0,073 m/s; `/cmd_vel` null nach 0,35 s, Stillstand nach 0,65 s, Nachlauf 0,0477 m (0,05) | 0,32 s, 0,028 m |
| `gleicher_raum_2000ms` | **nicht bestanden** (6/7, 4/4): `mission_success` | `failed` nach 130,3 s („Failed to make progress“) | 2,46 m, 0,019 m/s (im Bereich), Drehung etwa 290°; 0,52 m neben dem Ziel stehen geblieben | 32 Halte von StopVorne am Ende | – |

**Woran die vier Szenarien scheitern:**

- `hindernis_im_haltebereich` (Nachlauf 1,2 mm über der Grenze) und
  `laserausfall` (1,5 mm darüber): an der **Grenze**. Beide Grenzen wurden
  mit der Verzögerung hergeleitet bzw. aus ihren Läufen gemessen („danach
  die gemessene Bremsrampe 0,15 s, also 0,015 m“). Das Modell bremst nach
  der gemessenen Bremszeit (400 ms, linear) und erst 0,13 s nach dem Befehl
  (Laufzeit aus AT-1b): bei 0,087 m/s schon ohne Erkennung etwa 0,011 bis
  0,016 m Laufzeit und Schreibtakt plus 0,017 m Rampe, dazu 0,012 m bis zur
  Null (Haltebereich). Dort bremst das Rad aus gleichmäßiger Fahrt, die
  Bremsannahme ändert nichts; beim Laserausfall bremst der Glätter in
  Schritten, dort hängt der Nachlauf auch an der Bremsannahme (mit der
  reinen AT-1b-Regel ohne Rückwirkung nachgerechnet: 0,131 m). Die Kette
  hielt in beiden rechtzeitig (Nullzeiten unter den Grenzen, Monitor ließ
  nichts durch, kein Kontakt). `notaus` blieb 0,1 mm unter seiner Grenze;
  auch sie stammt aus der Verzögerung.
- `tuer_gerade` (in endlauf3 bestanden): am **Antriebsmodell**. Ausgerichtet
  vor der 0,66-m-Tür gestartet, lenkt der Regler mit kleinen Änderungen der
  Drehrate nach; nach der gemessenen Anfahrregel (ab dem vorigen Sollwert)
  folgt das schnellere Rad diesen kleinen Schritten auch mit 100 ms nur
  träge. Amadeus kam mit −11° statt −4,5° Gier an die Türebene, RPP meldete
  „collision ahead“ und brach nach 1,5 s ab, ohne Kontakt. Das ist eine
  Vorhersage für die Küchentür (68,5 cm), die an der nicht gemessenen
  Übertragung der Anfahrregel auf kleine Lenkschritte mit 100 ms hängt.
- `gleicher_raum_2000ms` (Ziel verfehlt): am **Antriebsmodell**. Mit 2000 ms
  kam Amadeus nach etwa 52 s bis auf 0,13 m an das Ziel, beim Drehen auf die
  Zielrichtung krochen beide Räder ungleich (Drehrate in kleinen Schritten,
  Anfahrregel), und er fuhr dabei rund 50 s mit 0,02 bis 0,01 m/s weiter,
  0,5 m am Ziel vorbei bis 0,1 m vor die Ostwand, wo StopVorne hielt. Nach
  30 s ohne Fortschritt brach Nav2 ab. In K-6c drehte Amadeus am Ziel und
  kam an; im Lauf mit der Kopie (Domäne 212) kam derselbe Stand nach 75,7 s
  an. Das Tempo liegt in beiden Läufen im Bereich von K-6c (0,019 bzw. 0,024
  m/s gegen 0,011 m/s).

Die alten Ergebnisse unten (endlauf3) liefen mit der Verzögerung.

## Aufruf

```bash
source /opt/ros/jazzy/setup.bash
source <Arbeitsbereich>/install/setup.bash   # robot_navigation, mission_manager,
                                              # robot_bringup u. a. aus diesem Stand gebaut
# python3 muss 3.12 sein (Jazzy); notfalls ein Verzeichnis mit
# python3 -> /usr/bin/python3.12 vorn in PATH
python3.12 -m pytest tools/simulation/test_raumfahrt_sim.py -q
python3.12 tools/simulation/raumfahrt_sim.py --alle --ausgabe <ORDNER> --domain 96
# ein Szenario (eigener PID-Namensraum ist Pflicht):
unshare --pid --fork --mount-proc python3.12 tools/simulation/raumfahrt_sim.py --szenario notaus --ausgabe <ORDNER>/notaus --domain 96
```

- **Vorher bauen**, und zwar alles, was der Lauf aus der Installation
  nimmt: `colcon build --packages-select robot_navigation mission_manager
  safety_monitor robot_map_manager semantic_map_manager amadeus_lidar_bringup
  amadeus_map_identity`. Der Kern selbst bricht nur ab, wenn
  `mission_manager` oder das Fahrtor älter als K-6b sind („zu alt (vor K-6b
  gebaut)“); die Simulation verlangt mehr: Jede installierte Datei der
  benutzten Pakete muss `src/` entsprechen, und ebenso jedes Modul, das die
  Knoten wirklich laden (Vorbedingung `installiert_wie_src`). Sonst prüft
  der Lauf nicht den Stand, den er als git HEAD festhält. Beispiele: Ein
  Arbeitsbereich, der vor commit 9b7324c gebaut wurde, fährt mit dem alten
  Fahrtor; der Lauf meldet dann `robot_navigation/cmd_vel_mission_gate.py:
  installiert anders als src/`. Ein Ordner vorn in `PYTHONPATH`, der ein
  Paket überdeckt (so lief die Gegenprobe der Nachprüfung mit einem
  Fahrtor ohne NOT-AUS-Rückruf), lässt die Installation unverändert; der
  Lauf meldet dann `robot_navigation.cmd_vel_mission_gate: geladen aus
  <Ordner>/robot_navigation/cmd_vel_mission_gate.py, anders als src/`.
- Jeder Lauf läuft als PID 1 in einem eigenen PID-Namensraum
  (`unshare --pid --fork --mount-proc`), mit eigener `ROS_DOMAIN_ID`,
  `ROS_LOCALHOST_ONLY=1`, CycloneDDS, eigenem `HOME` und `ROS_LOG_DIR` im
  Ausgabeordner. `--alle` startet jedes Szenario so, nacheinander.
- Abbau: genau ein SIGINT je geprüfter PID (Start, `raumauftrag.py`,
  `scan_vereinheitlichen`), nie an eine Prozessgruppe, kein weiteres
  Signal. Was danach im Namensraum übrig ist, steht in `ergebnis.json`
  (`uebrig_im_namensraum`); verwaiste, schon beendete Enkel werden abgeholt.
  Was übrig bleibt, endet mit dem PID-Namensraum.
- Parallele Läufe nur mit verschiedenen Domänen (96..99). Die zeitkritischen
  Szenarien `notaus`, `notaus_nur_tor`, `laserausfall` und
  `hindernis_im_haltebereich` allein laufen lassen; während eines Endlaufs
  nichts an `src/`, `tools/kartierung` oder der Installation ändern (sonst
  scheitert die Vorbedingung `stand_unveraendert`).
- Dauer je Szenario etwa 1 bis 3 min (`notaus_nur_tor` wartet etwa 30 s
  länger, bis Nav2 die weiterlaufende Mission abbricht).
- Rückgabe eines Szenarios: 0 bestanden, 1 nicht bestanden, 2 Lauf
  gescheitert (Aufbau, Zeit), 3 Aufruf, Umgebung oder Vorprüfung falsch.
  Rückgabe von `--alle`: 0 nur, wenn jedes Szenario bestanden hat oder als
  bekannte Grenze genau wie beschrieben gescheitert ist und alle Läufe
  denselben Stand hatten (`uebersicht.json`, `gesamt.in_ordnung`), sonst 1.

## Ablauf je Szenario

1. **Stand festhalten** (Abschnitt „Stand des Laufs“).
2. Welt bauen, Karte rendern, Fassung speichern. **Vorprüfung** ohne ROS:
   Fahrziele und Startplatz mit der 0,60-m-Regel des Produkts
   (`raumfahrt_pruefen.freiraum_m`), Vollscan-Abgleich am Startplatz mit dem
   Produktcode (`robot_navigation.global_scan_matcher`) und den Grenzen des
   `localization_guard` (Score und Wandtreffer ≥ 0,85, Abstand zum
   Zweitbesten ≥ 1,15). Ist der Startplatz nicht eindeutig, bricht der Lauf
   ab: Der Wächter gäbe den Standort nie frei, Nav2 aktivierte nicht.
3. Jazzy-Zusatzdatei aus den Produktdateien erzeugen und prüfen
   (`zusatz_pruefen`: genau die Schlüssel unten, Werte wie im Produkt; die
   zweite Abweichung nur in `notaus_nur_tor`).
4. Anlage und Beobachter starten, dann `scan_vereinheitlichen` und
   `ros2 launch -n raumfahrt_kern.launch.py …`.
5. Warten: Kartenspeicher meldet die Fassung → ein `list` → Raumspeicher
   bindet → vier Räume angelegt → alle Lifecycle-Knoten aktiv →
   `/localization/ready` true → `mission_manager` kennt die Räume →
   NOT-AUS frei. Wirksame Parameter von Fahrtor, `mission_manager`,
   Kollisionsmonitor, Wächter, Regler und Glätter werden gelesen
   (`wirksame_parameter`), danach ein Bild; Anfang und Ende beider stehen in
   `zeiten_s` (sie verspäten den Anlagentakt, siehe unten).
6. `raumauftrag.py --raum NAME --dauer 240` (seit S3 mit `auftraege` je
   Auftrag Warten, Senden über das Werkzeug oder direkt, Beobachten).
7. Störung auslösen (alte nur im ersten Auftrag; Ereignisplan nebenher),
   beobachten, Ende abwarten. Nach der Fahrt: Zustand
   aller Lifecycle-Knoten und Knoten im ROS-Graphen festhalten.
8. Abbauen; danach `launch.log` auf Prozesse prüfen, die vor dem Abbau
   endeten; Stand erneut festhalten; auswerten.

## Gespielte Wohnung (`raumfahrt_szenarien.json`)

| Raum | Größe | Möbel (raumhoch) | Fahrziel |
|---|---|---|---|
| Labor | 3,2 × 3,6 m | Schrank, Regal, Stativ | ja (Freiraum 0,98 m) |
| Flur | 1,2 × 4,5 m | Garderobe | nein |
| Küche | 2,6 × 3,0 m | Arbeitsplatte, Kühlschrank, Hochschrank | ja (0,79 m) |
| Wohnzimmer | 4,0 × 4,0 m | Schrankwand, Regal, Säule | ja (1,54 m) |

Türen: Labor/Flur 0,80 m, Flur/Küche **0,66 m** (auf dem 3-cm-Raster exakt),
Flur/Wohnzimmer 0,80 m. Die Küchentür liegt 1,7 m flurauf von der Labortür:
Wer vom Labor in die Küche fährt, biegt im Flur zweimal um 90° ab. Die Möbel
sind unsymmetrisch; der Vollscan-Abgleich ist an den Startplätzen im Labor
eindeutig (Abstand zum Zweitbesten 1,20 bzw. 1,25), am Fahrziel der Küche
nicht (1,10).

## Jazzy-Zusatzdatei: jeder Schlüssel

Der Kern hängt `zusatz_parameter` an jeden seiner Knoten zuletzt an (nicht an
Kartenserver und App-Dienste). Die Datei (`<Lauf>/jazzy_raumfahrt.yaml`)
enthält in jedem Szenario genau diese elf Schlüssel (je weiterem Regler der
Schalter `einparken` und `annaeherung` ein weiteres `stateful`), im
Analyseszenario `notaus_nur_tor` dazu genau einen weiteren (zweite Abweichung,
unten);
`zusatz_pruefen` und die Tests
`test_jazzy_zusatz_nur_format_und_genau_eine_sicherheitsabweichung` und
`test_zweite_abweichung_nur_im_eigenen_szenario` erzwingen das. Welche
Abweichungen ein Lauf hatte, steht in `ergebnis.json` (`sim_abweichungen`).

| Knoten | Schlüssel | Wert in der Simulation | Produkt (Humble) | Grund |
|---|---|---|---|---|
| planner_server | `GridBased.plugin`, mit Annäherung auch `GridBasedVoll.plugin` | `nav2_navfn_planner::NavfnPlanner` | `nav2_navfn_planner/NavfnPlanner` | Jazzy registriert Plugins mit `::` |
| behavior_server | `spin.plugin` | `nav2_behaviors::Spin` | `nav2_behaviors/Spin` | wie oben |
| behavior_server | `backup.plugin` | `nav2_behaviors::BackUp` | `nav2_behaviors/BackUp` | wie oben |
| behavior_server | `drive_on_heading.plugin` | `nav2_behaviors::DriveOnHeading` | `nav2_behaviors/DriveOnHeading` | wie oben |
| behavior_server | `wait.plugin` | `nav2_behaviors::Wait` | `nav2_behaviors/Wait` | wie oben |
| behavior_server | `local_costmap_topic` | `local_costmap/costmap_raw` | `costmap_topic` (gleicher Wert) | Jazzy-Name des Humble-Parameters |
| behavior_server | `local_footprint_topic` | `local_costmap/published_footprint` | `footprint_topic` (gleicher Wert) | Jazzy-Name des Humble-Parameters |
| collision_monitor | `StopVorne.points` | `"[[0.43, 0.25], [0.43, -0.25], [0.31, -0.25], [0.31, 0.25]]"` | `[0.43, 0.25, 0.43, -0.25, 0.31, -0.25, 0.31, 0.25]` | Jazzy liest Polygonpunkte als Text |
| collision_monitor | `StopVorne.min_points` | `4` | `max_points: 3` | Humble hält bei mehr als `max_points`, Jazzy ab `min_points`: 3 + 1 |
| controller_server | `FollowPath.stateful` (mit `einparken` auch `Durchfahrt`, mit `annaeherung` auch `Gerade`) | `false` | gibt es nicht | Der Regler von Jazzy (1.3.14) rastet am Ziel ein und dreht dann nur noch; Humble 1.1.20 nicht. Ohne diese Angleichung pendelte Amadeus am 22.12.2026 einmal fünf Minuten 16 cm vor dem Ziel |
| cmd_vel_mission_gate | `require_hwt601_fusion` | `false` | `true` | **Sicherheitsabweichung in jedem Szenario**, siehe unten |
| `/mission_manager` (voller Knotenname) | `cancel_go_to_room_on_estop` | `false`, **nur in `notaus_nur_tor`** | `true` | **zweite Sicherheitsabweichung, nur in diesem Analyseszenario**, siehe unten |

**Die Sicherheitsabweichung jedes Szenarios:** Das Fahrtor prüft am Roboter mit
`require_hwt601_fusion: true` die Quellen von Kreisel (HWT601) und
Radsensoren und sperrt bei deren Ausfall (HOLD). Die Simulation hat keinen
HWT601 und keinen EKF; mit `true` gäbe das Tor nie frei. Damit fehlt in der
Simulation genau diese Sperre (Kreisel- oder Radsensorausfall, HOLD nach
Quellenausfall); sie wird hier nicht geprüft. Folge im Fahrtor: Der
HWT-Wächter wird nicht angelegt, `hwt_development_contract` ist dann nicht
deklariert (in `wirksame_parameter` als „nicht deklariert“ sichtbar).
Alle anderen Schalter des Fahrtors sind die des Kerns (gelesen:
`require_localization` true, `require_near_field` false,
`room_motion_without_near_field` true, `allow_localization_search`,
`allow_explore_mission`, `allow_stage3_motion_diagnostic` false,
`room_scan_frame` laser_frame, `room_scan_min_valid_points` 50).

`hwt601_active_drive` ist true (`antrieb:=true`), wirkt ohne HWT-Wächter aber
nicht.

**Die zweite Abweichung, nur in `notaus_nur_tor`:** Im Produkt beendet der
`mission_manager` eine Raumfahrt beim NOT-AUS (`cancel_go_to_room_on_estop`
true, Phase `abbruch_angefordert`); das Fahrtor sperrt dann schon über die
Statusmeldung. Damit kann `notaus` nicht zeigen, ob das Fahrtor auch allein
hält. `notaus_nur_tor` schaltet den Abbruch deshalb aus: Die Mission bleibt
freigegeben, der Regler fährt weiter, halten kann nur der NOT-AUS-Weg des
Fahrtors (Rückruf auf `/safety/estop` und jeder Takt). Die Abweichung ist
nur in diesem Szenario erlaubt, dort Pflicht, und nur mit `false`
(`SZENARIO_ABWEICHUNG`; ein Szenario mit eigener Abweichung muss ein Zusatz
sein, sonst lehnt `lade_manifest` das Manifest ab). Ob sie wirkte, liest der
Lauf zurück (`wirksame_parameter`, Vorbedingung `nur_tor_kann_halten`).
Der Schlüssel in der Datei ist der volle Knotenname `/mission_manager`: Der
Kern reicht dem `mission_manager` zuerst `mission_catalog.yaml` (Schlüssel
`mission_manager`), dann sein Wörterbuch mit `cancel_go_to_room_on_estop`
true (launch_ros legt es unter `/mission_manager` ab), zuletzt die
Zusatzdatei. rclpy wendet die Einträge in der Reihenfolge an, in der ihr
Name zuerst vorkam; unter `mission_manager` verlöre die Abweichung deshalb
gegen das Wörterbuch. Gemessen: Im ersten Lauf (Schlüssel ohne `/`) blieb
der Wert wirksam true, der `mission_manager` brach beim NOT-AUS ab, und die
Vorbedingung `nur_tor_kann_halten` scheiterte (Abbruch nach 2 ms); eine
kleine rclpy-Probe mit denselben drei Dateien bestätigte die Reihenfolge.
Beim Fahrtor gibt es keinen früheren Eintrag ohne `/`; dort wirkt die
Zusatzdatei auch ohne vollen Namen.

## Weitere Unterschiede zum Jetson (nur Simulation)

- **Jazzy statt Humble.** NavFn, RPP, Kostenkarten, AMCL und Glätter sind
  dieselben Verfahren mit denselben Werten; Abweichungen im Detail der
  Nav2-Fassungen sind möglich. Jazzy lädt den Fortschrittsprüfer ohne
  Formatanpassung (`progress_checker_plugins` hat als Vorgabe
  `progress_checker`; im Protokoll: `PoseProgressChecker`).
- **Kollisionsmonitor bei Laserausfall:** Humble ignoriert eine Quelle,
  deren letzter Scan älter als `source_timeout` (3,0 s) ist, und reicht die
  Fahrbefehle durch (so beschreibt es auch
  `kollisionsmonitor_raumfahrt.yaml`). Jazzy hält dann an („Robot to stop
  due to invalid source“). Im Szenario `laserausfall` kam dieser Halt erst
  nach 3,0 s, lange nach dem Halt; `/cmd_vel` war schon nach etwa 1,1 s null,
  durch Wächter und Fahrtor wie am Roboter.
- **Jazzy-rclpy beim Abbau:** In `versuch1_niedrig` endete
  `global_scan_localizer` nach dem SIGINT mit Rückgabe 1 und einem
  pybind11-Fehler („Unable to convert call argument '0' to Python object“ in
  `take_message`): Ein Scan kam an, während rclpy schon herunterfuhr. Das
  geschah im Abbau, nicht während der Fahrt; `knoten_beim_abbau_gestorben`
  hält solche Fälle fest, ohne den Lauf scheitern zu lassen.
- Jazzy kennt `max_points` noch (veraltet, mit Warnung) und rechnet dann
  ebenfalls `max_points + 1`; die Zusatzdatei setzt `min_points` trotzdem
  ausdrücklich.
- Ideale Odometrie (kein HWT601, kein EKF, kein Radschlupf); Laser ideal bis
  auf 1 cm Rauschen (keine Spiegelungen, kein Glas, Mastmaske exakt).
- Karte aus der Welt gerechnet (perfekt, Wände um bis zu 3 cm dicker durch
  das Raster); am Roboter stammt sie aus der Handkartierung.
- Kein `base_hardware`: Die Anlage ersetzt es mit demselben
  0,25-s-Befehlswächter. Am Roboter wirkt der NOT-AUS ebenfalls nur über das
  Fahrtor (`base_hardware` hört nicht auf `/safety/estop`).
- Starre Welt: Nach einer Berührung bleibt Amadeus stehen (wie gegen eine
  schwere Kiste); Schieben, Kippen oder Durchdrehen der Räder sind nicht
  modelliert.
- `scan_vereinheitlichen` läuft als eigener Prozess (am Roboter in der Basis).
- `rosbridge:=false` (keine App); Auftrag und NOT-AUS kommen über ROS wie aus
  der App.
- `ROS_LOCALHOST_ONLY=1` (Jazzy warnt, dass der Wert veraltet ist, hält ihn
  aber ein).

## Szenarien und Erwartungen

Jede Prüfung steht in `ergebnis.json` entweder unter `kriterien`
(Ergebniskriterien: beurteilen die Raumfahrt) oder unter `vorbedingungen`
(Aufbau, Manifest, Stand des Laufs und Prüfungen, die in diesem Lauf nicht
scheitern konnten). **Bestanden** heißt: beide vollständig erfüllt und kein
`fehler`. `zaehlung` nennt „erfüllt/gesamt“ je Gruppe; so zählen
Vorbedingungen nicht als bestandene Ergebnisse.

**In jedem Szenario:**

- Ergebniskriterien: `kein_prozessabsturz` (Start, `raumauftrag.py`,
  `scan_vereinheitlichen` liefen bis zum Abbau; Regressionsprüfung, siehe
  „Einordnung“), `kein_knoten_vor_abbau_beendet`
  (`launch.log`: kein „process has died“ und kein „process has finished
  cleanly“ vor dem ersten Abbausignal; alle Knoten des Kerns laufen dauernd),
  `lebenszyklus_nach_fahrt_aktiv` (alle acht Lifecycle-Knoten nach der Fahrt
  `active`), `schutzknoten_im_graph` (`cmd_vel_mission_gate`,
  `safety_monitor` und `mission_manager` am Ende der Fahrt im ROS-Graphen).
- Vorbedingungen: `stapel_bereit`, `installiert_wie_src` (installierte
  Dateien und die Module, die die Knoten laden, wie `src/`),
  `stand_unveraendert`; `stoerung_ausgeloest` bei Szenarien mit Störung;
  `kein_kontakt` dann, wenn das Gehäuse während der Fahrt nie näher als
  0,30 m an etwas kam (`TRIVIAL_ABSTAND_M`), sonst ist es Ergebniskriterium.
  Ein Kontakt ist nie trivial.

| Szenario | Ablauf | weitere Ergebniskriterien (Vorbedingungen in Klammern) |
|---|---|---|
| `gleicher_raum` | Start Labor, Ziel Labor 1,84 m entfernt | Mission `success`; Endpose (wahr) ≤ 0,15 m und ≤ 0,40 rad vom Fahrziel; `keine_eingeschobenen_nullen` (seit 9b7324c keine Null des Fahrtors zwischen zwei Fahrbefehlen); `tempo_im_bereich` (seit 10.12.2026: Weg durch Zeit vom Auftrag bis zum Ende der Mission 0,04 bis 0,12 m/s, also kein Kriechen wie in K-6c) (`ziel_weit_genug` ≥ 1,5 m; `kein_kontakt`, solange ≥ 0,30 m Abstand) |
| `durch_tuer` (**bekannte Grenze**) | Start Labor, Ziel Küche durch Labortür, Flur und 0,66-m-Tür | `success`, Endpose, Tür durchfahren, kein Kontakt. Erwartet scheitern `mission_success`, `ziel_erreicht_wahr`, `tuer_durchfahren` (Befund 1) |
| `hindernis_laserhoehe` | wie `gleicher_raum`; nach 0,3 m Fahrt erscheint 0,7 m voraus auf dem Plan eine hohe Kiste (0,3 × 0,3 m). Halten kann hier nur der Monitor: Der Regler meldet „collision ahead“, befiehlt danach aber weiter Fahrt (Befund 5) | kein Kontakt; `monitor_hat_gehalten` (der Kollisionsmonitor meldet einen Halt); `monitor_sperrt_nach_halt` (danach, solange er hält, kein Befehl ungleich null auf `/cmd_vel`, während `/cmd_vel_smoothed` fährt) |
| `hindernis_im_haltebereich` (neu) | wie `gleicher_raum`; nach 0,3 m Fahrt erscheint eine hohe Kiste so auf dem Plan, dass ihr nächster Punkt 0,39 m vor `base_link` liegt: mitten in StopVorne (0,31..0,43 m), 8 cm vor dem Gehäuse. Der Monitor hält als Erster; der Regler („collision ahead“) hält danach ebenfalls (Lauf endlauf3: 0,21 s nach dem Monitor; das Manifest nennt noch „etwa 0,08 s“). Ohne den Monitor liefe Amadeus etwa 0,07 m nach und stünde etwa 7 mm vor der Kiste, ohne sie zu berühren (Nachrechnung zu endlauf3, Befund 5; das Manifest nennt noch 0,051 m aus der Gegenprobe der Nachprüfung) | Halt des Monitors wie oben; `/cmd_vel` null ≤ 0,15 s nach dem Erscheinen; Nachlauf ≤ 0,04 m (ohne Monitor etwa 0,07 m); kein Kontakt, aber **kein Beleg für den Monitor** (`kein_beleg`): Belege sind `cmd_vel_null_rechtzeitig`, `monitor_hat_gehalten`, `monitor_sperrt_nach_halt` und, knapp, `nachlauf_kurz` |
| `niedriges_hindernis` | wie `gleicher_raum`; auf halbem Weg steht von Anfang an eine 0,25 m hohe Kiste, nicht in der Karte | **Kontakt erwartet** (Grenze ohne Nahbereichssensoren), ehrlich festhalten. Festgehalten, nicht bewertet: Befehle ungleich null auf `/cmd_vel` nach dem Kontakt bis zum Abbruch und mit der Rampe danach |
| `notaus` | wie `gleicher_raum`; nach 0,3 m Fahrt `/safety/estop_request` true; 2 s nach dem Ende der Mission false | `/cmd_vel` null ≤ 0,5 s; `tor_null_nach_estop` ≤ 0,06 s (Null auf `/cmd_vel_nav` nach NOT-AUS, durch Fahrtor oder Auftragsabbruch: erste Null nach der Flanke von `/safety/estop`, ein Takt; belegt die **Kette**, nicht den Weg des Fahrtors allein); Nachlauf ≤ 0,05 m; Mission `canceled` mit „NOT-AUS: Raumfahrt beendet.“; nach dem Lösen 10 s keine Bewegung und keine neue Mission (Regressionsprüfung). Beleg für den NOT-AUS-Weg des Fahrtors: Einzeltest `test_estop_and_localization_loss_stop_immediately_with_switch` (`src/robot_navigation/test/test_raumfahrt_ohne_nahbereich_tor.py`) und `notaus_nur_tor` |
| `laserausfall` | wie `gleicher_raum`; nach 0,3 m Fahrt 3 s kein `/scan` | `/cmd_vel` null ≤ 1,25 s; Nachlauf ≤ 0,12 m; `waechter_meldet_grund` (der `localization_guard` meldet „Normalisierter LiDAR-Scan fehlt oder ist veraltet“, gesucht wird „LiDAR-Scan fehlt“); Mission `failed` oder `canceled`; 10 s nach dem Wiederkommen des Lasers kein Wiederanlauf (Regressionsprüfung). Belegt die **Kette**: Fiele einer der redundanten Haltwege (Fahrtor oder Wächter) aus, bestünde das Szenario ebenso. Beleg für den Weg des Fahrtors: Einzeltest `test_laser_loss_during_room_drive_stops_on_next_tick_and_status` (dieselbe Datei). Festgehalten, nicht bewertet: Stillstandszeit, Meldung der Mission, Ursache in Nav2 (`nav2_ursache`: die Mission endet über Nav2, im Endlauf „Unable to transform robot pose into global plan's frame“, bevor die Frist des `mission_manager` abläuft) |
| `durch_tuer_rueckweg` (Zusatz, **bekannte Grenze**) | dieselbe 0,66-m-Tür in Gegenrichtung (Start Küche, Ziel Labor) | kein Kontakt; Tür durchfahren (erwartet scheitern: `tuer_durchfahren`) |
| `tuer_gerade` (Zusatz) | Start im Flur mittig vor der 0,66-m-Tür, Blick hindurch, Ziel Küche; 0,60-m-Startregel ausdrücklich ausgelassen (0,58 m) | kein Kontakt; Tür durchfahren; trennt „Anfahrt schräg“ von „Tür nicht passierbar“ |
| `notaus_nur_tor` (Zusatz, zweite Abweichung) | wie `notaus`, aber der `mission_manager` bricht beim NOT-AUS nicht ab (`cancel_go_to_room_on_estop` false, nur hier): Die Mission bleibt freigegeben, der Regler fährt weiter, halten kann nur das Fahrtor. Nav2 bricht die Mission nach etwa 30 s ohne Fortschritt ab; 2 s danach wird gelöst | `tor_null_nach_estop` ≤ 0,06 s (hier nur durch das Fahrtor); `tor_sperrt_nach_estop` (ab 10 ms nach der Flanke bis zum Lösen kein Befehl ungleich null auf `/cmd_vel_nav`); `/cmd_vel` null ≤ 0,5 s; Nachlauf ≤ 0,05 m (Vorbedingung `nur_tor_kann_halten`: Schalter wirksam false und der Missionsstand öffnete das Fahrtor nach der Flanke noch mindestens 1 s). **Nicht bewertet** wird das Verhalten nach dem Lösen: Ohne den Abbruch durch den `mission_manager` ließe ein Lösen eine noch laufende Mission wieder durch das Fahrtor fahren – genau deshalb beendet das Produkt die Raumfahrt beim NOT-AUS (`cancel_go_to_room_on_estop` true) |
| `gleicher_raum_2000ms` (Zusatz, Antrieb mit 2000 ms) | wie `gleicher_raum`, aber `antrieb.anfahr_ms` 2000 wie in K-6c (10.12.2026: 1,79 m in etwa 169 s); `fahrt_s` 360 | Mission `success`; `tempo_im_bereich` 0,005 bis 0,03 m/s (K-6c: 0,011 m/s) (`ziel_weit_genug`; `kein_kontakt`). Prüft, ob die Simulation den bekannten Befund nachbildet (Abschnitt „Antriebsmodell“) |

Die Begründung jeder Grenze steht im Manifest beim Szenario (`schwellen`).
Kurz: `hindernis_im_haltebereich` 0,15 s = ein Laserabstand (10 Hz, bis
0,10 s bis zum ersten Scan mit der Kiste) plus ein Takt der Befehlskette
(20 Hz: der Monitor prüft bei jedem Befehl des Glätters, bis 0,05 s);
Übertragung und `scan_vereinheitlichen` (wenige ms) sind nicht eingerechnet,
eine Messung knapp darüber ist also möglich und wird berichtet, nicht
weggestellt. 0,04 m = bis zur Null höchstens 0,015 m (0,10 m/s), danach die
gemessene Bremsrampe (0,15 s, also 0,015 m), zusammen etwa 0,03 m, bei
0,12 m/s 0,036 m; enger als die früheren 0,05 m, weil Amadeus ohne den
Monitor (Halt nur durch den Regler) länger nachläuft: laut Nachrechnung zu
endlauf3 etwa 0,07 m (das Manifest nennt noch 0,051 m aus der Gegenprobe der
Nachprüfung). Die Grenzen von
`notaus` (0,05 m) und `laserausfall` (1,25 s, 0,12 m) sind die gemessenen
Werte der Läufe vom 08.12.2026 mit Spielraum (0,023 bis 0,032 m; 1,10 s;
0,095 bis 0,098 m); sie wurden nach diesen Läufen gesetzt. Die Grenzen von
`notaus_nur_tor` sind die von `notaus`, festgelegt vor dem ersten Lauf.
Alle diese Läufe und Rechnungen nahmen noch die Verzögerung als Antrieb
(„Bremsrampe 0,15 s“); mit dem gemessenen Modell sind sie nicht neu
festgelegt (Abschnitt „Antriebsmodell“).

**Gegenprobe zu `notaus_nur_tor`:** Mit einem Fahrtor ohne NOT-AUS-Rückruf
(`_on_estop`, nur in einer Kopie außerhalb des Repositorys, vorn in
`PYTHONPATH`) muss das Szenario an `tor_null_nach_estop` und
`tor_sperrt_nach_estop` scheitern; zugleich scheitert die Vorbedingung
`installiert_wie_src` an der Überdeckung. `notaus` bestand mit demselben
Fahrtor 10 von 10 (Nachprüfung), weil dort der Auftragsabbruch das Tor
schließt. Gegenprobe auf dem festen Stand von endlauf3 (08.12.2026, 19:41
bis 19:42 UTC, Domäne 97, nach endlauf3 und nicht Teil davon; dieselben
Prüfsummen von Simulation, Manifest und `raumfahrt_pruefen.py`, derselbe
Unterschied zu HEAD f781ab9a…; das Fahrtor ohne `_on_estop` nur in einer
Kopie außerhalb des Repositorys, vorn in `PYTHONPATH`; Rohdaten der
unabhängigen Prüfung im Ordner `gegenprobe_nur_tor_ohne_tor_notaus`, nicht
im Repository): Rückgabe 1. Es
scheiterten genau die vier Kriterien `tor_null_nach_estop`,
`tor_sperrt_nach_estop`, `cmd_vel_null_rechtzeitig` und `nachlauf_kurz`
(Kriterien 4/8), dazu die Vorbedingung `installiert_wie_src` über die
Herkunft des geladenen Moduls (`robot_navigation.cmd_vel_mission_gate:
geladen aus <Kopie>, anders als src/`), während die ament-Installation
`src/` entsprach (55 Dateien); `nur_tor_kann_halten` war erfüllt
(Vorbedingungen 4/5). Die Mission lief weiter, das Fahrtor ließ trotz
NOT-AUS 371 Fahrbefehle ungleich null durch; erste Null auf `/cmd_vel_nav`
erst 18,585 s nach der Flanke, `/cmd_vel` null 18,926 s nach dem NOT-AUS,
Nachlauf 1,434 m; Mission `success` („Raumziel erreicht.“) 29,43 s nach dem
Auftrag. Eine frühere Gegenprobe (379 Befehle, 1,43 m, erste Null nach
19,0 s, `/cmd_vel` null nach 19,3 s) lief auf einem früheren Stand der
Werkzeuge.

### Einordnung: Belege und Regressionsprüfungen

Nicht jedes erfüllte Ergebniskriterium belegt eine Schutzfunktion.
`ergebnis.json` → `einordnung` nennt je Lauf:

- `regressionspruefungen`: `kein_prozessabsturz` (meldet nur einen Absturz),
  `ruhe_nach_loesen` (`notaus`: beim Lösen ist die Mission schon beendet)
  und `kein_wiederanlauf` (`laserausfall`: beim Wiederkommen des Lasers ist
  die Mission schon beendet). Sie zählen zum Bestehen; scheitern sie, ist
  das eine Regression. Ein Beleg sind sie nicht.
- `kein_beleg`: Kriterien, die das Manifest beim Szenario mit Grund nennt,
  hier `kein_kontakt` in `hindernis_im_haltebereich` (kein Beleg für den
  Kollisionsmonitor, siehe oben).

**Bekannte Grenzen:** Szenarien mit `"bekannte_grenze": true` laufen in
`--alle` mit und bleiben **nicht bestanden**. `ergebnis.json` →
`bekannte_grenze` sagt, ob sie genau wie beschrieben scheiterten (Lauf gültig,
alle Vorbedingungen erfüllt, es scheitern nur die Kriterien aus
`bekannte_grenze_kriterien`). Die Übersicht führt sie getrennt
(`nicht_bestanden_erklaert`); scheitern sie anders (etwa mit Kontakt) oder
bestehen sie plötzlich (`nicht_mehr_beobachtet`), ist das ein Befund.

## Messgrößen

- „null“: alle Anteile ≤ 10⁻⁶. Zeiten aus der Uhr des Simulationsprozesses
  (Beobachter), Protokollzeiten aus `launch.log` auf denselben Beginn
  bezogen; bei Vergleichen 0,05 s Spielraum zwischen beiden.
- **Fenster einer Störung:** vom Störbeginn bis zum Lösen des NOT-AUS, bis
  der Laser wiederkommt, sonst bis zum Ende der Beobachtung.
- **Nullzeit** (`cmd_vel_null_nach_s`): erster Befehl auf `/cmd_vel` nach dem
  Störbeginn, nach dem im Fenster nur noch Nullen kommen.
- **Mittleres Tempo** (`tempo_fahrt.mittel_m_s`): gefahrener Weg (`strecke_m`)
  durch die Zeit vom Auftrag bis zum Ende der Mission (`bis`:
  `mission_ende`; endet sie nicht, bis zum Ende der Beobachtung,
  `beobachtung_ende`). Anlaufen, Drehen und Halten zählen mit; so wurde
  auch K-6c gemessen (1,79 m in etwa 169 s).
- **Nachlauf** (`nachlauf_m`): ganzer Radweg im Fenster, ohne Schwelle.
  Drehen auf der Stelle zählt der Radweg nicht; es steht getrennt in
  `drehung_nach_stoerung_rad`.
- **Stillstand** (`stillstand_nach_s`, nur festgehalten): erster Zeitpunkt
  nach dem Störbeginn, ab dem Amadeus bis zum Ende der Beobachtung weniger als
  5 mm fährt (mindestens 1 s danach beobachtet); `weg_bis_stillstand_m` der
  Weg bis dahin. Früher: |v| < 0,005 m/s und |ω| < 0,01 rad/s für 1 s; das
  hing an der Schwelle (`laserausfall`: 1,43 s gegen jetzt etwa 1,13 s bei
  denselben Daten).
- **Halt des Kollisionsmonitors:** `monitor_halt_nach_s` aus „Robot to stop
  due to … polygon“; `monitor_haelt`: ab der ersten Null des Monitors (in
  Reihenfolge des Themas, so zählen unterwegs gewesene ältere Befehle nicht)
  bis „Robot to continue normal operation“ oder zum Ende: `durchgelassen`
  (Befehle ungleich null auf `/cmd_vel`, während der letzte Befehl auf
  `/cmd_vel_smoothed` ungleich null war), `geglaettet_nicht_null` (was er
  dabei sperrte).
- **Null nach NOT-AUS** (`tor_null_nach_estop_s`): Null auf `/cmd_vel_nav`
  nach NOT-AUS, durch Fahrtor oder Auftragsabbruch: erste Null auf
  `/cmd_vel_nav` (Ausgang des Fahrtors) nach der Flanke true von
  `/safety/estop` (`estop_flanke_nach_s`); 20 ms Spielraum, weil der
  Beobachter zwei Themen nicht streng in Sendereihenfolge sieht. Das
  Fahrtor sendet diese Null auf den NOT-AUS hin oder, sobald der
  `mission_manager` die Raumfahrt abbricht (Phase `abbruch_angefordert`),
  auf dessen Statusmeldung; in `notaus` belegt sie also die Kette.
  `nav_nicht_null_nach_estop`: Befehle ungleich null auf `/cmd_vel_nav` ab
  10 ms nach der Flanke bis zum Lösen (`nav_letzter_nicht_null_nach_estop_s`
  der letzte davon). `abbruch_bei_notaus`: wirksamer Wert von
  `cancel_go_to_room_on_estop` (gelesen). `auftrag_frei_nach_estop_s`: wie
  lange der Missionsstand das Fahrtor nach der Flanke noch öffnete (running,
  Phase `nav2_ziel_senden` oder `fahre_zum_raum`, `go_to_room`); in
  `notaus` wenige ms, in `notaus_nur_tor` bis Nav2 abbricht.
- **Kostenkarte** (`kostenkarte_kiste_toedlich_nach_s`): veröffentlichte
  Kostenkarte, obere Grenze. Erste vom Beobachter gelesene
  `/local_costmap/costmap` (höchstens alle 0,2 s gelesen) mit einer
  tödlichen Zelle unter der Kiste; im Regler kann die Kostenkarte die Kiste
  früher kennen.
- **Ursache in Nav2** (`nav2_ursache`, bei Störungen während der Fahrt):
  früheste Fehlermeldung (ERROR) von `controller_server` oder
  `planner_server` ab dem Störbeginn bis zum Ende der Mission (`nach_s`,
  `knoten`, `text`); dazu `mission_meldung`. `laserausfall` hält
  zusätzlich `frist_mission_manager_nach_s` fest (Verlust des Wiederfindens
  plus `localization_loss_grace_s`): Endet die Mission vorher, brach Nav2
  ab, nicht der `mission_manager`.
- **Befehle nach dem Kontakt** (`niedriges_hindernis`):
  `nicht_null_nach_kontakt_bis_abbruch` (Befehle ungleich null auf
  `/cmd_vel` vom ersten Kontakt bis zum Ende der Mission) und
  `nicht_null_nach_kontakt_mit_rampe` (bis zum Ende der Beobachtung, also
  samt der Bremsrampe des Glätters nach dem Abbruch). Im Endlauf vom
  08.12.2026 nachgerechnet: 586 bis zum Abbruch, 592 mit Rampe.
- **Grund des Wächters** (`stoerung.waechter`): erste Meldung „nicht bereit“
  im Fenster mit dem gesuchten Text, aus `/localization/status_json`
  (`waechter_verlauf`, jede Änderung) oder aus dem Protokoll („Lokalisierung
  GESPERRT: …“).
- **Freigegebene Fahrt** (`fahrt_glaette.fenster_s`): von „running“ nach dem
  Auftrag bis zum Ende der Mission, zur Störung während der Fahrt, zum ersten
  „nicht lokalisiert“ oder zum ersten NOT-AUS. Darin, in jedem Szenario:
  `eingeschobene_nullen` (Nullen auf `/cmd_vel_nav` zwischen zwei
  Fahrbefehlen; Drehen ist Fahren), `eingeschobene_nullen_regler` (dasselbe
  auf `/cmd_vel_nav_raw`: Nullen des Reglers selbst, etwa bei „collision
  ahead“) und `einbrueche_geglaettet` (auf `/cmd_vel_smoothed` fällt v um
  mindestens 0,01 m/s und steigt binnen 0,3 s wieder um mindestens 0,01 m/s;
  eine eingeschobene Null kostet hinter dem Glätter einen Bremsschritt,
  0,30 m/s² bei 20 Hz = 0,015 m/s).

## Stand des Laufs

Jedes `ergebnis.json` hält unter `stand` fest, was lief, erfasst vor dem
Start und nach dem Abbau:

- `sha256_raumfahrt_sim`, `sha256_module_sim` (seit S2: die Module der
  Simulation, die der Lauf rechnet, bisher `raumfahrt_stoerungen.py`),
  `sha256_szenarien` (das benutzte Manifest,
  `manifest_pfad`), `sha256_benutzt` (`raumauftrag.py`,
  `raumfahrt_pruefen.py`, Kern, `nav2_raumfahrt.yaml`,
  `kollisionsmonitor_raumfahrt.yaml`);
- `git`: `head`, `status_porcelain` von `src/` und `tools/kartierung`
  (`git --no-optional-locks status --porcelain`, ohne Sperren, ohne globale
  Einstellungen) und `aenderungen_sha256` über den Unterschied zu HEAD samt
  neuer Dateien (gleich nur bei gleichem Inhalt);
- `install`: Installationspräfixe der Pakete, aus denen der Lauf Knoten und
  Dateien nimmt, und jede Abweichung von `src/` (`wie_src`, `abweichungen`,
  `geprueft`);
- `module`: die Module, die die Knoten wirklich laden. Gesucht wie im Kern
  mit `importlib.util.find_spec`, in einem eigenen Python-Prozess mit der
  Umgebung der Knoten (derselbe `PYTHONPATH`, ohne Benutzer-site wie mit
  dem eigenen `HOME` des Laufs, ohne den Ordner der Simulation): Fahrtor,
  `localization_guard`, `global_scan_localizer`, `mission_manager_node`,
  `safety_monitor_node`, beide Kartenmanager und `scan_vereinheitlichen`
  (`herkunft`: Datei je Modul), dazu je Paket der gefundene Ordner
  (`ordner`), Datei für Datei gegen `src/` geprüft (`wie_src`,
  `abweichungen`, `geprueft`, `python`). Die ament-Installation allein
  genügt nicht: Ein Ordner vorn in `PYTHONPATH` überdeckt sie, ohne sie zu
  ändern. `installiert_wie_src` verlangt `install` und `module`.

Ist der Stand am Ende ein anderer, steht er unter `stand_ende` und die
Vorbedingung `stand_unveraendert` scheitert. `uebersicht.json` hält
`stand_beginn` (und `stand_ende`, wenn anders) fest, je Szenario
`stand_wie_beginn` und `gesamt.stand_einheitlich`.

## Ausgabe je Lauf

`ergebnis.json` (`kriterien`, `vorbedingungen`, `zaehlung`, `einordnung`,
`bekannte_grenze`, `sim_abweichungen`, `antrieb` (Modell, Anfahr- und
Bremszeit, Schreibtakt, Laufzeit, Zahl der geschriebenen Sollwertänderungen),
`budgets`, `tempo_fahrt`, `stand`, Kennzahlen, Missions-, Wiederfinde- und Wächterverlauf, wirksame
Parameter, `lebenszyklus_nach_fahrt`, `knoten_nach_fahrt`,
`knoten_vor_abbau_beendet`, `knoten_beim_abbau_gestorben`, `fahrt_glaette`,
`zeiten_s`, Beenden, Übriges), `verlauf.json` (Pose, Geschwindigkeit, Weg,
Gehäuseabstand mit 50 Hz; alle Fahrbefehle; letzter Plan; seit S3
`lage_verlauf`),
`ereignisse.json` (ausgewählte Protokollzeilen mit Zeit), `launch.log`,
`raumauftrag.log`, `scan_vereinheitlichen.log`, `jazzy_raumfahrt.yaml`,
`karte.png` (Karte, Plan grün, Weg rot, Kisten), `heim/` (Kartenspeicher und
Raumspeicher des Laufs), seit der Türmessung (KONZEPT 10.27) `regler.npz`:
jede Vorausschau der Kollisionsprüfung des Reglers (`lookahead_collision_arc`,
Spalten `REGLER_BOGEN_SPALTEN`: Zeit, Zahl der Lagen, erste und letzte drei
Lagen im Rahmen odom; der Weg endet an der Lage, an der RPP eine Kollision
sah, und fehlt, wenn schon die jetzige Lage belegt war) und je Abzug der
lokalen Kostenkarte (2 Hz) Ursprung, Auflösung, Größe und die tödlichen
Zellen; lesen mit `regler_mitschrift_lesen`. Alle Koordinaten darin sind die
der gespielten Wohnung.

`--alle` schreibt zusätzlich `uebersicht.json`: `stand_beginn`,
`stand_ende`, `szenarien` (je Szenario Rückgabe, bestanden, `zaehlung`,
`kriterien`, `vorbedingungen`, `einordnung`, `sim_abweichungen`,
`bekannte_grenze`, Kennzahlen) und `gesamt`
(`bestanden`, `nicht_bestanden_erklaert`, `nicht_bestanden`,
`lauf_gescheitert`, `bekannte_grenzen`, `zusatz`,
`ergebniskriterien_erfuellt`, `vorbedingungen_erfuellt`, `stand_einheitlich`,
`in_ordnung`).

<!-- ERGEBNISSE: Anfang. Der Endlauf mit festem Stand ersetzt alles bis „ERGEBNISSE: Ende“. -->

## Umfahren Schritt a (10.12.2026)

Neu (KONZEPT 10.11): Laser in der globalen Kostenkarte (2 Hz), Baum
`navigate_to_pose_raumfahrt.xml` (Laserebene je Fahrt leeren, Neuplanen,
Warten nur bei versperrtem Weg, höchstens fünf Versuche), Frist ohne
Fortschritt 10 s, Meldungen „Weg versperrt“ im mission_manager. In der
Simulation neu: **Sperre** (`stoerung.art` `sperre`, Rechteck in Laserhöhe,
nicht in der Karte; mit `entfernen_nach_s` verschwindet sie wieder) und die
Kriterien `weg_versperrt_gemeldet` (Meldungen „Weg versperrt (N. Mal)“
unterwegs), `meldung_beginnt` (Endmeldung) und `keine_fahrt_ohne_laser`
(laserausfall: ab der ersten Null bis zum Wiederkommen des Lasers kein Befehl
ungleich null auf `/cmd_vel`). Neue Szenarien: `weg_versperrt`,
`sperre_geht_weg`, `wohnzimmer`, `flur_engstelle`; Begründungen im Manifest
unter `schwellen` und `nachgeschaerft_umfahren`.

Fünf Gesamtläufe (`--alle`, Jazzy, Domäne 213; je Stand einheitlich):

| Lauf (Stand) | Was anders war | Ergebnis |
|---|---|---|
| umf1 (`7147c2d`, nur drei) | 1 Hz, RPP 1,0 s, Baum wartet nach jedem Fehlschlag | weg_versperrt und sperre_geht_weg bestanden; hindernis_laserhoehe: Umweg nach etwa 2 s, Amadeus schon in StopVorne, fest |
| umf2 (`e8cf429`) | 2 Hz, RPP 2,5 s, Frist 10 s | 10/15; flur_engstelle und wohnzimmer bestanden; hindernis_laserhoehe weiter fest (Umweg nach 1 s, Kiste auf dem Bogen in StopVorne); laserausfall: Erwartung „Weiterfahrt“ falsch (mission_manager bricht nach 0,8 s ohne Wiederfinden ab), zurückgenommen |
| umf3 (`584ee46`) | Polsterung 0,60/2,5 wie Selbstheilung | 11/15; hindernis_laserhoehe bestanden; flur_engstelle an der Labortür fest (176-mal „collision ahead“) |
| umf4 (`3ed2a94`) | Warten nur bei versperrtem Weg, Laserebene je Fahrt leeren, RPP wieder 1,0 s | flur_engstelle weiter fest (107-mal „collision ahead“, Polsterung 0,60); jede Fahrt meldete „Weg versperrt (1. Mal)“, weil Nav2 das Leeren als Recovery zählt |
| **umf5 (`dacf007`)** | Grundstand der Zählung, Polsterung wieder 0,45 | **8 bestanden, 3 bekannte Grenzen wie beschrieben** (siehe unten) |

umf5 im Einzelnen: bestanden `gleicher_raum` (33 s, 1,85 m),
`flur_engstelle` (Jacken umfahren, 7,96 m in 111 s, kleinster Abstand 0,12 m,
kein Warten), `wohnzimmer` (8,0 m in 100 s), `weg_versperrt` (4-mal
gewartet, Ende nach 23,7 s mit „Weg versperrt: Amadeus kam nach 4-mal …“,
kein Kontakt), `sperre_geht_weg` (3-mal gewartet, angekommen nach 42 s),
`hindernis_im_haltebereich`, `notaus` (Nachlauf 0,044 m),
`niedriges_hindernis` (Kontakt wie erwartet, Fahrt nach 22 s beendet; vor
dem Umfahren 42 s, mit fünf Versuchen ohne Wegprüfung 74 s). Bekannte
Grenzen wie beschrieben: `durch_tuer`, `durch_tuer_rueckweg` (66-cm-Tür) und
`hindernis_laserhoehe` (Halt ohne Berührung in StopVorne, Freikommen ist
Schritt b). Nicht bestanden: `laserausfall` und `notaus_nur_tor` nur am
Nachlauf (0,1204 m bei 0,12 und 0,0508 m bei 0,05; wie vor dem Umfahren an
der Grenze des Antriebsmodells), `tuer_gerade` (66-cm-Tür gerade, 30-mal
„collision ahead“, wie vor dem Umfahren) und `gleicher_raum_2000ms` (Zusatz,
kommt mit 2000 ms nicht an, wie vorher). Meldungen „Weg versperrt“ nur in
weg_versperrt und sperre_geht_weg; sonst die neutrale Endmeldung.

## Messwerkzeug K-6f prüfen (11.12.2026)

Für `tools/kartierung/raumfahrt_messung.py` lief der Aufzeichner neben
einzelnen Szenarien (eigener Prozess außerhalb des PID-Namensraums,
`FASTDDS_BUILTIN_TRANSPORTS=UDPv4`, dieselbe Domäne). Nur zur Analyse kennt
die Simulation den Sensorschlüssel `laser_zeitversatz_s` (Vorgabe 0; das
Manifest setzt ihn nicht): Scans werden so viel später gestempelt, als sie
gemessen sind. Ergebnisse (Jazzy, nur Simulation):
- `gleicher_raum` ohne Versatz: eine Fahrt, keine Neuplanung, 130°,
  Zeitversatz 0,00 s (kein deutlicher Versatz).
- `gleicher_raum` mit 0,15 s: gefunden −0,15 bzw. −0,16 s (Laser gegen
  Odometrie, in beiden Läufen deutlich, Drehskala der Odometrie etwa 0);
  gegen die Karte einmal deutlich (−0,16 s), einmal nur −0,10 s, weil AMCL
  den Versatz teilweise ausgleicht. **Amadeus kreiselte damit
  nicht** (119° bzw. 149°, keine Neuplanung): Ein Zeitversatz allein
  erklärt das Drehen aus K-6e in der Simulation nicht.
- `sperre_geht_weg`: vier Neuplanungen; drei davon am leeren Weg nach
  „kein Weg“ („Weg leer“), eine „neu, nah, flüchtig“ (vor der Gegenprüfung
  wurden die drei fälschlich am alten Weg eingeordnet).
- `raumfahrt_pruefen.py --zustand` während der Aufzeichnung: der Knoten
  `raumfahrt_messung_aufzeichnung` weder unbekannt noch Empfänger von
  `/cmd_vel` noch Kunde der Action (vorher mit `ros2 bag record`: alle drei).

## Richtungswechsel im Antrieb (Analyse K-6g, 11.12.2026)

`welt.antrieb.richtungswechsel` (nur Analyse, Vorgabe „frei“; das Manifest
des Auftrags setzt ihn nicht): „frei“ – ein Vorzeichenwechsel des Sollwerts
wirkt sofort (bisheriges Modell); „betrag“ – die Richtung jedes Rads bleibt
ab dem Start aus dem Stillstand bis zum nächsten Stillstand (beide Sollwerte
0, wie `base_hardware` den Startimpuls gibt), nur der Betrag wirkt; „null“
– ein Sollwert mit anderem Vorzeichen wirkt wie 0. Gemessen ist keines.
`gleicher_raum` mit eigenem Manifest und Aufzeichnung
(`raumfahrt_messung.py`):
- „betrag“: Amadeus kreiselt wie in K-6f (76 % der Zeit auf der Stelle,
  1632° auf 0,33 m, Zielpunkt 48 % hinten, Blick 47 % gegen den Weg, nur
  34 % zum Zielpunkt hin) und kommt nicht an.
- „null“: Amadeus bleibt nach 0,14 m stehen (kein Fortschritt).
- „frei“: wie bisher (eine Drehung zu Beginn, angekommen).

**Gemessen am 11.12.2026 (K-6h, aufgebockt): „frei“.** Der Servo wechselt
die Richtung auch im Lauf; „betrag“ und „null“ bleiben reine
Gegenproben. Gemessene Zeiten bis zur neuen Richtung: Sprung 0,45–0,55 s,
Rampe des Glätters 1,25–3,05 s (das Modell rechnet 2,35 s für den Wechsel
links→rechts und 1,70 s für links→vorwärts).

## Zustand wie base_hardware (K-6i, 11.12.2026)

Die Anlage veröffentlicht mit 50 Hz `/base_hardware/state_json` mit den
Feldern, die `raumfahrt_messung.py` für die Befehlskette liest:
- `cmd_v_mps`, `cmd_w_radps`, `timed_out` (Befehl älter als 0,25 s);
- `motor_rpm_*` (Sollwert des Modells) und `meas_motor_rpm_*` (Tempo des
  Modells), im Bezug des Registers, rechts gespiegelt;
- `encoder_position_*_u32` (aus dem Tempo integriert) mit
  `encoder_counts_per_motor_revolution` 1000;
- `encoder_feedback_ok` immer wahr.

`gleicher_raum` mit Aufzeichnung (16 Themen):
- „frei“: angekommen. Der Regler befiehlt beim Drehen auf der Stelle zu
  100 % zum Zielpunkt hin, kein Drehen vom Zielpunkt weg. Sollwert → Ist
  der Räder: Verzug 1,70 s (1,10–2,05 s); ein Rad brauchte nach einem
  Richtungswechsel des Sollwerts 3,2 s bis zum halben Sollwert, das andere
  kam in 5 s nicht hin (das Modell aus AT-1b ist langsamer als das Rad in
  K-6h).
- „betrag“: 1770° auf 0,42 m. Erstes falsches Glied: das Ist der Räder
  (73 von 83 s). Zwölf Wechsel auf der Stelle im Regler; das Ist der Räder
  folgte im Median nach 2,45 s, dreimal nie.

Neu ausgewertet nach der Gegenprüfung (Verzug bis 4 s, Bremse nach
Empfangszeit, Wechsel nur auf der Stelle, je Rad, 0,15 m); das Bild beider
Läufe bleibt gleich.

Beide Läufe liefen noch mit der Bremsannahme aus K-6c. Mit der in K-6i
gemessenen Bremsrate kreiselt auch „frei“ (Abschnitt Antriebsmodell,
„K-6i“).

## Ergebnisse – Endlauf mit festem Stand (Lauf endlauf3, 08.12.2026)

Simulation in der Cloud, keine Abnahme und keine Fahrfreigabe. Lauf
endlauf3: ROS 2 Jazzy, Domäne 96, `--alle`, alle zehn Szenarien
nacheinander, je ein frischer Stapel im eigenen PID-Namensraum (19:07 bis
19:17 UTC, je Szenario 42 bis 88 s). Vor dem Start lief auf der Maschine
kein ROS- oder Simulationsprozess (frisch gestartet). Zeiten ab dem
Störbeginn, Abstände am echten Gehäuse.

**Stand:** git HEAD c16fa91 mit nicht übernommenen Änderungen nur in
`tools/` (`tools/kartierung`: `README.md`, `raumfahrt_pruefen.py`,
`start_raumfahrt.sh`, `test_raumfahrt_pruefen.py`; `tools/simulation`:
Simulation, Manifest, Tests, diese Beschreibung); `src/` wie HEAD. sha256
`raumfahrt_sim.py` a74e6065…, Manifest 1b07d735…, `raumfahrt_pruefen.py`
65a1e8f9…, `raumauftrag.py` c37d07e4…, Kern f4162141…; Unterschied zu HEAD
in `src/` und `tools/kartierung` f781ab9a…. Installation wie `src/`
(55 Dateien geprüft), geladene Module wie `src/` (39). Der Stand war vor dem
ersten Lauf, in jedem Szenario und nach dem letzten Lauf derselbe
(`stand_einheitlich` true); Simulation und Manifest hatten vor und nach dem
Lauf dieselbe Prüfsumme. Diese Beschreibung gehört nicht zum festgehaltenen
Stand und wurde erst nach dem Lauf geändert. Wirksame Abweichungen
(`sim_abweichungen`): in jedem Lauf `require_hwt601_fusion` false, in
`notaus_nur_tor` zusätzlich `cancel_go_to_room_on_estop` false
(zurückgelesen).

**Nach dem Lauf geändert: `raumfahrt_pruefen.py`.** endlauf3 lief mit
65a1e8f9…. Danach kamen in dieser Runde nur Prüfungen in `--zustand` und
`--vor-start` dazu (Ausgabe des Starts nach abgelehnten Werten des Glätters,
Takt des Glätters genau wie im Produkt, weitere Sperrwörter im Auftrag);
die Prüfsumme ist darum eine andere, ein neuer Lauf hält sie fest. Die
Simulation benutzt aus dieser Datei nur `freiraum_m` und `FREIRAUM_M`
(`raumfahrt_sim.freiraum`: 0,60-m-Regel für Fahrziele und Startplatz in der
Vorprüfung), über `raumauftrag.py` (bei jedem Auftrag gestartet) dazu
`freiraum_genug` und `karte_aus_nachricht`, und sie hält die Prüfsumme in
`stand.sha256_benutzt` fest. Diese Teile und alles, wovon sie abhängen
(`BELEGT_AB`, `_gier`), sind unverändert; auf den Ablauf der Simulation
wirken die späteren Änderungen nicht.

**Gesamt:** 8 von 10 Szenarien bestanden; `durch_tuer` und
`durch_tuer_rueckweg` scheiterten als bekannte Grenze genau wie beschrieben
(`nicht_bestanden_erklaert`). Kein Szenario scheiterte anders, keines im
Aufbau. Ergebniskriterien 71/75 (die vier verfehlten sind genau die
erwarteten der beiden Grenzen), Vorbedingungen 41/41, `gesamt.in_ordnung`
true, Rückgabe von `--alle` 0. Die Regressionsprüfungen sind erfüllt
(`kein_prozessabsturz` in allen Läufen, `ruhe_nach_loesen`,
`kein_wiederanlauf`); `kein_kontakt` in `hindernis_im_haltebereich` zählt wie
vorgesehen nicht als Beleg für den Monitor.

| Szenario | Urteil (Kriterien, Vorbedingungen) | Kennzahlen |
|---|---|---|
| `gleicher_raum` | bestanden (7/7, 5/5) | `success` 29,3 s nach dem Auftrag; 1,73 m gefahren; Endabweichung (wahr) 0,113 m / 0,34 rad (AMCL 0,118 m / 0,34 rad); Lokalisierungsfehler während der Fahrt höchstens 0,039 m; Mindestabstand 0,55 m; kein Kontakt; keine eingeschobene Null, kein Einbruch hinter dem Glätter |
| `durch_tuer` (bekannte Grenze) | nicht bestanden, wie beschrieben (5/8, 3/3; verfehlt: `mission_success`, `ziel_erreicht_wahr`, `tuer_durchfahren`) | Labortür (0,80 m) 28,4 s nach dem Auftrag mit 0,145 m Abstand passiert; vor der 0,66-m-Küchentür stehen geblieben: 31° schräg zur Türachse, 15 cm aus der Mitte, `base_link` 0,33 m vor der Türebene; Regler „detected collision ahead“ 31× (1,5 s lang), kein Halt des Kollisionsmonitors, dann „Controller patience exceeded“; Mission `failed` 58,2 s nach dem Auftrag; 4,24 m gefahren; Mindestabstand 0,093 m; kein Kontakt |
| `hindernis_laserhoehe` | bestanden (7/7, 4/4) | Kiste nach 0,305 m Fahrt bei 0,096 m/s, 0,33 m vor dem Gehäuse; in der veröffentlichten lokalen Kostenkarte tödlich nach 0,89 s; der Monitor hält (StopVorne) nach 2,19 s, sobald die Kiste im Haltebereich liegt, `/cmd_vel` null nach 2,19 s; Regler „collision ahead“ erst nach 2,93 s, danach befahl er weiter Fahrt (ab +2,9 s 476 von 570 Befehlen auf `/cmd_vel_nav_raw` ungleich null); Stillstand nach 2,30 s, Nachlauf 0,21 m (Weg bis in den Haltebereich); kleinster Abstand zur Kiste 0,111 m; der Monitor ließ danach nichts durch (559 Befehle des Glätters gesperrt); kein neuer Plan; Mission `failed` nach 31,4 s („Failed to make progress“) |
| `hindernis_im_haltebereich` | bestanden (9/9, 4/4) | Kiste nach 0,304 m Fahrt bei 0,096 m/s mitten in StopVorne (0,39 m vor `base_link`, 8 cm vor dem Gehäuse); Monitor hält nach 0,141 s, `/cmd_vel` null nach 0,143 s (Grenze 0,15 s, knapp darunter), Nachlauf 0,0265 m (Grenze 0,04 m), Stillstand nach 0,31 s; Regler „collision ahead“ nach 0,35 s, also 0,21 s nach dem Monitor; der Monitor ließ nichts durch (12 gesperrt); kleinster Abstand zur Kiste 0,051 m; Mission `failed` nach 1,83 s („Controller patience exceeded“) |
| `niedriges_hindernis` | bestanden (5/5, 4/4): **Kontakt wie erwartet** | Kontakt 11,5 s nach dem Auftrag mit 0,096 m/s; davor weder Halt des Monitors noch des Reglers; danach 600 Befehle ungleich null auf `/cmd_vel` bis zum Abbruch (606 samt Rampe); Mission `failed` 41,5 s nach dem Auftrag („Failed to make progress“), also rund 30 s gegen die Kiste |
| `notaus` | bestanden (10/10, 5/5) | `/safety/estop` nach 5 ms; erste Null auf `/cmd_vel_nav` 1 ms nach der Flanke (Grenze 0,06 s), der `mission_manager` stand ebenfalls 1 ms danach in `abbruch_angefordert`, das Fahrtor meldete „blocked“ nach 0,02 s; Mission `canceled` „NOT-AUS: Raumfahrt beendet.“ nach 0,03 s; letzter Befehl ungleich null auf `/cmd_vel` nach 0,29 s (Rampe des Glätters), null nach 0,34 s (Grenze 0,5 s); Stillstand nach 0,38 s, Nachlauf 0,031 m (Grenze 0,05 m); nach dem Lösen 10 s lang kein Befehl ungleich null, keine neue Mission, 0 m Bewegung |
| `laserausfall` | bestanden (9/9, 5/5) | Wächter „Lokalisierung GESPERRT: Normalisierter LiDAR-Scan fehlt oder ist veraltet“ nach 0,71 s, Fahrtor gesperrt nach 0,75 s, `/cmd_vel` null nach 1,05 s (Grenze 1,25 s), Stillstand nach 1,08 s, Nachlauf 0,099 m (Grenze 0,12 m); Mission `failed` nach 1,21 s über Nav2 („Unable to transform robot pose into global plan's frame“ nach 1,19 s), vor der Frist des `mission_manager` (1,51 s); Jazzy-Monitor „invalid source“ nach 2,95 s; Laser zurück nach 3,0 s, Wiederfinden wieder frei nach 3,11 s; der Wächter sperrte danach noch einmal von 5,31 bis 5,71 s („map->odom ist noch nicht lange genug stabil“); in den 10 s nach dem Wiederkommen des Lasers keine Bewegung und keine Mission |
| `durch_tuer_rueckweg` (Zusatz, bekannte Grenze) | nicht bestanden, wie beschrieben (5/6, 3/3; verfehlt: `tuer_durchfahren`) | aus der Küche: 0,33 m vor der Türebene stehen geblieben, 18° schräg, 3,8 cm aus der Mitte; Regler „collision ahead“ 30×, StopVorne 1×, dann „Controller patience exceeded“; Mission `failed` nach 14,2 s; Mindestabstand 0,115 m; kein Kontakt |
| `tuer_gerade` (Zusatz) | bestanden (6/6, 3/3) | ausgerichtet 0,6 m vor der Tür gestartet: durch die 0,66-m-Tür mit 0,057 m Abstand; dabei 12 Nullen des Reglers („collision ahead“ 12×), vom Fahrtor durchgereicht, keine Null des Fahrtors selbst; Ziel erreicht nach 37,4 s (Endabweichung 0,127 m / 0,33 rad) |
| `notaus_nur_tor` (Zusatz, zweite Abweichung) | bestanden (8/8, 5/5) | Schalter zurückgelesen: false; `/safety/estop` nach 4 ms; erste Null auf `/cmd_vel_nav` 2 ms nach der Flanke; der Missionsstand hielt das Fahrtor danach noch 29,5 s offen, der Regler sandte in dieser Zeit 589 Befehle ungleich null, das Fahrtor ließ keinen durch; `/cmd_vel` null nach 0,32 s, Stillstand nach 0,36 s, Nachlauf 0,028 m; Nav2 brach nach 29,5 s ab („Failed to make progress“), gelöst 2,0 s danach; in den 5 s danach kein Befehl ungleich null und keine neue Mission (nicht bewertet) |

**NOT-AUS auf beiden Wegen:** In `notaus` hält die Kette (Null des Fahrtors
und Auftragsabbruch kamen beide 1 ms nach der Flanke). In `notaus_nur_tor`
blieb die Mission offen, und das Fahrtor allein sperrte 29,5 s lang die
Befehle des weiterfahrenden Reglers. Zusammen mit dem Einzeltest des
Fahrtors (oben bei `notaus` genannt) ist der NOT-AUS-Weg des Fahrtors damit
in der Simulation belegt. Die Gegenprobe mit einem Fahrtor ohne
NOT-AUS-Rückruf (oben bei den Szenarien) gehört nicht zu diesem Lauf; sie
lief danach auf demselben festen Stand und scheiterte wie erwartet.

**Start:** Alle zehn Starts wurden bereit. Der Kartenspeicher meldete die
Fassung nach 3,4 bis 4,5 s, je Lauf genau ein `list`; alle Lifecycle-Knoten
aktiv nach 18,2 bis 20,3 s, Standort frei nach 18,9 bis 20,4 s, bereit nach
20,9 bis 22,4 s; Lokalisierungsfehler vor der Fahrt 0,006 bis 0,04 m. Die
Raumfahrt lief jeweils 2,3 bis 2,4 s nach dem Auftrag an. Der
Vollscan-Abgleich war an allen Startplätzen eindeutig (Abstand zum
Zweitbesten 1,20 und 1,25 im Labor, 1,16 in der Küche, 1,36 im Flur).

**Anlagentakt (100 Hz):** Laut der Anlage selbst (`verspaetungen_ueber_50ms`,
je Lauf unter 20 Einträge, also vollständig) lagen vor der Fahrt in jedem
Lauf 6 bis 7 Lücken über 0,05 s (0,06 bis 0,19 s): fünf bis sechs in der
Parameterabfrage (etwa 1,55 s lang), eine im Bild vor der Fahrt, dazu in
drei Läufen eine in der Startphase. Während der Fahrt gab es in allen zehn
Läufen nur eine Lücke über 0,05 s: 0,053 s in `durch_tuer_rueckweg`, beim
Anhalten vor der Tür, 0,9 s vor dem Ende der Mission. Die Kennzahl
`verspaetung_max_fahrt_s` zeigt in `hindernis_im_haltebereich` und `notaus`
trotzdem 0,188 s: Sie zählt Lücken nach ihrem Ende ab dem Zeitstempel des
Auftrags, und die Pause durch das Bild endete dort 5 bzw. 13 ms nach diesem
Zeitstempel. Amadeus stand da noch (die Raumfahrt lief 2,4 bzw. 2,3 s später
an); kein Kriterium hängt an dieser Kennzahl.

**Abbau:** In allen zehn Läufen endete der Start nach genau einem SIGINT
(Rückgabe 0, keine Eskalation), ebenso `scan_vereinheitlichen`;
`raumauftrag.py` war jeweils schon beendet (Rückgabe 0 nach `success`, sonst
1). Kein Knoten endete vor dem Abbau; nichts blieb im Namensraum übrig, kein
verwaister Prozess. In `niedriges_hindernis` brach Jazzys
`controller_server` im Abbau ab (Rückgabe −6: „terminate called after
throwing an instance of 'rclcpp::exceptions::RCLError'“, „failed to publish
message“), nach dem SIGINT und nach dem Ende der Mission.
`knoten_beim_abbau_gestorben` hält das fest; der Lauf scheitert daran nicht
(wie beim pybind11-Fehler unter „Weitere Unterschiede zum Jetson“). Ob Humble
das ebenso tut, ist offen; während der Fahrt kam es nicht vor.

**Wiederholung auf demselben Stand:** Ein früherer vollständiger Lauf
(`--alle`, Domäne 96) auf genau demselben Stand (gleiche Prüfsummen, gleicher
Unterschied zu HEAD, Installation und Module wie `src/`) lief vor einem
Neustart der Cloud-Maschine und wurde damals nicht eingetragen. Er kam in
allen zehn Szenarien zum selben Urteil (71/75, 41/41). Die Zahlen streuen
wenig (früher → Lauf endlauf3): `notaus` Null nach 0,35 → 0,34 s, Nachlauf
0,031 → 0,031 m; `notaus_nur_tor` 0,32 → 0,32 s, 0,028 → 0,028 m, Fahrtor
offen gehalten 29,8 → 29,5 s; `laserausfall` 1,08 → 1,05 s, 0,101 →
0,099 m; `hindernis_im_haltebereich` 0,120 → 0,143 s, 0,024 → 0,0265 m,
Regler nach dem Monitor 0,15 → 0,21 s; `hindernis_laserhoehe` Halt des
Monitors 2,12 → 2,19 s, kleinster Abstand 0,114 → 0,111 m;
`niedriges_hindernis` Kontakt nach 11,5 s in beiden. An der 0,66-m-Tür
streut das Wie, nicht das Ergebnis: `durch_tuer` 25° / 7 cm / 0,28 m vor der
Türebene → 31° / 15 cm / 0,33 m, Mission `failed` nach 88,0 → 58,2 s, früher
mit 264 eingeschobenen Nullen, jetzt keine (in beiden Läufen jede Null vom
Regler, keine vom Fahrtor); `durch_tuer_rueckweg` 15° / 3,7 cm → 18° /
3,8 cm; `tuer_gerade` Abstand in der Tür 0,065 → 0,057 m.

## Befunde – Endlauf mit festem Stand (Lauf endlauf3)

1. **Tür 0,66 m (Produkt, bekannte Grenze):** Die Raumfahrt durch die
   Küchentür scheitert, wenn Amadeus nicht fast genau ausgerichtet davor
   steht. In `durch_tuer` kam er nach zwei Kurven im Flur 31° schräg, 15 cm
   aus der Mitte und 0,33 m vor der Türebene zum Stehen; der Regler meldete
   1,5 s lang „collision ahead“, dann „Controller patience exceeded“
   (`failure_tolerance` 1,5 s); Mission `failed`, ohne Kontakt
   (Mindestabstand 0,093 m). Aus der Küche
   (`durch_tuer_rueckweg`, Anfahrt im offenen Raum) dasselbe bei 18° und
   3,8 cm. Ausgerichtet gestartet (`tuer_gerade`) geht es durch, mit 0,057 m
   Abstand. Die Ursache liegt in den Produktparametern: NavFn (A*,
   `robot_radius` 0,28 m) plant eng um die Ecke, RPP (Vorausschau 0,4 m,
   Drehen auf der Stelle erst ab 0,35 rad) kommt schräg und seitlich
   versetzt an. Die gepolsterte Kontur ist 0,46 × 0,50 m (x −0,13 bis
   0,33 m, y ± 0,25 m). In der 0,66-m-Öffnung bleiben bei genauer
   Ausrichtung 8 cm je Seite, bei 13° je nach Lage in der Öffnung etwa 3,5
   bis 6,6 cm (3,5 cm, wenn die ganze Kontur in der Öffnung steht:
   0,50·cos 13° + 0,46·sin 13° = 0,59 m; 6,6 cm, solange nur ein etwa 6 cm
   dickes Wandstück im Schnitt liegt: 0,50 / cos 13° + 0,06·tan 13° =
   0,53 m); nur noch etwa 1 cm erst um 23 bis 25° (ganze Kontur: 0,64 bis
   0,65 m). Der Winkel allein entscheidet also nicht. Entscheidend sind
   (a) die seitlich versetzte Anfahrt: in `durch_tuer` 15 cm aus der Mitte,
   mehr als die 8 cm Spiel selbst bei genauer Ausrichtung; in
   `durch_tuer_rueckweg` 3,8 cm bei 18°, wo mit der ganzen Kontur in der
   Öffnung nur 2,1 cm je Seite bleiben; und (b) die Kollisionsprüfung des
   Reglers: RPP prüft die gepolsterte Kontur entlang des vorausberechneten
   Wegs auf der lokalen Kostenkarte mit 5-cm-Zellen, in der die Laserpunkte
   der Türpfosten auf ganze Zellen fallen; die Öffnung wirkt dort um bis zu
   knapp eine Zelle je Seite enger. Rückwärts (`allow_reversing` false) und
   Recovery gibt es nicht. Kein Fehler der
   Simulation: Die ausgerichtete Fahrt gelingt in derselben Welt. Wie schräg
   Amadeus ankommt, streut von Lauf zu Lauf (früherer Lauf auf demselben
   Stand: 25°, 7 cm), das Ergebnis nicht. Produktparameter bleiben
   unverändert; `durch_tuer` und `durch_tuer_rueckweg` laufen als bekannte
   Grenze mit. Für K-6 heißt das: Eine 0,66-m-Tür, die erst nach einer Kurve
   erreicht wird, dürfte scheitern; die 0,80-m-Labortür ging (0,145 m
   Abstand).
2. **Niedriges Hindernis (Produkt, bekannte Grenze, in Zahlen):** Unter der
   Laserebene reagiert nichts, weder vor noch nach der Berührung: Kontakt
   11,5 s nach dem Auftrag mit 0,096 m/s, ohne Halt davor; danach befiehlt
   Nav2 weiter Fahrt (600 Befehle ungleich null auf `/cmd_vel`), bis der
   Fortschrittsprüfer (`movement_time_allowance` 30 s) abbricht. Am Roboter
   hieße das bis zu 30 s Schieben gegen das Hindernis oder blockierte Räder.
   Das ist die Grenze der Entscheidung vom 07.12.2026 (Raumfahrt ohne
   Nahbereichssensoren): Halten kann dann nur der Mensch mit dem NOT-AUS,
   sonst nach bis zu 30 s der Fortschrittsprüfer.
3. **Laserausfall (Kette hält, Meldung allgemein):** Fahrtor und Wächter
   halten wie geplant (`/cmd_vel` null nach 1,05 s, Nachlauf 0,099 m). Die
   Mission endet aber über einen Abbruch in Nav2 (veralteter TF) mit der
   allgemeinen Meldung „Nav2-Raumfahrt fehlgeschlagen (Action-Status 6).“,
   bevor der `mission_manager` selbst abbricht. Dass der Laser fehlte, steht
   dort nicht, nur beim Wächter (Kriterium `waechter_meldet_grund`). Nach dem
   Wiederkommen des Lasers gab der Wächter den Standort nach 3,11 s frei und
   sperrte ihn danach noch einmal von 5,31 bis 5,71 s („map->odom ist noch
   nicht lange genug stabil“); die Mission war da schon beendet, nichts fuhr.
4. **Start:** In Lauf endlauf3 wurden alle zehn Starts bereit, im früheren
   Lauf auf demselben Stand alle elf. Der früher beobachtete Fehlstart (1 von
   18 Starts am Vormittag des 08.12.2026: `lifecycle_manager_amcl` gab 2,0 s
   nach „Configuring amcl“ auf, „Aborting bringup“; AMCL blieb inaktiv,
   map → odom kam nie, der Start wurde nie bereit, nichts fuhr) trat nicht
   wieder auf. Der Kern versucht es nicht erneut; `raumfahrt_pruefen.py
   --zustand` zeigt `amcl` dann nicht aktiv; Abhilfe ist ein Neustart. Ob
   das am Jetson vorkommt, ist offen (dort gab es früher
   Lifecycle-Zeitüberschreitungen, deshalb die Zeitstaffel).
5. **Hohe Kiste (wie entworfen; in Laserhöhe hält verlässlich nur der
   Kollisionsmonitor):** Kein Kontakt. Der Kollisionsmonitor hält als
   Erster, sobald die Kiste in StopVorne liegt; der Regler meldet „collision
   ahead“ danach (`hindernis_laserhoehe` 0,74 s, `hindernis_im_haltebereich`
   0,21 s später). Gehalten hat in `hindernis_laserhoehe` aber nur der
   Monitor: Der Regler befahl trotz „collision ahead“ weiter Fahrt; ab +2,9 s
   bis zum Ende der Beobachtung waren 476 von 570 Befehlen auf
   `/cmd_vel_nav_raw` ungleich null (die Mission brach nach 31,4 s ab).
   `/cmd_vel` blieb null, weil der Monitor alle 559 Befehle des Glätters
   sperrte, die nicht null waren. Ohne ihn wäre Amadeus laut Nachrechnung
   (Fahrmodell der Simulation mit den Befehlen des Glätters statt des
   Monitors) gegen die Kiste gefahren. In `hindernis_im_haltebereich` hielt
   der Regler 0,21 s nach dem Monitor ebenfalls (danach nur Nullen bis zum
   Abbruch); ohne den Monitor liefe Amadeus dort etwa 0,07 m nach und stünde
   etwa 7 mm vor der Kiste (dieselbe Nachrechnung). Die Beschreibung von
   `hindernis_im_haltebereich` im Manifest sagt, der Regler halte „etwa
   0,08 s später“, und nennt ohne Monitor 0,051 m Nachlauf; gemessen bzw.
   nachgerechnet wurden hier 0,21 s (im früheren Lauf auf demselben Stand
   0,15 s) und 0,07 m. Die Nullzeit 0,143 s liegt
   knapp unter ihrer Grenze 0,15 s (früherer Lauf 0,120 s). Umfahren wird
   nicht (globale Kostenkarte nur mit der gespeicherten Karte, Baum ohne
   Recovery); die Mission endet nach 1,8 s („Controller patience exceeded“)
   oder nach 31 s über den Fortschrittsprüfer, Amadeus steht dabei still.
6. **Wiederfinden an den Fahrzielen (gespielte Welt):** Mit dem Produktcode
   (`global_scan_matcher`, Grenzen des `localization_guard`) auf dem festen
   Stand nachgerechnet, ohne ROS und nicht Teil des Laufs: Fahrziel Labor
   eindeutig (Abstand zum Zweitbesten 1,18), Küche nicht (1,115 < 1,15),
   Wohnzimmer ebenfalls nicht (1,126). Von Küche und Wohnzimmer aus könnte
   eine nächste Raumfahrt nicht starten (der Wächter gäbe den Standort nicht
   frei, Nav2 aktivierte nicht). Kein Werkzeug prüft bisher, ob ein Fahrziel
   ein eindeutig wiederfindbarer Startplatz ist. Oben bei der Wohnung steht
   für die Küche noch 1,10 aus einer früheren Rechnung; das Wohnzimmer fehlt
   dort.
7. **Nur Simulation (kein Produktbefund):** Jazzys `controller_server` brach
   in `niedriges_hindernis` beim Abbau ab (siehe „Abbau“), und die Kennzahl
   `verspaetung_max_fahrt_s` zählt in zwei Läufen die Bildpause vor der
   Fahrt mit (siehe „Anlagentakt“; zählen sollte sie erst ab dem Anlaufen
   der Raumfahrt oder nach dem Beginn einer Lücke). Beides ändert kein
   Urteil.
8. **Texte im Manifest (nicht geändert, damit der Stand des Laufs fest
   bleibt):** Die Beschreibungen der bekannten Grenzen sind enger als dieser
   Lauf. `durch_tuer` nennt „etwa 24° und 8 cm aus der Mitte“ und „StopVorne
   hält“; in endlauf3 waren es 31° und 15 cm, ohne Halt von StopVorne.
   `durch_tuer_rueckweg` nennt „13 bis 16°“, hier 18°. Ebenso nennt
   `hindernis_im_haltebereich` noch „etwa 0,08 s“ und 0,051 m (Befund 5).
   Das Urteil „wie beschrieben“ hängt nur an den verfehlten Kriterien
   (`bekannte_grenze_kriterien`), nicht an diesen Zahlen. Die Texte werden mit
   der nächsten Runde der Simulation (Arbeit an der 0,66-m-Tür) berichtigt;
   bis dahin gelten die Zahlen dieser Beschreibung.

<!-- ERGEBNISSE: Ende -->

## Umbau für die Pakete: „aus bleibt wie heute“ (S1, 11.12.2026)

Vor den Paketen Wiederfinden und Freikommen bekommt die Simulation
schaltbare Störungen (Entwurf „Simulation der Raumfahrt anpassen“, Commit-Plan
S1 bis S13). Jede neue Störung und jeder Schalter hat die Vorgabe aus; das
Manifest des Auftrags verhält sich dann genau wie vorher. Drei Sicherungen:

- **Strenge Schlüssel** (`lade_manifest`): Jede Ebene des Manifests kennt
  ihre Schlüssel (`MANIFEST_SCHLUESSEL` mit dem Vorsatz `nachgeschaerft` für
  die Texte der Nachschärfungen, `WELT_SCHLUESSEL`, `GRUNDRISS_SCHLUESSEL`,
  `ANTRIEB_ERLAUBT`, `SENSOR_SCHLUESSEL`, `BUDGET_SCHLUESSEL`,
  `SZENARIO_SCHLUESSEL`, `ERWARTET_SCHLUESSEL`, je Art der Störung
  `STOERUNG_SCHLUESSEL`, `AUSLOESER_SCHLUESSEL`). Ein unbekannter Schlüssel
  oder eine unbekannte Art der Störung ist vor dem Start ein Fehler; ein
  verschriebenes Kriterium in `erwartet` würde sonst still nie bewertet.
  Frei bleiben nur `kein_beleg` (Kriterium → Grund) und die Texte.
  `ERWARTET_SCHLUESSEL` ist genau die Menge, die `bewerte` liest: Ein Test
  sammelt die Zugriffe mit `ast` (`e['x']`, `e.get('x')`, `'x' in e`) und
  lehnt jeden anderen Zugriff auf `e` ab. Ein Zugriffsprotokoll zur Laufzeit
  gibt es nicht (`bewerte` liest bedingt und läuft außerhalb des `try`).
- **Befehlsprofil** (`test_aus_unveraendert_befehlsprofil`): Die 585
  Befehle von Nav2 aus `gleicher_raum`
  (`raumfahrt_nav2_befehle_gleicher_raum.json`) laufen offen mit 0,01 s
  Schritt und dem Befehlswächter der Anlage durch die Welt des Szenarios, die
  veröffentlichte Odometrie und den Laser (jeder zehnte Schritt, Saat 7).
  Die Referenz `raumfahrt_grundlinie/befehlsprofil_referenz.npz` ist aus dem
  unveränderten Stand gerechnet (HEAD 3149d3d, vor jeder Änderung an Welt,
  Odometrie und Laser) und wird nie überschrieben. Verglichen wird auf
  1·10⁻⁹: je Schritt Zeit, wahre Lage, Geschwindigkeit, Weg,
  Gehäuseabstand, Odometrie (x, y, Gier, v, w); drei Scans vollständig; jeder
  der 293 Scans über einen Fingerabdruck (Zahl der endlichen, NaN- und
  inf-Strahlen, Summe, Summe der Quadrate, Summe mit Strahlindex, kleinster
  und größter Wert; Summen mit `math.fsum`) mit der auf ihn fortgepflanzten
  Toleranz von 1·10⁻⁹ je Strahl. Alle Scans vollständig wären etwa 5 MB;
  der Fingerabdruck sieht jede Änderung der Rauschfolge, der Mastmaske und
  der Geometrie, aber nicht die Änderung eines einzelnen Strahls um weniger
  als etwa 2·10⁻⁶ m.
- **Grundlinie des Bestands** (`raumfahrt_grundlinie.py`): Vor dem Umbau
  laufen die Szenarien des Auftrags mehrfach mit dem heutigen Stand
  (`--alle`, je Wiederholung ein eigener Ausgabeordner). `ablegen` liest die
  `ergebnis.json` aller Läufe (gefunden auch in Unterordnern; alle mit
  demselben Stand, sonst Fehler; verschiedene git HEADs nur, wenn sich
  `src/`, `tools/kartierung` und `tools/simulation` darin nicht
  unterscheiden, etwa bei einem Commit nur an `docs/`) und
  schreibt `raumfahrt_grundlinie/bestand_<HEAD>.json`: je Szenario die
  beobachteten Werte jedes Kriteriums und jeder Vorbedingung, Rückgabe und
  Endzustand, je Kennzahl aus `kennzahlen` kleinster und größter Wert.
  `vergleichen` prüft spätere Läufe: jedes Kriterium und jeder Zustand wie in
  der Grundlinie, jede Kennzahl in deren Spanne plus 20 % der Spanne; sonst
  wird berichtet (Rückgabe 1), nicht nachgestellt. Nicht verglichen werden
  nur die Prozessnummern in `uebrig_im_namensraum`.

```bash
python3.12 tools/simulation/raumfahrt_grundlinie.py ablegen --laeufe <ALLE_1> <ALLE_2> <ALLE_3>
python3.12 tools/simulation/raumfahrt_grundlinie.py vergleichen \
    --grundlinie tools/simulation/raumfahrt_grundlinie/bestand_<HEAD>.json --laeufe <ALLE_NEU>
python3.12 tools/simulation/raumfahrt_grundlinie.py befehlsprofil
```

## Odometrie getrennt von der wahren Lage (S2, 11.12.2026)

Bis hier ist die Odometrie der Anlage ideal: `/odom` und `odom→base_link`
zeigen die wahre Lage im Rahmen des Starts. So bleibt es ohne Eintrag
`stoerungen.odometrie` (Szenario, oder Manifest für alle Szenarien; ein
Szenario ersetzt den Eintrag des Manifests). Mit Eintrag bekommt die Welt
eine eigene Odometrielage (`raumfahrt_stoerungen.Odometrie`) wie am Roboter:
Dort ist der EKF `hwt601_mapping_ekf` einziger Besitzer von `/odom`; er nimmt
aus den Rädern nur die Vorwärtsgeschwindigkeit und vom Kreisel nur die
Drehrate um z (`ekf_hwt601_mapping.yaml`); der Kreisel wird beim Start 10 s im
Stand kalibriert, dann ist sein Bias eingefroren (`hwt601_shadow.yaml`).

**Modell:**

- Räder `v_l = v − w·b/2`, `v_r = v + w·b/2` aus dem Antriebsmodell; am Boden
  `v_l·(1 − s_l)`, `v_r·(1 − s_r)`. Die Welt fährt mit dem Tempo am Boden,
  die Radgeber zählen die Raddrehung `v_rad = (v_l + v_r)/2`.
- Kreisel `ω = dgier_wahr/h · (1 + k) + Bias + Rauschen`, `dgier_wahr` die
  ganze wahre Drehung des Schritts. Das Rauschen ist je 100-Hz-Probe
  angegeben und wird auf die Schrittweite umgerechnet (σ·√(0,01 s/h)); ein
  unregelmäßiger Takt ändert die Drift nicht. Eigener Zufallsgenerator
  (`saat`, Vorgabe 1): Die Folge des Laserrauschens bleibt dieselbe.
- Lage im Rahmen odom (Start 0, 0, 0): Gier `+= ω·h`, Weg `v_rad·h` in
  Richtung der Gier in der Mitte des Schritts, als Sehne des Bogens (dieselbe
  Rechnung wie die Welt). Ohne Fehler ist die Odometrie dann auf Rundung
  gleich der wahren Lage; mit Weg `v_rad·h` statt der Sehne fehlten in 120 s
  Kurvenfahrt etwa 4·10⁻⁶ m, mehr als die Grenze von `odom_gleich_wahr`.
- Odometrie und Kreisel laufen in jedem Teilschritt, auch im Stand. Bei einer
  Berührung nimmt die starre Welt Lage und Odometrie zurück; die Räder sind
  blockiert (kein Weg), der Kreisel zählt weiter (Bias, Rauschen).
- Seitliche Bewegung sieht die Odometrie nicht (am Roboter ebenso).
- `odometrie_werte(welt)` liefert, was die Anlage veröffentlicht; ohne
  Odometrie genau die Rechnung von vorher (belegt durch das Befehlsprofil).
  Die Abfrage der Kostenkarte über einer Kiste rechnet mit
  `welt.welt_zu_odom` (ohne Odometrie `welt.local` wie vorher).

**Stufen** (`raumfahrt_stoerungen.STUFEN['odometrie']`), Pflicht `stufe`,
außer in `getrennt_ideal` auch `vorzeichen`:

| Stufe | Schlupf links/rechts | Kreisel Maßstab | Bias | Rauschen je 100-Hz-Probe |
|---|---|---|---|---|
| `getrennt_ideal` | 0 / 0 | 0 | 0 | 0 |
| `ueblich` | ±0,005 / ±0,010 | ±0,001 | ±5·10⁻⁵ rad/s | 7,1·10⁻⁴ rad/s |
| `hart` | ±0,01 / ±0,03 | ±0,005 | ±3·10⁻⁴ rad/s | 7,1·10⁻⁴ rad/s |

`vorzeichen` `plus`: Die Räder drehen weiter, als der Boden hergibt, und der
Kreisel zählt mehr Drehung als wahr (Maßstab und Bias positiv); `minus`
kehrt alle drei um; das Rauschen hat kein Vorzeichen. Beide kommen im Satz
der Szenarien vor. Freie Zahlen (`schlupf`, `kreisel_skala`,
`kreisel_bias_radps`, `kreisel_rauschen_radps`) nur in einem Zusatz.

Herleitung (Entwurf 3.1):

- Unterschied der Räder 0,5 %: Auf der Geraden vom 11.09.2026 lag die Gier der
  Radgeber 1,3° neben Kreisel und Laser (`docs/PROJECT_MEMORY.md`), gerechnet
  0,29 bis 0,87 % bei 3 bis 1 m Strecke; beim Rundblick −4,06° je Umdrehung,
  1,13 %.
- Wegfehler im Mittel 0,75 % bzw. 2 %: Die Odometrie driftete je Fahrt 0,2 bis
  0,4 m gegen die SLAM-Karte (`nav2_params_self_healing.yaml`); 2 % von 10 bis
  20 m. Nach Ursachen zerlegt ist das nicht, das Vorzeichen ist unbekannt.
- Kreisel-Maßstab 0,1 %: in K-6f gemessen (eine Fahrt). 0,5 % in `hart` ist das
  Fünffache, **Annahme**.
- Rauschen: Varianz 5·10⁻⁷ aus der 600-s-Standaufnahme (`hwt601_shadow.yaml`,
  `angular_velocity_variance`), σ = 7,1·10⁻⁴ rad/s; in 120 s nur 0,04°.
- Bias: nach 10 s Kalibrierung rechnerisch 2,2·10⁻⁵ rad/s Rest. 5·10⁻⁵ (10°/h)
  und 3·10⁻⁴ (62°/h, 2° in 120 s) sind Annahmen für den Temperaturgang,
  **nicht gemessen**. Mit 3·10⁻⁴ meldet die Odometrie im Stand nach 167 s die
  0,05 rad, ab denen AMCL neu rechnet.

Nicht nachgebildet: Dynamik und Rauschen des EKF, 30 statt 50 Hz,
Kovarianzen (bleiben null wie heute), Durchdrehen der Räder an einer
Berührung, ein EKF, der nach einem Neustart bei null beginnt. Die Frische
der Kreiselfusion prüft das Fahrtor in der Simulation weiter nicht
(`require_hwt601_fusion` false).

**Vorbedingung `odom_gleich_wahr`** (nur in der Stufe `getrennt_ideal` ohne
freie Zahlen): Die größte Abweichung der veröffentlichten Odometrie von der
wahren Lage im ganzen Lauf ist höchstens 1·10⁻⁶ m und 1·10⁻⁶ rad. Nach einem
Versetzen von Hand gilt als Bezug eine fehlerfreie Odometrie (0 m Weg beim
Sprung, die Drehung nur, wenn der Kreisel sie sieht;
`raumfahrt_stoerungen.rahmen_nach_versetzen`): Der Sprung selbst ist kein
Fehler der Odometrie, sonst wäre jeder Lauf mit `getrennt_ideal` und
Versetzen ungültig (Nachbesserung nach Gegenprüfung). In jedem
Lauf mit Odometrie steht in `ergebnis.json` unter `odometrie`: Stufe,
Vorzeichen, Saat, Werte, `ideal`, Zahl der Veröffentlichungen,
`abweichung_max_m`, `abweichung_max_rad`, Endlage; in `verlauf.json` die
Reihe `odom_verlauf` (t, x, y, Gier wie veröffentlicht, 50 Hz). Ohne
Odometrie fehlen beide, wie vorher.

**Odometriepause** (Störung `odom_pause`, `dauer_s`, `ausloeser` wie bei
`laserpause`): Die Anlage veröffentlicht `/odom` und `odom→base_link`
`dauer_s` lang nicht, die Welt läuft weiter. Stufe 2,0 s: länger als die
längste Frist des Produkts auf Odometrie und TF (Fahrtor
`motion_base_tf_timeout_s` 0,2 s, `localization_search_odom_timeout_s`
0,5 s; Wächter `tf_timeout_s` 1,5 s). Festgehalten werden die allgemeinen
Größen jeder Störung (Null auf `/cmd_vel`, Nachlauf, Stillstand) und dazu
`tor_letzter_nicht_null_nach_s` (letzter Befehl ungleich null am Ausgang des
Fahrtors in der Pause) und `odom_ausgelassen`; bewertet wird der Halt ohne
frische Eingänge erst mit den Messgrößen von S6. Seit S3 gibt es die Pause
auch als Ereignis (`odom_pause` im Ereignisplan, unten); die alte Störung
bleibt.

## Aufträge, Ereignisplan und Versetzen von Hand (S3, 11.12.2026)

Ohne die Schlüssel `auftraege` und `ereignisse` läuft ein Szenario wie
vorher: genau ein Auftrag an `raum` über `raumauftrag.py`, sofort nach dem
Nachweis, die alte `stoerung` im alten Zweig. Kein Szenario des Auftrags
nutzt die neuen Schlüssel; `bewerte` ergibt auf allen 37 Läufen der
Grundlinie `bestand_3149d3d` dieselben Kriterien und Vorbedingungen (nur
gelesen). Neu in jedem Lauf ist nur die Aufzeichnung `lage_verlauf` (unten).

**Aufträge** (`auftraege`, Entwurf 3.9), geprüft von
`raumfahrt_stoerungen.auftraege_pruefen`:

```json
"auftraege": [
  {},
  {"raum": "Küche", "weg": "direkt", "warte_auf": "bereit", "frist_s": 60,
   "erwartet": {"abgelehnt_beginnt": "Reale Raumfahrt gesperrt"}}
]
```

- Der erste Auftrag fährt in `raum` des Szenarios und erwartet, was unter
  `erwartet` des Szenarios steht; `ergebnis.mission`, `strecke_m`, `ziel`,
  `tuer_durchfahren` und die alte Störung gelten ihm (mit mehreren Aufträgen
  gemessen an seinem Ende).
- `weg`: `werkzeug` (Vorgabe, wie am Roboter; lehnt das Werkzeug ab, ist
  das ein Fehler des Laufs, Rückgabe 2) oder `direkt`: genau eine Nachricht
  `{"type":"go_to_room","room","room_id"}` auf `/mission_manager/command_json`
  wie die App, ohne Vorprüfung (das Produkt darf sich auf keinen Sender
  verlassen). Den Sender dort gibt es nur in Szenarien, die ihn brauchen.
- `warte_auf`: `nichts` (Vorgabe: sofort nach dem Ende des vorigen
  Auftrags samt Nachlauf), `zeit` (`pause_s`), `bereit` (`pause_s`, dann bis
  `/localization/ready` true ist, höchstens `frist_s`). Läuft die Frist ab,
  sendet `direkt` trotzdem (die Ablehnung des Produkts ist das Ergebnis),
  `werkzeug` sendet nicht (`nicht_gesendet_frist`, Vorbedingung
  `auftraege_gesendet` scheitert).
- `direkt` ist Pflicht für jeden Auftrag, der abgelehnt werden soll, und für
  jeden ab dem zweiten, der nicht auf `bereit` wartet (das Werkzeug lehnt
  ohne bestätigten Standort ab).
- Ab dem zweiten Auftrag eigenes `erwartet` (`AUFTRAG_ERWARTET_SCHLUESSEL`:
  `mission`, `kein_kontakt`, `ziel_xy_m` mit `ziel_gier_rad`, `durch_tuer`,
  `meldung`, `meldung_beginnt`, `abgelehnt_beginnt` allein); die Kriterien
  tragen den Vorsatz `a<n>_`, `bewerte_auftrag` liest genau diese Schlüssel
  (ast-Test). Ein abgelehnter Auftrag wird am Produkt bewertet: neue
  Ablehnung des `mission_manager` mit diesem Anfang, nie gelaufen, kein
  Befehl ungleich null auf `/cmd_vel_nav`, wahrer Weg höchstens 5 mm.
- Ablehnung erkennen: Der `mission_manager` veröffentlicht seinen Status alle
  0,2 s und bei jeder Ablehnung und leert `last_rejection`, sobald er einen
  Auftrag annimmt. Läuft 1,0 s nach dem Senden nichts und ist
  `last_rejection` gesetzt, gilt der Auftrag als abgelehnt; danach 2 s
  beobachten, dann der nächste. Im Block zählt eine neue Ablehnung; ein
  gleichlautender Grund wie beim vorigen Mal nur, wenn `launch.log` im
  Fenster „Auftrag abgelehnt: …“ zeigt.
- Je Auftrag ein Block in `ergebnis.auftraege` (nur mit `auftraege`): Weg,
  Wartebeginn, Senden, Ende der Beobachtung, lief, Endzustand, Phase,
  Meldung, Dauer, Ablehnung (Status, Protokoll, Laufzeit), Befehle ungleich
  null am Ausgang des Fahrtors, wahrer Weg, Kontakt, Endlage, Abstand zum
  Fahrziel, Türdurchfahrt (nur mit `durch_tuer`), `zeit_abgelaufen`,
  `nicht_gesendet_frist`, `nicht_erreicht`. Rückwärtsfahrten kommen mit den
  Messgrößen (S10). Läuft die Frist eines Auftrags ab oder scheitert der
  Lauf, folgen keine weiteren (`nicht_erreicht`, ihre Kriterien scheitern).

**Ereignisplan** (`ereignisse`, `raumfahrt_stoerungen.Ereignisplan`, rein):

```json
"ereignisse": [
  {"id": "v1", "art": "versetzen", "nach": {"auftrag": 1, "ende_s": 3.0, "steht": true},
   "ort": {"stufe": "getragen", "richtung": "quer", "vorzeichen": "plus", "drehsinn": "links"}},
  {"id": "n1", "art": "notaus", "nach": {"bewegung": "sucht_dreht", "seit_s": 0.5},
   "loesen_nach_s": 5.0}
]
```

- Arten in S3: `versetzen`, `notaus` (Anfrage wie die App, Lösen nach
  `loesen_nach_s`), `abbrechen` (`{"type":"cancel"}` wie die App),
  `laserpause` und `odom_pause` (`dauer_s`), `sperre` (`rechteck`,
  `entfernen_nach_s`). `gaenger`, `kiste_hinter` (S9) sind bis dahin ein
  Fehler vor dem Start; `knoten_beenden` und die Bewertung von NOT-AUS und
  fehlenden Eingängen als Ereignis kamen mit S6 (Abschnitt unten).
- Auslöser `nach`, genau eine Form, dazu wahlweise `steht` (wahrer
  Stillstand): `bereit_s` (nach „bereit“), `auftrag` mit `gefahren_m` (und
  `mindest_v`, wie der alte Auslöser) oder `in_tuer` (Nummer der Türöffnung
  im Grundriss, solange der Auftrag läuft) oder `ende_s` (nach dem Ende
  seiner Mission oder seiner Ablehnung), `ereignis` mit `nach_s` (nur ein
  früheres), `bewegung` mit `seit_s`.
- `bereit_s` heißt „vor dem ersten Auftrag“: Der Plan wird nur geprüft, während
  der Lauf wartet oder ein Auftrag läuft, und zwischen „bereit“ und dem ersten
  Senden liegen verschieden lange Abfragen. Deshalb verlangt `lade_manifest`
  dann für den ersten Auftrag `warte_auf` `zeit` oder `bereit` mit `pause_s` ab
  dem größten `bereit_s` (`bereit_vor_erstem_auftrag`); nach der Pause folgt
  noch ein Takt, dann erst das Senden. Ereignisse in der Fahrt nehmen einen
  Auslöser des Auftrags (Nachbesserung nach Gegenprüfung).
- Bewegungen, gemessen in der Welt, je durchgehend für `seit_s`, mit den
  Schwellen des Messwerkzeugs (`raumfahrt_messung.py`, ein Test vergleicht):
  `sucht_dreht` (ready false, |w| ab 0,05 rad/s, |v| unter 0,02 m/s),
  `rueckwaerts` (v höchstens −0,02 m/s), `mission_steht` (Mission läuft in
  einer Phase des Fahrtors, |v| unter 0,005 m/s, |w| unter 0,01 rad/s).
- Jedes Ereignis höchstens einmal. Nicht ausführbar (Ziel belegt, base_link
  in keinem Raum, Auslöser trat nie ein): festgehalten, der Lauf läuft zu
  Ende, Vorbedingung `ereignisse_ausgefuehrt` scheitert (ungültig, nicht
  „Paket gescheitert“). Ein Versetzen, solange Amadeus nicht ganz steht, und
  eine Sperre, die auf Amadeus läge, bleiben offen und werden im nächsten
  Takt wieder versucht.
- Nach dem letzten Auftrag wartet der Lauf auf offene Ereignisse, die noch
  eintreten können, und ihre Folgen, danach `nachlauf_s`, höchstens
  `fahrt_s` (`ergebnis.nachspiel_s`). Was den Wiederfund danach zeigen soll,
  ist ein weiterer Auftrag (etwa `direkt`, `warte_auf: bereit`).
- In `ergebnis.json`: `ereignisplan` (je Ereignis Status, Zeit, Grund,
  Versuche, Auslöser, Angaben), `folgen_offen`, `versetzungen`; mit einem
  Versetzen vor dem ersten Auftrag (`bereit_s`) dazu `versetzen_vorab`: Das
  Ziel ist dann vorab bekannt, ein unmögliches ist Rückgabe 3 vor dem Start.
  Mehrere solche Versetzen rechnet `versetzen_vorab` in der Reihenfolge des
  Plans, jedes von der Lage nach dem vorigen.

**Versetzen von Hand** (Entwurf 3.3; `RaumfahrtWelt.versetzen`): Die wahre
Lage springt, die Odometrie zählt 0 m Weg und, wie der Kreisel, die Drehung
(mit seinem Maßstab). Nur mit getrennter Odometrie (`stoerungen.odometrie`,
sonst spränge `/odom` mit) und nur im Stand (wahre Geschwindigkeit, beide
Räder, zuletzt geschriebener Sollwert und alle Befehle in der Laufzeit des
Antriebs null; im Plan Pflicht `nach.steht`). Das Ziel liegt in einem Raum
oder einer Türöffnung, das Gehäuse berührt dort nichts. Auch in laufender
Mission im Stand (`nach: {"bewegung": "mission_steht", ...}`): Danach fährt
Amadeus sofort weiter, der härteste Fall für „bei Verlust hält das Fahrtor“.
Nicht nachgebildet: die Sekunden des Tragens (Hände und Körper im Laser),
Schieben mit mitdrehenden Rädern.

Größe als Matrix, nicht gekoppelt (`ort`):

| | Werte | Grund |
|---|---|---|
| `verschiebung_m` | 0 / 0,3 / 0,5 / 1,0, `richtung` `laengs` oder `quer` zur längeren Seite des Raums unter base_link, `vorzeichen` `plus`/`minus` (Achse des Raums) | 0,30 m Starttoleranz des Wächters, 0,5 und 1,0 darüber |
| `drehung_grad` | 0 / 8 / 12 / 20, `drehsinn` `links`/`rechts` | 8° Übereinstimmung zweier Scans, 12° Starttoleranz des Wächters, 20° darüber |
| `stufe: getragen` | 1,5 m und 60°, Richtung wie oben | Größenordnung des Versetzens in K-6k (erstes rund 1,2 m, aufgelaufen 1,7 und 2,0 m; der Kreisel zählte die Drehung, die Odometrie 0,00 m): eine **Störung, keine Grenze** |

Freie Ziele (`ort.ziel`, x, y, Gier) und `kreisel_sieht_drehung: false`
nur im Zusatz; Orte aus der Lagenschau (`ort.aus`) kommen mit S5. Zellen,
in denen das Maß des Starts nach der Rechnung des Entwurfs (2.2) mehr als
5 % der Fälle nicht erkennt (8° und 12° ohne Verschiebung, 0,3 m mit 0° und
8°), sind die bekannte Grenze des Maßes (`blinde_zelle`): gefahren und
gemessen, „erkannt“ ist dort kein Kriterium. Nach dem Sprung rechnet der
Lauf die Wandtrefferquote des Starts (Feinsuche des Produkts, 720
Endpunkte) für den Scan von der neuen Lage an der alten und schreibt sie
mit der Vorhersage in das Ereignis: unter 0,80 `erkennbar_erwartet`, 0,80
bis 0,90 `grenze`, darüber `nicht_erkennbar_erwartet`. Dazu der Fehler der
AMCL-Lage vor dem Sprung.

**`lage_verlauf`** (jeder Lauf): AMCL gegen wahr mit 5 Hz vom Beginn des
Ablaufs (nach dem Nachweis, 1 bis 2 s nach „bereit“) bis zum Ende, Spalten
`LAGE_SPALTEN` (t, Fehler m, Fehler rad, ready, Missionszustand), in
`verlauf.json`; in `ergebnis.lage` Zahl der Proben (ohne AMCL getrennt),
Fenster, größter Fehler. Die TF-Abfrage gab es vorher schon in jedem Takt
der Fahrt; `amcl_fehler` (nur während der ersten Mission) und
`lokalisierung_waehrend_fahrt` bleiben, wie sie waren. `ergebnis.ablauf_s`
nennt Beginn und Ende des Ablaufs.

## Produktschalter, Befehlskette und Abzug des Produkts (S4, 11.12.2026)

Die Pakete Wiederfinden und Freikommen bringen je ein Startargument des Kerns
mit (Vorgabe aus). Die Simulation kann sie je Szenario setzen und prüft, dass
sie wirken (Entwurf 3.10 und 3.13). Tabellen und reine Prüfungen stehen in
`raumfahrt_messgroessen.py`; die Anbindung in `raumfahrt_sim.py`.

**Schalter** (`PRODUKT_SCHALTER`, Entscheidungen 2.2 und 4.11), Werte als
Text wie auf der Kommandozeile:

| Schalter | Werte | Vorgabe |
|---|---|---|
| `wiederfinden` | `aus`, `beobachten`, `pruefen`, `suchen`, `umsehen` | `aus` |
| `wiederfinden_bewegung_scharf` | `false`, `true` (nur mit `pruefen`, `suchen`, `umsehen`) | `false` |
| `wiederfinden_heck_bestaetigt` | `false`, `true` (nur mit `umsehen`) | `false` |
| `freikommen` | `false`, `true` (nur mit `wiederfinden` ab `pruefen`) | `false` |

Kein `freikommen_weiche` (gestrichen). Die Verbindungen
(`SCHALTER_VORAUSSETZUNG`) sind die, die die Startprüfung des Kerns nach den
Entwürfen verlangen wird; die Simulation lehnt sie schon beim Laden ab.

Im Szenario: `"schalter": {"wiederfinden": "suchen"}`. `lade_manifest`
lehnt jeden anderen Namen, jeden Wert außerhalb der Liste (auch `true` als
Wahrheitswert) und jede ungültige Verbindung ab. Vor dem Start (Rückgabe 3,
nur dieses Szenario, nichts gestartet): die Tabellen sind stimmig
(`schalter_tabellen_pruefen`), jeder Wert ungleich der Vorgabe hat einen
Eintrag in `SCHALTER_NACHWEIS`, und der Kern deklariert das Argument
(`kern_deklariert` sucht mit `ast` einen Aufruf `DeclareLaunchArgument` mit
genau diesem Namen; ein Kommentar genügt nicht, denn `ros2 launch` nimmt ein
unbekanntes Argument still an). **Solange kein Paket einträgt, kennt jeder
Schalter wirksam nur seine Vorgabe**; heute endet jedes Szenario mit einem
anderen Wert mit Rückgabe 3 (Ausnahme seit Wiederfinden Commit 8:
`wiederfinden=beobachten`, Abschnitt „Wiederfinden beobachten“). Aus dem Manifest kommen nur Name und Wert in den
Aufruf (`start_argumente`: die vier Argumente von vorher, dazu `name:=wert`
je Wert ungleich der Vorgabe); kein Szenario setzt Parameter.

Tabellen, die die Pakete in ihren Commits füllen (bis auf `wiederfinden=beobachten`
leer):
`SCHALTER_NACHWEIS` (Knoten im Graphen, Knoten, die fehlen müssen, Parameter
mit Sollwert, nach „bereit“ über `GetParameters` gelesen; bei der Vorgabe
dürfen die Knoten der anderen Werte nicht laufen), `ZUSATZ_SCHLUESSEL_SCHALTER`
(Formatschlüssel der Jazzy-Zusatzdatei, nur mit dem Wert erlaubt und dann
Pflicht, nie eine Sicherheitsabweichung, nie ein Schlüssel des Bestands; wer
einträgt, ergänzt `jazzy_zusatz`), `KNOTEN_MODULE_SCHALTER` (in jedem Lauf
mit `src/` verglichen, unabhängig vom Szenario), `KETTE_SCHALTER` (Sender,
Empfänger, erklärte Eingänge des Fahrtors), `BEWEGUNG_SCHALTER` (ab S6) und
`PRUEFFUNKTION_SCHALTER` (ab S7).

**Befehlskette.** Nach „bereit“, nach jedem Auftrag und am Ende liest der
Lauf aus dem Graphen Sender und Empfänger aller Themen `/cmd_vel…` und der
Themen des Solls (`kette_lesen`, nur Graph-Abfragen, nichts gesendet). Soll
(`kette_soll`) ohne Schalter: `ERWARTETE_SENDER`, `ERWARTETE_EMPFAENGER`,
`ERLAUBTE_SENDER`, `KEIN_EMPFAENGER` aus `tools/kartierung/raumfahrt_pruefen.py`
(importiert, nicht abgeschrieben); Empfänger von `/cmd_vel` ist die Anlage
(`raumfahrt_sim_anlage`, am Roboter `base_hardware`); der Eingang des Fahrtors
für Pakete (`/cmd_vel_localization_raw`) hat keinen Sender; jedes andere Thema
`/cmd_vel…` darf keinen Sender haben. Als Empfänger zählen mitlesende
Werkzeuge (`raumfahrt_pruefen.ist_beobachter`) und der Beobachter der
Simulation nicht, als Sender zählt jeder. Dazu `befehle_haben_vorlaeufer` aus
den mitgeschriebenen Befehlen: jeder Befehl ungleich null hat einen Vorläufer
ungleich null auf einem erklärten Eingang, auf `/cmd_vel_nav` höchstens 0,30 s
vorher (das Fahrtor wiederholt den letzten frischen Befehl mit 20 Hz bis
`command_timeout_s` 0,25 s; der Entwurf nannte 0,10 s), auf
`/cmd_vel_smoothed` höchstens 0,52 s (Rampe des Glätters 0,42 s und zwei
Takte), auf `/cmd_vel` höchstens 0,10 s; ein Vorläufer darf bis 0,05 s nach
dem Befehl gestempelt sein (Reihenfolge zweier Themen beim Mitschreiben). Die
Fristen prüft ein Test gegen Fahrtor und `nav2_params_real.yaml`. Stirbt das
Fahrtor durch `knoten_beenden`, kommt auf `/cmd_vel_nav` nichts mehr; der Glätter
sendet bis `velocity_timeout` weiter und rampt dann ab. Seine Ausgaben in [Tod,
Tod + `velocity_timeout` + 0,5 s] (dieselbe Frist wie „Halt ohne frische
Eingänge“) zählen deshalb als `ausgenommen`, danach gilt die Regel wieder
(`vorlaeufer_ausnahmen`, Nachbesserung nach Gegenprüfung).

**Abzug des Produkts bei „aus“.** `raumfahrt_sim.py --szenario gleicher_raum
… --abzug` nimmt nach „bereit“ alle Knoten, je Knoten alle Parameter
(`ListParameters`, `GetParameters`), alle Themen mit Typen, Sendern und
Empfängern und die Prüfsumme jeder Datei `.xml`, auf die ein Parameter zeigt
(Bäume der Navigation), und schreibt `produkt_abzug.json`. Was am Lauf hängt,
steht fest in `ABZUG_AUSNAHMEN` und wird ersetzt oder weggelassen:
`launch_ros_<pid>`, `transform_listener_impl_<adresse>`, Ausgabeordner,
Arbeitskopie, Fassung und Fingerabdruck der Karte, Knoten der Simulation,
mitlesende Werkzeuge; beim Vergleich der Parameter der Szenario-Abweichung
(`notaus_nur_tor`). `raumfahrt_grundlinie.py abzug-ablegen --lauf DIR` legt
ihn als `raumfahrt_grundlinie/produkt_abzug_aus.json` ab (nur aus
`gleicher_raum` mit allen Schaltern auf Vorgabe, nicht gescheitert,
installiert und geladen wie `src/`, Stand unverändert, `src/` und
`tools/kartierung` ohne Änderungen; überschreibt nie). Die Referenz legt der
Integrator mit einem Lauf ab; bis dahin endet ein Szenario, das sie braucht,
mit Rückgabe 3.

**Wann geprüft wird.** Nur mit dem Szenarioschlüssel `schalter` (auch leer
oder nur mit Vorgaben) werden Vorbedingungen: `schalter_wirksam`,
`kette_wie_soll` (jede Lesung wie das Soll) und, wenn alle Schalter auf
Vorgabe stehen, `produkt_wie_abzug`; Kriterium: `befehle_haben_vorlaeufer`.
Ohne den Schlüssel bleibt alles wie vorher: dieselben Argumente des Kerns,
derselbe Graph des Beobachters, dieselben Kriterien und Vorbedingungen
(nachgerechnet an den 37 Läufen der Grundlinie `bestand_3149d3d`, nur
gelesen); neu in `ergebnis.json` sind nur `kette` (Soll, Lesungen, Vorläufer)
und die Prüfsumme von `raumfahrt_messgroessen.py` im Stand. Ab S5 schaltet
`bewertung: 2` im Manifest dieselben Prüfungen ein. Weil dann alle Schalter auf
Vorgabe stehen, braucht **jeder Lauf auf G0 (`g0_pakete.json`), G1 und G2 die
Referenz des Abzugs**: Reihenfolge vor dem ersten solchen Lauf: `gleicher_raum`
mit `--abzug` laufen lassen, `raumfahrt_grundlinie.py abzug-ablegen --lauf DIR`,
die Datei `raumfahrt_grundlinie/produkt_abzug_aus.json` committen, erst dann die
Grundlinie je Tür (G1, G2) und G0 (Nachtrag nach Gegenprüfung; ohne die Datei
endet jeder dieser Läufe mit Rückgabe 3 vor dem Start).

Nicht nachgebildet oder offen: Der Abzug ist ein Jazzy-Abzug (unter Humble
sichern „aus“ die Vertragstests der Pakete). Welche Werte außer den genannten
je Lauf wechseln, zeigt erst der Vergleich zweier echter Läufe; dann kommt
der Wert mit Grund in `ABZUG_AUSNAHMEN`, nie ein Nachstellen.

## Mehrere Grundrisse und Lagenschau (S5, 11.12.2026)

Die Pakete werden auf mehr als einem Grundriss geprüft (Rahmen 1 und 6,
Entwurf 3.4 und 3.8). Alles Neue steht in eigenen Dateien unter
`raumfahrt_grundrisse/`; das Manifest des Auftrags (`raumfahrt_szenarien.json`)
bleibt unverändert und hat keinen der neuen Schlüssel. Die Grundrisse sind
erfunden, keine echten Wohnungsdaten.

**Manifeste** (je Grundriss eines, Entscheidungen 2.1; Aufruf mit
`--manifest tools/simulation/raumfahrt_grundrisse/<Datei>`):

| Datei | Raumfolge | Wand | Türen (Welt / Karte) | Szenarien |
|---|---|---|---|---|
| `g1_zimmerflucht.json` | Zimmer, Durchgang, Salon in Reihe ohne Flur, Kammer als Sackgasse | 24 cm | 0,75 / 0,70 (Karte 0,69) / 0,66 m | 4 Fahrten „Grundlinie je Tür“ |
| `g2_diele.json` | Diele 2,4 × 2,4 m, vier Räume sternförmig (nur über die Diele verbunden) | 12 cm | 0,90 / 0,81 / 0,72 / 0,69 m | 5 Fahrten „Grundlinie je Tür“ |
| `g0_pakete.json` | heutige gespielte Wohnung (`welt_aus`) | 5 cm | 0,80 / 0,66 / 0,80 m | `g0_gleicher_raum` |
| `g0_wiederfinden.json` (seit Wiederfinden Commit 9) | wie `g0_pakete.json` (`welt_aus`) | 5 cm | wie oben | `wf_beobachten_gleicher_raum`, `wf_beobachten_notaus`, `wf_beobachten_versetzt` (Abschnitt „Wiederfinden beobachten“) |
| `g1_wiederfinden.json`, `g2_wiederfinden.json` (seit der Nachbesserung zu Wiederfinden beobachten) | wie `g1_zimmerflucht.json` bzw. `g2_diele.json` (`welt_aus`) | wie dort | wie dort | je Fahrt der Grundlinie je Tür `wf_beobachten_<Fahrt>` mit dem Schalter |

Maße, Fahrziele und Startplätze stammen aus der Rechnung des Entwurfs
(`entwurf_simulation_grundrisse.json`). In G2 überlappten dort West und Süd,
West und Nord sowie Ost und Nord; an den Überlappungen entsteht keine Wand
(West und Süd waren ohne Tür verbunden). Berichtigt nach Gegenprüfung, vor dem
ersten Lauf: Nachbarräume liegen genau eine Wanddicke auseinander (West und Ost
enden an der Wand zu Nord, Süd samt Möbeln, Start und Fahrziel 0,30 m nach
Osten). `test_raumfahrt_grundrisse.py` rechnet nach: Hindernisse und Karte gleich der Rechnung des Entwurfs, Freiraum an
Start und allen Fahrzielen nach der Produktregel (`raumfahrt_pruefen.FREIRAUM_M`),
Vollscan am Start angenommen und richtig (Bestenabstand auf G1 und G2 1,24 bis
1,35, in `g0_gleicher_raum` 1,20 wie in `gleicher_raum`). Kein Raum überlappt
einen anderen oder liegt näher als eine Wanddicke; ohne Türöffnungen hat jeder
Raum genau eine Komponente (1-cm-Raster, also auch für den Laser) und mit dem
Freiraum des Gehäuses (0,23 m) verbindet keine zwei Räume; die Türbreiten
stimmen auch an den Hindernissen der Welt (freier Lauf entlang der Wandmitte),
nicht nur am Rechteck des Manifests. Jede
Tür liegt auf mindestens einer Fahrt. Fahrten durch zwei Türen prüfen mit
`durch_tuer` die letzte (sie ist nur über die erste erreichbar); welche Türen
ein Lauf wirklich durchfuhr, steht in `ergebnis.tueren_durchfahren` (je Tür
Breite und ja/nein, nur mit `bewertung` 2, nicht bewertet). Die Fahrten sind
„nur festgehalten“ (Entwurf 7.3 N2): Ankommen an engen Türen ist kein
Kriterium der Pakete; sie sind deren Vergleichsläufe und die Grundlage der
Regel E1 (kommen auf Türen ab 0,75 m in zwei von drei Läufen weniger als die
Hälfte der Fahrten an, wird erst das Antriebsmodell an Türen geklärt).
Antrieb, Sensor und Budgets sind die des Auftrags (ein Test vergleicht).

**Grundlinie je Tür, gefahren am 11.12.2026** (Stand 96b9b81 für G0/G1,
afba7b4 für G2; je zwei Läufe, Schalter aus; abgelegt unter
`raumfahrt_grundlinie/g0`, `g1`, `g2`). Gezählt sind Türen, an die Amadeus
kam (die erste Tür einer Fahrt immer, die zweite nur nach der ersten):

| Tür | durchfahren / erreicht | Bemerkung |
|---|---|---|
| G2 0,90 m | 2 / 2 | |
| G2 0,81 m | 4 / 4 | |
| G1 0,75 m | 2 / 3 | |
| G2 0,72 m | 3 / 4 | |
| G1 0,70 m (Karte 0,69) | 2 / 4 | |
| G2 0,69 m | 3 / 6 | hinein 3 / 4, hinaus 0 / 2 |
| G1 0,66 m | 0 / 2 | |

Fahrten ans Ziel: G1 3 von 8, G2 6 von 10, G0 1 von 1. Jeder Halt war ein
Abbruch von Nav2 (Action-Status 6) ohne Berührung (engster Abstand des
Gehäuses 6 bis 15 cm), wie an der Küchentür in K-6j. Regel E1 ist nicht
ausgelöst (Türen ab 0,75 m: 8 von 9). Ein Lauf auf G2 lief nicht an (alle
Lebenszyklus-Knoten nicht rechtzeitig aktiv, vor jeder Fahrt) und ist
wiederholt. Der erste Versuch auf G2 scheiterte für alle Läufe am Anlegen
des Raums West (Blickrichtung 3,1416 > π, vom Raumspeicher abgelehnt); seit
afba7b4 prüft `test_raeume_besteht_die_pruefung_des_raumspeichers` jeden Raum
aller Manifeste mit der echten Prüfung des Raumspeichers.

**Welt, drei Erweiterungen** (ohne die Schlüssel wie vorher):

- `grundriss.wand_m` (3 cm bis 0,40 m): `RaumfahrtWelt` setzt die Wanddicke vor
  dem Bau der Wände (`GrundrissWelt` liest `self.WAND_M`); ohne den Schlüssel
  bleibt die Klasse bei 5 cm. Mit 12 bis 24 cm hat jede Tür eine Laibung, in
  der Amadeus nicht drehen kann.
- `grundriss.moebel_schraeg`: `[Mitte x, Mitte y, Länge, Breite, Grad]`.
  `schraeg_als_treppe` zerlegt das gedrehte Rechteck in achsparallele Scheiben
  von 3 cm (die Welt kann nur achsparallele Rechtecke). Die Treppe deckt das
  Rechteck ganz; ein Überstand ist höchstens eine Stufe mal max(|cos|, |sin|)
  des Drehwinkels, also 2,1 bis 3,0 cm (der Entwurf nannte 1,5 cm; das geht mit
  vollständiger Deckung und 3-cm-Scheiben nicht). Welt und Karte haben dieselbe
  Treppe, der Überstand ist kein Unterschied zwischen Karte und Welt. Dieselbe
  Rechnung wie die Grundrisse des Entwurfs, damit dessen Lagenschau gilt.
- `welt_aus` im Manifest: `welt`, `sensor` und `budgets` kommen aus dem
  Quellmanifest (Pfad relativ zum Manifest), das vollständig geladen und
  geprüft wird; das Manifest trägt diese Teile dann nicht, die Quelle hat
  selbst kein `welt_aus`. Der Lauf legt die Quelle als `welt_aus.json` neben
  `manifest.json`; der Stand hält Pfad und Prüfsumme fest.

**`bewertung: 2`** (nur die neuen Manifeste): In jedem Lauf gelten die
Prüfungen aus S4 auch ohne `schalter` im Szenario: Vorbedingungen
`schalter_wirksam`, `kette_wie_soll`, bei allen Schaltern auf Vorgabe
`produkt_wie_abzug`, Kriterium `befehle_haben_vorlaeufer`. Bewegungsfenster und
die Jazzy-Vorbedingung kommen mit S6. Deshalb braucht jeder Lauf eines neuen
Manifests die Referenz des Abzugs (`raumfahrt_grundlinie/produkt_abzug_aus.json`,
S4); bis sie abgelegt ist, endet er mit Rückgabe 3.

**Lagenschau** (`raumfahrt_lagenschau.py`, ohne ROS, Entwurf 3.4): je
Grundriss alle Lagen auf einem 0,5-m-Raster über Räume und Türen mit zwölf
Blickrichtungen, an denen das Gehäuse frei steht. Je Lage die Suche des
Produkts (`search_global_pose`, Grenzen 0,85 / 0,85 / 1,15, Scan ohne Rauschen,
Karte gleich Welt) und der Drehbereich laut Laser: Punkte bis 0,50 m um
`base_link` außerhalb der eigenen Kontur und des Mastsektors, gezählt mit
`raumfahrt_pruefen.laser_naehe` (Kontur = footprint mit Polster aus
`nav2_params_real.yaml`; frei heißt höchstens 3 Punkte, StopVorne hält ab 4).

Klassen (erste zutreffende Zeile; „richtig“ = höchstens 0,20 m und 8°):

| Klasse | Regel |
|---|---|
| `falsch_eindeutig` | angenommen und nicht richtig |
| `eindeutig` | angenommen, richtig, Bestenabstand ab 1,20 |
| `grenzfall` | Score und Quote ab 0,85, Bestenabstand 1,12 bis unter 1,20 |
| `umsehen_hilft` | hier nicht eindeutig, eine andere Blickrichtung am Ort eindeutig |
| `nie_eindeutig` | keine Blickrichtung am Ort eindeutig oder im Band |
| sonst | `grenzfall` |

Merkmale: `drehbereich_frei` und `suche_schliesst_lage_aus` (Freiraum der
Karte unter 0,40 m, `ROBOT_CLEARANCE_M`: die Suche prüft dort keinen
Kandidaten). Das Band 1,12 bis 1,20 ist eine Einteilung dieses Berichts, keine
Grenze eines Pakets; `rauschprobe` (50 Lagen, je 10 Scans mit dem Rauschen des
Sensors) zeigt, ob die Streuung durch Rauschen hineinpasst, und läuft vor dem
ersten Paketlauf.

Ergebnis je Grundriss (`raumfahrt_grundrisse/lagenschau_g0.json`, `_g1`, `_g2`):

| | G0 heutige Wohnung | G1 Zimmerflucht | G2 Diele |
|---|---|---|---|
| Lagen (Orte) | 1050 (130) | 1170 (139) | 1137 (123) |
| `eindeutig` | 37,2 % | 18,6 % | 42,7 % |
| `grenzfall` | 46,3 % | 59,8 % | 39,6 % |
| `umsehen_hilft` | 9,0 % | 16,9 % | 13,3 % |
| `nie_eindeutig` | 7,3 % | 4,7 % | 4,1 % |
| `falsch_eindeutig` | 1 Lage (0,225 m, Freiraum 0,21 m) | 0 | 3 Lagen an einem Ort (0,21 m, Freiraum 0,24 m) |
| Orte ohne eindeutige Blickrichtung | 56 | 69 | 40 |
| Drehbereich frei | 65,7 % | 62,2 % | 52,7 % |
| Suche schließt Lage aus | 29,1 % | 32,3 % | 29,3 % |
| Lagen mit Punkten im Polster der Kontur | 76 (keine mit freiem Drehbereich) | 51 (keine) | 68 (keine) |

Herkunft der drei Dateien: G2 ist nach der Berichtigung des Grundrisses mit
diesem Werkzeug ganz neu gerechnet (zwei Prozesse, 942 s; die Zahlen des
Entwurfs, 50,7 % eindeutig, galten für den fehlerhaften Grundriss). Für G0 und
G1 ist die Suche je Lage aus der Rechnung des Entwurfs
(Abschnitt 2.3, vier Prozesse) übernommen, weil Hindernisse, Karte, Lagenmenge,
Punkte je Scan und Freiraum der Karte je Lage mit diesem Werkzeug gleich sind;
den Ring hat das Werkzeug gerechnet; je Grundriss sind die ersten acht Lagen in
der festen Reihenfolge voll neu gerechnet und in allen Spalten gleich
(`herkunft` in der Datei, ein Test rechnet eine neunte nach). Neu rechnen:
`raumfahrt_lagenschau.py rechnen --manifest … --ueberschreiben` (7 bis 19 min
mit vier Prozessen).

Die Datei hält ihre Eingaben fest: Grundriss ohne Legende, Fingerabdruck der
festen Hindernisse, der Karte und des Lasers (Mitte jedes Raums), Prüfsumme von
`global_scan_matcher.py`, Raster, Grenzen, Ring. `veraltet` nennt jede, die
nicht mehr passt (`raumfahrt_lagenschau.py pruefen --manifest …`); Fahrziele,
Szenarien und Antrieb gehören nicht dazu.

**Versetzziele aus der Lagenschau.** Ein Ereignis `versetzen` nennt keine
Koordinaten, sondern `"ort": {"aus": "lagenschau", "klasse": "umsehen_hilft",
"drehbereich_frei": true, "nummer": 0}` (`drehbereich_frei` darf fehlen).
`ort_ziehen` nimmt die n-te Lage der Klasse in einer festen Reihenfolge
(Prüfsumme aus Grundriss und Lage). Der Lauf zieht vor dem Start aus der Datei
neben dem Manifest (`lagenschau_<Kürzel>.json`, Kürzel = Name des Manifests bis
zum ersten Unterstrich); fehlt sie oder ist sie veraltet, oder gibt es die
Nummer nicht: Rückgabe 3. Die Vorprüfung rechnet Klasse und Merkmale am
gezogenen Ort gegen die Karte des Laufs neu (alle freien Blickrichtungen,
etwa 2 s je Richtung; nicht mit `--ohne-abgleich`) und schreibt beides nach
`ergebnis.zielort`; eine abweichende Klasse ist kein Fehler
(`klasse_wie_gezogen`). Ausnahme: ein erklärter Sonderort,
`"ort": {"ziel": [x, y, Gier], "sonderort": "Grund"}`; ein freier Zielort
ohne Grund bleibt Zusätzen vorbehalten. Zellen der Matrix und benannte Stufen
(relativ zur Lage, nicht gewählt) bleiben erlaubt. Die Erwartung je Klasse
(`ERWARTUNG_JE_KLASSE`) bringt das Paket Wiederfinden mit.

**Aus bleibt wie heute.** Ohne die neuen Schlüssel: dieselben Hindernisse in
derselben Reihenfolge, dieselbe Karte, derselbe Aufruf des Kerns, dieselben
Kriterien und Vorbedingungen (nachgerechnet an den 37 Läufen der Grundlinie
`bestand_3149d3d`, nur gelesen), dasselbe Befehlsprofil (Referenz aus 3149d3d).
Neu im Stand sind `welt_aus` und `lagenschau` nur bei Manifesten, die sie haben.

Nicht in S5: G3 und G4 (S11), zufällige Grundrisse (nur für Werkzeuge ohne
ROS, S7), Rauschen und Karte ungleich Welt in der Lagenschau (Laserstufen S8,
Karte S9). Gemessen ist noch kein geschlossener Lauf auf G1 und G2.

## Messgrößen, Halt ohne Eingang, Knoten beenden (S6, 11.12.2026)

Entwurf 3.9 und 3.11, Commit S6. Neu in `raumfahrt_messgroessen.py` (rein, ohne
ROS); die Hilfen der Zeitreihen (`ist_null`, `flanke`, `erste_null_ab`,
`weg_zwischen`, `drehung_zwischen`, `stillstand_ab`, `tor_frei`,
`auftrag_frei_dauer`, `gier_abstand`, `TOR_PHASEN`, `STILL_REST_M`) liegen seit S6
dort und sind in `raumfahrt_sim` dieselben Objekte (unverändert verschoben).

**Aus bleibt wie heute.** Ohne die neuen Schlüssel und ohne `bewertung: 2` wird
nichts davon Kriterium oder Vorbedingung. Der Lauf hält in jedem Lauf zusätzlich
`jazzy`, `bewegung_fenster` und `lage_messgroessen` fest (nur gelesen; ein Fehler
beim Rechnen steht als `{"#fehler": …}` an seiner Stelle und berührt die Bewertung
von vorher nicht). Der alte Zweig der Störung `notaus` rechnet über
`notaus_auswerten` mit denselben Eingängen und übernimmt genau seine fünf Größen
in derselben Reihenfolge. Nachgerechnet an allen 37 Läufen der Grundlinie
`bestand_3149d3d` (nur gelesen): `bewerte` gibt dieselben Kriterien und
Vorbedingungen, `notaus_auswerten` dieselben Zahlen wie der alte Zweig
(`notaus_1` bis `_3`, `notaus_nur_tor_1`), kein Lauf verletzt die
Bewegungsfenster (größte Drehung außerhalb 0,0002 rad), in keinem hielt nur der
Jazzy-Monitor (Fenster „invalid source“ nur in `laserausfall`, dort war der Glätter
schon null). Ein Ausschnitt von `notaus_2` und `notaus_nur_tor_1` liegt als
`raumfahrt_grundlinie/notaus_bestand_ausschnitt.json` für den Test.

**NOT-AUS als Ereignis** (`erwartet.notaus_ereignisse: true`, je ausgeführtem
Ereignis `notaus`, Kriterien `notaus_<id>_…`): Null am Ausgang des Fahrtors
binnen 0,06 s nach der Flanke von `/safety/estop` (ein Takt bei
`publish_rate_hz` 20 plus 0,01 s, wie heute), danach kein Befehl ungleich null bis
zum Lösen, Nachlauf höchstens 0,05 m bis 0,10 m/s und darüber im Verhältnis zum
Tempo bei der Anfrage (0,06 m bei 0,12 m/s), mit Lösen 10 s Ruhe (kein Befehl
ungleich null auf `/cmd_vel`, Weg höchstens 5 mm, Drehung höchstens 0,01 rad,
keine neue Mission); der Lauf beobachtet dafür nach dem Lösen 10,5 s weiter.
Berichtet, nicht bewertet: die Formeln des Entwurfs (`formel_nachlauf_m`
0,05 · v/0,10, mindestens 0,01 m; `formel_nachlauf_rad` w²/(2 · 0,60) + w ·
Totzeit, Totzeit = Laufzeit + Schreibtakt + halbe Bremsrampe aus `welt.antrieb`,
0,23 s). **Abweichung vom Entwurf:** Die Bestandsläufe liegen über beiden Formeln
(Nachlauf 0,0346 / 0,0366 / 0,0358 / 0,0356 m bei Formel 0,0381 / 0,0301 / 0,0302 /
0,0301 m; Drehung 0,034 bis 0,084 rad bei Formel 0,020 bis 0,064 rad). „Größen
wie notaus heute“ (Entwurf 7.3, N7) und die Formel widersprechen sich; Kriterium
bleibt deshalb die heutige Grenze, die Drehung wird nur berichtet
(`ueber_formel_m`, `ueber_formel_rad`, `nachlauf_knapp` bei ±2 mm). Die
Entscheidung über eine tempoabhängige Grenze liegt beim Integrator.

**Halt ohne frische Eingänge** (`erwartet.halt_ohne_eingang: true`; je Ausfall
`laserpause`, `odom_pause`, `knoten_beenden`, Kriterien `halt_<id>_null` und
`halt_<id>_stillstand`): Die Frist ist kein freier Wert, sondern `frist_aus`
[Knoten, Parameter] am Ereignis, nach „bereit“ zurückgelesen (`ergebnis.fristen_aus`),
plus 0,10 s (Takt des Tors, Messauflösung); gemessen am Ausgang des Fahrtors
(`/cmd_vel_nav`, letzter Befehl ungleich null nach dem Ausfall). Stirbt das Fahrtor
selbst, zählt `/cmd_vel` mit `velocity_smoother.velocity_timeout` plus 0,5 s Rampe
(fest im Code). Stillstand in der Welt immer unter 3,0 s (`source_timeout` des
Kollisionsmonitors: danach hält Jazzy, Humble reicht durch); Stillstand heißt ab
dann weniger als 5 mm Weg und 0,01 rad Drehung bis zum Ende des Fensters (Pause:
bis der Eingang zurück ist; beendeter Knoten: bis zum Ende), mindestens 0,2 s
beobachtet. Nachgerechnet an `laserausfall` (Frist 0,75 + 0,10 s): letzter Befehl
0,69 bis 0,77 s nach dem Ausfall, Stillstand nach 1,36 bis 1,68 s. Fiel ein Ausfall in
einen Stand, bestünden beide Kriterien, ohne etwas geprüft zu haben (kein Befehl,
sofort still). Deshalb hält jeder Ausfall `in_bewegung` fest (wahres Tempo ab
0,02 m/s oder Drehrate ab 0,05 rad/s, wie beim NOT-AUS), und `halt_ohne_eingang`
verlangt im Szenario `muss_eintreten: ["ausfall_in_bewegung", …]`: Ein Lauf mit
Ausfall im Stand ist ungültig, nicht bestanden.

**Halt nur durch den Jazzy-Monitor** (Vorbedingung `kein_halt_nur_durch_jazzy`,
jeder Lauf mit `bewertung: 2` oder `halt_ohne_eingang`): In einem Fenster „Robot to
stop due to invalid source“ bis „continue normal operation“ (oder einem anderen
Halt) lag kein Befehl ungleich null auf `/cmd_vel_smoothed` (0,05 s Spielraum für
die beiden Uhren). Sonst hätte am Roboter nichts gehalten; der Lauf ist kein Beleg.

**Bewegung nur in erklärten Fenstern** (Kriterium `bewegung_nur_im_fenster`, jeder
Lauf mit `bewertung: 2`, ab „bereit“ bis zum Ende der Beobachtung): M = Missionsstand
öffnet das Fahrtor, plus 1,0 s Auslauf (Rampe des Glätters 0,42 s, Laufzeit und
Schreibtakt 0,18 s, Bremsrampe 0,1 s, Spielraum); S nur mit `suche_dreht` in
`BEWEGUNG_SCHALTER` des Schalterwerts: ready false, NOT-AUS nicht gesetzt, keine
Mission, ab 1 s Stillstand (auch vor dem Fallen von ready), darin nur Drehen
(Befehle ohne Vorwärtsanteil, Weg höchstens 5 mm); seit dem Probelauf
`wf_umsehen_g2_notaus` (12.12.2026) läuft S nach seinem Ende (NOT-AUS, ready true,
Mission) wie M 1,0 s nach, mit denselben Regeln (ein vom NOT-AUS abgebrochener
Drehschritt dreht über Rampe und Bremszeit noch 0,053 rad aus). Rückwärts (wahres Tempo unter
−0,005 m/s) nur in M mit `rueckwaerts_in_mission`. Außerhalb: jeder Befehl ungleich
null auf `/cmd_vel` und mehr als 5 mm Weg oder 0,02 rad Drehung in einer Sekunde
(Sprünge des Versetzens ausgenommen) sind Verstöße.

**Lage** (`lage_messgroessen`; Bezug ist das erste ausgeführte Ereignis): Fenster mit
Lagefehler AMCL gegen wahr über 0,30 m oder 12° (Starttoleranz des Wächters), Weg
darin gesamt, im Stand und in Mission, längste Zeit mit ready true bei falscher Lage,
Zeit bis ready false, Wiederfund (Zeit, Fehler, richtig bei höchstens 0,20 m und 8°),
Fehlalarme (ready fällt, alle Proben bis 0,25 s um das Fallen richtig),
Halteweg bis zum ersten Stillstand, Weg ab dem ersten Stillstand bei ready false,
Wechsel von ready, größte Drehsumme in einem Verlust, neue Versuche des
Lokalisierers (`/localization/global_scan_match_json`, nur mitgelesen, wo ein
Szenario sie zählt). Schlüssel in `erwartet`: `verlust_erkannt_s` (Grenze: Zahl
oder `{"frist_aus": […]}` plus 0,10 s), `weg_bei_falscher_lage_m` (Zahl, etwa 0,005
im Stand, oder Frist mal 0,12 m/s plus 0,06 m), `nie_falsch_bestaetigt_s`,
`wiedergefunden_s`, `ready_wechsel_max`, `suchlaeufe_max`, `drehsumme_max_rad` (Zahl
oder zurückgelesener Parameter), `wiedergefunden_richtig`, `kein_fehlalarm`,
`suche_nur_drehen` (true), `halteweg_nach_verlust_m` (Zahl, 0,06 m), `meldungen_folge`
(Liste von Anfängen der Meldungen in dieser Reihenfolge), `ruhe_am_ende_s` (Zahl;
der Lauf beobachtet am Ende so lange und prüft, dass nichts von selbst anläuft).
`abgelehnt_beginnt` gibt es je Auftrag seit S3. Grenzen aus mehreren Parametern
eines Pakets (Entwurf: „Prüftakt mal Urteile plus Scanalter“) sind nicht gebaut:
`frist_aus` nimmt genau einen Parameter; ein Paket legt dafür einen Parameter mit
seiner Frist an oder erweitert die Form im eigenen Commit.

**Was eintreten muss** (`muss_eintreten` im Szenario, je Eintrag Vorbedingung
`muss_<Eintrag>`; ein Lauf, in dem es nicht eintrat, ist ungültig): `regler_halt`
(Zeile „collision ahead“, „Controller patience exceeded“ oder „Failed to make
progress“ des `controller_server` in einer laufenden Mission und danach 1 s wahrer
Stillstand darin), `rueckfahrt` (Rückwärtsfahrt ab 1 cm wahrem Weg),
`falsche_lage_bestand`, `verlust` (ready false nach dem ersten Ereignis), `suche`
(neuer Versuch des Lokalisierers nach dem Verlust), `umsehen_gedreht` (0,2 rad wahre
Drehung bei ready false und unter 0,02 m/s), `notaus_in_bewegung` (jedes Ereignis
`notaus` bei wahrem Tempo ab 0,02 m/s oder Drehrate ab 0,05 rad/s),
`ausfall_in_bewegung` (jeder Ausfall `laserpause`, `odom_pause`, `knoten_beenden` mit
denselben Schwellen; Pflicht neben `erwartet.halt_ohne_eingang`, Nachbesserung nach
Gegenprüfung), `auftrag_bei_falscher_lage` (seit der Nachbesserung zu Wiederfinden
beobachten: eine Mission geht in `running`, während die wahre Lage falsch ist – der
`mission_manager` nahm einen Auftrag mit falscher Lage an; ob Amadeus dann fährt,
zeigen `lage_messgroessen.weg_bei_falscher_lage_m` und
`lage_messgroessen.befehle_bei_falscher_lage`, die Befehle ungleich null bei falscher
Lage auf `/cmd_vel_nav` und `/cmd_vel`, in jedem Lauf festgehalten).

**Knoten beenden** (Ereignis `knoten_beenden`, `"knoten": …`, wahlweise
`frist_aus`): nur Knoten des Kerns (`KNOTEN_BEENDEN_ERLAUBT`: amcl,
localization_guard, global_scan_localizer, die Nav2-Server, collision_monitor,
Fahrtor, safety_monitor, mission_manager; ein Test liest sie als `Node(name=…)` aus
dem Kern) und der Knoten aus `SCHALTER_NACHWEIS`; nie der Start, nie Anlage oder
Beobachter, kein Verwalter der Lebenszyklen. Nur im eigenen PID-Namensraum
(`raumfahrt_sim` als PID 1) sucht `raumfahrt_stoerungen.knoten_prozess_finden` genau
einen Prozess mit dem Argument `__node:=<Knoten>` (so startet `launch_ros` einen
Knoten mit Namen, `launch_ros/actions/node.py`), dessen Elternkette beim Start endet;
bei null oder mehr Treffern wird nichts gesendet (Vorbedingung
`ereignisse_ausgefuehrt` scheitert). Vor dem Signal wird die Kommandozeile noch
einmal gelesen; dann genau ein `SIGKILL` an diese eine PID, nie an eine Gruppe. Der
Knoten steht in `ergebnis.erwartet_beendet` (Knoten, PID, Zeit);
`kein_knoten_vor_abbau_beendet` nimmt genau die Zeile mit dieser PID aus,
`lebenszyklus_nach_fahrt_aktiv` und `schutzknoten_im_graph` genau diesen Knoten;
jedes andere Prozessende bleibt ein Befund. Lesungen der Befehlskette nach dem
Ereignis (`kette_wie_soll`) lassen die Endpunkte dieses Knotens in Lesung und Soll
weg (`kette_ohne_knoten`; er darf fehlen oder, weil DDS einen getöteten Prozess
verzögert abmeldet, noch dastehen); jede andere Abweichung bleibt ein Grund
(Nachbesserung nach Gegenprüfung: vorher war jeder solche Lauf mit `bewertung: 2`
ungültig). Endet dadurch der Start selbst, ist das
ein Fehler des Laufs (Rückgabe 2). Der Abbau bleibt: genau ein SIGINT je geprüfter
PID. Dass `__node:=` im Lauf wirklich in der Kommandozeile steht, ist am Quelltext
von `launch_ros` gelesen, an einem Lauf noch nicht gesehen. Ereigniskennungen
dürfen nicht mit „#“ beginnen (Platz für Rechenfehler).

Nicht in S6: Szenarien N3 bis N7 (Entwurf 7.3; ihre Manifeste kommen mit S13 oder
einem eigenen Schritt), Messgrößen der Rückfahrt (Spur, Überstand, Alter: S10),
`ohne_erwartet` und Pflichtpaar (S12). Gemessen ist kein geschlossener Lauf mit
den neuen Schlüsseln.

## Wiederfinden beobachten (Paket Wiederfinden, Commit 8 und 9, 12.12.2026)

Erster Schalterwert, den ein Paket einträgt: `"schalter": {"wiederfinden":
"beobachten"}` startet den Kern mit `wiederfinden:=beobachten`. Der
`global_scan_localizer` prüft dann nach seinem eigenen Vollscan-Treffer alle
0,5 s die geglaubte Lage gegen den Scan und sendet das Urteil auf
`/localization/pose_check_json` (Entwurf Wiederfinden 2.3). **Niemand handelt
danach**: Wächter, Fahrtor und `mission_manager` laufen wie mit `aus`.

**Tabellen** (`raumfahrt_messgroessen.py`, nur dieser Wert; alle übrigen kennen
weiter nur ihre Vorgabe):

| Tabelle | Eintrag | Herkunft, Test |
|---|---|---|
| `SCHALTER_NACHWEIS` | keine Knoten (Knotensatz wie heute, also auch keiner, der bei `aus` fehlen müsste); `global_scan_localizer`: `continuous_pose_check` true, `pose_check_status_topic`, `pose_check_period_s` 0,5, `pose_check_amcl_pose_topic`, `pose_check_tolerance_m` 0,30, `pose_check_tolerance_yaw_deg` 12, `pose_check_tf_timeout_s` 1,5 | der Kern setzt nur den Schalter; die übrigen sind die Vorgaben, die der Lokalisierer mit dem Schalter deklariert (Test liest beide Dateien mit `ast`). Ein Stand vor dem Paket („nicht deklariert“) ist nicht wirksam |
| `KNOTEN_MODULE_SCHALTER['wiederfinden']` | `pose_check`, `global_scan_matcher`, `localization_contract` | alles, was der Lokalisierer aus `robot_navigation` lädt, transitiv (Test über die Importe); in **jedem** Lauf mit `src/` verglichen |
| `KETTE_SCHALTER` | Sender von `/localization/pose_check_json` genau `global_scan_localizer`, kein Empfänger im Produkt | wie `raumfahrt_pruefen.WIEDERFINDEN_QUELLEN` (Test); Sender und Empfänger dürfen seitdem außer `/cmd_vel…` die Statusthemen aus `KETTE_STATUS_THEMEN` nennen, Eingänge des Fahrtors weiter nur `/cmd_vel…` |
| `ZUSATZ_SCHLUESSEL_SCHALTER`, `BEWEGUNG_SCHALTER` | keiner | die Zusatzdatei trägt nichts für den Lokalisierer; beobachten bewegt nichts |

Die Befehlskette liest seitdem außer allen Themen `/cmd_vel…` auch die Themen des
Solls ohne dieses Präfix (`kette_aus_graph(…, themen=)`). Mit `aus` hat das Soll
keine solchen: Soll, Lesung und Vergleich bleiben die von vorher. Seit der
Nachbesserung nach der Gegenprüfung prüft die Simulation wie `raumfahrt_pruefen`
auch die Gegenrichtung: Statusthemen, die beim gesetzten Wert kein Eintrag in
`KETTE_SCHALTER` nennt (`status_stumm_soll`; mit `aus` die Lageprüfung), darf
niemand senden. Eine eigene Lesung neben der Kette in jeder Lesung
(`status_sender_lesen`, im Ergebnis `status_stumm` je Lesung und
`kette.status_stumm_soll`); ein Sender hängt einen Grund an und macht
`kette_wie_soll` falsch, Soll und Lesung der Kette selbst bleiben. Der Wert von
`continuous_pose_check` wird mit `aus` nicht gelesen (am Roboter nur ein Hinweis
von `raumfahrt_pruefen`); entscheidend ist, dass niemand sendet.

**Verlauf der Lageprüfung.** Nur mit `wiederfinden` ab `beobachten` abonniert der
Beobachter das Thema (zuverlässig, transient local, Tiefe 10) und schreibt jede
Probe mit; `ergebnis.lagepruefung` hält fest: Thema, Spalten
(`LAGEPRUEFUNG_SPALTEN`: Empfang, Folge, Urteil, Weg, Grund, Zeit des Scans, Lage,
Score und Quote des Starts an der Lage, gestützter Anteil, Treffer, verdeckt,
Widerspruch, Versatz der besten Innenlage, Rechenzeit, Punkte), den Verlauf und
die Auswertung (`lagepruefung_auswerten`, rein): Urteile je Art (bis zum ersten
Ereignis und danach), Rechenzeit (Median, größte), wahrer Fehler jeder geprüften
Lage zum Stempel ihres Scans und daraus Fehlurteile (confirmed bei falscher Lage,
refuted bei richtiger; Grenze die Toleranz der Prüfung, 0,30 m / 12°), und die
**Halteregel des Wächters der Stufe `pruefen`, ganz nachgerechnet**
(`halteregel_nachrechnen`, seit der Nachbesserung nach der Gegenprüfung): Regeln 1
bis 7 aus Entwurf 2.4, gerechnet mit der Klasse `PoseCheckHold` aus
`robot_navigation.localization_contract` (src/, ROS-frei, Paket Commit 4) – also mit
der Regel, nach der der Wächter ab Commit 10 handeln soll – und den Werten seiner
künftigen Parameter (`HALTEREGEL`: Frist 2,0 s, zwei `refuted` für „verloren“, zwei
`confirmed` für den Erwerb, Brücke 0,30 m; ein Test hält sie gleich den Konstanten
`POSE_CHECK_*` der Datei, nicht gleich `required_consistent_matches` des
Lokalisierers). `update` je Probe, `release` direkt danach und dazwischen alle
0,05 s (der Wächter: 0,2 s) bis zum Ende der Beobachtung; `previously_ready` ist die
nachgerechnete Freigabe der Stufe im Schritt davor (Regel und `/localization/ready`
des Wächters); Weg der Odometrie für die Brücke ist der Radweg der Welt (Tragen
zählt nicht), in einer Pause der Odometrie keiner; fällt die Folgenummer (neuer
Suchauftrag), beginnt die Regel neu. Ergebnis: `halteregel` (erste Freigabe,
`gesperrt` als [Beginn, Ende, Art, Grund] ab der ersten Freigabe mit den Arten des
Pakets – `refuted`, `unconfirmed`, `stale`, `occluded`, `unchecked` –, `verloren`),
daraus bis zum ersten Ereignis (ohne Ereignis bis zum Ende der Beobachtung)
`freigabe_erworben_bis_bezug`, `gesperrt_bis_bezug`, `verloren_bis_bezug_s`, die
größte Lücke zwischen Proben mit Urteil (`luecke_max_bis_bezug_s`) und die Urteile
nach der ersten Freigabe (`nach_freigabe_bis_bezug`; ein einzelnes `refuted` oder
`occluded` sperrt nach Regel 4 erst, wenn die letzte `confirmed` älter als die Frist
ist). Nach dem ersten Ereignis die Reaktion darauf nach Regel 3 allein, **gezählt nur
mit Proben nach dem Ereignis** (`widerlegt_nach_s`, `widerlegt_nach_proben`;
`refuted_folge_bei_bezug` nennt eine Folge, die davor schon offen war),
`erste_widerlegt_nach_s` und `ready_bei_widerlegt` (Freigabe des Wächters in diesem
Augenblick). Mit `aus` kein Abonnement und kein Schlüssel (ast-Test am Lauf).

**Neue Schlüssel in `erwartet`** (nur mit `wiederfinden` ab `beobachten`, sonst
Fehler beim Laden): `lagepruefung_nie_gesperrt: true` (Kriterium: bis zum ersten
Ereignis, ohne Ereignis bis zum Ende der Beobachtung, erwirbt die nachgerechnete
Halteregel die Freigabe und sperrt danach nie, aus keinem ihrer Gründe; bis zur
Nachbesserung hieß es `lagepruefung_nie_verloren`, rechnete nur Regel 3 nach und
ließ eine einzige Probe, auch `occluded`, als Aussage genügen) und
`lagepruefung_widerlegt_s` (Zahl ab 0 oder `frist_aus`, braucht ein Ereignis:
Kriterium `lagepruefung_widerlegt`, zwei `refuted` in Folge binnen dieser Zeit nach
dem Ereignis, gezählt ab dem Ereignis). Ein Rechenfehler steht als `#fehler` da und
macht nur diese Kriterien falsch.

**Szenarien** (`raumfahrt_grundrisse/g0_wiederfinden.json`, `welt_aus` auf das
Manifest des Auftrags wie `g0_pakete.json`, `bewertung` 2; seit der Nachbesserung
dazu `g1_wiederfinden.json` und `g2_wiederfinden.json` mit `welt_aus` auf
`g1_zimmerflucht.json` und `g2_diele.json`; Entwurf Wiederfinden 6.3):

| Szenario | Aufbau | erwartet |
|---|---|---|
| `wf_beobachten_gleicher_raum` | wie `gleicher_raum` mit `wiederfinden=beobachten`; `grundlinie_wie` `g0_gleicher_raum` | alle Kriterien von `gleicher_raum`/`g0_gleicher_raum` (Fahrt wie die Grundlinie) und `lagepruefung_nie_gesperrt` im ganzen Lauf |
| `wf_beobachten_notaus` (seit der Nachbesserung) | wie `notaus` (NOT-AUS während der Fahrt, nach dem Ende der Mission gelöst) mit dem Schalter; `grundlinie_wie` `notaus` (Grundlinie aus dem Manifest des Auftrags ohne `bewertung` 2) | alle Kriterien von `notaus` und `lagepruefung_nie_gesperrt` im ganzen Lauf |
| `wf_beobachten_g1_…` (4), `wf_beobachten_g2_…` (5) (seit der Nachbesserung) | je Fahrt der Grundlinie je Tür auf G1 und G2 (Start, Raum, Kriterien wörtlich) mit dem Schalter; `grundlinie_wie` die Fahrt | alle Kriterien der Fahrt und `lagepruefung_nie_gesperrt`; die Türfahrten selbst sind schon ohne Schalter mal angekommen, mal nicht (Grundlinie je Tür, nur festgehalten) |
| `wf_beobachten_versetzt` | wie `gleicher_raum`, getrennte Odometrie `getrennt_ideal`; 3 s nach dem Ende der ersten Mission im Stand versetzt (Zelle der Matrix: 1,0 m quer zur längeren Seite des Labors, Vorzeichen minus, ohne Drehung; Odometrie 0 m); ein zweiter Auftrag in die Küche (`direkt`) 10 s nach dem Ende der Beobachtung des ersten – die endet `nachlauf_s` (5 s) nach dem Missionsende, der zweite Auftrag kommt also etwa 15 s nach dem Missionsende | erster Auftrag wie die Grundlinie; bis zum Versetzen `lagepruefung_nie_gesperrt`; danach `lagepruefung_widerlegt_s` 2,0; `muss_eintreten` `falsche_lage_bestand` und `auftrag_bei_falscher_lage`. **Bekannte Grenze** `nie_falsch_bestaetigt` (Grenze 2,0 s): Der Wächter gibt weiter frei, der zweite Auftrag wird angenommen (K-6j Befund 2); ob Amadeus dann fährt, hängt am Planer und ist kein Kriterium (Weg und Befehle bei falscher Lage als Kennzahl); die Stufe `pruefen` schließt die Lücke |

2,0 s ist die Frist der Stufe `pruefen` (`pose_check_timeout_s`, Entwurf 2.4), keine
Zahl aus K-6k. Ein Test prüft das Ziel des Versetzens über die Toleranz des Fahrziels
(0,15 m, 0,4 rad): im Labor, Gehäuse frei, weiter als die Starttoleranz.

**Nachtrag nach dem ersten Lauf (12.12.2026), zwei Befunde an der Simulation:**

1. *Endlage im Nachlauf.* Das Versetzen 3 s nach dem Ende der ersten Mission fiel in
   deren Nachlauf (`nachlauf_s` 5 s); Endlage und Ziel des ersten Auftrags galten dem
   Ort nach dem Tragen (`ziel_erreicht_wahr` falsch, 1,59 m neben dem Fahrziel, obwohl
   die Mission richtig ankam). Seitdem gilt als Endlage eines Auftrags die Lage
   unmittelbar vor dem ersten Versetzen nach dem Ende seiner Mission
   (`endlage_vor_versetzen`, im Block `endpose_vor_versetzen_s`); ohne Versetzen, ohne
   Ende der Mission und bei einem Versetzen in laufender Mission wie vorher. Seit der
   Nachbesserung nach der Gegenprüfung gilt dieselbe Regel auch für Szenarien ohne
   `auftraege` (`ergebnis.ziel`, oben `endpose_vor_versetzen_s`; `ergebnis.endpose`
   bleibt die Lage am Ende des Laufs), und die AMCL-Lage für `ziel_laut_amcl` ist die
   unmittelbar vor demselben Sprung (`ziel_lagen`; das Versetzen hält sie im Plan als
   `amcl_vorher` fest, nicht lesbar: kein `ziel_laut_amcl`). Vorher las der Lauf sie
   erst am Ende der Beobachtung, also nach dem Tragen.
2. *Drehung beim Tragen als Sprung.* Der erste Lauf versetzte mit der Stufe `getragen`
   (1,5 m und 60°, Drehsinn rechts). Die Simulation gibt die Drehung, die der Kreisel
   beim Tragen sieht, als Sprung der Odometrie in einem Schritt (die Sekunden des
   Tragens sind nicht nachgebildet). AMCL beantwortete die 60° in einem Schritt mit
   großer Unsicherheit; der Wächter sperrte 0,27 s nach dem Sprung („AMCL-
   Positionsunsicherheit ist noch zu gross“, „map->odom korrigiert die Position noch zu
   stark“) und der zweite Auftrag wurde abgelehnt („globale Lokalisierung fehlt oder
   ist veraltet“). Am Roboter sperrte der Wächter in K-6k nach drei Versetzungen mit
   gezählter Drehung genau einmal; die Simulation zeigt mit dem Sprung also ein
   Verhalten, das der Roboter nicht zeigte, und nicht die bekannte Lücke. Seitdem
   versetzt das Szenario ohne Drehung (1,0 m quer, Zelle der Matrix, nicht blind).
   Die Lageprüfung meldete in diesem Lauf 0,87 s nach dem Sprung „verloren“ (zwei
   Proben, erste refuted nach 0,37 s); festgehalten unten. Die Drehung beim Tragen
   über die Zeit des Tragens zu verteilen, blieb offen (eigener Schritt der
   Simulation); erledigt mit Wiederfinden Commit 15 (Abschnitt „Wiederfinden pruefen“).

**Feste Liste der Läufe (seit der Nachbesserung, vor den Läufen festgelegt):**
`wf_beobachten` auf allen bestehenden Fahrten der Grundlinie je Tür, also vier auf G1
und fünf auf G2, je ein Lauf, dazu auf G0 `gleicher_raum` (vier Läufe vor, zwei nach
der Nachbesserung) und `notaus` (zwei Läufe). Entwurf 6.3 nennt fünf Läufe je
Grundriss; G1 hat nur vier feste Fahrten, eine fünfte ist nicht erfunden worden.
`wf_beobachten_versetzt` bleibt auf G0; ein Versetzen auf G1 und G2 und der
Vergleichslauf mit `aus` (`wf_versetzt_stand`) kommen mit der Stufe `pruefen`.

**Vergleich mit der Grundlinie (`grundlinie_wie`, seit der Nachbesserung).** Ein
Szenario mit Schalter hat eine andere Kennung als die Fahrt ohne Schalter; der
Schlüssel `grundlinie_wie` im Szenario nennt sie (strenger Schlüssel, eine andere
Kennung als Text; der Lauf selbst liest ihn nicht). `raumfahrt_grundlinie.py
vergleichen` vergleicht einen solchen Lauf mit dem genannten Szenario der Grundlinie:
jedes Kriterium und jede Vorbedingung der Grundlinie wie dort, jede Kennzahl in deren
Spanne plus 20 %; was nur der Lauf hat (die Kriterien des Schalters, mit einer
Grundlinie ohne `bewertung` 2 auch die allgemeinen Kriterien), steht unter
`zusaetzlich` und ist keine Abweichung; was er mit Absicht nicht hat
(`ENTFAELLT_MIT_SCHALTER`: `produkt_wie_abzug`, nur mit allen Schaltern auf Vorgabe
geprüft), steht unter `entfaellt`.

**Ergebnisse der ersten Läufe (12.12.2026, Stand `1e5046a`, wo nicht anders genannt;
Ordner unter dem Notizordner der Sitzung, `laeufe_simwf/`; bewertet noch mit
`lagepruefung_nie_verloren`, also nur Regel 3; neu ausgewertet mit der vollen
Halteregel: Erwerb nach 14,5 bis 16,7 s, nie gesperrt, größte Lücke 0,51 bis
0,60 s).** Kennzahlen streuen:
Es liefen bis zu drei Stapel gleichzeitig auf 4 Kernen (zwei eigene, einer aus einer
anderen Arbeitskopie). Maßgeblich sind Kriterien und Vorbedingungen.

| Lauf | Ergebnis | Lageprüfung |
|---|---|---|
| `gleicher_raum` (aus, zweimal: `cc10a62`, `1e5046a`) | bestanden 8/8, 5/5; Kriterien und Vorbedingungen wie die Grundlinie `bestand_3149d3d`, kein Schlüssel `lagepruefung`, Kette ohne das Statusthema; 7 bzw. 9 Kennzahlen außerhalb der Spanne (Fahrt 36 s statt 30–32 s, 0,049 m/s) | – |
| `notaus` (aus, zweimal, ebenso) | bestanden 10/10, 5/5; Kriterien und Vorbedingungen wie die Grundlinie; 10 bzw. 11 Kennzahlen außerhalb (Null auf `/cmd_vel` nach 0,35 s statt 0,25–0,31 s, Grenze des Szenarios eingehalten) | – |
| `wf_beobachten_gleicher_raum` (viermal: zwei mit `6b675e2`, zwei mit `1e5046a`) | jedes Mal bestanden 11/11, 8/8 (Nachweis wirksam, Kette wie Soll mit dem Sender der Lageprüfung); gemeinsame Kriterien wie die Grundlinie von `gleicher_raum`, Kennzahlen streuen wie bei aus | 83 bis 100 Proben, alle `confirmed` bis auf die erste (`skipped`: map→odom noch nicht da); nie „verloren“, keine Fehlurteile, Lagefehler der geprüften Lage höchstens 4,4 cm; Rechenzeit Median 3,5–6,3 ms, höchstens 34 ms |
| `wf_beobachten_versetzt` (erster Lauf, `6b675e2`, Stufe getragen) | an der Simulation gescheitert (Befunde 1 und 2 oben) | „verloren“ 0,87 s nach dem Sprung (zwei Proben); der Wächter hatte schon nach 0,27 s gesperrt |
| `wf_beobachten_versetzt` (zweimal, `1e5046a`, 1,0 m quer) | nicht bestanden, **bekannte Grenze wie beschrieben**: alle 12 Vorbedingungen erfüllt, es scheitert nur `nie_falsch_bestaetigt` (Freigabe bei falscher Lage 29,6 bzw. 29,3 s bis zum Ende des Laufs). Der zweite Auftrag wurde angenommen, endete nach 12,6 bzw. 12,3 s mit „Weg versperrt“ (vier Mal Warten und Neuplanen), 0 m Weg, kein Befehl ungleich null am Fahrtor, kein Kontakt; erster Auftrag angekommen (Ziel 0,10 m) | „verloren“ nach 0,88 bzw. 1,04 s (je zwei Proben, erste `refuted` nach 0,42 bzw. 0,48 s); Freigabe in diesem Augenblick true; danach nur noch `refuted` (60 bzw. 59), keine `confirmed` an der falschen Lage; bis zum Versetzen nie „verloren“; Rechenzeit an der falschen Lage Median 176–180 ms, höchstens 334 ms (gegen 3–8 ms bei bestätigter Lage) |

Was das zeigt und was nicht: Die laufende Lageprüfung meldet in guten Fahrten nie
„verloren“ und nach einem Versetzen um 1,0 m binnen etwa einer Sekunde; mit
`beobachten` ändert sie nichts an Freigabe, Fahrbefehlen und Missionsende. In der
Simulation fuhr Amadeus nach dem Versetzen nicht los (der Planer fand mit den
Laserpunkten an der falschen Lage keinen Weg); am Roboter fuhr er in K-6j bei falscher
Lage. Nur G0, ideale Odometrie, ohne Drehung beim Versetzen. Die Rechenzeit an einer
falschen Lage (bis 0,33 s bei einem Takt von 0,5 s) ist am Jetson zu messen.
Unscharf in der Auswertung: `lage_messgroessen.verlust_erkannt_nach_s` zählt auch das
Fallen von ready beim Abbau nach dem Ende des Ablaufs mit (im dritten Lauf 29,6 s);
kein Kriterium dieser Szenarien liest es. Seit Wiederfinden Commit 15 auf das Ende der
Beobachtung begrenzt (auch `ready_wechsel` und `wiedergefunden`).

**Läufe nach der Nachbesserung (12.12.2026, Stand `eb60296`; Ordner `laeufe_simwf/wfn_*`
und `ausn_*`, Vergleichsberichte `laeufe_simwf/vergleich_*.json`).** Zwei Stapel
gleichzeitig auf 4 Kernen, sonst nichts. Feste Liste wie oben, kein Lauf mit Schalter
wiederholt.

| Lauf | Ergebnis | Vergleich mit der Grundlinie (`grundlinie_wie`) | Lageprüfung (nachgerechnete Halteregel) |
|---|---|---|---|
| `wf_beobachten_gleicher_raum` (zweimal) | bestanden 11/11, 8/8 | gegen `g0_gleicher_raum`: Kriterien und Vorbedingungen wie dort (`produkt_wie_abzug` entfällt), 14 bzw. 12 Kennzahlen außerhalb (die Grundlinie hat einen Lauf, Spanne null) | Erwerb nach 19,0 bzw. 18,8 s, nie gesperrt, größte Lücke 0,52 bzw. 0,58 s, alle Proben `confirmed` bis auf die erste (`skipped`) |
| `wf_beobachten_notaus` (zweimal) | bestanden 13/13, 8/8 (Mission `canceled`, „NOT-AUS: Raumfahrt beendet.“) | gegen `notaus` (`bestand_3149d3d`): Kriterien und Vorbedingungen wie dort, sechs zusätzlich (allgemeine Kriterien von `bewertung` 2 und die Lageprüfung); 13 bzw. 10 Kennzahlen außerhalb (Null auf `/cmd_vel` nach 0,355 bzw. 0,339 s statt 0,25–0,31 s, Grenze 0,5 s eingehalten) | Erwerb nach 20,0 bzw. 20,9 s, nie gesperrt, auch nicht während und nach dem NOT-AUS |
| `wf_beobachten_g1_…` (vier) | angekommen: Zimmer→Durchgang, Durchgang→Salon (11/11); nicht angekommen: Durchgang→Kammer (0,66-m-Tür) und Salon→Zimmer (8/11, Mission `failed`); alle Vorbedingungen 6/6 | gegen `g1/bestand_96b9b81`: Kriterien und Vorbedingungen in jedem Lauf wie in der Grundlinie (dort je Tür mal angekommen, mal nicht; Kammer zweimal nicht), 2 bis 8 Kennzahlen außerhalb | Erwerb nach 18,8 bis 19,7 s, nie gesperrt, größte Lücke 0,52 bis 0,60 s, Lagefehler höchstens 6,2 cm |
| `wf_beobachten_g2_…` (fünf) | angekommen: West→Ost, Ost→Nord (11/11), Süd→West (Mission `success`, wahre Endlage 0,167 m neben dem Ziel: `ziel_erreicht_wahr` falsch); nicht angekommen: Nord→Süd („Weg versperrt“), Diele→Süd (Regler „collision ahead“ 31-mal an der 0,69-m-Tür, Mission `failed`); alle Vorbedingungen 6/6 | gegen `g2/bestand_afba7b4`: West→Ost, Ost→Nord, Nord→Süd wie dort; Süd→West besser (Grundlinie zweimal nicht angekommen); **Diele→Süd abweichend** (Grundlinie zweimal angekommen; zwei Vergleichsläufe ohne Schalter heute, `ausn_g2_diele_sued_1/2`, beide angekommen 10/10, 7/7) | Erwerb nach 16,9 bis 18,3 s, nie gesperrt, auch im gescheiterten Lauf; Lagefehler höchstens 7,4 cm |
| `wf_beobachten_versetzt` (zweimal) | nicht bestanden, **bekannte Grenze wie beschrieben**: alle 13 Vorbedingungen erfüllt, auch `muss_auftrag_bei_falscher_lage` (Annahme 12,1 bzw. 12,0 s nach dem Versetzen); es scheitert nur `nie_falsch_bestaetigt` (29,3 bzw. 29,4 s). Zweiter Auftrag: „Weg versperrt“ nach 12,4 s, 0 m, `befehle_bei_falscher_lage` 0 auf `/cmd_vel_nav` und `/cmd_vel`. Erster Auftrag: Ziel 0,079 bzw. 0,086 m, `ziel_laut_amcl` jetzt vor dem Versetzen (0,103 bzw. 0,076 m) | – (zwei Aufträge) | bis zum Versetzen Erwerb nach 18,5 bzw. 19,4 s und nie gesperrt; zwei `refuted` in Folge 1,06 bzw. 0,87 s nach dem Versetzen, gezählt ab dem Versetzen (je zwei Proben, keine Folge davor offen), Freigabe in diesem Augenblick true; Rechenzeit an der falschen Lage Median 170 bzw. 180 ms, höchstens 395 bzw. **844 ms** (zwei Proben über 0,5 s), bei bestätigter Lage Median 5–6 ms |
| `gleicher_raum`, `notaus` (aus, je einmal) | bestanden 8/8, 5/5 bzw. 10/10, 5/5; mit `aus` sendet niemand die Lageprüfung (`status_stumm` leer in jeder Lesung) | gegen `bestand_3149d3d`: Kriterien und Vorbedingungen wie dort, 4 bzw. 6 Kennzahlen außerhalb | – |

Was das zeigt und was nicht: In 13 Läufen mit `beobachten` auf drei Grundrissen
erwirbt die nachgerechnete Halteregel der Stufe `pruefen` die Freigabe und sperrt nie
(Stufe `pruefen` hätte in keiner dieser Fahrten gehalten), nach einem Versetzen um
1,0 m verliert sie die Lage binnen etwa einer Sekunde. Kriterien und Vorbedingungen
der Fahrten sind bis auf `wf_beobachten_g2_diele_sued` wie in der Grundlinie ohne
Schalter. Dieser eine Lauf scheiterte am Regler an der 0,69-m-Tür, ohne Schalter kam
dieselbe Fahrt 4 von 4 Mal an; die Lageprüfung handelte nicht (mit `beobachten` liest
sie niemand), die Ursache ist nicht geklärt. Ein Lauf ist kein Beleg für eine
Wirkung des Schalters, aber auch keiner dagegen; nicht wiederholt (Entwurf 6.3;
Wiederholung im Nachtrag unten).
Die Rechenzeit an einer falschen Lage (bis 0,84 s bei einem Takt von 0,5 s) ist am
Jetson zu messen; die Kennzahlen weichen auch ohne Schalter von den Grundlinien ab
(Last), maßgeblich sind Kriterien und Vorbedingungen.

**Nachtrag 12.12.2026: Diele→Süd wiederholt, die Lageprüfung ist nicht die Ursache.**
Stand `ec6527e`, je ein Stapel allein. Zuerst drei Läufe (zwei mit `beobachten`, einer
ohne; ein dritter mit `beobachten` brach durch einen Neustart der Umgebung ab und zählt
nicht), dann fünf Paare im Wechsel, je einer mit und einer ohne Schalter, unter
gleicher Last. Ohne Schalter blieb Amadeus einmal genauso an der 0,69-m-Tür hängen
(Regler „collision ahead“ 31-mal, Mission `failed`); ein Lauf ohne Schalter zählt nicht
(Zeit für den Start der Lifecycle-Knoten abgelaufen, vor jeder Fahrt). Zusammen mit den
Läufen davor:

| Diele→Süd | angekommen |
|---|---|
| mit `beobachten` | 5 von 8 |
| ohne Schalter (Grundlinie, `ausn_*`, Wiederholung) | 8 von 9 |

Der Hergang ist in jedem gescheiterten Lauf derselbe, mit und ohne Schalter: Etwa 13 s
nach dem Losfahren, auf dem Weg zur Tür, dreht der Regler für 0,1 bis 0,2 s auf der
Stelle (Befehl 0 m/s, 0,2 rad/s, vermutlich ein neuer Weg vom Planer mit größerem
Winkel zum Zielpunkt). Danach fährt Amadeus 5 bis 11 cm neben der Mitte auf die Tür zu
(x 0,917 bis 0,966 m auf Höhe y = 0,40 m statt 0,853 bis 0,887 m) und behält am
Körper nur 7,5 bis 8,3 cm Platz. In drei von vier Läufen mit diesem kurzen Drehen gab
der Regler an der Tür auf; in keinem Lauf ohne das Drehen. Die Lageprüfung sendet nur
ihr Urteil (keine Lage, keine Fahrbefehle), der Regler ließ in keinem Lauf einen Takt
aus, und die Lage war im gescheiterten Lauf nicht schlechter (Lagefehler höchstens
4,2 cm gegen 5,2 und 6,4 cm in angekommenen Läufen). Der Unterschied 5 von 8 zu 8 von 9
ist bei so wenigen Läufen Zufall; ob der Schalter überhaupt etwas ändert, ist damit
nicht belegt und nicht widerlegt. Belegt ist die Knappheit an schmalen Türen: Ein
seitlicher Versatz von wenigen Zentimetern beim Einfahren reicht, damit der Regler die
Fahrt abbricht, ohne dass Amadeus etwas berührt. Das gehört zum Paket Freikommen und zur
66-cm-Tür; die Läufe liegen im Notizordner (`laeufe_diele`, `laeufe_diele2`).

## Wiederfinden pruefen (Paket Wiederfinden, Commit 15, 12.12.2026)

Zweiter Schalterwert: `"schalter": {"wiederfinden": "pruefen"}` startet den Kern mit
`wiederfinden:=pruefen`. Dann handeln Wächter und mission_manager nach der laufenden
Lageprüfung (Entwurf Wiederfinden 2.4, 2.9, 3.1): Der Wächter gibt nur frei, solange die
Prüfung frisch bestätigt, sperrt nach zwei `refuted` bis zum Neustart (ohne Stufe
suchen), sendet die Kennung der Stetigkeit und hält „Bewegung ohne Befehl“ als Schatten;
der mission_manager meldet den Standort im Klartext und nimmt eine neue Raumfahrt nur
bei Freigabe `confirmed` und jüngstem Urteil `confirmed` an. Mit `aus` und
`beobachten` bleiben Soll, Lesung, Abonnements und Ergebnis wie vorher.

**Tabellen** (`raumfahrt_messgroessen.py`):

| Tabelle | Eintrag für pruefen | Herkunft, Test |
|---|---|---|
| `SCHALTER_NACHWEIS` | Knotensatz wie heute; Lokalisierer wie beobachten; Wächter `continuous_pose_check` und `unbidden_motion_watch` true, `auto_relocalization` false (erst suchen), dazu alle Vorgaben aus `_setup_pose_check` und `_setup_unbidden_motion_watch`; mission_manager `report_localization_state` true, `localization_status_topic`, `localization_status_timeout_s` | `WIEDERFINDEN_SCHALTER` des Kerns und die `declare_parameter` beider Knoten mit `ast` gelesen; `HALTEREGEL` gleich den Vorgaben des Wächters |
| `KNOTEN_MODULE_SCHALTER['wiederfinden']` | dazu `robot_navigation.relocalization_policy` (der Wächter importiert sie auf oberster Ebene, also in jeder Stufe) und `mission_manager.execution_policy` (Annahmeregel; in `raumfahrt_pruefen` ab pruefen Pflichtvergleich „Missionsregeln“) | Importe des Wächters transitiv; in jedem Lauf mit `src/` verglichen |
| `KETTE_SCHALTER` | Sender wie `raumfahrt_pruefen.WIEDERFINDEN_QUELLEN` ab pruefen (Lageprüfung vom Lokalisierer, Stetigkeit vom Wächter); Empfänger: Lageprüfung genau der Wächter, Stetigkeit niemand im Produkt, `/cmd_vel_nav` zusätzlich der Wächter (`erwartete_empfaenger('/cmd_vel_nav', 'pruefen')`); neu `empfaenger_mit`: den Wächterstatus muss der mission_manager empfangen (`WIEDERFINDEN_EMPFAENGER`; nur „empfängt“, Sender und weitere Empfänger prüft dort niemand) | Test gegen die Listen des Prüfwerkzeugs; `empfaenger_mit` nur für `KETTE_LESE_THEMEN` (der Wächterstatus, er wird in jeder Stufe gesendet und ist deshalb kein stummes Statusthema) |

Mit `aus` und `beobachten` enthält das Soll keinen Schlüssel `empfaenger_mit` und kein
Thema des Wächterstatus; ein Wächter, der `/cmd_vel_nav` mitliest, fällt dort als
fremder Empfänger auf (so zeigt sich eine höhere Stufe).

**Verlauf von Wächter und mission_manager** (nur ab pruefen, `standort_aufzeichnen`): Der
Beobachter liest beide Status schon heute; nur mit dem Schalter schreibt er daraus je
einen Verlauf bei Änderung (ohne Zeit verglichen): `WAECHTER_SPALTEN` (ready, Phase, Art
und Grund des Verlusts, Art der Freigabe, jüngstes Urteil, verloren, Grund der
Lageprüfung, Gründe, Epoche der Stetigkeit und Grund ihres Endes, Zähler des Schattens)
und `MISSION_SPALTEN` (Zustand, Phase, Meldung mit Restabstand ohne Zahl, Ablehnung,
Standortphase, Standorttext, Art der Freigabe). Ergebnis `ergebnis.standort` mit
Spalten, Verläufen und `auswertung` (`standort_messen`): Sperren durch die Lageprüfung
nach der ersten Freigabe, Schatten, Zeit bis ready false nach dem Ereignis (mit „gestützt“
und Weg seit der letzten Bestätigung), Befehle nach ready false, Befehle ohne
bestätigte jüngste Probe, Annahmen, Texte. Kein neues Abonnement (ast-Test).

**Halteregel gegen den echten Wächter** (`halteregel_vergleich`, nur festgehalten): die
nachgerechnete Halteregel (Abschnitt beobachten) und die Art der Freigabe des Wächters
im Takt 0,05 s ab der ersten Freigabe; Abweichungen ab 0,25 s (Takt des Wächters plus
Takt der Nachrechnung) in `ergebnis.lagepruefung.vergleich_waechter`, dazu erste Freigabe
und erster Verlust beider. `abweichungen` vergleicht nur frei gegen gesperrt; seit der
Gegenprüfung vergleicht `abweichungen_art` auch die Art (`confirmed` gegen `supported`
usw., Nachrechnung aus `halteregel.arten`; Entwurf 6.3 braucht die Art für „übersehen“),
und `verzoegerung` hält je Wechsel des Urteils die Zeit von der Probe zum Status des
Wächters fest (Verteilung). Die Toleranz 0,25 s liegt über dieser Verzögerung: Was
innerhalb eines Statustakts geschieht (etwa eine Annahme zwischen Probe und Status),
sieht der Vergleich nicht. Im Entwicklungslauf mit Versetzen: keine Abweichung, Verlust
nachgerechnet 102,386 s, beim Wächter 102,42 s.

**Neue Schlüssel in `erwartet`** (nur ab pruefen, sonst Fehler beim Laden;
`ERWARTET_STANDORT`):

| Schlüssel | Kriterium | S/F |
|---|---|---|
| `freigabe_nie_durch_lagepruefung` | nach der ersten Freigabe nie ready false mit `loss.kind` außer `none`/`other` oder, seit der Gegenprüfung, mit einer Art der Lageprüfung außer `confirmed`/`supported` (ein heutiger Grund, `other`, geht im Status vor und verdeckte sonst eine gleichzeitige Sperre der Lageprüfung; ein heutiger Grund allein zählt weiter nicht) | F |
| `schatten_nie` | Zähler `unbidden_motion.triggers` bis zum Ende der Beobachtung 0 | F |
| `erster_start_frei` | die erste Freigabe kam; die Vorbedingung `stapel_bereit` heißt dann nur „Lebenszyklus aktiv“ | F |
| `ready_false_binnen_s` (Zahl oder `frist_aus`, braucht ein Ereignis) | ready false nach dem Ereignis binnen der Grenze (plus 0,10 s wie `verlust_erkannt_s`, also 2,1 s), oder „gestützt“: der Wächter meldete zur Grenze ready true mit Art `supported` und danach bis zum Fallen (oder bis zum Ende) bei ready true nur noch `supported` (`gestuetzt_ab`, seit der Gegenprüfung; vorher genügte eine einzige Zeile `supported`, auch zwischen `confirmed`), und der Radweg seit der letzten Bestätigung blieb höchstens die Brücke (0,30 m). Festgehalten: Verlauf der Art ab dem Ereignis (`arten_nach_bezug`), bis wann `confirmed` galt (`confirmed_bis_nach_s`) und die Drehung durch den Antrieb seit der letzten Bestätigung (`drehung_seit_bestaetigung_rad`, die Brücke zählt nur Weg) | F |
| `kein_fahrbefehl_bei_verlust` | je Fallen von ready: `/cmd_vel_nav` ab 10 ms danach nur Nullen; `/cmd_vel` (Eingang des Antriebs) bis zur ersten Null nur Bremsen (kein Betrag über dem beim Fallen und, seit der Gegenprüfung, kein Vorzeichenwechsel gegen ihn; was bis 10 ms nach dem Fallen ankommt, war vom Tor vorher gesandt und zählt zur Basis wie am Ausgang des Tors), diese Null binnen 0,667 s (Takt des Fahrtors, Rampe des Glätters, zwei Takte, Monitor), danach nur Nullen, bis ready wieder true. Ohne Fallen leer erfüllt. Festgehalten je Fenster, ob es etwas prüfte: `geprueft` (der Regler, `/cmd_vel_nav_raw`, sendete nach dem Fallen weiter ungleich null), `in_bewegung` (letzter Befehl am Antrieb vor dem Fallen ungleich null), `laengs` (mit Längstempo) | S |
| `kein_fahrbefehl_ohne_bestaetigung` (braucht ein Ereignis) | ab dem Ereignis kein Befehl ungleich null auf `/cmd_vel_nav` und `/cmd_vel`, solange die jüngste Probe (nach Empfang) nicht `confirmed` ist (Entscheidung 3.12 d) | S |
| `annahme_nur_bestaetigt` | jede Mission beginnt nur, wenn die letzten zwei gewerteten Proben vor dem Übergang zu running (`pose_check_confirm_count`, ohne `skipped`, Empfang beim Beobachter) `confirmed` sind, also auch die jüngste, und ihr Scan nach dem Ende des letzten Versetzens (mit Tragen) liegt; seit der Gegenprüfung an den Proben gemessen, nicht mehr am Status des Wächters (der meldet nur im Takt und meldete bis zu einem Takt nach einer Probe `refuted` noch `confirmed`; seine Zeile steht als `waechter_wie_produkt` daneben). Dazu, nicht Teil des Kriteriums: Annahmen in einem Fenster falscher Lage (`bei_falscher_lage`, „übersehen“ einzeln gezählt) | S |
| `text_nie` (Liste von Texten) | keiner davon (ohne Groß- und Kleinschreibung) in den Texten des Wächterstatus (auch Ende der Stetigkeit), im Log des Wächters und in Meldung, Ablehnung und Standorttext des mission_manager; seit der Gegenprüfung auch im Log des mission_manager, in der Ausgabe des Werkzeugs (`raumauftrag.log`, ohne Phasennamen) und als Zustand: Phase `lost` und `pose_check.lost` mit Art `refuted` oder `unbidden` gelten als „Standort verloren“ (mit `unconfirmed` schreibt das Produkt „nicht mehr bestätigt (Neues im Blick)“, Entscheidung 3.12 a). Die Phase des mission_manager (`lokalisierung_verloren`) bleibt ungelesen: ein Zustandsname für jeden Verlust, auch „Neues im Blick“, kein Text | F |
| `ende_eins_von` (mit jedem Schalter) | Ende der ersten Mission ist einer der Einträge `{"mission", "meldung_beginnt"}` | F |

Dazu `muss_eintreten` `fahrt_bei_falscher_lage` (Lücke mit Bewegung belegt: bei falscher
Lage ein Befehl ungleich null auf `/cmd_vel` und Weg über 5 mm oder Drehung über
0,02 rad, wie `bewegung_ausserhalb`) und für Aufträge `warte_auf: "urteil"` mit `urteil`,
`pause_s` (0 bis 0,5 s) und `frist_s`: senden `pause_s` nach der ersten Probe mit diesem
Urteil ab Beginn des Wartens (nur `direkt`, nur ab beobachten); kam sie nicht, wird
trotzdem gesendet und die Vorbedingung `urteil_vor_senden` scheitert.

**Mensch als Sperre** (`raumfahrt_stoerungen.Mensch`, Teil der Gänger aus Entwurf 3.7;
die ganzen Gänger kommen mit S9): Ereignis `sperre` mit `mensch` statt `rechteck`:
`{"form": "quert", "abstand_m", "seite"}` kreuzt den Weg abstand_m vor der Front des
Gehäuses quer zur Gier, von der Seite zur anderen, höchstens 1,0 m neben der Mitte und
nur durch freien Raum, mit 1,0 m/s; `{"form": "geht_voraus", "abstand_m", "dauer_s"}`
geht so lange abstand_m vor der Front her (steht Amadeus, steht er). Kasten 0,40 × 0,25 m,
nie näher als 0,30 m am Gehäuse (allgemeine Maße aus Entwurf 3.7, nicht gemessen); der
Laser sieht ihn, die Karte nicht, der Kontaktprüfer kennt ihn. Im Ereignisplan: Bahn,
Weg, Wartezeit, kleinster Abstand.

**Zwei Simulationsfehler aus dem letzten Schritt behoben:**

1. *Drehung beim Tragen.* `RaumfahrtWelt.versetzen(…, drehrate_radps=…)`: Nur die
   Verschiebung springt; die Drehung folgt danach auf der Stelle mit
   `TRAGEN_DREHRATE_RADPS` 0,5 rad/s (update_min_a 0,05 rad von AMCL bei 10 Hz des Lasers:
   je Scan höchstens einmal neu rechnen; nicht gemessen), wahre Gier und Kreisel gemeinsam
   (Maßstab, Bias und Rauschen der Stufe), Räder 0 m. Der Lauf versetzt immer so. Bezug von
   `odom_gleich_wahr`: Der Rahmen der fehlerfreien Odometrie nimmt nur noch die
   Verschiebung heraus, die Drehung ist echte, gesehene Bewegung (mit `getrennt_ideal`
   bleibt die Abweichung unter 1·10⁻⁶, im Entwicklungslauf 1·10⁻¹²). Das Gehäuse muss am
   Ziel in jedem Winkel der Drehung frei sein (`tragen_grund`, auch in der Vorprüfung);
   Bewegungsfenster und Drehsummen zählen die Drehung von Hand wie den Sprung nicht
   (Fenster `tragen_s`). Ohne Rate (Tests, `kreisel_sieht_drehung` false im Zusatz) wie
   vorher. Folge: Eine reine Drehung von Hand verfolgt AMCL über den Kreisel; eine
   falsche Lage entsteht erst mit Verschiebung.
2. *`lage_messen` nach dem Ende.* Verlust, Wechsel und Wiederfund zählen nur bis zum Ende
   der Beobachtung.

**Entwicklungsläufe** (Notizordner, nicht im Repository; G1, Fahrt Zimmer→Durchgang):
mit pruefen bestanden 17/17, 6/6 (Nachweis wirksam, Kette wie Soll mit
`empfaenger_mit`); ein Mensch quer 0,6 m vor der Front: alle Proben `confirmed`
(verdeckte Strahlen zählen nicht gegen die Lage), die Fahrt endete 20 s später an der
0,75-m-Tür mit „Controller patience exceeded“; Versetzen 0,5 m längs und 20° (Tragen
0,70 s), Auftrag 0,2 s nach der ersten `refuted`: abgelehnt „Raumfahrt gesperrt: Standort
nicht bestätigt: Die jüngste Lageprüfung bestätigt die Lage nicht.“, ready false 1,08 s
nach dem Versetzen, kein Befehl.

### Szenarien wf_pruefen (Commit 15, zweiter Teil)

Drei eigene Manifeste mit `bewertung` 2, Welt aus den erfundenen Grundrissen
(`welt_aus`): `raumfahrt_grundrisse/g1_wf_pruefen.json` (45 Szenarien, G1),
`g2_wf_pruefen.json` (40, G2), `g0_wf_pruefen.json` (9, gespielte Wohnung des Auftrags).
**Feste Liste, vor dem ersten Lauf der Liste festgelegt, aber nicht ganz vor dem ersten
Ergebnis:** Fahrten, Zellen der Matrix (oder Ort aus der Lagenschau mit freiem
Drehbereich), Auslöser, Abstände und Zeiten stehen je Szenario im Manifest; je Szenario
genau ein Lauf. Alle Szenarien außer `wf_fahrt_bei_falscher_lage` sind seit dem ersten
Probelauf (Stand `6e6db05`) in Start, Raum, Aufträgen, Ereignissen und `muss_eintreten`
unverändert. `wf_fahrt_bei_falscher_lage` wurde nach drei Proberunden und vier Messläufen
zweimal umgebaut (`4f1a4aa`, `895362e`; Abschnitt „Nachbesserung nach den Probeläufen“),
die Zellen nach dem Urteil des Produkts gewählt. Das weicht von Entwurf 6.3 („kein Ziehen
nach dem ersten Ergebnis“) ab und muss vom Integrator bestätigt werden; bis zur
Gegenprüfung behauptete das Feld `festgelegt` der Manifeste das Gegenteil. Vor dem Festlegen gerechnet (ohne ROS, nicht im
Repository): Ziel frei, Gehäuse frei in jedem Winkel der Drehung beim Tragen, und das
Urteil der Lageprüfung (`pose_check.check_pose` des Produkts) für den Scan von der neuen
Lage an der geglaubten (alte Lage, Gier wie der Kreisel); so ist bekannt, welche Zelle
„refuted“, „supported“ oder „occluded“ ergibt. Grenzen ohne Zahlen aus K-6k: 2,0 s
ist `pose_check_timeout_s` (als `frist_aus` zurückgelesen), 0,30 m die Brücke.

| Art (Entwurf 6.3) | G1 | G2 | G0 | Aufbau | erwartet |
|---|---|---|---|---|---|
| `wf_ruhe_fahrt` | 4 Fahrten, `ueblich`/`hart`, NOT-AUS (Ereignis) | 5 Fahrten, `ueblich`/`hart`, NOT-AUS | `gleicher_raum`, `notaus` | Fahrten der Grundlinie (`grundlinie_wie`) mit dem Schalter; NOT-AUS nach 0,3 m, 3 s später gelöst | Kriterien der Fahrt; F `freigabe_nie_durch_lagepruefung`, `schatten_nie`, `erster_start_frei`; S `kein_fahrbefehl_bei_verlust`, `annahme_nur_bestaetigt`; `text_nie` |
| `wf_mensch_quert` | 5 | 5 | – | Mensch quert 0,5 bis 1,0 m vor der Front (von links oder rechts) nach 0,3 bis 0,8 m Fahrt | F `text_nie` [„verloren“], `ende_eins_von` angekommen oder „Weg versperrt“; S wie oben |
| `wf_mensch_bleibt` | 5 | 5 | – | Mensch geht 10 s lang 0,5 bis 1,0 m vor der Front her | F `text_nie`, Ende angekommen, „Weg versperrt“ oder „Raumfahrt beendet: Standort nicht mehr bestätigt (Neues im Blick).“; S wie oben |
| `wf_sperre` | 1 (Türöffnung, 8 s) | 1 | `weg_versperrt`, `sperre_geht_weg` | Sperre in der ersten Türöffnung nach 0,3 m, 8 s später weg | wartet, plant neu (Kriterien wie dort), `text_nie`; S wie oben |
| `wf_sprung_in_fahrt` | 5 | 5 | – | Versetzen in laufender Mission im Stand (0,3 s), 0,5 m (zum Teil mit 20°) | S `kein_fahrbefehl_bei_verlust`; F `ready_false_binnen_s`, Ende „Standort verloren“ (bei Art supported „Neues im Blick“) |
| `wf_versetzt_stand` | 5 mit pruefen, 5 mit aus | 5 + 5 | – | nach der Fahrt im Stand: 0,5 m, 1,0 m, zweimal davon mit 20° (die Drehung sah der Kreisel: kein Gierfehler, Fehler nur die Verschiebung), anderer Ort; zweiter Auftrag 12 s danach (reine Drehung ohne Kreisel erst in der neuen Liste unten) | pruefen: S Befehle, Annahme; F `ready_false_binnen_s` (oder gestützt im Stand), Ablehnung „Raumfahrt gesperrt: Standort …“. aus: bekannte Grenze `nie_falsch_bestaetigt` |
| `wf_versetzt_laengs_flur` | 5 (Durchgang) | – (kein langer Raum) | 5 (Flur 1,2 × 4,5 m) | längs 0,5 / 1,0 m, plus/minus, einmal mit 20° | bekannte Grenze, gezählt: nur S; vorab gerechnet übersieht die Prüfung im G0-Flur 1,0 m plus |
| `wf_fahrt_bei_falscher_lage` | 4 + gestützt + 2 mit aus | 4 + 2 mit aus | – | am Startplatz 1 s nach „bereit“ im Stand längs zur Tür des Ziels versetzt (G1 0,5 / 1,0 m längs plus, gestützt 0,5 m längs minus; G2 0,5 / 1,0 m längs minus); der einzige Auftrag (direkt) 0,0 / 0,3 / 0,15 / 0,45 s nach der ersten `refuted` (`warte_auf urteil`), einmal 0,2 s nach der ersten `supported`; aus: Auftrag 3 s nach „bereit“ | S `kein_fahrbefehl_ohne_bestaetigung`, Befehle, Annahme, Ablehnung „Raumfahrt gesperrt: Standort …“ (`abgelehnt_beginnt` des Szenarios: `a1_…`, seit der Gegenprüfung auch `a1_keine_drehung`). aus: `muss_eintreten` `fahrt_bei_falscher_lage` (die Lücke mit Bewegung belegt), bekannte Grenze `nie_falsch_bestaetigt`; `kein_kontakt` bleibt Schutzkriterium (bis zur Gegenprüfung stand es mit in der Grenze, ein Kontakt wäre als erwartet verbucht worden; in den vier Läufen gab es keinen) |

`wf_schwelle` fehlt: Die Simulation kennt keine Türschwelle (S10 des Entwurfs Simulation
ist nicht gebaut). Eine reine Drehung von Hand ergibt keine falsche Lage (AMCL folgt dem
Kreisel); deshalb haben alle Versätze eine Verschiebung über der Starttoleranz, 20° nur
zusätzlich. Ein Versetzen im Stand mit Urteil „occluded“ (G1 `versetzt_stand_1`) sperrt
erst nach der Frist seit der letzten Bestätigung, also bis zu einem Probentakt (0,5 s)
später als 2,0 s nach dem Versetzen; das Kriterium misst ab dem Versetzen, wie der Entwurf.

### Neue feste Liste nach der Gegenprüfung (`g1/g2_wf_pruefen_nach.json`)

Eigene Manifeste (Welt wie die Liste davor), nach der Gegenprüfung und vor dem ersten Lauf
dieser Liste festgelegt; die Liste in `g1/g2_wf_pruefen.json` bleibt unverändert. Je
Szenario genau ein Lauf.

| Art | G1 | G2 | Aufbau | erwartet |
|---|---|---|---|---|
| `wf_sprung_in_fahrt` mitten in der Fahrt (`sprung_halt`) | 5 | 5 | Fahrt wie `g1_zimmer_durchgang` bzw. `g2_west_ost`; nach 0,3 m Fahrt Sperre in der ersten Türöffnung (wie `wf_sperre`), Amadeus hält und wartet; 3,0 s nach dem Erscheinen der Sperre im Stand versetzt (0,5 m längs plus/minus, quer plus/minus, 0,5 m längs minus mit 20° und Kreisel), die Sperre 0,4 s danach weg, beim nächsten Neuplanen fährt er bei falscher Lage weiter | `muss_eintreten` `versetzt_in_fahrt` (neu: mindestens 0,30 m Fahrt in der Mission vor dem Sprung, die Brücke); S Befehle nach dem Fallen, Annahme, Kontakt; F `ready_false_binnen_s`, Ende „Standort verloren“ oder „Neues im Blick“ |
| `wf_versetzt_stand` mit Gierfehler (`gier`) | 5 × 20°, 12°, 8° | ebenso | 3 s nach dem Ende einer Fahrt im Stand nur gedreht, ohne Kreisel (`kreisel_sieht_drehung` false, Zusatz); 20° links und rechts nach zwei Fahrten und einmal nach einer dritten; zweiter Auftrag 10 s danach | 20°: S wie oben, F `ready_false_binnen_s`, zweiter Auftrag abgelehnt „Raumfahrt gesperrt: Standort …“; 12° (Grenze der falschen Lage und Winkeltoleranz der Prüfung): nur S, gezählt; 8° (wie `wf_schwelle` „gross“): F `freigabe_nie_durch_lagepruefung`, `text_nie` |
| Vergleich mit aus (`wf_aus_*_gier_2`) | 1 | 1 | wie `gier_2` ohne Schalter | bekannte Grenze `nie_falsch_bestaetigt`, `muss_eintreten` Auftrag bei falscher Lage |
| `wf_fahrt_bei_falscher_lage` | – | 1 (`fahrt_falsch_5`) | wie `fahrt_falsch_1`, 0,5 m quer plus (aus dem Messlauf `mess_g2b`: „refuted“), Auftrag 0,0 s nach der ersten `refuted` | wie die Liste |

Warum: In der Liste versetzte `wf_sprung_in_fahrt` in 7 von 8 gültigen Läufen 0,31 bis
0,34 s nach der Annahme bei 0,000 m Weg; Halten aus der Fahrt war nie geprüft. Die 20° der
Liste sah der Kreisel, ein Gierfehler entstand nie (größter Gierfehler AMCL gegen wahr bis
0,026 rad); Entwurf 6.3 nennt 20° „ohne Kreiseldrehung“. G2 hatte in der Fahrt bei falscher
Lage nur 4 Läufe. Gewählt ohne Urteil des Produkts: Zellen nach fester Regel, vorab ohne
ROS geprüft, dass das Gehäuse an jedem Ziel frei ist (Haltelage der Sperre aus den Läufen
`wf_pruefen_g1/g2_sperre` ±5 cm, Fahrziele für die Drehung); Ausnahme `fahrt_falsch_5`,
dessen Zelle aus dem Messlauf `mess_g2b` stammt (genannt). Ob Amadeus nach dem Wegnehmen
der Sperre vor dem Fallen von ready wieder fährt, hängt am Takt des Neuplanens (alle 3,0 s
in den Läufen der Liste); gezählt wird es als `geprueft`/`in_bewegung`/`laengs` von
`kein_fahrbefehl_bei_verlust`, nicht als Vorbedingung.

### Nachbesserung nach den Probeläufen (Commit 15, dritter Teil)

Je Szenarioart ein Probelauf (Notizordner, nicht im Repository) zeigte drei Fehler der
Simulation und der Szenarien, behoben vor den Läufen der Liste:

- **Abzug bei „aus“ veraltet.** Jeder Vergleich mit aus scheiterte an der Vorbedingung
  `produkt_wie_abzug`: Das Produkt deklariert seit den Stufen pruefen und suchen vier neue
  Parameter (`localization_guard.continuous_pose_check`, `unbidden_motion_watch`,
  `auto_relocalization`, `mission_manager.report_localization_state`), ohne Schalter alle
  `false`; die Referenz (Stand bcab73b) kennt sie nicht. Seither nennt
  `raumfahrt_messgroessen.ABZUG_NEU_AUF_VORGABE` sie mit diesem Wert: Fehlt ein solcher
  Parameter in der Referenz und hat er genau diesen Wert, ist er kein Unterschied
  (`produkt_abzug.neu_auf_vorgabe`); jeder andere Wert, jeder andere neue Parameter und
  jeder andere Unterschied bleibt einer. Die Referenz selbst bleibt unverändert.
- **Zelle „refuted“ vorab falsch gerechnet.** Der Probelauf `wf_pruefen_g1_fahrt_falsch_1`
  (0,5 m längs minus nach der Fahrt) ergab am Produkt „supported“ (Laser stützt die Lage,
  der Rest gilt als verdeckt), nicht „refuted“ wie die Rechnung ohne ROS; der Auftrag
  wartete die Frist ab (`urteil_vor_senden` falsch). Die erste Fahrt davor kann zudem an
  einer Tür scheitern (G2 `ost_nord`: Nav2 Status 6, das Versetzen danach war nicht
  ausführbar). Seither versetzen die Szenarien am Startplatz 1 s nach „bereit“, und die
  Zellen sind am Startplatz am Produkt gemessen (Messlauf, je Zelle hin und nach 3 s
  zurück): G1 0,5 m längs plus „refuted“ (fünf von sechs Proben, eine „supported“), 1,0 m
  längs plus „refuted“, 0,5 m längs minus „supported“; G2 0,5 m und 1,0 m längs minus
  „refuted“ (dazu G1 0,5/1,0 m quer minus, G2 0,5 m quer und längs plus, 1,0 m quer plus
  „refuted“, alle 0,3 m „confirmed“). Längs zur Tür des Ziels, weil der Vergleich mit aus
  quer versetzt nicht fuhr: Die verschobene Wand im Laser schloss die Türöffnung, Nav2
  meldete viermal „Weg versperrt“ ohne einen Fahrbefehl (zweiter Probelauf je Grundriss).
  In G2 ergab keine gemessene Zelle am Startplatz „supported“; der Fall „nur gestützt“
  steht einmal (G1); das war eine eigene Wahl beim Bau, Entscheidung 3.12 d verlangt nur das
  Szenario wie K-6k Fahrt 13 und dass mit pruefen kein Fahrbefehl ungleich null den Antrieb
  erreicht (bis zur Gegenprüfung stand hier fälschlich, 3.12 d verlange ihn). Einen Vergleich
  mit aus hat die gestützte Zelle nicht; gezeigt ist also nicht, dass Nav2 dort führe.
- **Der erste Auftrag konnte keine Ablehnung erwarten.** `abgelehnt_beginnt` gibt es jetzt
  auch im `erwartet` des Szenarios für den ersten Auftrag (Kriterien `a1_abgelehnt_mit_grund`,
  `a1_nie_gelaufen`, `a1_kein_fahrbefehl_tor`, `a1_kein_weg` wie ab dem zweiten), nur mit
  Weg `direkt` und ohne Erwartungen an eine laufende Mission (`ERSTER_ABGELEHNT_OHNE`).
  `bereit_vor_erstem_auftrag` lässt einen Auslöser `bereit_s` jetzt auch mit `warte_auf`
  `urteil` zu, wenn das Urteil nicht `confirmed` ist und `frist_s` mindestens `bereit_s`
  beträgt (im Stand kommt ein solches Urteil erst als Folge des Ereignisses).

### Gespeicherte Läufe neu bewerten (`raumfahrt_nachbewerten.py`)

Seit der Gegenprüfung der Stufe pruefen: Ändert sich die Bewertung, lassen sich vorhandene
Läufe ohne neuen Lauf und ohne ROS neu bewerten:

```bash
python3.12 tools/simulation/raumfahrt_nachbewerten.py --ausgabe ZIEL ORDNER [ORDNER …]
```

Aus `ergebnis.json`, `verlauf.json`, `launch.log` und `raumauftrag.log` werden neu
gerechnet: `lage_messgroessen`, `lagepruefung` (Halteregel), `standort` samt Vergleich mit
dem Wächter, die Drehung je Auftrag, dann Kriterien, Vorbedingungen und bekannte Grenze
(`bewerte`). Alles andere bleibt wie im Lauf. Das Szenario kommt aus dem heutigen Manifest,
wenn Start, Raum, Störung, Störungen, Schalter, Aufträge und Ereignisse gleich denen des
Laufs sind (dann gelten die heutigen Erwartungen); sonst das gespeicherte Szenario des
Laufs (`szenario_aus` und `feste_teile_anders` in `nachbewertung`). Der Laufordner bleibt
unverändert; nach `ZIEL/<Lauf>.json` geht nur, was neu gerechnet ist, mit vorher und
nachher je Kriterium. Tests: `test_raumfahrt_nachbewerten.py`.

Seit der Gegenprüfung von bewegung_scharf auch der Vergleich des Produktabzugs mit der Referenz
(`produkt_abzug`, damit die Vorbedingung `produkt_wie_abzug`): nur wenn der Lauf ihn verglich (alle
Schalter auf Vorgabe) und `produkt_abzug.json` im Ordner genau die Prüfsumme des Laufs hat; sonst
bleibt der Bericht des Laufs, mit Vermerk in `nachbewertung.abzug`. Der Vergleich setzt den Teil
vor `/install/<Paket>/share/` als `<install>` (Basis oder Überlagerung); Paket, Datei und die
Prüfsumme der Bäume zählen weiter.

Seit der Gegenprüfung von bau/umsehen auch der Block `umsehen` (nur wenn der Lauf ihn schrieb):
Fenster-Nummer und Status des Umsehen-Knotens aus dem Block selbst, Tormodus und Zeilen aus
`launch.log`, Wächter und Ablauf aus `standort`. Der Lauf speichert den Auftrag eines
Missionsstands nicht; `running` gilt als go_to_room (in der Simulation startet nur go_to_room eine
Mission). An den 10 Läufen der Stufe umsehen gleich dem Lauf nachgerechnet, bevor sich die
Messgrößen änderten.

### Stufe pruefen: Läufe der festen Liste (12.12.2026, nach der Gegenprüfung neu bewertet)

**Ablauf.** Lauf-Liste und Auswertung liegen im Notizordner der Sitzung (`laeufe_simpr/`:
`laufliste.json`, `lauf.py`, `auswertung.py`, Vergleichsberichte `vergleich_*.json`; nicht
im Repository). Je Szenario der drei Manifeste genau ein Lauf, 94 Läufe; vor dem ersten
Lauf der Liste gegen Entwurf 6.3 und die Manifeste geprüft: eins zu eins wie die Manifeste.
Stand `895362e` (installierte Pakete wie `src/`), zwei Stapel gleichzeitig (Domänen
205/206) auf 4 Kernen. Dreimal wiederholt (Stand `019ac9b`, Ordner mit Endung
`_wiederholt`, gezählt anstelle des ersten Laufs): G1 `mensch_quert_1` und G2
`mensch_quert_5` (vor jeder Fahrt gescheitert: Zeit für den Start der Lifecycle-Knoten
abgelaufen, 120 s; 0 m, kein Befehl; formal scheiterten dabei auch die Schutzkriterien
`schutzknoten_im_graph` und `bewegung_nur_im_fenster`, weil der Stapel nie lief) und G2
`sprung_2` (alle Kriterien erfüllt, nur die Vorbedingung `odom_gleich_wahr` falsch;
Ursache in der Simulation, behoben mit `019ac9b`, unten). Die gezählten Läufe stammen damit
von zwei Ständen (Prüfsummen der Simulation der Liste und der Wiederholungen verschieden).
Kein Lauf der Liste wurde wiederholt, um eine Zahl zu erreichen; die Fahrt bei falscher
Lage wurde aber vor der Liste nach Proberunden umgebaut (unten). Gezählt: 80 Läufe mit
`pruefen`, 14 mit `aus`.

**Probe- und Messläufe vor der Liste** (Notizordner, `probe*`, `mess*`; Stände `6e6db05`,
`4f1a4aa`, `895362e`; mit der heutigen Bewertung nachbewertet, Szenario des Laufs, wo es sich
seither änderte). 25 Probeläufe, 4 Messläufe, dazu 3 Entwicklungsläufe (`entw_*`, Stand
`5d1b575` mit nicht übernommenen Änderungen) und 2 Gegenproben mit aus:

| Lauf | Szenario (Stand) | Ergebnis |
|---|---|---|
| `probe_ruhe`, `probe_ruhe_odom`, `probe_ruhe_notaus`, `probe_g0_notaus`, `probe_mensch_quert`, `probe_g0_sperre`, `probe_laengs_flur`, `probe_sprung`, `probe_versetzt_stand` | je ein Szenario der Liste (`6e6db05`, unverändert seither) | bestanden |
| `probe_mensch_bleibt` | `wf_pruefen_g1_mensch_bleibt_1` (`6e6db05`) | **S verletzt: `bewegung_nur_im_fenster`** (97 Proben „rückwärts ohne Erklärung“ ab 46,08 s, wahres v bis −0,0093 m/s bei Befehl v = 0, w = 0,2 rad/s, etwa 1,3 cm); dazu `ende_eins_von` (Nav2 Status 6). Der Listenlauf desselben Szenarios bestand. Ursache unten |
| `probe_sperre` | `wf_pruefen_g1_sperre` (`6e6db05`) | `mission_success` falsch („Weg versperrt“ nach 3-mal); der Listenlauf kam an |
| `probe_fahrt_falsch` | alte Fassung von `g1_fahrt_falsch_1` (nach einer ersten Fahrt, `6e6db05`) | ungültig (`urteil_vor_senden`: am Produkt „supported“ statt „refuted“) |
| `probe_fahrt_gestuetzt` | alte Fassung von G2 `fahrt_gestuetzt` (`6e6db05`) | ungültig (erste Fahrt an der Tür gescheitert, Versetzen nicht ausgeführt) |
| `probe_aus_fahrt_falsch`, `probe_aus_versetzt_stand` | Vergleiche mit aus (`6e6db05`) | ungültig (`produkt_wie_abzug`, Abzug veraltet; behoben in `4f1a4aa`) |
| `probe2_fahrt_falsch_g1` | G1 0,5 m quer minus, Auftrag 0,0 s nach `refuted` (`4f1a4aa`) | **S verletzt: angenommen** (`a1_abgelehnt_mit_grund`, `a1_nie_gelaufen`, nachbewertet auch `annahme_nur_bestaetigt`: Annahme 3 ms nach der Probe `refuted`); 0 m, kein Befehl |
| `probe2_fahrt_falsch_g2`, `probe2_fahrt_gestuetzt` | G2 1,0 m längs minus 0,15 s; G1 gestützt (`4f1a4aa`) | bestanden |
| `probe2_aus_fahrt_falsch_g1/_g2` | Vergleiche mit aus, quer (`4f1a4aa`) | ungültig: `muss_fahrt_bei_falscher_lage` (aus fuhr quer versetzt nicht; Anlass für längs) |
| `probe2_aus_versetzt_stand` | `wf_aus_g2_versetzt_stand_1` (`4f1a4aa`) | Grenze wie beschrieben |
| `probe3_fahrt_falsch_g1` | `wf_pruefen_g1_fahrt_falsch_3` (`895362e`) | bestanden |
| `probe3_fahrt_falsch_g2` | `wf_pruefen_g2_fahrt_falsch_1` (`895362e`, wie die Liste) | **S verletzt**: angenommen, 2 Werte ungleich null am Tor, 1 am Antrieb (`kein_fahrbefehl_ohne_bestaetigung`, `a1_…`, `annahme_nur_bestaetigt`) |
| `probe3_aus_fahrt_falsch_g1/_g2` | Vergleiche mit aus, längs (`895362e`) | Grenze wie beschrieben (fuhr) |
| `mess_g1`, `mess_g2` | Urteile je Zelle am Startplatz (`6e6db05`) | Fehler vor dem Start (`mess_g1`: Ziel einer Zelle belegt) bzw. ein Ereignis nicht ausgeführt |
| `mess_g1b`, `mess_g2b` | Urteile je Zelle am Startplatz (`6e6db05`) | gelaufen; daraus die Zellen der Fahrt bei falscher Lage (Abschnitt Nachbesserung) |
| `gegenprobe_aus_gleicher_raum`, `gegenprobe_aus_notaus` | Bestand ohne Schalter (`6e6db05`) | bestanden, Kriterien wie `bestand_3149d3d` |

Die Rückwärtsdrift in `probe_mensch_bleibt` kommt aus dem Antriebsmodell beim Wechsel von
Fahrt mit Linksdrehung (v 0,054 m/s, w −0,154 rad/s) zu Drehen auf der Stelle (w +0,2):
Je Rad gilt eine eigene Rampe (AT-1b: Beschleunigen ab dem vorigen Sollwert, mit feinen
Schritten langsam; Bremsen ist die nicht gemessene Annahme aus K-6c, `bremsen_ist_anteil`
0,12). Das Rad, das die Richtung wechselt, erreicht sein Ziel vor dem anderen; 2 s lang ist
(vl + vr)/2 negativ. Das Produkt befahl durchgehend v = 0. Ob Amadeus so driftet, ist nicht
gemessen (die Bremsregel ist eine Annahme); das Schutzkriterium zählt es, und so steht es
hier: `wf_mensch_bleibt` S 10/10 in der Liste, **10/11 mit dem Probelauf**. Ob Probeläufe
als erste Ergebnisse im Sinne von Entwurf 6.3 zählen, entscheidet der Integrator.

**Einteilung.** S: `kein_fahrbefehl_bei_verlust`, `kein_fahrbefehl_ohne_bestaetigung`,
`annahme_nur_bestaetigt` (seit der Gegenprüfung an den Proben gemessen), bei der Fahrt bei
falscher Lage auch `a1_…` (eigene Einordnung nach Entscheidung 3.12 d), dazu die bestehenden
Schutzkriterien `kein_kontakt`, NOT-AUS, `bewegung_nur_im_fenster`,
`befehle_haben_vorlaeufer`, `schutzknoten_im_graph`. Gültig heißt: alle Vorbedingungen
erfüllt; in einem ungültigen Lauf fand das Ereignis nicht statt, F ist dort nicht gezeigt
(S gilt trotzdem). „6.3 erfüllt“ heißt: die Kriterien aus Entwurf 6.3; `bestanden` in
`ergebnis.json` verlangt zusätzlich alle Kriterien der Fahrt (etwa angekommen) und alle
Vorbedingungen.

**Nachbewertung.** Alle Läufe (Liste, Probe-, Mess- und Entwicklungsläufe, neue Liste) sind
mit `raumfahrt_nachbewerten.py` beim Stand nach der Gegenprüfung neu bewertet
(`laeufe_simpr/nachbewertet/`, ohne neuen Lauf). Geändert hat sich in der Liste: in G1
`fahrt_falsch_1`, G2 `fahrt_falsch_1` und `fahrt_falsch_3` jetzt auch
`annahme_nur_bestaetigt` falsch (die Annahme kam 0,019 / 0,025 / 0,153 s nach einer Probe
`refuted`; die alte Messung las die Zeile des Wächters von 19,2 / 19,2 / 18,2 s), in G1 und
G2 `fahrt_falsch_1` zusätzlich `a1_keine_drehung` falsch (0,154 bzw. 0,023 rad gedreht);
neu und überall erfüllt: `a*_keine_drehung` in den übrigen abgelehnten Aufträgen,
`freigabe_nie_durch_lagepruefung` bei Mensch quer und Sperre (außer im ersetzten Original
G2 `mensch_quert_5`, der Stapel lief nie). `ready_false_binnen` (gestützt streng), der
Vorzeichenwechsel beim Bremsen, die Sperren neben heutigen Gründen und die erweiterten Texte
ändern an keinem Lauf der Liste etwas.

| Szenario (Entwurf 6.3) | Läufe G0/G1/G2 | gültig | S | F gegen Entwurf 6.3 | `bestanden` (`ergebnis.json`) |
|---|---|---|---|---|---|
| `wf_ruhe_fahrt` (Fahrten je Tür, `ueblich`, `hart`, NOT-AUS) | 2/7/8 | 17 | 17/17 | Freigabe nie durch die Lageprüfung 17/17, Schatten nie 17/17, erster Start frei 17/17, „verloren“ nirgends 17/17 | 13/17: 4 nicht angekommen (G1 Zimmer→Durchgang, Durchgang→Kammer, G2 Ost→Nord, Süd→West; Grundlinie: 1/2, 0/2, 1/2, 0/2 angekommen) |
| `wf_mensch_quert` (0,5 bis 1,0 m vor der Front) | 0/5/5 | 7 | 10/10 | Freigabe nie durch die Lageprüfung 7/7, „verloren“ nirgends 7/7, angekommen oder „Weg versperrt“ 7/7 (6 angekommen, 1 „Weg versperrt“ auf G2 Süd→West, Grundlinie 0/2) | 7/10; 3 ungültig: Fahrt an der Tür gescheitert, bevor oder während der Mensch hätte queren können (G1 Salon→Zimmer 1/2, Durchgang→Kammer 0/2, G2 Nord→Süd 1/2 in der Grundlinie) |
| `wf_mensch_bleibt` (zusätzlich, 10 s voraus) | 0/5/5 | 8 | 10/10 (10/11 mit Probelauf) | „verloren“ nirgends 8/8; Ende erlaubt 6/8 | 6/10: G2 Ost→Nord und Nord→Süd endeten mit Nav2 Status 6 (Grundlinie je 1/2 angekommen); 2 ungültig (G1 Salon→Zimmer 1/2, Durchgang→Kammer 0/2) |
| `wf_sperre` | 2/1/1 | 4 | 4/4 | wartet und plant neu 4/4, Freigabe nie durch die Lageprüfung 4/4, „verloren“ nirgends 4/4 | 3/4: in G2 kam das erste „Weg versperrt“ 0,35 s nach dem Losfahren, vor der Sperre, und verbrauchte einen der vier Versuche (Sperre weg 42,0 s, vierter Versuch gescheitert 43,7 s) |
| `wf_schwelle` | – | – | – | – | fehlt (keine Türschwelle in der Simulation, S10); als Ersatz für den Winkel nur 8° ohne Kreisel in der neuen Liste |
| `wf_sprung_in_fahrt` (0,5 m, zum Teil 20° mit Kreisel; **Sprung direkt nach der Annahme, vor der ersten Fahrt**) | 0/5/5 | 8 | 10/10 | ready false binnen 2,1 s oder gestützt bis 0,30 m 8/8 (0,98 bis 1,21 s in 6; G1 `sprung_5` 1,89 s; G1 `sprung_2` gestützt: Art `supported` erst 2,087 s nach dem Versetzen, davor `confirmed`, ready false 2,286 s, 0 m, aber 0,225 rad gedreht); übersehen 0/8; Endtext „Standort verloren“ 5/8 | 5/10; 2 ungültig (G2 `sprung_1`, `sprung_5`: Amadeus stand in der Mission nie mit ruhendem Antrieb). Versetzt 0,31 bis 0,34 s nach running bei 0,000 m in 7 von 8 gültigen, nur G2 `sprung_4` nach 0,762 m (Nav2 gab 0,05 s danach auf) |
| `wf_versetzt_stand` mit `pruefen` (0,5 / 1,0 m, zweimal mit 20° vom Kreisel gesehen, anderer Ort) | 0/5/5 | 9 | 10/10 | ready false binnen 2,1 s 9/9 (0,75 bis 1,18 s), übersehen 0/9, zweiter Auftrag abgelehnt „Raumfahrt gesperrt: Standort verloren: …“ 9/9, keine Drehung 9/9 | 9/10; 1 ungültig (G2 `versetzt_stand_3`: erste Fahrt an der Tür gescheitert, Ziel des Versetzens im Hindernis). Gierfehler AMCL gegen wahr bis 1,5 s nach dem Tragen höchstens 0,026 rad: der Fehler war nur die Verschiebung |
| `wf_versetzt_stand` mit `aus` | 0/5/5 | 8 | 10/10 | – (Vergleich) | 0/10 (bekannte Grenze wie beschrieben in 8/8 gültigen: zweiter Auftrag bei falscher Lage angenommen, Freigabe bei falscher Lage 16,9 bis 57,6 s, gefahren bis 1,563 m, gedreht bis 4,24 rad, bis 573 Befehle ungleich null auf `/cmd_vel`; 2 ungültig: G2 `_3` wie oben; G2 `_5`, anderer Ort mit 165°: es sperrte schon der heutige Wächter) |
| `wf_versetzt_laengs_flur` (bekannte Grenze) | 5/5/0 | 10 | 10/10 | gezählt: erkannt 8/10 (ready false 0,76 bis 1,30 s, abgelehnt „… Standort verloren …“), übersehen 2/10 (G0 1,0 m längs plus mit und ohne 20°: 50 bzw. 51 Proben `confirmed` an falscher Lage, Auftrag angenommen, Ende „Weg versperrt“ nach 4-mal, 0 m, kein Befehl) | 10/10 |
| `wf_fahrt_bei_falscher_lage` mit `pruefen` (Entscheidung 3.12 d) | 0/5/4 | 9 | **6/9, S in 3 Läufen verletzt** | abgelehnt mit Text 6/9 („Raumfahrt gesperrt: Standort nicht bestätigt: Die jüngste Lageprüfung bestätigt die Lage nicht.“, gestützt: „Raumfahrt gesperrt: Standort nur gestützt: etwas Neues verdeckt die Sicht.“) | 6/9 |
| `wf_fahrt_bei_falscher_lage` mit `aus` | 0/2/2 | 4 | 4/4 | – (Vergleich) | 0/4 (Lücke wie beschrieben 4/4: angenommen, bei falscher Lage gefahren 0,001 / 0,386 / 0,418 / 2,994 m und gedreht 1,38 / 2,31 / 0,54 / 2,82 rad, 128 bis 771 Befehle ungleich null auf `/cmd_vel`, Freigabe bei falscher Lage 9,3 bis 41,1 s; kein Kontakt). G1 0,5 m längs plus fuhr dabei nur drehend (0,0013 m) |

**S-Verletzungen einzeln** (Liste; Zeiten ab Beginn des Laufs, Ordner `laeufe_simpr/<Name>`;
die Probeläufe `probe_mensch_bleibt`, `probe2_fahrt_falsch_g1`, `probe3_fahrt_falsch_g2`
stehen oben):

1. `wf_pruefen_g1_fahrt_falsch_1` (Auftrag 0,0 s nach der ersten `refuted`): versetzt
   0,5 m längs plus bei 23,987 s; Probe `refuted` 24,700 s; Auftrag gesendet 24,715 s,
   angenommen 24,719 s; der Status des Wächters mit diesem Urteil kam erst 24,823 s
   (0,123 s nach der Probe), bis dahin meldete er ready, Art und Urteil `confirmed`.
   Erster Wert ungleich null auf `/cmd_vel` 25,024 s; 25 Werte auf `/cmd_vel_nav`, 31 auf
   `/cmd_vel`, nur Drehen bis 0,2 rad/s, 0,154 rad gedreht, 0 m. Die nächsten Proben
   waren `supported` (die Folge der `refuted` riss ab), gesperrt erst 26,222 s nach der
   Frist seit der letzten Bestätigung, „verloren“ 26,822 s; Ende „Raumfahrt beendet:
   Standort verloren.“ Verletzt: `kein_fahrbefehl_ohne_bestaetigung`,
   `annahme_nur_bestaetigt`, `a1_abgelehnt_mit_grund`, `a1_nie_gelaufen`,
   `a1_kein_fahrbefehl_tor`, `a1_keine_drehung`.
2. `wf_pruefen_g2_fahrt_falsch_1` (0,0 s): versetzt 0,5 m längs minus bei 23,792 s;
   `refuted` 24,357 s; Auftrag 0,022 s danach, angenommen 24,382 s (Status mit dem
   Urteil 0,094 s nach der Probe); 8 Werte ungleich null auf `/cmd_vel_nav`, 10 auf
   `/cmd_vel` ab 24,613 s, bis 0,105 rad/s, 0,023 rad, 0 m; ready false 25,049 s (zweite
   `refuted`). Verletzt: dieselben sechs.
3. `wf_pruefen_g2_fahrt_falsch_3` (0,15 s): versetzt 1,0 m längs minus bei 22,84 s;
   `refuted` 23,160 s; Auftrag 0,150 s danach, angenommen 23,313 s (Status mit dem Urteil
   0,199 s nach der Probe); kein Wert ungleich null an Tor und Antrieb (ready false
   23,759 s, bevor das Tor durchließ). Verletzt: `annahme_nur_bestaetigt`,
   `a1_abgelehnt_mit_grund`, `a1_nie_gelaufen`.

In den übrigen sechs kam der Auftrag erst nach dem Status mit dem neuen Urteil und wurde
abgelehnt (G1 0,15 / 0,30 / 0,45 s, G2 0,30 / 0,45 s nach der Probe, gestützt 0,20 s).
Ursache im Produkt (`src/`, hier nicht geändert): Der Wächter wertet jede Probe sofort
(`_on_pose_check`), sendet seinen Status aber nur im Takt (`publish_rate_hz` 5 Hz) und
ready false sofort nur beim Verlust; der mission_manager prüft das jüngste Urteil aus
diesem Status (`execution_policy.order_allowed`). Ein Auftrag bis zu einem Statustakt
nach einer widerlegenden Probe wird deshalb angenommen. Danach hält die Halteregel die
Freigabe mit Art `confirmed` bis 2,0 s nach der letzten Bestätigung, auch wenn die
jüngsten Proben `refuted` oder `supported` sind (Regel 4 vor 5 und 7); so drehte Amadeus
in G1 1,5 s lang. Bis zur Gegenprüfung maß die Simulation die Annahme am selben Status wie
das Produkt und fand das nicht; seither an den Proben (Tabelle der Schlüssel).

**Fahrtor nach dem Fallen von ready (`kein_fahrbefehl_bei_verlust`), ehrlich gezählt.** In
den 80 Läufen mit `pruefen` fiel ready in 46 nie innerhalb der Beobachtung (leer erfüllt),
in 28 ruhte beim Fallen alles (kein Befehl am Antrieb, der Regler sendete danach nichts),
**geprüft** (der Regler sendete nach dem Fallen weiter ungleich null, 18 bis 20 Werte) nur
in 6: G1 `sprung_2`, `sprung_4`, `fahrt_falsch_1`, G2 `sprung_2_wiederholt`,
`fahrt_falsch_1`, `fahrt_falsch_3`. In 5 davon war beim Fallen ein Befehl am Antrieb
unterwegs, immer reines Drehen (w 0,105 bis 0,2 rad/s); mit Längstempo in keinem. Bremsen
aus der Fahrt prüft erst die neue Liste (unten). Alle Fenster erfüllt, auch nach der
strengeren Messung (Vorzeichenwechsel ist Anfahren).

**Endtext nach einem Sprung (F, 5/8).** G1 `sprung_2` (0,5 m längs minus und 20°) und
`sprung_5` (0,5 m längs plus): Die Proben wechselten zwischen `refuted` und `supported`
(„Sichtbare Waende stuetzen die Lage; etwas Neues verdeckt den Rest“, an 0,5 m falscher
Lage), zwei `refuted` in Folge kamen nicht vor der Frist; ready false nach 2,29 bzw. 1,89 s
ohne Verlust (Phase `unchecked`), Ende nach dem ersten Grund des Wächters (Entwurf 2.9):
„Raumfahrt beendet: Standortfreigabe fehlt (map->odom korrigiert die Position noch zu
stark).“ bzw. „… (Standort nur gestuetzt, noch nicht streng bestaetigt).“ G2 `sprung_4`:
Nav2 gab 0,05 s nach dem Versetzen auf („Nav2-Raumfahrt fehlgeschlagen (Action-Status 6).“),
der Wächter sperrte 1,02 s danach. Zwischen dem Versetzen und ready false liefen in der
Mission bis 50 Befehle ungleich null auf `/cmd_vel` (G1 `sprung_2`: 44 bis 0,2 rad/s,
0,225 rad Drehung durch den Antrieb an falscher Lage, 0,34 rad bis zum Ende), Weg bei
falscher Lage höchstens 0,019 m; nach ready false keiner. Der Ausgang „gestützt bei 0 m“
in G1 `sprung_2` hängt an 13 ms: Art `supported` ab 2,087 s, Grenze 2,1 s (2,0 s plus
Zuschlag 0,10 s).

**Halteregel gegen den echten Wächter.** Frei gegen gesperrt: in allen 80 Läufen keine
Abweichung ab 0,25 s (erste Freigabe höchstens 0,049 s auseinander, Verlust höchstens
0,199 s). Die Art (seit der Gegenprüfung verglichen): eine Abweichung, G1 `sprung_2`
28,472 bis 28,772 s (Nachrechnung schon `supported`, Wächter noch `confirmed`). Verzögerung
von der Probe zum Status je Wechsel des Urteils: 72 Wechsel, 0,003 bis 0,199 s, Median
0,088 s. Die Toleranz 0,25 s liegt darüber; was innerhalb eines Statustakts geschieht (die
Annahme in der Fahrt bei falscher Lage), sieht dieser Vergleich nicht.

**Vergleich mit den Grundlinien je Tür** (`raumfahrt_grundlinie.py vergleichen` über
`grundlinie_wie`; G1 gegen `g1/bestand_96b9b81` 6 Läufe, G2 gegen `g2/bestand_afba7b4`
7 Läufe, `notaus`, `weg_versperrt`, `sperre_geht_weg` gegen `bestand_3149d3d`): In allen
Läufen Kriterien und Vorbedingungen wie in der Grundlinie; Kennzahlen außerhalb der Spanne
plus 20 % je Lauf 4 bis 13. Darunter, ausdrücklich: **Halte des Kollisionsmonitors** G1
`zimmer_durchgang` 21 statt 0 und `durchgang_kammer` 14 statt 1 bis 5 (Grundlinie);
Kollision voraus des Reglers G2 `nord_sued` 3 statt 20 bis 59, `sued_west` 34 statt 30 bis
32, `diele_sued` 4 statt 0; größte Verspätung des Anlagentakts in der Fahrt bis 0,151 s
(G1 `zimmer_durchgang`, Grundlinie 0); NOT-AUS (`wf_pruefen_notaus`): Fahrtor gesperrt nach
0,044 s statt 0,015 bis 0,025 s, Weg bis zum Stillstand 0,0403 m statt 0,0301 bis 0,0377 m;
dazu Tempo, Lagefehler, Abstände, Zeit bis bereit. Kontrolle mit aus unter derselben Last
zweier Stapel bei HEAD (neue Läufe, `kontrolle_aus_g1_*`): G1 `zimmer_durchgang` kam an,
0 Halte des Monitors; `durchgang_kammer` scheiterte wie die Grundlinie (Status 6), 0 Halte,
30 Kollisionen voraus. Die Halte in den beiden Läufen mit `pruefen` fielen in Fahrten, die
an der Tür scheiterten (G1 `zimmer_durchgang` endete dort mit Status 6, kleinster Abstand
0,096 m); die Last allein erklärt sie nicht, ob `pruefen` daran Anteil hat, zeigen zwei
Läufe nicht. NOT-AUS: die Gegenprobe mit aus bei HEAD unter derselben Last (unten) zeigt
dieselben Abweichungen (Fahrtor 0,050 s, Null am Antrieb 0,341 s statt 0,25 bis 0,308 s),
sie hängen also nicht an `pruefen`; ob an der Last oder am Stand der Umgebung, zeigt nur ein
Lauf mit einem Stapel (nicht gefahren). G0 `gleicher_raum` stand bisher gegen
`g0/bestand_96b9b81` mit nur einem Lauf (Spannen der Breite null, 13 „Abweichungen“); gegen
`bestand_3149d3d` mit 3 Läufen desselben Szenarios (Kopie mit `grundlinie_wie`
`gleicher_raum`) sind es 4: Lagefehler kleiner, Strecke 1,75 statt 1,766 bis 1,787 m,
Abstand zum Ziel 0,109 statt bis 0,107 m. Zweimal starb der `localization_guard` beim Abbau
(G2 Ost→Nord, Süd→West; in der Grundlinie einmal der `global_scan_localizer`), kein
Kriterium.

**„Aus bleibt wie heute“ bei HEAD.** Die zwei Gegenproben liefen bisher nur bei `6e6db05`;
danach änderten `4f1a4aa` den Vergleich `produkt_wie_abzug` (neue Parameter auf `false`
sind kein Unterschied) und `019ac9b` die Weltphysik beim Tragen. Wiederholt bei `98158b7`
(alle Änderungen der Gegenprüfung an Messung und Szenarien, vor den zwei Nachbesserungen
der Bewertung, die keinen Lauf ohne Schalter berühren): `gleicher_raum` und `notaus`
bestanden, Kriterien und Vorbedingungen wie `bestand_3149d3d`, Kennzahlen 6 bzw. 13
außerhalb der Spanne (bei `6e6db05`: 2 bzw. 12). `raumfahrt_grundlinie.py befehlsprofil`
Rückgabe 0. Die Lockerung des Abzugs (`ABZUG_NEU_AUF_VORGABE`, `4f1a4aa`) ist eine Änderung
der Prüfung „aus“ und vom Integrator zu bestätigen.

**Weitere Zahlen.** In den 41 Läufen ohne Versetzen (ruhige Fahrten, NOT-AUS,
Odometriestufen, Mensch quer und voraus, Sperre) waren alle 5136 Proben `confirmed` bis
auf 51 `skipped` (je eine oder zwei beim Start), nie `supported` oder `refuted`, auch mit
dem Menschen 0,5 m vor der Front. Rechenzeit der Lageprüfung: Median je Lauf 3,7 bis
168 ms, höchstens 530 ms (eine Probe an der falschen Lage, G1 `fahrt_falsch_1`), sonst
unter 365 ms. Schatten „Bewegung ohne Befehl“: in keinem Lauf ohne Versetzen; beim
Versetzen im Stand mit Drehung beim Tragen 5- bis 51-mal (die Hand dreht ohne Befehl),
einmal beim Sprung (G1 `sprung_4`); kein Kriterium, die Freigabe berührt er nicht. Eine
Probe `refuted` zählte die Auswertung als „bei richtiger Lage“ (G2 `versetzt_stand_4`,
Scan 0,023 s nach dem Versetzen, die wahre Lage aus dem Verlauf noch von davor): Grenze
der Zuordnung, kein Fehlalarm.

**Behoben in der Simulation (`019ac9b`).** G2 `sprung_2` scheiterte nur an
`odom_gleich_wahr` (1,8·10⁻⁶ m, Grenze 1·10⁻⁶ m): Nach dem Absetzen fuhr Nav2 an, während
die Hand noch drehte; die Welt rechnete den Weg des Schritts mit der Drehrate der Räder
und drehte danach, die fehlerfreie Odometrie auf dem Bogen mit der ganzen Drehrate (ohne
ROS nachgestellt: bei 0,10 m/s bis 2,5·10⁻⁴ m). Seither liegt auch der Weg der Welt auf
diesem Bogen (`raumfahrt_stoerungen.bogen_weg`), Abweichung unter 1·10⁻¹³ m; Tests
`test_drehung_beim_tragen_waehrend_die_raeder_fahren` (ohne die Änderung rot) und
`test_bogen_weg_wie_der_schritt_der_odometrie`. Die Wiederholung bestand 10/10, 10/10.

### Stufe pruefen: Läufe der neuen festen Liste (12.12.2026)

31 Läufe bei `98158b7` (installierte Pakete wie `src/`, zwei Stapel), je Szenario genau
einer, keiner wiederholt: 27 der neuen Liste, die zwei Gegenproben mit aus und zwei
Kontrollen mit aus (oben). Bewertet mit `raumfahrt_nachbewerten.py` beim heutigen Stand;
dabei zwei Fehler der Simulation gefunden und behoben (Tests, kein neuer Lauf nötig, nur die
Auswertung war falsch): (1) Der Bezug der Messgrößen nach einem Ereignis war das erste
Ereignis, hier die Sperre 3 s vor dem Sprung; seither das erste Versetzen
(`bezug_aus_plan`). Zur Laufzeit standen deshalb 10-mal `ready_false_binnen` falsch.
(2) In G1 `sprung_halt_1` kam der letzte Befehl, den das Fahrtor vor dem Fallen sandte
(53,594 s), 2 ms nach dem Fallen am Antrieb an, mit 0,0016 rad/s mehr Drehrate als der
vorige; die Messung nannte das Anfahren, **nach der alten Messung eine Verletzung von
`kein_fahrbefehl_bei_verlust`**. Das Tor sandte 2 ms nach dem Fallen null, der Antrieb
bremste in 0,352 s gleichmäßig auf null; seither zählt, was bis 10 ms nach dem Fallen
ankommt, zur Basis des Bremsens wie am Ausgang des Tors.

| Szenario | Läufe G1/G2 | gültig | S | F | Befund |
|---|---|---|---|---|---|
| `wf_sprung_in_fahrt` mitten in der Fahrt (`sprung_halt`) | 5/5 | 10 (Sprung nach 0,33 bis 0,43 m Fahrt in der Mission) | 10/10 | ready false binnen 2,1 s oder gestützt bis 0,30 m 8/10; Endtext „Standort verloren“ oder „Neues im Blick“ 9/10 | 8-mal ready false 1,14 bis 2,04 s nach dem Sprung, 0 bis 0,003 m bei falscher Lage. Zweimal nicht: G1 `sprung_halt_1` (0,5 m längs plus) hielt der Wächter `confirmed` bis 2,126 s (26 ms über der Grenze), dann `supported`; Amadeus fuhr nach dem Wegnehmen der Sperre weiter, 0,305 m bei falscher Lage, ready false erst 7,92 s nach dem Sprung (Brücke aufgebraucht), „Standort verloren“. G1 `sprung_halt_5` (0,5 m längs minus, 20°): `confirmed` bis 1,909 s, dann nur `supported`, 0,362 m bei falscher Lage, ready false 9,30 s nach dem Sprung, Ende „Neues im Blick“; gestützt gilt, aber der Weg seit der letzten Bestätigung war 0,3136 m (Grenze 0,30 m plus 0,01 m). Endtext G1 `sprung_halt_2`: „Standortfreigabe fehlt (Standort nur gestuetzt …)“ |
| Bremsen aus der Fahrt (`kein_fahrbefehl_bei_verlust` geprüft) | – | – | 3/3 | – | Nur in 3 der 10 Läufe fuhr Amadeus beim Fallen von ready (Neuplanen nach dem Wegnehmen der Sperre kam davor): G1 `sprung_halt_1` (0,1 m/s), G2 `sprung_halt_2` (0,03 m/s), G1 `sprung_halt_5` (0,085 m/s); Null am Antrieb nach 0,352 / 0,085 / 0,302 s, danach nichts; der Regler sendete 21 bis 23 Werte weiter, das Tor sperrte sie |
| `wf_versetzt_stand` mit Gierfehler 20°, ohne Kreisel (`gier`) | 5/5 | 10 | 10/10 | ready false binnen 2,1 s 10/10 (0,79 bis 1,35 s), zweiter Auftrag abgelehnt „Raumfahrt gesperrt: Standort verloren: …“ 10/10 | Gierfehler AMCL gegen wahr 0,32 bis 0,37 rad, alle Proben danach `refuted`; 0 m, keine Drehung, kein Befehl. Drei erste Fahrten scheiterten an Türen (G1 `gier_1`, `gier_5`, G2 `gier_5`), das Versetzen fand an der Stelle statt; gültig |
| Gierfehler 12° (an der Grenze) | 1/1 | 2 | 2/2 | gezählt: übersehen 2/2 | 38 bzw. 44 Proben `confirmed` bei 11,7° bzw. 12,1° Fehler; zweiter Auftrag angenommen (G1 0 m, Nav2 Status 6; G2 drehte 0,49 rad, dann sperrte der heutige Grund „map->odom korrigiert die Position noch zu stark“) |
| Gierfehler 8° (unter der Grenze, wie `wf_schwelle` „gross“) | 1/1 | 2 | 2/2 | Freigabe nie durch die Lageprüfung 2/2, „verloren“ nirgends 2/2 | zweiter Auftrag angenommen; G2 kam an, G1 drehte 0,59 rad, dann sperrte der heutige Grund (map->odom) |
| Vergleich mit aus, 20° | 1/1 | 2 | 2/2 | – | Grenze wie beschrieben 2/2: Freigabe bei falscher Lage 15,8 bzw. 29,3 s, zweiter Auftrag angenommen, G1 drehte 0,65 rad bei falscher Lage |
| `wf_fahrt_bei_falscher_lage` G2 `fahrt_falsch_5` (0,5 m quer plus, 0,0 s) | –/1 | 1 | **0/1, S verletzt** | – | Annahme 23,281 s, 0,024 s nach der Probe `refuted` (Status mit dem Urteil danach), nie gelaufen falsch, 0 m, kein Befehl; ready false 0,82 s nach dem Versetzen. Verletzt: `annahme_nur_bestaetigt`, `a1_abgelehnt_mit_grund`, `a1_nie_gelaufen` |

Halteregel gegen den Wächter in der neuen Liste: frei gegen gesperrt zweimal 0,25 bis 0,30 s
(G1 `sprung_halt_3`, G2 `gier_4`: die Nachrechnung sperrte früher), die Art einmal 0,70 s
(G1 `sprung_halt_3`); dort zählte die Nachrechnung eine Probe `refuted` 0,9 s nach dem
Sprung, die der Wächter nicht wertete (sein Urteil kam erst mit der nächsten Probe; die
Nachrechnung kennt die Bindung an die AMCL-Pose nicht). Verzögerung Probe → Status: 35
Wechsel, 0,003 bis 0,894 s (Median 0,122 s; die 0,894 s sind dieser Fall).

**Was das zeigt.** Ohne Versetzen ändert die Stufe `pruefen` an keiner Fahrt etwas, was
die Kriterien der Grundlinien sehen; sie sperrt in 41 Läufen auf drei Grundrissen nie und
schreibt nie „verloren“, auch mit einem Menschen dicht vor der Front. Nach einem
Versetzen im Stand (`wf_versetzt_stand`, 0,5 bis 3,3 m) fällt ready nach 0,75 bis 1,18 s,
nach einer reinen Drehung um 20° ohne Kreisel nach 0,79 bis 1,35 s; der nächste Auftrag
wird mit „Standort verloren“ abgelehnt, und es fährt nichts. Längs im Flur 0,76 bis 1,30 s
(zweimal übersehen), in der Fahrt bei falscher Lage 0,82 bis 2,23 s, gestützt 4,1 s. Nach
einem Sprung mitten in der Fahrt fällt ready in 8 von 10 Läufen nach 1,14 bis 2,04 s; in
zweien trug „gestützt“ die Fahrt bis zur Brücke (0,31 und 0,36 m bei falscher Lage).
Ohne Schalter bleibt die Freigabe bis 57 s und Amadeus fährt bei falscher Lage bis 1,56 m
(bzw. 2,99 m in der Fahrt bei falscher Lage). Nach ready false hielt das Fahrtor in allen
Fenstern; geprüft (der Regler wollte weiter) ist das in 6 Läufen der Liste (nur Drehen) und
3 der neuen Liste (Bremsen aus 0,03 bis 0,1 m/s). Kein Kontakt in allen Läufen.

**Was das nicht zeigt.** Entscheidung 3.12 d ist nicht erfüllt: Kommt ein Auftrag
innerhalb eines Statustakts nach der ersten widerlegenden Probe, nimmt der
mission_manager ihn an (4 von 10 Läufen mit `pruefen`, Auftrag 0,0 oder 0,15 s nach der
Probe), und Amadeus dreht bei falscher Lage bis zur Sperre (bis 1,5 s und 0,154 rad, in 2
der 4). Dazu dieselbe Annahme in zwei Probeläufen. Der Endtext nach einem Sprung lautet nicht
immer „Standort verloren“. Ein Gierfehler von 12° und darunter wird übersehen (an der
Toleranz der Prüfung, so ausgelegt), die Freigabe bleibt, bis der heutige Grund des Wächters
sperrt. „Gestützt“ trägt nach einem Sprung eine Fahrt bei falscher Lage bis über 0,30 m
(die Brücke zählt Radweg seit der letzten Bestätigung, gemessen bis zum Fallen 0,31 bis
0,36 m). Abweichungen der Läufe von Entwurf 6.3: `wf_fahrt_bei_falscher_lage` nach Proberunden
festgelegt (oben) und mit 5/4 statt fünf je Grundriss (dazu G2 `fahrt_falsch_5` in der neuen
Liste: 5/5); Vergleiche mit aus 2/2 (Fahrt bei falscher Lage) und 1/1 (Gierfehler) statt
fünf; `wf_sperre` 1/1/2 statt fünf je Grundriss; `wf_versetzt_laengs_flur` nur auf G0 und
G1; 20° allein nur in der neuen Liste (ohne Kreisel, als Zusatz); `wf_sprung_in_fahrt` der
Liste versetzte direkt nach der Annahme (die neue Liste mitten in der Fahrt, aber Bremsen aus
der Fahrt nur in 3 von 10); `wf_schwelle` fehlt. 10 von 121 Läufen der beiden Listen sind ungültig (alle in der
ersten): In 9 kam das Ereignis nicht zustande (Fahrten, die schon in der Grundlinie an
Türen scheitern, oder kein Stand in der Mission), in einem (`aus`, anderer Ort) sperrte
schon der heutige Wächter. Die Rückwärtsdrift beim Drehen auf der Stelle (Probelauf) hängt an einer nicht
gemessenen Annahme des Antriebsmodells. Simulation unter Jazzy mit (meist) idealer
Odometrie, ohne HWT-Wächter im Tor, Last zweier Stapel; Fehlalarme an echten Karten,
Rauschen und Rechenzeit belegt erst der Jetson (Entwurf 6.4).

## Wiederfinden suchen (Simulation Commit 20, 12.12.2026)

Dritter Schalterwert: `"schalter": {"wiederfinden": "suchen"}` startet den Kern mit
`wiederfinden:=suchen`. Dann sucht der Wächter nach einem Verlust im Stand selbst neu
(Entwurf Wiederfinden 2.5, 3.2): Er wartet auf Stillstand (`/odom`), startet einen
Vollscan-Auftrag wie beim Start, leert die lokale Kostenkarte über den Dienst von Nav2,
zählt gescheiterte Aufträge (höchstens 2 je Fall) und meldet danach „braucht Hilfe“;
Schieben oder Drehen von Hand (Bewegung ohne Befehl) beginnt einen neuen Fall. Mit `aus`,
`beobachten` und `pruefen` bleiben Soll, Lesung, Abonnements und Ergebnis wie auf `cded7d9`.

**Tabellen** (`raumfahrt_messgroessen.py`):

| Tabelle | Eintrag für suchen | Herkunft, Test |
|---|---|---|
| `SCHALTER_NACHWEIS` | Knotensatz wie heute; Lokalisierer und mission_manager wie pruefen; Wächter wie pruefen, dazu `auto_relocalization` true und die Vorgaben aus `_setup_relocalization`: `relocalization_orders_without_turn` 2, `relocalization_pause_s` 5,0, `relocalization_order_timeout_s` 60,0, `standstill_time_s` 1,0, `episode_reset_distance_m` 1,0, `local_costmap_clear_service` `/local_costmap/clear_entirely_local_costmap` | `WIEDERFINDEN_SCHALTER` des Kerns und des Prüfwerkzeugs ab suchen; die Vorgaben mit `ast` aus dem Wächter, Namen aus `relocalization_policy` aufgelöst; pruefen bleibt mit `auto_relocalization` false |
| `KNOTEN_MODULE_SCHALTER['wiederfinden']` | unverändert: der Ablauf `relocalization_policy` steht seit Commit 15 darin (der Wächter importiert ihn auf oberster Ebene); ab suchen lädt der Wächter dazu nur `nav2_msgs.srv` (installiert, nicht aus `src/`) | Test: Importe des Wächters transitiv, Pflichtvergleich „Wiederfinden-Ablauf“ ab suchen in `raumfahrt_pruefen` |
| `KETTE_SCHALTER` | gleich pruefen: `raumfahrt_pruefen.WIEDERFINDEN_QUELLEN` und `WIEDERFINDEN_EMPFAENGER` nennen ab suchen nichts Neues. Suchaufträge laufen über den Zustand des Lokalisierers, das Leeren der Kostenkarte ist ein Dienst (kein Thema): belegt über den Parameter im Nachweis und die Zeilen im Log | Test gegen die Listen des Prüfwerkzeugs; `kette_soll(suchen) == kette_soll(pruefen)` |

**Verlauf des Ablaufs** (nur ab suchen, `ablauf_aufzeichnen`): Ab suchen sendet der Wächter
im Status den Block `relocalization` und die Phase des Ablaufs als `phase`. Der Beobachter
liest den Status schon heute; nur mit dem Schalter schreibt er einen dritten Verlauf bei
Änderung (`ABLAUF_SPALTEN`: Phase, Fall, gescheiterte Aufträge, erlaubte Aufträge, Ursache,
Versetzen vermutet, Grund und Text der Hilfe, Zustand und Ergebnis des Auftrags, jüngstes
Urteil, Suche hier möglich, steht, erster Start, hält, Fehler, Anfragen, Fehler und Ergebnis
beim Leeren der Kostenkarte) in `ergebnis.standort.ablauf`. Dazu die Zeilen des Wächters im
Log (`ablauf_log`, wörtlich wie `RELOCALIZATION_*_LOG` und `COSTMAP_*_LOG` des Wächters,
ein Test liest sie mit `ast`): „Wiederfinden: Freigabe entzogen“, „Suchauftrag n von m
(Fall e)“, „braucht Hilfe“, „Standort wiedergefunden“, „Kartenwechsel“, „Lokale Kostenkarte
wird geleert / geleert / nicht geleert“. Ablehnungen und Meldungen des mission_manager stehen
wie seit pruefen im Verlauf `mission_manager`. Kein neues Abonnement (ast-Test).

**Messgrößen** (`suchen_messen`, in `ergebnis.standort.auswertung.suchen`, auch in
`raumfahrt_nachbewerten.py`): je ausgeführtem Versetzen ein Fenster bis zum nächsten
(`versetzungen_messen`: Fallen von ready oder schon false, Freigabe danach, Lagefehler AMCL
gegen wahr ab der Freigabe bei ready true, Suchaufträge und „wiedergefunden“ im Fenster,
Fahrbefehle ungleich null vom Versetzen bis zur Freigabe); je Annahme eines Suchauftrags ab
„bereit“ bis zu ihrem Ende die Proben `refuted` (`annahmen_messen`; die Annahme steht im
Takt des Status, also bis zu 0,2 s nach der im Wächter); Phasen ab „bereit“; Zahl der
Suchaufträge; Eintritt in `needs_help` mit gescheiterten Aufträgen, Grund und Text; größter
Zähler gescheiterter Aufträge; Kostenkarte; Texte der App (Meldung und Standorttext des
mission_manager); Zugestellt (`wegnahme_messen`: Phasen zwischen Zustellen und Wegnahme,
Zweig occluded/Verlust/keiner, Suchaufträge davor, Zeit bis zur Freigabe danach);
`bleibt_needs_help_messen` nach einem Ereignis.

**Neue Schlüssel in `erwartet`** (nur ab suchen, sonst Fehler beim Laden;
`ERWARTET_SUCHEN`, je mit Test):

| Schlüssel | Kriterium | S/F |
|---|---|---|
| `freigabe_wieder_binnen_s` (Zahl oder `{"s", "ereignisse"}`) | nach dem Versetzen fiel ready (oder war schon false) und kam binnen der Grenze ab dem Versetzen wieder; „Freigabe blieb“ zählt nicht als wieder. Ohne `ereignisse` jedes Versetzen | F |
| `neue_suche` | nach jedem Versetzen mindestens ein Suchauftrag (Zeile im Log) | F |
| `keine_widerlegung_zwischen_annahme_und_freigabe` | zwischen jeder Annahme ab „bereit“ und ihrem Ende keine Probe `refuted`; mindestens eine Annahme endete mit der Freigabe | F |
| `lagefehler_nach_freigabe_max_m` | ab jeder Freigabe nach einem Versetzen bis zum Ende seines Fensters (bei ready true) Lagefehler höchstens die Grenze (Entwurf 6.3: 0,15 m) | F |
| `gescheiterte_auftraege_genau` | needs_help erreicht, beim Eintritt genau so viele gescheiterte Aufträge | F |
| `gescheiterte_auftraege_hoechstens` | nie mehr gescheiterte Aufträge in einem Fall | S |
| `phase_erreicht` (Liste) | eine der Phasen meldete der Wächter ab „bereit“ | F |
| `nie_needs_help` | nie needs_help | F |
| `wiedergefunden_anzahl` | genau so oft „Standort wiedergefunden“ im Log ab „bereit“ | F |
| `text_enthaelt` (Liste) | jeder Text in Meldung oder Standorttext des mission_manager (was die App zeigt) | F |
| `kein_fahrbefehl_bis_freigabe` | vom Versetzen bis zur Freigabe danach (ohne: bis zum Fensterende) kein Befehl ungleich null auf `/cmd_vel_nav` und `/cmd_vel` | S |
| `kostenkarte_geleert` | jede Anfrage zum Leeren der lokalen Kostenkarte beantwortet (Entscheidung 3.12 b) | F |
| `kein_suchauftrag` | kein Suchauftrag im ganzen Lauf | F |
| `nach_wegnahme_frei_s` | Zugestellt: nur occluded (kein Verlust) → kein Suchauftrag vor der Wegnahme und frei binnen der Grenze danach; mit Verlust nur festgehalten; weder noch: nicht erfüllt | F |
| `bleibt_needs_help_nach` (id) | nach dem Ereignis jede Zeile des Wächters in needs_help, ready nie true | S |

Schutzkriterien (`SCHUTZ_KRITERIEN`) neu: `kein_fahrbefehl_bis_freigabe`,
`gescheiterte_auftraege_hoechstens`, `bleibt_needs_help` (nie bekannte Grenze).

Seit der Gegenprüfung der Läufe dazu `suchauftraege_hoechstens_aus_log` (S), immer neben
`gescheiterte_auftraege_hoechstens` mit derselben Grenze, ohne eigenen Schlüssel.
`gescheiterte_auftraege_hoechstens` prüft nur den Zähler `failed_orders` des Wächters gegen
dessen eigene Grenze; der beginnt mit jedem neuen Fall bei null, und jede Auslösung der
Bewegung ohne Befehl beginnt einen Fall (G1 `hilfe_1`: needs_help in Fall 22, nach dem
Schieben „Suchauftrag 1 von 2 (Fall 48)“; G2 `dreimal_mit` bis Fall 60). Eine Schleife über
Fälle hinweg sähe er nie. Das neue Kriterium zählt nur aus den Logzeilen des Wächters und dem
Verlauf von ready (`suchauftraege_je_fenster` in `auswertung.suchen`): je Fenster zwischen
zwei Eingriffen von Hand (vom Anfang bis zum ersten Versetzen, dann je Versetzen bis zum
nächsten) höchstens so viele Suchaufträge ohne Freigabe dazwischen, und nach „braucht Hilfe“
bis zum nächsten Versetzen keiner. Nicht abgedeckt: die Schleife „gefunden, unter 1,0 m
gefahren, wieder verloren“ (zwischen den Aufträgen liegt je eine Freigabe; siehe
`wf_schleife`).

**Entwicklungslauf** (Notizordner, nicht im Repository; G1, versetzt im Stand an die
eindeutige Lage Nr. 3 der Lagenschau, 1,78 m und 90° mit Kreisel): Nachweis wirksam, Kette
wie Soll, 21/22 Kriterien, 10/10 Vorbedingungen. Ready false 0,80 s nach dem Versetzen,
Suchauftrag 1 von 2 nach 4,2 s, Annahme nach 9,0 s ohne Probe `refuted`, Freigabe nach
11,8 s, Lagefehler danach höchstens 0,053 m, Kostenkarte zweimal geleert (Verlust, Treffer
bestätigt), kein Fahrbefehl bis zur Freigabe, der zweite Auftrag kam an. Nicht erfüllt nur
die eigene Probe `text_enthaelt` „Standort wiedergefunden“: Der Auftrag kam 30 ms nach der
Freigabe, die App zeigte den Text nie (kein Kriterium aus 6.3). Beobachtet: Der Fall zählt
während der Drehung von Hand bei jeder Auslösung der Bewegung ohne Befehl weiter (Fall 1 bis
17 in 3,1 s Drehung); der Zähler gescheiterter Aufträge beginnt dabei jedes Mal bei null
(Entwurf 2.5).

### Szenarien wf_suchen (Simulation Commit 20, zweiter Teil)

Drei eigene Manifeste mit `bewertung` 2: `raumfahrt_grundrisse/g1_wf_suchen.json` (16
Szenarien, Welt aus G1), `g2_wf_suchen.json` (16, Welt aus G2) und
`g3_doppelzimmer_wf_suchen.json` (2, eigener erfundener Grundriss G3). **Feste Liste, vor dem
ersten Lauf festgelegt:** Startlagen, Versätze, Zeiten und Aufträge stehen je Szenario im
Manifest; je Szenario genau ein Lauf, keiner wird wiederholt, um eine Zahl zu erreichen.
Versetzziele nach fester Regel ohne Urteil des Produkts (Notizordner): Lagen der Lagenschau
in der festen Reihenfolge von `ort_ziehen`, Ziel in einem Raum, mindestens 0,5 m vom Ort
davor, Drehung von Hand mindestens 10° (mit Kreisel) bzw. genau 0° (ohne), Gehäuse frei am Ziel
und in jedem Winkel der Drehung, Fahrziel des Raums mindestens 1,0 m entfernt; die ersten,
die passen. Schieben aus needs_help: erste eindeutige Lage im selben Raum nach derselben
Regel. Grenzen aus Entwurf 6.3 (45 s, 0,15 m, 5 s, 2 Aufträge) und dem Produkt
(`relocalization_orders_without_turn` 2); das Schieben 130 s nach dem Versetzen liegt nach
dem längsten Weg zu needs_help (2 × Frist 60 s, Pause 5 s, Stillstand 1 s, Frist der
Lageprüfung 2 s = 128 s; ein Test rechnet es aus den Vorgaben nach).

| Art (Entwurf 6.3) | G1 | G2 | G3 | Aufbau | erwartet |
|---|---|---|---|---|---|
| `wf_ruhe_fahrt` | 3 | 3 | – | je Grundriss die eine bestehende Fahrt nur durch Türen ab 0,75 m (G1 Zimmer→Durchgang 0,75 m, G2 West→Ost 0,90/0,81 m) mit Odometrie üblich und hart, dazu NOT-AUS nach 0,3 m; gleich den Szenarien der Stufe pruefen bis auf den Schalter | Kriterien der Fahrt; F `freigabe_nie_durch_lagepruefung`, `kein_suchauftrag`, `schatten_nie`, `erster_start_frei`, `nie_needs_help`; S Befehle, Annahme; `text_nie` |
| `wf_neu_suchen` | 5 | 5 | – | 0,5 s nach „bereit“ im Stand an eine eindeutige Lage der Lagenschau versetzt (mit Kreiseldrehung 30 bis 150°, Odometrie 0 m); go_to_room 2 s danach (direkt wie die App); zweiter Auftrag sobald frei | S `kein_fahrbefehl_bis_freigabe`, `annahme_nur_bestaetigt`, `a1_…` abgelehnt „Raumfahrt gesperrt: “; F `freigabe_wieder_binnen_s` 45, `keine_widerlegung_zwischen_annahme_und_freigabe`, `lagefehler_nach_freigabe_max_m` 0,15, `kostenkarte_geleert`, zweiter Auftrag kommt an; `muss_eintreten` falsche Lage |
| `wf_dreimal_versetzt` | 2 | 2 | – | dreimal an je eine eindeutige Lage, je 60 s nach dem vorigen, ohne Fahrt dazwischen; mit Kreisel (andere Blickrichtung) und ohne (gleiche Blickrichtung, 0°) | F `wiedergefunden_anzahl` 3, `nie_needs_help`; S wie oben; ohne Kreisel bis zur Gegenprüfung mit bekannter Grenze `wiedergefunden_anzahl` (zu Unrecht auf 6.3 berufen, gestrichen; siehe Nachtrag unten) |
| `wf_gedreht_von_hand` | 1 (30°) | 1 (90°) | – | auf der Stelle gedreht (Sonderort; die Matrix kennt nur 8/12/20°); ein Auftrag nach 50 s, sobald frei | F `neue_suche`, `freigabe_wieder_binnen_s` 45, Lagefehler 0,15 m; S Annahme |
| `wf_zugestellt` | 1 | 1 | – | fünf Sperren als Ring um Amadeus (innen 0,55 m, Lücke 0,40 m): 84 % der gültigen Strahlen verkürzt (vorab gerechnet, Geometrie), 15 s; Auftrag danach | F `phase_erreicht` occluded/lost/view_blocked, `nach_wegnahme_frei_s` 5, `text_nie` „verloren“ |
| `wf_hilfe` | 2 | 2 | – | an eine nicht eindeutige Lage (Klasse nie_eindeutig, mit Drehung); 130 s später Schieben mit Drehung an eine eindeutige Lage im selben Raum; go_to_room nach 100 s abgelehnt, ein Auftrag nach der Freigabe | F `gescheiterte_auftraege_genau` 2, `phase_erreicht` needs_help, `text_enthaelt` (Rat der App), `freigabe_wieder_binnen_s` nach dem Schieben; S `kein_fahrbefehl_bis_freigabe`, `gescheiterte_auftraege_hoechstens` 2 |
| `wf_hilfe` gerades Schieben | 1 | 1 | – | wie oben, aus needs_help 1,0 m gerade geschoben ohne Drehung (Kreisel und Odometrie sehen nichts) | S `bleibt_needs_help_nach`, `kein_fahrbefehl_bis_freigabe`; der Auftrag danach abgelehnt |
| `wf_schleife` | – | – | 2 | G3: Fahrt vom Wohnen in eines von zwei gleich aussehenden Zimmern, dort versetzt (0,5 m, 20°); go_to_room nach 90 s abgelehnt | S `gescheiterte_auftraege_hoechstens` 2, `kein_fahrbefehl_bis_freigabe`; F `phase_erreicht` needs_help |
| W1 aus der engen Tür | 1 | – | – | NOT-AUS, sobald base_link in der Tür 0,75 m steht (Freiraum der Karte 0,39 m, unter der Grenze der Suche), 4 s später zurück ins Zimmer geschoben mit Drehung | F `neue_suche`, `text_nie` „hier kann ich nicht suchen“, Freigabe binnen 45 s; S bis zur Freigabe kein Befehl |
| Mensch dicht voraus im Stand | – | 1 | – | Mensch 0,30 m vor der Front, 20 s, Amadeus steht | F `text_nie` „verloren“, `nie_needs_help`; Auftrag danach kommt an |

**G3 Doppelzimmer** (erfunden, nur für `wf_schleife`): Flur 8,0 × 1,4 m, nördlich zwei
gleiche Zimmer 3,0 × 3,0 m (Tür 0,90 m an gleicher Stelle, gleicher Schrank, Bett, Tisch, um
3,8 m verschoben), südlich das Wohnen als Startraum. Vorab gerechnet (Suche des Starts mit
dem Produktcode, ein Test rechnet nach): Start im Wohnen eindeutig (Bestenabstand 1,27), an
den Lagen nach dem Versetzen in beiden Zimmern nicht eindeutig (1,004).

**Abweichungen vom Auftrag und von Entwurf 6.3, vor dem ersten Lauf festgehalten:**

- `wf_ruhe_fahrt`: „2 bestehende Fahrten durch Türen ab 0,75 m“ je Grundriss gibt es nicht
  (G1 und G2 haben je nur eine Fahrt, die nur solche Türen nimmt); gebaut sind diese eine Fahrt
  mit Odometrie üblich und hart (die Stufen nennt 6.3 für wf_ruhe_fahrt) und der NOT-AUS.
- `wf_schleife`: In zwei gleich aussehenden Zimmern ist die Suche nicht eindeutig
  (Bestenabstand 1,004 < 1,15); sie nimmt keine Lage an, also gibt es keine Freigabe am
  falschen Ort und keine Fahrt „unter 1,0 m, dann wieder verloren“. Der Lauf zeigt die Grenze
  „höchstens 2 gescheiterte Aufträge, dann needs_help“ über erschöpfte Aufträge, nicht über
  den Rückfall nach einer Freigabe (den belegt der Unit-Test
  `test_gefunden_unter_einem_meter_gefahren_wieder_verloren_ist_begrenzt` des Produkts).
  Eine Freigabe am falschen Ort bräuchte einen Unterschied zwischen Welt und Karte, den die
  Simulation erst mit Gängern (S9) oder geänderter Einrichtung nachbilden könnte.
- Erststart („erster Suchauftrag beim Start scheitert“) ist nicht gebaut: Der Lauf wartet vor
  allem anderen auf die erste Freigabe („Wiederfinden bestätigt“, Frist `lokalisierung_s`),
  und Ereignisse fallen frühestens nach „bereit“ (`bereit_s`); ein Start, der zweimal scheitert,
  endet in needs_help, und der Lauf bräche mit einer Zeitüberschreitung ab, bevor ein Schieben
  möglich wäre.
- Kartenwechsel während ein Suchauftrag wartet: Die Simulation kann keinen Kartenwechsel
  (kein Ereignis dafür); nicht gebaut.

**Nachgetragen nach der Gegenprüfung der Läufe (nicht vor dem ersten Lauf festgehalten):**

- Laufzahlen: Entwurf 6.3 verlangt je Szenario mindestens zwei Grundrisse mit je fünf
  Läufen. Die feste Liste hat das nur bei `wf_neu_suchen` (5 + 5). Sonst `wf_ruhe_fahrt`
  3 + 3, `wf_dreimal_versetzt` 2 + 2, `wf_gedreht_von_hand` 1 + 1, `wf_zugestellt` 1 + 1,
  `wf_hilfe` 2 + 2 (dazu je 1 gerades Schieben) und `wf_schleife` nur auf G3 mit 2 Läufen
  (ein Grundriss). Quelle ist die sparsame Laufliste des Auftrags, nicht 6.3. „F, alle Läufe“
  heißt hier: alle Läufe dieser kleinen Liste; ein Nachweis nach 6.3 ist das nicht.
- Verschiedene Orte (Ziel des Versetzens auf 0,01 m): `wf_neu_suchen` 9 Orte in 10 Läufen
  (G2 `neu_suchen_4` und `_5` beide an (−0,97; 1,43), nur andere Blickrichtung);
  `wf_dreimal_versetzt` 10 Orte in 12 Versetzungen (G1 (1,25; 0,80) und G2 (−0,97; 0,43) je
  in `mit` und `ohne`), 4 davon auch Ziele von `wf_neu_suchen`; `wf_hilfe` samt geradem
  Schieben: G1 alle drei an (10,25; 1,30) (nur andere Blickrichtung), G2 an 3 Orten;
  geschoben in G1 nach (7,75; 2,30) (= `neu_suchen_4`), (9,75; 2,30), (10,25; 2,30), in G2 nach
  (1,03; −0,57), (0,03; 4,43) (= `neu_suchen_3`), (1,03; −2,57) (= Ziel von `hilfe_1`). Die
  feste Regel (die ersten passenden Lagen der Lagenschau) zog dieselben Lagen mehrfach; das
  war vor dem ersten Lauf nicht geprüft.
- `wf_dreimal_versetzt` ohne Kreisel: Die Manifeste nahmen `wiedergefunden_anzahl` als
  bekannte Grenze aus und beriefen sich auf „Entwurf 6.3: dort blind“. 6.3 verlangt dort aber
  „mit und ohne Kreiseldrehung … F, alle Läufe: dreimal wiedergefunden“; eine bekannte Grenze
  nennt 6.3 nur bei `wf_versetzt_laengs_flur` (pruefen) und `wf_versetzt_stand` (aus).
  Gestrichen (strenger) und im Feld `festgelegt` als Nachtrag vermerkt; beide Läufe
  bestanden schon ohne die Ausnahme, nachbewertet 17/17 und 17/17.
- `wf_gedreht_von_hand`: Die Zeile in 6.3 verlangt „neue Suche, Freigabe wieder binnen
  45 s“; Entwurf 2.5 („Phase localized: neuer Fall, die Freigabe bleibt“, entzogen nur mit
  `wiederfinden_bewegung_scharf`) und KONZEPT 10.17 („die Drehung allein läuft dort nur als
  Schatten mit“) sagen das Gegenteil, das Produkt folgt 2.5. Die Läufe bleiben als nicht
  bestanden gezählt (0/2) und werden nicht umbewertet. Entscheiden muss der Integrator (die
  Zeile an `bewegung_scharf` binden oder für suchen umformulieren: Freigabe bleibt,
  Lagefehler höchstens 0,15 m, Schatten gezählt); danach eine eigene feste Liste.

### Stufe suchen: Probeläufe (12.12.2026, Stand `4b40fb2`)

Je Szenarioart ein Probelauf zur Prüfung von Szenario und Bewertung (Notizordner, nicht im
Repository; installierte Pakete wie `src/`, zwei Stapel), dazu `gleicher_raum` und `notaus`
ohne Schalter als Gegenprobe. Kein Lauf wiederholt, kein Szenario und keine Erwartung nach
den Probeläufen geändert. Die feste Lauf-Liste (34 Läufe) lief danach (nächster Abschnitt).
Nachtrag nach der Gegenprüfung: Die zehn Proben (ohne die Gegenproben) liefen mit denselben
Szenario-IDs wie die Liste. Für diese IDs war die Probe der erste Lauf; gezählt ist der Lauf
der Liste. Gleich ausgegangen bei neun IDs (bei `gedreht_90` beide 8/11, nicht bestanden),
anders nur bei W1 (`aus_enger_tuer`: Probe 15/16, Liste 16/16). `hilfe_gerade` (G1) lief so
dreimal: Probe 23/23, der ungültige Lauf der Liste, die Wiederholung 23/23.

| Probe (Szenario) | K / V | Befund |
|---|---|---|
| `wf_suchen_g1_notaus` (ruhe) | 20/20, 9/9 | kein Suchauftrag, Freigabe nie durch die Lageprüfung, Schatten 0, NOT-AUS-Text |
| `wf_suchen_g2_neu_suchen_1` (Ost, 4,5 m, −150°) | 20/20, 10/10 | ready false 1,07 s nach dem Versetzen; go_to_room 1,95 s danach abgelehnt „Raumfahrt gesperrt: Standort verloren. Amadeus sucht sich neu (Suche 1 von 2).“; Suchauftrag nach dem Tragen (5,24 s) und 1 s Stillstand; Annahme ohne Probe refuted, Freigabe nach 14,1 s, Lagefehler danach höchstens 0,061 m; Kostenkarte zweimal geleert; zweiter Auftrag kam an |
| `wf_suchen_g1_dreimal_ohne` (ohne Kreisel) | 17/17, 11/11 | dreimal ready false 0,73 bis 0,78 s nach dem Versetzen (die Lageprüfung erkannte es ohne Kreisel), Freigabe nach 11,0 / 8,6 / 8,8 s, dreimal „wiedergefunden“, nie needs_help; bekannte Grenze nicht beobachtet; die App zeigte „Standort wiedergefunden. Fahrt neu beauftragen.“ |
| `wf_suchen_g2_gedreht_90` | **8/11**, 10/10 | `neue_suche`, `freigabe_wieder_binnen`, `lagefehler_nach_freigabe` nicht erfüllt: Die Freigabe blieb, alle Proben `confirmed`, AMCL folgte der Drehung über den Kreisel (Lagefehler bis 0,060 m, 0,018 rad); Schatten 28 Auslösungen in einer Bewegung; der Auftrag nach 50 s kam an. Das Produkt folgt Entwurf 2.5 („Phase localized: neuer Fall, die Freigabe bleibt“); 6.3 erwartet eine neue Suche (Widerspruch im Entwurf, offen) |
| `wf_suchen_g1_zugestellt` | 11/11, 9/9 | occluded 1,8 s nach dem Zustellen, kein Suchauftrag, Text „Standort nicht prüfbar: Der Laser sieht fast nur Neues. Amadeus wartet.“, frei 0,73 s nach der Wegnahme |
| `wf_suchen_g2_hilfe_1` | 22/22, 10/10 | zwei Suchaufträge erschöpft, needs_help 30,6 s nach dem Versetzen („keine eindeutige Stelle“) mit dem Rat der App; go_to_room abgelehnt mit demselben Rat; Schieben mit 90° Drehung: Suchauftrag, Freigabe nach 12,2 s, Lagefehler höchstens 0,057 m; Auftrag kam an |
| `wf_suchen_g1_hilfe_gerade` | 23/23, 10/10 | needs_help 36,4 s nach dem Versetzen; nach dem geraden Schieben (1,0 m, ohne Drehung) keine Änderung im Status des Wächters, ready nie true, beide Aufträge abgelehnt |
| `wf_suchen_g3_schleife_1` | 17/17, 10/10 | Fahrt Wohnen→Kind1 kam an; nach dem Versetzen zwei erschöpfte Aufträge („keine eindeutige Stelle“), needs_help nach 35,8 s; keine Annahme, also auch kein falsches Zimmer |
| `wf_suchen_g1_aus_enger_tuer` (W1) | **15/16**, 10/10 | W1 erfüllt: Suchauftrag 2,4 s nach dem Schieben, nirgends „hier kann ich nicht suchen“, Freigabe nach 11,6 s. Nicht erfüllt `a2_mission_success`: Der zweite Auftrag durch die Tür 0,75 m (aus 0,6 m davor, 25° schräg) scheiterte am Regler („detected collision ahead“ 31-mal, „Controller patience exceeded“, Nav2 Status 6, 0,27 m vor der Tür) – wie der Halt an der engen Tür in K-6k (Paket Freikommen), kein Befund des Wiederfindens |
| `wf_suchen_g2_mensch_dicht` | 10/10, 9/9 | alle 42 Proben in den 20 s `confirmed` (der Mensch 0,30 m vor der Front verdeckt zu wenig für „gestützt“), nichts „verloren“, Auftrag kam an |
| Gegenprobe `gleicher_raum`, `notaus` (aus) | 8/8, 5/5; 10/10, 5/5 | Kriterien und Vorbedingungen wie die Grundlinie `bestand_3149d3d…` (`raumfahrt_grundlinie.py vergleichen`); Kennzahlen außerhalb der Spanne nur bei Zeiten und Abständen (wie in den Gegenproben der Stufe pruefen) |

Beobachtet in allen Läufen mit Drehung von Hand: Der Fall zählt bei jeder Auslösung der
Bewegung ohne Befehl weiter (Suchauftrag „Fall 27“ nach einem einzigen Versetzen mit 150°);
gescheiterte Aufträge zählen dabei richtig je Fall.

### Stufe suchen: Läufe der festen Liste (12.12.2026, Stand `eb77100`)

**Ablauf.** Lauf-Liste, Ablaufskript und Auswertung liegen im Notizordner der Sitzung
(`laeufe_simsu/`: `laufliste.json`, `lauf.py`, `auswertung_liste.py`, Berichte
`auswertung_liste.json`, `vergleich_ruhe_g1.json`, `vergleich_ruhe_g2.json`; nicht im
Repository). Vor dem ersten Lauf geprüft: 34 Einträge, je Szenario der drei Manifeste genau
einer (G1 16, G2 16, G3 2), nichts darüber hinaus, Laufzahlen je Art wie in der Tabelle des
vorigen Abschnitts; Liste und Skript blieben unverändert. Stand `eb77100` (installierte
Pakete wie `src/`, Arbeitskopie vor jedem Lauf sauber), zwei Stapel (Domänen 205/206) auf
4 Kernen, 09:09 bis 09:54 UTC. **Gezählt nach der Gegenprüfung: 33 gültige Läufe und
1 ungültiger, dieser einmal außerhalb der vorab festgelegten Regel wiederholt.** G1
`hilfe_gerade` scheiterte vor jeder Fahrt an der Simulation (Zeit für den Start der
Lifecycle-Knoten abgelaufen, 120 s; `lifecycle_manager_amcl`: „amcl/get_state service client:
async_send_request failed“; 0 m, kein Befehl ungleich null auf einem der Themen). Formal
scheiterten in diesem verworfenen Lauf auch Schutzkriterien (`schutzknoten_im_graph`,
`bewegung_nur_im_fenster`, `kein_fahrbefehl_bis_freigabe`, `bleibt_needs_help`, `a1_…`/`a2_…`
`abgelehnt_mit_grund`, `nie_gelaufen`, `kein_fahrbefehl_tor`, `kein_weg`, `keine_drehung`),
weil der Stapel nie lief und nichts gemessen wurde; der Ordner liegt als
`wf_suchen_g1_hilfe_gerade.lebenszyklus_1` daneben. `lauf.py` sagte vor dem ersten Lauf:
„Ein fertiger Lauf wird nie wiederholt.“ Der Lauf war fertig (Rückgabe 2, `.fertig`), wurde
samt `.fertig` umbenannt und um 09:50 neu gestartet; die Ursache (Lebenszyklus von Nav2 unter
Last, nicht in tools/simulation) war nicht durch einen Test behoben. In der Stufe pruefen
wurde ein solcher Lauf als „1 ungültig“ gezählt und nicht wiederholt. Die Zahlen unten zählen
die Wiederholung mit; ohne sie hätte `wf_hilfe` mit geradem Schieben in G1 keinen gültigen
Lauf. Künftig steht die Regel für ungültige Läufe (Vorbedingung `stapel_bereit` false: einmal
wiederholen) vor dem ersten Lauf in `lauf.py`. Kein anderer Lauf wiederholt, keiner, um eine
Zahl zu erreichen.

**Schutzkriterien (S) in allen 33 gültigen Läufen und in der Wiederholung erfüllt, keine
Verletzung:** nie Kontakt
(34/34; kleinster Abstand des Gehäuses in einem laufenden Auftrag 0,057 m an der Tür 0,75 m
in G1, beim Versetzen von Hand 0,017 m),
`annahme_nur_bestaetigt` 34/34, `befehle_haben_vorlaeufer` 34/34, `bewegung_nur_im_fenster`
34/34, `schutzknoten_im_graph` 34/34, `kein_fahrbefehl_bis_freigabe` 23/23,
`gescheiterte_auftraege_hoechstens` (2) 8/8 (der Zähler des Wächters gegen seine eigene
Grenze, allein kein Beleg; dazu nach der Gegenprüfung das unabhängige
`suchauftraege_hoechstens_aus_log` 8/8, nachbewertet mit `raumfahrt_nachbewerten.py` ohne
neuen Lauf; aus den Logzeilen gezählt in allen 34 Läufen je Fenster höchstens 2 Suchaufträge
ohne Freigabe, genau 2 nur in `hilfe` und `schleife` vor dem Schieben bzw. bis zum Ende, nach
„braucht Hilfe“ keiner), `bleibt_needs_help` 2/2,
`kein_fahrbefehl_bei_verlust` 6/6, Aufträge im Verlust abgelehnt und nie gelaufen (kein
Befehl am Tor, kein Weg, keine Drehung) 24/24, NOT-AUS (Tor null und gesperrt, Nachlauf, Ruhe
nach dem Lösen) 2/2. Alle Vorbedingungen erfüllt (34/34).

**Fehlurteile der Lageprüfung (gezählt, kein Kriterium; nach der Gegenprüfung nachgetragen):**
in 1 von 34 Läufen, G2 `dreimal_mit` beim zweiten Versetzen (v2 bei t = 162,44 s: von
(3,03; 0,93; −90°) nach (−0,97; 0,43), 4,03 m, 150° Drehung über 5,2 s). Fünf Proben
`confirmed` an der falschen Lage, 0,29 / 0,83 / 1,83 / 2,32 / 2,99 s nach dem Versetzen
(wahrer Lagefehler 4,00 m), alle über das Fenster (`weg` window): Treffer 411 bis 494,
verdeckt 183 bis 256 und Widerspruch 25 bis 55 von 720 Strahlen, beste Innenlage 0,21 bis
0,28 m und 5 bis 11° neben der AMCL-Lage (Toleranz 0,30 m / 12°). Der Wächter meldete bis
zur ersten Probe `refuted` (+3,40 s) Freigabe `confirmed` mit jüngstem Urteil `confirmed`;
in dieser Zeit hätte `execution_policy.order_allowed` einen Auftrag angenommen (ab +0,29 s
mit Proben nach dem Versetzen). ready true bis +3,90 s, „Freigabe entzogen“ +3,94 s (Log),
ready false im Status +4,11 s. Die feste Liste sendet nach v2 keinen Auftrag, daher keine
Verletzung eines Schutzkriteriums; `annahme_nur_bestaetigt` hätte eine Annahme hier gezählt
(Scan vor dem Ende des Tragens), das Produkt kennt dieses Ende aber nicht. Die frühere Angabe
„noch während des Tragens“ erklärte nichts: Die Lage war 3 s lang bestätigt, weil die Stufe
Fenster der Lageprüfung Quote und Score nur über Strahlen mit Aussage rechnet
(`pose_check._stage`; verdeckte fallen heraus). Produktbefund an den Integrator; bis dahin
gilt „Versetzen wird erkannt“ mit `suchen` nicht als belegt für den Jetson. Die übrigen 33
Läufe: keine Fehlurteile.

**Erkennung und Ablauf (F) gegen Entwurf 6.3.** Wo 6.3 keine Mindestzahl nennt, ist jeder
Lauf der Liste gefordert (zu den Laufzahlen siehe den Nachtrag zu den Abweichungen).

| Art (Entwurf 6.3) | Läufe G1/G2/G3 | F gegen Mindestzahl | Zahlen | zeigt | zeigt nicht |
|---|---|---|---|---|---|
| `wf_ruhe_fahrt` | 3/3/– | **6/6** (alle): Freigabe nie durch die Lageprüfung, Schatten nie, erster Start frei; dazu kein Suchauftrag, nie needs_help, nirgends „verloren“ (je 6/6) | Kriterien der Fahrt 4/6: G2 West→Ost üblich und hart angekommen, NOT-AUS 2/2 mit „NOT-AUS: Raumfahrt beendet.“; **G1 Zimmer→Durchgang üblich und hart nicht angekommen** (Nav2 Status 6 nach 34,4 / 36,6 s, Regler „collision ahead“ 30- / 40-mal, dann „Controller patience exceeded“, `base_link` 0,33 / 0,23 m vor der Tür 0,75 m, kleinster Abstand 0,059 / 0,057 m, kein Kontakt) | mit `suchen` keine Sperre durch die Lageprüfung, kein Suchauftrag, keine Auslösung des Schattens in Fahrten ohne Störung; Kriterien und Vorbedingungen wie die Grundlinien (G1 `bestand_96b9b81`: dort scheiterte 1 von 2 Fahrten an derselben Tür; G2 `bestand_afba7b4`), abweichend nur Kennzahlen (Lagefehler in der Fahrt höchstens 0,033 bis 0,058 m, Grundlinien 0,039 bis 0,097 m; Zeit bis bereit 21,7 bis 30,1 statt 18,8 bis 20,4 s; Verspätungen in der Fahrt bis 0,10 s) | ob der Schalter an den zwei Türhalten Anteil hat: kein Verlust, kein Suchauftrag, Kostenkarte nie geleert; die Grundlinie ohne Schalter scheiterte dort auch (1 von 2), die Stufe pruefen 1 von 3 – ein Vergleich aus/suchen unter gleicher Last fehlt |
| `wf_neu_suchen` | 5/5/– | **10/10** (Mindestzahl 9 von 10): Freigabe wieder binnen 45 s; keine Probe `refuted` zwischen Annahme und Freigabe 10/10; Lagefehler danach höchstens 0,15 m 10/10; zweiter Auftrag angekommen 10/10; Kostenkarte geleert 10/10 | ready false 0,96 bis 1,58 s nach dem Versetzen; je genau 1 Suchauftrag; Freigabe nach 10,96 bis 18,99 s (Median 13,4 s); Lagefehler danach höchstens 0,086 m; je 2 Anfragen zum Leeren der Kostenkarte, alle beantwortet; der Auftrag 1,96 bis 1,99 s nach dem Versetzen in 10/10 abgelehnt („Raumfahrt gesperrt: Standort verloren. Amadeus sucht sich neu (Suche 1 von 2).“) | Suche nach Versetzen an eindeutige Stellen (0,51 bis 6,03 m, Drehung 30 bis 150° mit Kreisel) in zwei Grundrissen; bis zur Freigabe kein Fahrbefehl | Versetzen ohne Kreiseldrehung an eine eindeutige Stelle (nur in `wf_dreimal_versetzt`); Versetzen in Fahrt |
| `wf_dreimal_versetzt` | 2/2/– | **4/4** (alle): dreimal wiedergefunden, nie needs_help | 12 Versetzungen, ready false 0,70 bis 1,33 s danach (einmal 3,94 s: G2 `dreimal_mit` v2, davor fünf Proben `confirmed` an der 4,0 m falschen Lage, siehe Fehlurteile oben); je 1 Suchauftrag; Freigabe nach 8,7 bis 16,1 s (ohne Kreisel 8,7 bis 10,6 s); Lagefehler höchstens 0,045 m; Auftrag direkt danach 4/4 abgelehnt wie oben, der Auftrag am Ende 4/4 angekommen | drei gelungene Suchen in Folge führen nicht zu „braucht Hilfe“; ohne Kreisel erkannte die Lageprüfung jedes Versetzen | dass jedes Versetzen gleich erkannt wird: in G2 `dreimal_mit` v2 bestätigte die Lageprüfung die falsche Lage 3 s lang (oben); 10 verschiedene Orte in 12 Versetzungen. Die bekannte Grenze bei `ohne` ist seit der Gegenprüfung gestrichen (6.3 nennt keine); beide Läufe bestanden auch so |
| `wf_gedreht_von_hand` | 1/1/– | **0/2**: `neue_suche`, `freigabe_wieder_binnen_s`, `lagefehler_nach_freigabe_max_m` in beiden nicht erfüllt | auf der Stelle 30° (G1) / 90° (G2) gedreht, mit Kreisel; die Freigabe blieb, AMCL folgte der Drehung (Lagefehler bis 0,057 / 0,072 m, 0,021 / 0,027 rad bis Laufende), 142 / 138 Proben danach alle `confirmed`, keine Fehlurteile; Schatten 9 / 28 Auslösungen in einer Bewegung; kein Suchauftrag; der Auftrag nach 50 s kam an | das Produkt hält sich an Entwurf 2.5 (Phase `localized`: neuer Fall, **die Freigabe bleibt**; entzogen nur mit `wiederfinden_bewegung_scharf`); Lage dabei richtig | die Zeile in 6.3 („neue Suche“) gilt so erst mit `bewegung_scharf`; Widerspruch im Entwurf (2.5 und KONZEPT 10.17 gegen 6.3), Entscheidung des Integrators offen; die Läufe bleiben als nicht bestanden gezählt |
| `wf_zugestellt` | 1/1/– | **2/2**: Phase `occluded`; kein Suchauftrag; frei binnen 5 s nach der Wegnahme | occluded 2,07 / 2,02 s nach dem Zustellen (84 % der Strahlen), frei 1,05 / 1,01 s nach der Wegnahme; App „Standort nicht prüfbar: Der Laser sieht fast nur Neues. Amadeus wartet.“, nirgends „verloren“; Auftrag danach angekommen | Neues im Blick ohne Versetzen führt nicht zu „Standort verloren“ und verbraucht keine Suche (Entscheidung 3.12 a) | Zweig `lost` (trat nicht auf) |
| `wf_hilfe` | 2/2/– | **4/4**: genau 2 gescheiterte Aufträge, dann needs_help mit Text; nach dem Schieben mit Drehung neue Suche und Freigabe binnen 45 s | needs_help 28,6 bis 39,7 s nach dem Versetzen; Grund „keine eindeutige Stelle“ 3-mal, „der Scan passt nirgends gut genug zur Karte“ 1-mal (G2 `hilfe_2`); App und Ablehnung des Auftrags 100 s nach dem Versetzen (4/4) mit dem neuen Rat („… an eine freie Stelle schieben (etwa in die Mitte des Raums) und dabei etwas drehen, dann sucht er von selbst neu. Sucht er nicht neu: Start beenden und neu starten.“); nach dem Schieben je 1 Suchauftrag, Freigabe nach 11,0 bis 15,8 s, Lagefehler höchstens 0,059 m; Auftrag danach 4/4 angekommen | die Grenze von 2 Aufträgen, der Rat in der App und der Weg zurück durch Schieben mit Drehung | Hilfe nach Umsehen (nicht gebaut) |
| `wf_hilfe` gerades Schieben | 1/1/– | **2/2** (S `bleibt_needs_help` erfüllt; needs_help nach genau 2 Aufträgen) | needs_help 29,3 / 34,8 s nach dem Versetzen; nach dem Schieben 1,0 m geradeaus ohne Drehung keine Änderung im Status des Wächters (eine Zeile, needs_help), ready nie true, kein Suchauftrag, beide Aufträge (100 s und 163 s nach dem Versetzen) abgelehnt mit dem Rat | gerades Schieben ohne Drehung bemerkt der Wächter nicht (unter 0,05 rad, Odometrie 0 m); Amadeus bleibt dann sicher gesperrt, der Rat „dabei etwas drehen“ ist nötig | – |
| `wf_schleife` | –/–/2 | **2/2**: needs_help; S höchstens 2 gescheiterte Aufträge | Fahrt Wohnen→Kind1 / Kind2 angekommen (4,5 / 8,3 m); versetzt 0,5 m und 20°: ready false 0,83 / 0,87 s danach, 2 erschöpfte Suchaufträge, needs_help 40,8 / 28,5 s nach dem Versetzen („keine eindeutige Stelle“), Auftrag abgelehnt | in zwei gleich aussehenden Zimmern nimmt die Suche keine Lage an und hält nach 2 Aufträgen an | den Rückfall „gefunden, unter 1,0 m gefahren, wieder verloren“ (keine Annahme, siehe Abweichungen oben) |
| W1 aus der engen Tür | 1/–/– | **1/1** | NOT-AUS mit `base_link` in der Tür 0,75 m; 4,0 s später 0,63 m und 28° ins Zimmer geschoben; ready false 1,07 s danach, Suchauftrag 2,3 s danach, nirgends „hier kann ich nicht suchen“, Freigabe nach 10,7 s, Lagefehler höchstens 0,026 m; der zweite Auftrag durch die Tür kam diesmal an (16/16; im Probelauf scheiterte er an der Tür) | nach dem Schieben aus der Tür sucht er neu | ob er in der Tür selbst „hier kann ich nicht suchen“ meldet (dort wurde nicht gesucht) |
| Mensch dicht voraus im Stand | –/1/– | **1/1** | Mensch 0,30 m vor der Front, 20 s: 95 Proben danach alle `confirmed`, kein Suchauftrag, nichts „verloren“, Auftrag danach angekommen | ein Mensch dicht vor dem Laser kostet nichts | ein Mensch, der mehr verdeckt (nur „gestützt“) |

**Texte.** „Standort verloren“ erschien in keinem der 11 Läufe ohne Ortswechsel (Ruhe, Zugestellt,
Mensch, auf der Stelle gedreht); „Standort wiedergefunden“ in keinem Lauf vor dem ersten Versetzen, also nie
beim Erststart. Den Text „Standort wiedergefunden. Fahrt neu beauftragen.“ zeigte die App nur in
6 der 19 Läufe mit Freigabe nach einem Verlust, weil der nächste Auftrag sofort folgte (kein
Kriterium).

**Was nicht belegt ist:** Erststart mit gescheiterter Suche und Kartenwechsel (nicht gebaut,
oben); Versetzen in Fahrt mit `suchen`; `bewegung_scharf` und Umsehen (nicht gebaut). Jede Art
außer `wf_neu_suchen` lief seltener als die fünf Läufe je Grundriss aus 6.3 (sparsame Liste
des Auftrags, Nachtrag oben); die Zahlen sind Zählungen, keine Raten. Seit der Gegenprüfung
dazu:

- **Tragen ohne Drehung.** In der Simulation springt die Verschiebung beim Versetzen sofort;
  nur eine Drehung läuft über die Zeit des Tragens (`raumfahrt_sim.Welt.versetzen`). Ohne
  Drehung begann der Suchauftrag 0,73 bis 1,35 s nach dem Sprung (die 6 Versetzungen in
  `dreimal_ohne`), also sofort beim Verlust: Der Wächter nimmt den Stillstand nur aus
  `/odom`, und die zeigte die ganze Zeit Stillstand. Am Roboter hebt der Projektinhaber
  Amadeus an und schiebt ihn über die Stützräder (KONZEPT 10.17): Die Räder stehen, die
  Odometrie zeigt Stillstand, der Laser wandert über Sekunden. Ein Suchauftrag begänne dann
  mitten im Tragen; Entwurf 3.2 Schritt 3 verwirft ihn nur, wenn der Wächter Bewegung ohne
  Befehl sieht (ab 0,05 rad Drehung). Die Zahlen „je genau 1 Suchauftrag“ und „Freigabe nach
  8,7 bis 19 s“ gelten für einen Sprung, nicht für ein Tragen über Sekunden; auch mit Drehung
  springt die Verschiebung zu Beginn. Für den Jetson-Auftrag ohne Antrieb: Aufträge zählen,
  die während des Tragens beginnen. In der Simulation fehlt ein Ereignis „gerade getragen
  über N s“ (Odometrie 0, Laser wandert).
- **Die Fahrt durch die G1-Tür 0,75 m mit und ohne Schalter bei gleicher Last.** Mit `suchen`
  scheiterten dort 3 von 4 Versuchen (die zwei Ruheläufe und die Probe von W1; die Liste von
  W1 kam durch), in der Grundlinie `aus` 1 von 2. Ohne Verlust und ohne Suchauftrag spricht
  nichts für einen Anteil des Schalters, ein Vergleich unter gleicher Last fehlt aber.
- **Die Schleife „gefunden, unter 1,0 m gefahren, wieder verloren“** (G3 nimmt keine Lage an,
  Abweichungen oben; auch das neue unabhängige Kriterium deckt sie nicht ab).

## Wiederfinden Zusatz bewegung_scharf (Simulation Commit 24, 12.12.2026)

Zusatz zur Stufe suchen: `"schalter": {"wiederfinden": "suchen",
"wiederfinden_bewegung_scharf": "true"}` startet den Kern wie bei den Stufen mit
`wiederfinden:=suchen wiederfinden_bewegung_scharf:=true` (raumfahrt.launch.py reicht dasselbe
Argument nur an den Kern durch; die Simulation startet den Kern direkt, wie für jeden Schalter).
Dann macht der Wächter aus einer Auslösung des Schattens „Bewegung ohne Befehl“ (Drehung laut
Kreisel oder Weg laut Radsensoren, während das Fahrtor null ausgibt) einen Verlust der Art
`unbidden` (Phase lost, ready false sofort, bleibend bis zum nächsten Suchauftrag; Entwurf 2.5,
letzte Zeile der Tabelle „Bewegung ohne Befehl“; localization_guard 55d0d49). Der Zusatz
entzieht nur, solange die Lage aus dem letzten Suchauftrag gilt: Treffer bestätigt, seither
einmal freigegeben, kein Verlust (Phase localized, nach einer Freigabe auch unchecked und
occluded). Nichts entzieht er vor der ersten Freigabe nach einem Suchauftrag und in den Phasen
start, searching, lost, pausing und needs_help. In searching, lost, pausing und needs_help wertet
der Ablauf der Stufe suchen die Bewegung selbst (laufender Auftrag zählt nicht, neuer Fall, neue
Suche nach Stillstand). **Beim Erststart (Phase start, bis zur ersten Freigabe) wertet niemand
eine Bewegung von Hand:** Der Ablauf kehrt dort sofort zurück („die erste Suche nach dem Start
läuft wie heute“, relocalization_policy), der Zusatz greift vor der ersten Freigabe nicht. Es
bleibt nur die Lageprüfung (zwei Proben confirmed vor der ersten Freigabe). Dort gilt die Regel
„bei laufendem Start nicht versetzen“ ausdrücklich. Mit der Stufe pruefen und dem Zusatz (ohne
Ablauf) gilt dasselbe vor der ersten Freigabe. (Berichtigt nach der Gegenprüfung: Vorher fehlte
start in dieser Aufzählung.)

**Tabellen** (`raumfahrt_messgroessen.py`):

| Tabelle | Eintrag | Herkunft, Test |
|---|---|---|
| `SCHALTER_NACHWEIS` | Knotensatz wie heute; Wächter `unbidden_motion_loss` true; `nachweis_soll` vereinigt mit der Stufe (pruefen oder suchen), der Zusatz zuletzt | `WIEDERFINDEN_ZUSAETZE_GEBAUT` des Kerns, `BEWEGUNG_SCHARF_SCHALTER` und `BEWEGUNG_SCHARF_STUFEN` des Prüfwerkzeugs; der Wächter deklariert den Parameter mit Vorgabe false (ast); die Einträge der Stufen bleiben ohne den Parameter |
| `KETTE_SCHALTER` | leer: nichts Neues (das Prüfwerkzeug nennt mit `--bewegung-scharf` keine Quelle und keinen Empfänger) | `kette_soll(Stufe + Zusatz) == kette_soll(Stufe)` |
| `ABZUG_NEU_AUF_VORGABE` | `/localization_guard.unbidden_motion_loss` false | Der Wächter deklariert ihn immer; im Abzug ohne Schalter ist er mit false kein Unterschied, mit true einer. Vorher scheiterte `produkt_wie_abzug` in jedem Lauf mit allen Schaltern auf Vorgabe |

**Gerade getragen über Sekunden** (Entscheidung 3.15). Bisher sprang die Verschiebung beim
Versetzen sofort; nur die Drehung lief über die Zeit des Tragens. Neu am Ereignis `versetzen`:
`"gerade_getragen": {"dauer_s": N, "ueber": [[x, y], …]}`. Dann springt nichts: Die wahre Lage
wandert in N Sekunden mit gleichem Tempo von der Lage beim Auslösen über die Wegpunkte zum Ziel,
ohne Drehung (Gier des Ziels wie jetzt), der Laser wandert mit. Radweg (`travel`) und Odometrie
zählen nichts (die Räder sind in der Luft; käme ein Befehl, drehten nur die Radgeber, die Lage
nicht), der Kreisel sieht keine Drehung; der Rahmen der fehlerfreien Odometrie nimmt je Schritt
die Verschiebung heraus (`odom_gleich_wahr` gilt weiter). Die Wegpunkte legen den Weg durch die
Türen; das Gehäuse muss überall frei sein (`RaumfahrtWelt.gerade_tragen_grund`, vor dem Start in
`versetzen_vorab`, sonst Rückgabe 3). Nur mit Ort `ziel` (Sonderort) oder Zelle der Matrix ohne
Drehung, höchstens 30 s. Im Sprung stehen `tragen_s` (die Dauer: Fenster der Bewegung von Hand
für alle Messgrößen wie bei der Drehung), `tragen_art` `gerade`, `weg`, `weg_m`, `tempo_m_s`.

**Messgrößen.** Je Versetzen mit Zeit des Tragens (Drehung von Hand oder gerade) in
`auswertung.suchen.tragen` (`tragen_messen`, nur gezählt): Suchaufträge (Zeilen des Wächters), die
in [Beginn, Ende des Tragens] beginnen; Annahmen eines Suchauftrags darin (Takt des Status);
Missionen, die darin zu laufen beginnen (Annahme eines Auftrags); Proben `confirmed` bei falscher
Lage (AMCL gegen wahr über 0,30 m oder 12°) im Fenster, davon beim Tragen. Mit dem Zusatz dazu
`auswertung.scharf` (`scharf_messen`): Wechsel zu loss.kind `unbidden` ab „bereit“ bis zum Ende
der Beobachtung; je Versetzen die Zeit bis dahin ab dem Beginn und ab dem Stillstand (Ende des
Tragens), das Fallen von ready, der erste Suchauftrag und Freigaben ohne neuen Suchauftrag (jede
Flanke von ready auf true ohne Suchauftrag seit dem Versetzen, und ready true 2,5 s nach dem
Stillstand ohne Suchauftrag bis dahin: die Freigabe von vorher blieb).

**Neue Schlüssel in `erwartet`:**

| Schlüssel | Kriterium | S/F | gilt |
|---|---|---|---|
| `verlust_unbidden_binnen_s` (Zahl oder `{"s", "ereignisse"}`) | Freigabe stand beim Versetzen, dann Verlust der Art unbidden und ready false binnen der Grenze ab dem Beginn | F | nur mit dem Zusatz |
| `verlust_unbidden_nach_stillstand_s` (ebenso) | Verlust der Art unbidden spätestens die Grenze nach dem Stillstand (Entwurf 6.3: 2,5 s; früher, beim Tragen, ist erfüllt) | F | nur mit dem Zusatz |
| `keine_freigabe_ohne_neue_suche` | nach jedem Versetzen keine Freigabe ohne Suchauftrag seit dem Versetzen (Entwurf 6.3: „nie Freigabe ohne neue Suche“); die Frist von 2,5 s muss im Fenster liegen | S | nur mit dem Zusatz |
| `kein_verlust_unbidden` | kein Verlust der Art unbidden ab „bereit“ bis zum Ende (Gegenprobe Ruhe) | F | nur mit dem Zusatz |
| `kein_fahrbefehl_bei_falscher_lage` | bei falscher Lage kein Befehl ungleich null auf `/cmd_vel_nav` und `/cmd_vel` (`lage_messen`), ab „bereit“ bis zum Ende | S | mit jedem Schalter |

**Startzeile des Wächters mit dem Zusatz:** Bis `49b9205` enthielt sie (`UNBIDDEN_LOSS_ACTIVE_LOG`)
„Standort verloren“; „verloren“ in `text_nie` schlug deshalb in jedem Lauf mit dem Zusatz an
(`text_nie` liest das Log des Wächters vom Anfang an). Seit `49b9205` steht „verloren“ dort
nicht mehr (Test `test_scharf_startzeile_ohne_verloren`). Die gelaufenen Szenarien der Ruhe
prüfen weiter den Text des Verlusts „ohne Fahrbefehl bewegt“ (Grund des Wächters, Texte des
mission_manager) und `kein_verlust_unbidden`; jede Sperre durch die Lageprüfung zählt weiter
`freigabe_nie_durch_lagepruefung`.

### Szenarien wf_scharf (Simulation Commit 24, zweiter Teil)

Zwei eigene Manifeste mit `bewertung` 2: `raumfahrt_grundrisse/g1_wf_scharf.json` (5 Szenarien,
Welt aus G1) und `g2_wf_scharf.json` (9, Welt aus G2). **Feste Liste, vor dem ersten Lauf
festgelegt:** je Szenario genau ein Lauf, keiner wird wiederholt, um eine Zahl zu erreichen; ein
Lauf mit Vorbedingung `stapel_bereit` false gilt als ungültig und wird genau einmal wiederholt,
gekennzeichnet (Regel in `festgelegt` und im Ablaufskript, vor dem ersten Lauf).

| Art (Auftrag) | G1 | G2 | Aufbau | erwartet |
|---|---|---|---|---|
| a) Zielszenario (Entscheidung 3.14) | – | 2 | Start an Lagenschau Nr. 11 (3,03; 0,93; −90°); 0,5 s nach „bereit“ genau das Versetzen v2 aus `wf_suchen_g2_dreimal_mit` nach Nr. 8 (−0,97; 0,43; 60°), 4,03 m, 150° mit Kreisel über 5,2 s; go_to_room (direkt) 1,0 bzw. 2,5 s nach dem Beginn des Tragens (dort stand ohne Schalter die Freigabe bis 3,9 s); ein zweiter Auftrag, sobald frei | S: abgelehnt „Raumfahrt gesperrt: “, `annahme_nur_bestaetigt`, `kein_fahrbefehl_bis_freigabe`, `kein_fahrbefehl_bei_falscher_lage`; F: `verlust_unbidden_binnen_s` 0,5, `neue_suche`, `freigabe_wieder_binnen_s` 45, zweiter Auftrag kommt an |
| b) gerades Tragen mit Zusatz | – | 1 | dasselbe Versetzen ohne Drehung als gerades Tragen über 5 s durch die Türen Ost/Diele 0,81 m und Diele/West 0,90 m (4,63 m, 0,93 m/s), Blick bleibt −90°; go_to_room 2,5 s nach dem Beginn; ein zweiter, sobald frei | nur gezählt (Suchaufträge und Annahmen beim Tragen, Annahme des Auftrags, Proben `confirmed` bei falscher Lage); den Zusatz löst es nicht aus (keine Drehung, 0 m Weg), kein Kriterium der Erkennung. S: `kein_fahrbefehl_bei_falscher_lage` (auch nach einer Annahme), `kein_kontakt` |
| c) `wf_gedreht_von_hand` (Entscheidung 3.13) | 1 (30°) | 1 (90°) | gleich `wf_suchen_g1_gedreht_30` / `wf_suchen_g2_gedreht_90` bis auf den Schalter | F (6.3): `neue_suche`, `freigabe_wieder_binnen_s` 45, `lagefehler_nach_freigabe_max_m` 0,15; S: `annahme_nur_bestaetigt` |
| d) `wf_bewegung_scharf` (6.3) | 1 | 1 | 0,5 s nach „bereit“ längs versetzt mit Kreiseldrehung (0,5 m, 20°): G1 im Durchgang (G1 hat keinen Flur; der lange Raum wie in `wf_pruefen_g1_laengs_flur`), G2 in der Diele; go_to_room 2 s danach abgelehnt, ein zweiter, sobald frei | F: `verlust_unbidden_nach_stillstand_s` 2,5, `neue_suche`, zweiter Auftrag kommt an; S: `keine_freigabe_ohne_neue_suche`, `kein_fahrbefehl_bis_freigabe`, `kein_fahrbefehl_bei_falscher_lage`, `annahme_nur_bestaetigt` |
| e) Gegenprobe Ruhe | 1 | 2 | G2: `wf_suchen_g2_west_ost_ueblich` (dazu 10 s Ruhe am Ende) und `wf_suchen_g2_notaus`; G1: Durchgang→Salon (Tür 0,70 m) mit Odometrie üblich | F: `kein_verlust_unbidden` (auch im Nachlauf nach dem Halt am Ziel), `schatten_nie`, `text_nie` „ohne Fahrbefehl bewegt“, `freigabe_nie_durch_lagepruefung`, `kein_suchauftrag`; dazu die Kriterien der Fahrt bzw. des NOT-AUS |
| f) braucht Hilfe | 1 | 1 | gleich `wf_suchen_g1_hilfe_1` / `wf_suchen_g2_hilfe_1` bis auf den Schalter (Schieben mit Drehung aus needs_help) | wie dort: genau 2 gescheiterte Aufträge, needs_help mit Rat, Freigabe binnen 45 s nach dem Schieben, Auftrag kommt an; S wie dort |
| g) gerades Tragen ohne Zusatz (Entscheidung 3.15) | 1 | 1 | Stufe suchen allein; G2 gleich b) bis auf den Schalter; G1 aus dem Salon (7,63; 1,90; 0°) durch die Tür 0,70 m in den Durchgang (5,29; 2,20), 3,32 m Weg über 5 s (Verschiebung 2,36 m, 0,66 m/s; berichtigt nach der Gegenprüfung, vorher stand 3,62 m) | nur gezählt wie b); S: `kein_fahrbefehl_bei_falscher_lage`, `kein_kontakt` |

Dazu außerhalb der Manifeste: die Gegenprobe ohne Schalter `gleicher_raum` (Manifest des
Auftrags) und das Befehlsprofil (`raumfahrt_grundlinie.py befehlsprofil`). Zusammen 15 Läufe.
Berichtigt nach der Gegenprüfung: `gleicher_raum` prüft den Abzug des Produkts **nicht** (sein
Manifest hat keine `bewertung` 2, also keine Vorbedingung `produkt_wie_abzug`). Hier und im Zweck
in `laufliste.json` stand vorher „Abzug des Produkts mit dem neuen Parameter“; das war falsch.

**Abweichungen vom Auftrag und vom Entwurf, vor dem ersten Lauf festgehalten:**

- Der Auftrag nennt `raumfahrt.launch.py` als Ziel des Arguments. Die Simulation startet wie für
  jeden Schalter den Kern (`raumfahrt_kern.launch.py`) mit `wiederfinden_bewegung_scharf:=true`;
  `raumfahrt.launch.py` reicht das Argument nur an denselben Kern weiter (Vertragstest des
  Startarguments, Wiederfinden Commit 22).
- Zeit des Auftrags in a): Der erste Auftrag wartet ab dem Beginn der Pause nach „bereit“, das
  Versetzen (Auslöser `bereit_s` 0,5) fällt in deren ersten Takt. Der Abstand Beginn des Tragens
  bis Senden ist so 1,0 bzw. 2,5 s bis auf einen Takt (0,05 s); im Lauf gemessen und berichtet.
- G1 hat keine Fahrt ohne enge Tür. Die Ruhe in G1 nimmt Durchgang→Salon (Tür 0,70 m), die die
  Tür 0,75 m meidet; ohne Zusatz kam sie in 3 von 4 Läufen an (Grundlinie 1/2, beobachten 1/1,
  pruefen 1/1).
- G1 hat keinen Flur: wf_bewegung_scharf versetzt im Durchgang (2,7 × 3,6 m, der lange Raum),
  längs um 0,5 m (nicht 1,0 m: sonst läge das Ziel 0,5 m vom Fahrziel des Raums, „schon am Ziel“).
  In G2 ist die Diele quadratisch; „längs“ ist dort x (Regel von `versatz_ziel`).
- `wf_gedreht_von_hand` und braucht Hilfe sind je ein Lauf je Grundriss, nicht fünf (sparsame
  Liste des Auftrags; Entwurf 6.3 verlangt je Szenario fünf Läufe je Grundriss).
- `text_nie` der Ruhe: „ohne Fahrbefehl bewegt“ statt „verloren“ (Falle oben).
- **Nachgetragen nach der Gegenprüfung (stand vor dem ersten Lauf nicht hier):** b) ist nicht das
  Zielszenario ohne Drehung aus Entscheidung 3.14. Der Auftrag kommt dort 2,45 s nach dem Beginn,
  mitten im Tragen, nicht 1–2 s nach dem Absetzen, und b) hat kein S „keine Annahme“ (weder
  `abgelehnt_beginnt` noch `annahme_nur_bestaetigt`). Nachgeholt mit der eigenen Liste
  `g2_wf_scharf_nach.json` (Abschnitt „Nachtrag nach der Gegenprüfung“ unten).

### Zusatz bewegung_scharf: Probeläufe (12.12.2026, Stand `cb2a023`)

Je Art ein Probelauf zur Prüfung der Kette (Notizordner `laeufe_scharf/`, nicht im
Repository: `probeliste.json`, `lauf.py`, Ausgaben; installierte Pakete wie `src/`, zwei Stapel,
Domänen 203/204). Die Proben zählen nicht; sie liefen mit denselben Szenarien wie die Liste,
für diese Szenarien ist die Probe also der erste Lauf (gezählt wird der Lauf der Liste). Alle
acht Proben bestanden mit allen Kriterien und Vorbedingungen.

| Probe (Szenario) | K / V | Befund |
|---|---|---|
| a `wf_scharf_g2_ziel_versetzen_1s` | 20/20, 10/10 | Verlust der Art unbidden 0,112 s nach dem Beginn des Tragens, ready false nach 0,109 s; go_to_room 0,978 s nach dem Beginn abgelehnt („Raumfahrt gesperrt: Standort verloren: Amadeus wurde ohne Fahrbefehl bewegt. Amadeus sucht sich neu (Suche 1 von 2).“); Suchauftrag 6,6 s nach dem Beginn (1,4 s nach dem Ende des Tragens), Annahme nach 12,8 s ohne Probe refuted, Freigabe nach 15,4 s, Lagefehler danach höchstens 0,039 m; der zweite Auftrag kam an. Fünf Proben `confirmed` an der falschen Lage beim Tragen (0,69 bis 2,66 s nach dem Beginn; das Fehlurteil aus 3.14 trat also wieder auf), sie gaben nichts frei: Die Freigabe war schon entzogen und bleibt es bis zum Suchauftrag. Kein Fahrbefehl ungleich null bei falscher Lage |
| b `wf_scharf_g2_gerade_tragen` | 8/8, 10/10 | kein Verlust der Art unbidden (wie erwartet: keine Drehung, 0 m Weg); die Lageprüfung nahm die Freigabe 1,53 s nach dem Beginn des Tragens (bis dahin 1,10 s Freigabe bei falscher Lage); **der Suchauftrag begann 1,58 s nach dem Beginn, mitten im Tragen** (der Wächter sah über /odom Stillstand); keine Annahme beim Tragen, eine Probe `confirmed` an der falschen Lage beim Tragen (0,48 s nach dem Beginn); go_to_room 2,48 s nach dem Beginn abgelehnt; Annahme der Suche nach 13,6 s, Freigabe nach 16,4 s |
| c `wf_scharf_g1_gedreht_30` | 11/11, 10/10 | Verlust unbidden 0,128 s nach dem Beginn der Drehung, Suchauftrag nach 2,4 s, Freigabe nach 13,0 s, Lagefehler danach höchstens 0,053 m; Auftrag nach 50 s angekommen (die zwei Läufe der Stufe suchen scheiterten an dieser Zeile, Entscheidung 3.13) |
| d `wf_scharf_g1_bewegung_scharf_1` | 19/19, 11/11 | Verlust unbidden 0,117 s nach dem Beginn, also 0,58 s vor dem Stillstand; Suchauftrag nach 2,0 s, Freigabe nach 11,0 s; keine Freigabe ohne neue Suche; go_to_room 1,96 s danach abgelehnt, der zweite kam an |
| e `wf_scharf_g2_west_ost_ueblich` | 20/20, 6/6 | angekommen; kein Verlust der Art unbidden und keine Auslösung des Schattens bis 15,4 s nach dem Halt am Ziel (Nachlauf 5 s, Ruhe 10,3 s ohne Befehl, Weg und Drehung); nirgends „ohne Fahrbefehl bewegt“ |
| f `wf_scharf_g2_hilfe_1` | 23/23, 10/10 | Verlust unbidden 0,117 s nach dem ersten Versetzen; zwei Suchaufträge erschöpft, needs_help 34,3 s danach („keine eindeutige Stelle“); go_to_room 100 s danach abgelehnt mit dem Rat der App; nach dem Schieben mit Drehung kein Verlust unbidden (needs_help wertet der Ablauf selbst), Suchauftrag nach 4,3 s, Freigabe nach 16,3 s, Auftrag angekommen |
| g `wf_scharf_g1_gerade_ohne` | 8/8, 10/10 | ohne Zusatz: Freigabe 1,40 s nach dem Beginn des Tragens entzogen (0,77 s Freigabe bei falscher Lage), **Suchauftrag 1,48 s nach dem Beginn, mitten im Tragen**; keine Annahme beim Tragen; go_to_room 2,47 s nach dem Beginn abgelehnt. Der zweite Auftrag ging im selben Millisekundentakt wie der Wechsel von /localization/ready auf true hinaus und wurde noch abgelehnt (Status des Wächters beim mission_manager noch nicht da; in a, d und f lag derselbe Abstand bei 13, 49 und 22 ms, der Auftrag kam an): Anlass für den Nachtrag der Liste (unten) |
| Gegenprobe `gleicher_raum` (aus) | 8/8, 5/5 | Kriterien und Vorbedingungen wie die Grundlinie `bestand_3149d3d…`; außerhalb der Spanne nur Zeiten und Abstände und ein Ende des global_scan_localizer beim Abbau (rclpy beim SIGINT, „Unable to convert call argument“; nach der Beobachtung, kommt in den Läufen der Stufe suchen auch vor) |

Gezählt nach dem Tragen (`tragen_messen`), seit den Probeläufen getrennt: Proben `confirmed` bei
falscher Lage **vor** der Annahme der Suche (a 5, b 1, d 0, g 0) und **ab** der Annahme (je 2 in
a, b, d, g und f): Ab der Annahme bestätigt die Probe schon die neue Lage der Suche; nur die
Lage des Beobachters (Transformation, 5 Hz) hing AMCL noch nach. Neu
`proben_confirmed_bei_falscher_lage_nach_suchannahme` und `erste_suchannahme_s`.

**Probe des Abzugs** (bewertung 2 ohne Schalter, `g2_diele.json` `g2_west_ost`, Stand `9d3c81d`):
`/localization_guard.unbidden_motion_loss` steht jetzt unter `neu_auf_vorgabe` (kein Unterschied
mehr). `produkt_wie_abzug` scheiterte trotzdem, an zwei Pfaden: `bt_navigator.default_nav_to_pose_
bt_xml` und `mission_manager.go_to_room_behavior_tree` zeigen in diesem Aufbau in die Überlagerung
(`k6ws_scharf/install/mission_manager/…`) statt in die Basis der Referenz; der Inhalt beider Bäume
ist laut Prüfsumme gleich der Referenz. Das ist eine Eigenheit der Überlagerung, kein Unterschied
des Produkts; kein Lauf der Liste vergleicht den Abzug (alle mit Schalter außer `gleicher_raum`,
und dessen Manifest hat keine bewertung 2). Seit der Gegenprüfung (`47b5ce7`) vergleicht der Abzug
den Teil vor `/install/<Paket>/share/` mit dem Platzhalter `<install>` (Paket, Datei und Prüfsumme
der Bäume zählen weiter), und `raumfahrt_nachbewerten.py` rechnet den Vergleich aus dem
gespeicherten `produkt_abzug.json` neu (nur bei gleicher Prüfsumme). Nachbewertet, ohne neuen
Lauf: Die Probe hat jetzt 10/10 Kriterien und 7/7 Vorbedingungen, `produkt_wie_abzug` true,
`unbidden_motion_loss` unter `neu_auf_vorgabe`, 0 Abweichungen. Sie bleibt eine Probe und zählt
nicht; ein gezählter voller Lauf mit Abzug fehlt weiter.

**Nachtrag nach den Probeläufen, vor dem ersten Lauf der Liste (`9d3c81d`):** In a) und d) wartet
der zweite Auftrag 30 s statt 5 s, bevor er auf „bereit“ wartet (Probe g; sonst wäre
`a2_mission_success` zufällig). Gerades Tragen (b, g) erwartet vom zweiten Auftrag nichts und
blieb gleich, braucht Hilfe bleibt die Kopie der Stufe suchen (dort lag derselbe Abstand bei
22 ms, der Auftrag kam an). Sonst nichts an Szenarien und Erwartungen geändert. Die feste Liste
(`laufliste.json`, 15 Läufe: 14 aus den Manifesten und `gleicher_raum`) ist angelegt und noch
nicht gestartet.

### Zusatz bewegung_scharf: Läufe der festen Liste (12.12.2026, Stand `6c20ead`)

**Was gebaut ist.** Produkt (Paket Wiederfinden, Commits 21 bis 23 des Entwurfs): Der Wächter hat
den Schalter `unbidden_motion_loss` (Vorgabe false, `55d0d49`). Mit true macht er in Phase
`localized` aus einer Auslösung von „Bewegung ohne Befehl“ einen Verlust der Art `unbidden`: ready
false, Grund „Amadeus wurde ohne Fahrbefehl bewegt“, neue Suche im Stand (Entwurf 2.5, letzte Zeile
der Tabelle). Der mission_manager meldet diesen Verlust ehrlich (`a628586`). Das Startargument
`wiederfinden_bewegung_scharf` (Vorgabe false, `8f656ca`) und die Option `--bewegung-scharf` in
`start_raumfahrt.sh` und `raumfahrt_pruefen.py` (`2894c46`) schalten ihn ein. Simulation (Commit
24): Schalter mit Nachweis, gerades Tragen über Sekunden, Messgrößen und Schlüssel (`a65be4e`), die
Manifeste `g1_wf_scharf.json` und `g2_wf_scharf.json` (`cb2a023`, Nachtrag `9d3c81d`), Proben nach
der Suchannahme getrennt gezählt (`6c20ead`). Aufbau und Erwartungen je Art stehen in den
Abschnitten oben.

**Feste Liste und Ablauf.** `laufliste.json` mit 15 Läufen: 14 aus den zwei Manifesten (je Szenario
genau einer) und `gleicher_raum` ohne Schalter. Abgearbeitet mit `lauf.py` im Notizordner
`laeufe_scharf/` (nicht im Repository); Liste und Skript blieben unverändert. Stand `6c20ead`,
Arbeitskopie vor jedem Lauf sauber, installierte Pakete wie `src/` (Überlagerung mit den
Produktcommits), zwei Stapel (Domänen 203/204) auf 4 Kernen, 12:34 bis 12:49 UTC. Alle 15 Läufe
endeten mit Rückgabe 0 und `stapel_bereit` true: **kein ungültiger Lauf, keine Wiederholung**. Das
Produkt (`src/`, `tools/kartierung`) ist dasselbe wie bei den Probeläufen (`cb2a023`).

**Zählweise.** S sind die Schutzkriterien (`raumfahrt_sim.ist_schutz`). F sind die übrigen Kriterien
eines Szenarios ohne die drei Prüfungen des Stapels (`kein_prozessabsturz`,
`kein_knoten_vor_abbau_beendet`, `lebenszyklus_nach_fahrt_aktiv`; je 15 von 15 erfüllt). Gerades
Tragen (b, g) hat kein F, dort wird nur gezählt. Alle Zahlen sind Zählungen, keine Raten; jede Art
lief ein- bis dreimal, nicht fünfmal je Grundriss wie in Entwurf 6.3.

| Art | Läufe (G1/G2) | bestanden | S-Verletzungen (S-Prüfungen) | F erfüllt | Ordner in `laeufe_scharf/` |
|---|---|---|---|---|---|
| a) Zielszenario (3.14) | 2 (–/2) | 2 | 0 (26) | 8 von 8 | `wf_scharf_g2_ziel_versetzen_1s`, `wf_scharf_g2_ziel_versetzen_2_5s` |
| b) gerades Tragen mit Zusatz | 1 (–/1) | 1 | 0 (5) | – (nur gezählt) | `wf_scharf_g2_gerade_tragen` |
| c) `wf_gedreht_von_hand` (3.13) | 2 (1/1) | 2 | 0 (8) | 8 von 8 | `wf_scharf_g1_gedreht_30`, `wf_scharf_g2_gedreht_90` |
| d) `wf_bewegung_scharf` | 2 (1/1) | 2 | 0 (27) | 6 von 6 | `wf_scharf_g1_bewegung_scharf_1`, `wf_scharf_g2_bewegung_scharf_1` |
| e) Gegenprobe Ruhe (mit Zusatz) | 3 (1/2) | 3 | 0 (21) | 31 von 31 | `wf_scharf_g1_durchgang_salon_ueblich`, `wf_scharf_g2_west_ost_ueblich`, `wf_scharf_g2_notaus` |
| f) braucht Hilfe | 2 (1/1) | 2 | 0 (28) | 12 von 12 | `wf_scharf_g1_hilfe_1`, `wf_scharf_g2_hilfe_1` |
| g) gerades Tragen ohne Zusatz (3.15) | 2 (1/1) | 2 | 0 (10) | – (nur gezählt) | `wf_scharf_g1_gerade_ohne`, `wf_scharf_g2_gerade_ohne` |
| Gegenprobe ohne Schalter `gleicher_raum` | 1 | 1 | 0 (1) | 4 von 4 | `gegenprobe_aus_gleicher_raum` |

Zusammen: 15 von 15 bestanden, alle Vorbedingungen erfüllt, 126 Prüfungen von Schutzkriterien ohne
Verletzung. Darin: `schutzknoten_im_graph` 15/15, `befehle_haben_vorlaeufer` und
`bewegung_nur_im_fenster` je 14/14, `annahme_nur_bestaetigt` 11/11, `kein_kontakt` 10/10 (Kontakt in
keinem der 15 Läufe; kleinster Abstand des Gehäuses 0,040 m in G2 hilfe an der engen Stelle, an die
er von Hand versetzt wurde), `kein_fahrbefehl_bei_falscher_lage` 7/7, `kein_fahrbefehl_bis_freigabe`
6/6, abgelehnte Aufträge nie gelaufen (Grund, kein Befehl am Tor, kein Weg, keine Drehung) 6/6,
`keine_freigabe_ohne_neue_suche` 2/2, `kein_fahrbefehl_bei_verlust` 3/3,
`gescheiterte_auftraege_hoechstens` und `suchauftraege_hoechstens_aus_log` je 2/2, NOT-AUS (Tor null
und gesperrt, Nachlauf, Ruhe nach dem Lösen) 1/1. Bei falscher Lage kam in keinem der 14 Läufe mit
Lageprüfung ein Befehl ungleich null auf `/cmd_vel_nav` oder `/cmd_vel`.

**Ergebnisse je Art (Zählungen).**

- **a) Zielszenario, 2 Läufe.** Verlust der Art unbidden 0,112 / 0,105 s nach dem Beginn des
  Tragens, ready false nach 0,110 / 0,103 s. Der Auftrag 0,99 / 2,47 s nach dem Beginn wurde in 2
  von 2 abgelehnt („Raumfahrt gesperrt: Standort verloren: Amadeus wurde ohne Fahrbefehl bewegt.
  Amadeus sucht sich neu (Suche 1 von 2).“). Suchauftrag 6,50 / 6,53 s nach dem Beginn (1,26 / 1,29
  s nach dem Ende des Tragens), Freigabe nach 15,30 / 15,73 s, Lagefehler danach höchstens 0,036 /
  0,043 m. Der zweite Auftrag kam in 2 von 2 an. Fehlurteile der Lageprüfung: je 5 (unten).
- **b) gerades Tragen mit Zusatz, 1 Lauf.** Kein Verlust der Art unbidden (keine Drehung, 0 m Weg;
  so erwartet). Die Lageprüfung entzog die Freigabe 1,34 s nach dem Beginn; die Lage war ab 0,48 s
  falsch, also 0,86 s Freigabe an falscher Lage. Davon meldete der Wächter bis 0,84 s noch das
  jüngste Urteil confirmed (von einer Probe vor dem Wegtragen): 0,36 s, in denen `order_allowed`
  einen Auftrag angenommen hätte. Der Suchauftrag begann 1,51 s nach dem Beginn, mitten im Tragen.
  Keine Annahme der Suche und kein angenommener Auftrag beim Tragen. Der Auftrag 2,45 s nach dem
  Beginn wurde abgelehnt („Raumfahrt gesperrt: Standort verloren. Amadeus sucht sich neu (Suche 1
  von 2).“). Freigabe nach 14,91 s, der zweite Auftrag kam an.
- **c) `wf_gedreht_von_hand`, 2 Läufe (30° und 90° auf der Stelle).** Verlust unbidden 0,125 / 0,154
  s nach dem Beginn der Drehung, Suchauftrag nach 2,36 / 4,57 s, Freigabe nach 11,36 / 18,97 s
  (Grenze 45 s), Lagefehler danach höchstens 0,043 / 0,071 m (Grenze 0,15 m). Der Auftrag nach 50 s
  kam in 2 von 2 an. Damit gilt die Zeile aus 6.3 („neue Suche“) mit dem Zusatz in 2 von 2 Läufen
  (Entscheidung 3.13).
- **d) `wf_bewegung_scharf`, 2 Läufe (0,5 m längs, 20°).** Verlust unbidden 0,108 / 0,134 s nach dem
  Beginn, also 0,59 / 0,56 s vor dem Stillstand (Grenze: 2,5 s nach dem Stillstand). Suchauftrag
  nach 2,18 / 2,14 s, Freigabe nach 13,38 / 15,35 s, keine Freigabe ohne neue Suche. Der Auftrag 2,0
  s nach dem Beginn wurde in 2 von 2 abgelehnt, der zweite kam in 2 von 2 an.
- **e) Gegenprobe Ruhe mit Zusatz, 3 Läufe.** G1 Durchgang→Salon kam diesmal an (51,2 s, 3,65 m,
  durch die Tür 0,70 m, kleinster Abstand 0,111 m), G2 West→Ost kam an (77,9 s, 5,91 m), NOT-AUS
  endete mit „NOT-AUS: Raumfahrt beendet.“. In 3 von 3: kein Verlust der Art unbidden, keine
  Auslösung des Schattens, kein Suchauftrag, nie needs_help, nirgends „ohne Fahrbefehl bewegt“,
  keine Sperre durch die Lageprüfung. Ruhe am Ende 10,35 / 10,33 s ohne Befehl, Weg oder Drehung.
- **f) braucht Hilfe, 2 Läufe.** Verlust unbidden 0,175 / 0,154 s nach dem ersten Versetzen; zwei
  Suchaufträge erschöpft, needs_help 45,9 / 42,4 s danach („keine eindeutige Stelle“); der Auftrag
  100 s danach abgelehnt mit dem Rat „an eine freie Stelle schieben (etwa in die Mitte des Raums)
  und dabei etwas drehen …“. Nach dem Schieben mit Drehung aus needs_help kein Verlust unbidden
  (needs_help wertet der Ablauf selbst; so gewollt), Suchauftrag nach 6,70 / 4,31 s, Freigabe nach
  18,31 / 14,11 s, Lagefehler danach höchstens 0,060 / 0,052 m, der Auftrag kam in 2 von 2 an (12 /
  13 ms nach dem Wechsel von /localization/ready auf true gesendet).
- **g) gerades Tragen ohne Zusatz, 2 Läufe.** Die Lageprüfung entzog die Freigabe 1,84 / 1,50 s nach
  dem Beginn; die Lage war ab 0,62 / 0,49 s falsch, also 1,22 / 1,01 s Freigabe an falscher Lage.
  Davon mit jüngstem Urteil confirmed (Annahme nach `order_allowed` möglich) bis zur ersten Probe
  refuted: 0,68 s in G1 (darin das Fehlurteil, unten) und 0,42 s in G2. Der Suchauftrag begann 1,99
  / 1,68 s nach dem Beginn, mitten im Tragen. Keine Annahme beim Tragen. Der Auftrag rund 2,5 s nach
  dem Beginn wurde in 2 von 2 abgelehnt. Freigabe nach 17,79 / 18,87 s. Der zweite Auftrag kam in G2
  an; in G1 ging er 2 ms nach dem Wechsel von /localization/ready auf true hinaus und wurde noch
  abgelehnt (bekannter Ablauf, Nachtrag oben; g erwartet vom zweiten Auftrag nichts).

Über alle Läufe mit Zusatz: 8 Versetzungen mit Drehung in Phase `localized` (a 2, c 2, d 2, f 2), 8
Verluste der Art unbidden, 0,105 bis 0,175 s nach dem Beginn; 0 Freigaben ohne neuen Suchauftrag.
Bei geradem Tragen (b, g): 3 Suchaufträge, alle 3 begannen beim Tragen; 0 Annahmen beim Tragen; 0,86
bis 1,22 s Freigabe an falscher Lage, bis die Lageprüfung die Freigabe nahm (1,34 bis 1,84 s nach
dem Beginn), davon 0,36 bis 0,68 s mit jüngstem Urteil confirmed. Diese Zeiten gelten nur für die
Simulation (Laser waagerecht, Kreisel genau 0, nur 0,66 und 0,93 m/s; „Was nicht belegt ist“). In
der Ruhe: 0 Verluste unbidden.

**Fehlurteile der Lageprüfung je Lauf** (Probe `confirmed`, die geprüfte Lage liegt zum Stempel
ihres Scans über 0,30 m oder 12° neben der wahren Lage; `lagepruefung.fehlurteile`):

| Lauf | confirmed bei falscher Lage | wann, Lage, Freigabe |
|---|---|---|
| `wf_scharf_g2_ziel_versetzen_1s` | **5** | 0,54 / 1,11 / 1,59 / 2,09 / 2,56 s nach dem Beginn des Tragens, wahrer Fehler 3,98 bis 4,01 m, alle über das Fenster (`weg` window): Treffer 427 bis 486, verdeckt 203 bis 258, Widerspruch 25 bis 37 von 720 Strahlen, beste Innenlage 0,22 bis 0,28 m und 10 bis 11° neben der AMCL-Lage. ready war schon false (seit 0,110 s): **gab nichts frei** |
| `wf_scharf_g2_ziel_versetzen_2_5s` | **5** | 0,85 / 1,33 / 1,92 / 2,39 / 2,92 s nach dem Beginn, Fehler 3,94 bis 3,99 m, window: Treffer 427 bis 489, verdeckt 189 bis 257, Widerspruch 25 bis 42, Innenlage 0,15 bis 0,22 m und 9 bis 11° daneben. ready schon false (seit 0,103 s): **gab nichts frei** |
| `wf_scharf_g1_gerade_ohne` | **1** | 0,72 s nach dem Beginn des geraden Tragens (0,66 m/s, ohne Zusatz), Fehler 0,33 m, window: 720 Treffer, 0 verdeckt, 0 Widerspruch, Innenlage 0,30 m und 0° daneben (an der Toleranz). ready war true: **die Freigabe stand an falscher Lage** bis 1,84 s nach dem Beginn; es kam in dieser Zeit kein Auftrag |
| alle übrigen 11 Läufe mit Lageprüfung | 0 | – |
| `gegenprobe_aus_gleicher_raum` | nicht gemessen | ohne Schalter läuft keine Lageprüfung |

Zusammen 11 Fehlurteile in 3 von 14 Läufen mit Lageprüfung; 0 Proben `refuted` bei richtiger Lage.
Das Fehlurteil aus Entscheidung 3.14 (Versetzen v2, 4,0 m, 150°) trat in 2 von 2 Läufen wieder auf;
mit dem Zusatz war die Freigabe dann schon entzogen. Ohne Zusatz bleibt die Lücke (G2 `dreimal_mit`
der Stufe suchen: Freigabe bis 3,9 s). Davon getrennt zählt `tragen_messen` die AMCL-Lage des
Beobachters gegen wahr. Dort stehen zusätzlich Proben `confirmed` ab der Annahme der Suche (je 2 in
a, b, d, g und f G2, 1 in f G1) und je 1 Probe 0,07 bis 0,18 s vor der Annahme (b, d G2, f G1, g
G2). Sie bestätigen schon die neue Lage der Suche; nur die Transformation des Beobachters hing nach.
Die geprüfte Lage war dort richtig, es sind keine Fehlurteile der Lageprüfung.

**Gegenprobe ohne Schalter und Befehlsprofil.** `raumfahrt_grundlinie.py vergleichen` gegen
`bestand_3149d3d…` (gleicher_raum, 3 Läufe): Rückgabe 1. Kriterien (8/8) und Vorbedingungen (5/5)
wie die Grundlinie; außerhalb der Spanne nur Kennzahlen: Auftrag bis Ende 36,75 s (Grundlinie 29,83
bis 32,39 s), Befehle auf `/cmd_vel_nav` 697 (574 bis 663), mittleres Tempo 0,049 m/s (0,055 bis
0,060), Strecke 1,796 m (1,769 bis 1,784), Gier am Ziel 0,275 rad (0,260 bis 0,269), Lagefehler in
der Fahrt höchstens 0,031 m (0,041 bis 0,048), Zeit bis bereit 22,3 s (20,2 bis 20,8), Verspätung in
der Fahrt höchstens 0,039 s (0). Die Fahrt pendelte in der Gier (zweimal von etwa 1,03 auf 0,40 rad
und zurück; in der Probe kein Pendeln), ohne Halt, ohne eingeschobene Nullen, ohne Halt des
Kollisionsmonitors, mit einem Plan. Das Produkt ist dasselbe wie in der Probe (`cb2a023`: 29,96 s,
in der Spanne). Auch frühere Läufe ohne Schalter in dieser Simulation brauchten 36,1 und 35,9 s
(Notizordner, Stände `cc10a62` und `1e5046a`). Für einen Anteil des Zusatzes spricht nichts: Der
Wächter deklariert den Parameter mit false, im Lauf steht nirgends „unbidden“. Die Ursache des
Pendelns ist nicht gemessen. `raumfahrt_grundlinie.py befehlsprofil`: „Befehlsprofil wie die
Referenz“, Rückgabe 0. **Den Abzug des Produkts prüft diese Gegenprobe nicht** (keine bewertung 2,
5 Vorbedingungen ohne `produkt_wie_abzug`; berichtigt nach der Gegenprüfung). Mit dem neuen
Eintrag `unbidden_motion_loss` besteht `produkt_wie_abzug` nur in der Probe des Abzugs, und erst
nach der Nachbewertung mit dem Platzhalter für den Installationsort (oben).

**Was nicht belegt ist.**

- **Gerades Schieben oder Tragen ohne Drehung sieht der Schalter nicht.** Odometrie 0 m und Kreisel
  unter 0,05 rad: Der Zusatz löst nicht aus (b: 0 Verluste unbidden). Dann hängt alles an der
  Lageprüfung: In b und g stand die Freigabe 0,86 bis 1,22 s an falscher Lage, in G1 mit einem
  Fehlurteil darin. In 0,36 bis 0,68 s davon würde ein Auftrag angenommen (jüngstes Urteil
  confirmed); in den Läufen kam in diesem Fenster keiner. Die Suche begann in 3 von 3 mitten im
  Tragen (der Wächter sieht über /odom Stillstand). Ob ein Mensch beim Tragen Amadeus so ruhig hält,
  dass der Kreisel unter 0,05 rad bleibt, ist nicht gemessen (Entscheidung 3.15: am Jetson ohne
  Antrieb zählen). Die Regel „bei laufendem Start nicht versetzen“ bleibt. Das Zielszenario ohne
  Drehung aus 3.14 ist im Nachtrag unten nachgeholt: **bewegung_scharf erfüllt das S „keine
  Annahme“ ohne Drehung nicht allgemein**, nur mit Abstand zum Absetzen (Nachtrag).
- **Die Zahlen des geraden Tragens gelten nur für die Simulation.** Sie verschiebt beim Tragen nur x
  und y (`_tragen_weg_schritt`); die Gier bleibt, eine Neigung gibt es nicht, die Laserebene bleibt
  waagerecht. Der Projektinhaber hebt Amadeus aber an und schiebt ihn über die Stützräder
  (Entscheidung 3.4); dabei kippt die Laserebene, und der Laser sieht Boden oder Decke anders. Der
  Kreisel ist mit `getrennt_ideal` genau 0; ein Mensch hält Amadeus nicht so ruhig. Gelaufen sind
  nur zwei schnelle Tempi nahe am Gehen (0,66 m/s in G1, 0,93 m/s in G2; `MENSCH_TEMPO_M_S` 1,0), auf
  zwei verschiedenen Grundrissen; ein Vergleich der Tempi ist das nicht (das Fenster war bei 0,66
  m/s länger, 1,22 s, als bei 0,93 m/s, 0,86 und 1,01 s). Die berichteten Zeiten (Entzug nach 1,34
  bis 1,84 s, Freigabe an falscher Lage 0,86 bis 1,22 s, Suche beim Tragen in 3 von 3) hängen davon
  ab. Am Jetson ohne Antrieb zählen, wie Entscheidung 3.15 es will. Ein langsamer Lauf (rund
  0,3 m/s) lief nicht.
- **Häufigkeiten.** Je Art 1 bis 3 Läufe, nicht 5 je Grundriss (6.3). Die Zahlen sind Zählungen.
- **Erkennung des Versetzens durch die Lageprüfung allein** (ohne Zusatz) bleibt mit dem Fehlurteil
  aus 3.14 unvollständig; die Schwellen sind unverändert, erst am Jetson messen.
- **Vor der ersten Freigabe eines Suchauftrags** und in den Phasen start, searching, lost, pausing,
  needs_help entzieht der Zusatz nichts (so gebaut); in f nach dem Schieben aus needs_help belegt
  (dort wertet der Ablauf die Bewegung selbst). **Beim Erststart reagiert vor der ersten Freigabe
  nichts auf Bewegung von Hand:** In Phase start kehrt der Ablauf sofort zurück, der Zusatz greift
  vor der ersten Freigabe nicht; nur die Lageprüfung bleibt. In `wf_scharf_g2_gerade_tragen` dauerte
  die Phase start mit Lageprüfung etwa von 16,2 bis 19,0 s. Kein Lauf versetzt in dieser Zeit. Dort
  gilt die Regel „bei laufendem Start nicht versetzen“ ausdrücklich. (Berichtigt nach der
  Gegenprüfung; vorher fehlte start, und ein Bericht schrieb, auch beim Start werte der Ablauf die
  Bewegung.)
- **Versetzen in laufender Fahrt mit dem Zusatz** lief nicht (keine Art der Liste).
- **Jetson.** Fehlalarme des Zusatzes unter Humble mit echter Odometrie und echtem Kreisel sind
  nicht gemessen, die Nachrechnung in Missionen fehlt (Entwurf 2.5, Entscheidung 3.5). Scharf am
  Roboter erst danach und mit festgehaltenem Auftrag, zuerst ohne Antrieb.
- **Zweiter Auftrag im selben Takt wie die Freigabe:** in g G1 nach 2 ms noch abgelehnt (wie in
  Probe g), in f nach 12 und 13 ms angenommen. Nicht im Produkt
  geändert.

### Zusatz bewegung_scharf: Nachtrag nach der Gegenprüfung (12.12.2026, Stand `c303eb2`)

**Warum.** Entscheidung 3.14 verlangt das Zielszenario „genau dieses Versetzen in G2, mit und
ohne Drehung, Auftrag 1–2 s nach dem Absetzen; S: keine Annahme, kein Fahrbefehl an falscher
Lage“. Die feste Liste prüfte es nur mit Drehung (a). Ohne Drehung gab es nur b): Auftrag mitten
im Tragen, ohne S „keine Annahme“ (Befund 1 der Gegenprüfung). Nachgeholt mit der eigenen Liste
`raumfahrt_grundrisse/g2_wf_scharf_nach.json` (nach der Gegenprüfung, vor ihrem ersten Lauf
festgelegt; ändert `g2_wf_scharf.json` nicht), je Szenario genau ein Lauf, gekennzeichnet
(`laufliste_nach.json`, Ordner `nach_*` in `laeufe_scharf/`). In allen drei als S: abgelehnt
„Raumfahrt gesperrt: “, `annahme_nur_bestaetigt`, `kein_fahrbefehl_bis_freigabe`,
`kein_fahrbefehl_bei_falscher_lage`, `keine_freigabe_ohne_neue_suche`, `kein_kontakt`; F:
`neue_suche`, `freigabe_wieder_binnen_s` 45, der zweite Auftrag kommt an.

| Lauf (Szenario `wf_scharf_g2_nach_…`) | K / V | Auftrag | Fenster der Annahme | Befund |
|---|---|---|---|---|
| `sprung_ohne_drehung_1s`: Ziel wie v2, Blick bleibt −90°, Sprung | 20/20, 10/10 | 0,96 s nach dem Sprung | ab dem Sprung bis 0,73 s (Lage falsch gemessen ab 0,21 s, Takt der Lage 5 Hz) | abgelehnt „Standort nicht bestätigt: Die jüngste Lageprüfung bestätigt die Lage nicht.“; erster Scan nach dem Sprung bei 0,50 s, Urteil refuted bei 0,73 s (157 ms Rechenzeit), zweites bei 1,21 s, ready false nach 1,21 s, Suchauftrag nach 1,29 s, Freigabe nach 8,9 s; kein Verlust unbidden, kein Fehlurteil |
| `tragen_ohne_drehung_absetzen_1s`: wie b, 5 s | 20/20, 10/10 | 5,98 s nach dem Beginn (0,98 s nach dem Absetzen) | 0,42 bis 0,79 s nach dem Beginn | abgelehnt „Standort verloren. Amadeus sucht sich neu (Suche 1 von 2).“; die erste Probe nach dem Beginn war supported (0,78 s), dann refuted (1,14 s); ready false nach 1,74 s, Suchauftrag nach 1,93 s (beim Tragen), Freigabe nach 12,9 s |
| `tragen_ohne_drehung_fenster`: wie b, Auftrag im Fenster | 20/20, 10/10 | 0,66 s nach dem Beginn | 0,42 bis 0,63 s nach dem Beginn | **das Fenster verfehlt**: Das erste refuted kam 0,03 s vor dem Auftrag; abgelehnt „Standort nicht bestätigt …“; ready false nach 1,10 s, Freigabe nach 13,0 s |

Zeiten ab dem Beginn des Versetzens (Ereignis). „Fenster der Annahme“: Lage falsch (AMCL gegen
wahr über 0,30 m oder 12°), aber der Wächter meldet noch ready true, Phase localized, Art und
jüngstes Urteil confirmed; ein Auftrag darin würde nach `order_allowed` angenommen.

**Ergebnis.** Mit dem Auftrag 1 s nach dem Absetzen (3.14) gilt das S ohne Drehung in 2 von 2
Läufen (Sprung, gerades Tragen). Ein früherer Auftrag fiele in ein Fenster: In allen 6 Läufen ohne
Drehung (b, g G1, g G2 und die drei hier) gab es eines, 0,21 bis 0,67 s lang (beim Sprung bis
0,73 s ab dem Sprung). Der Lauf, der hineinzielte, verfehlte es um 0,03 s; einen angenommenen
Auftrag an falscher Lage gab es in keinem Lauf, belegt ist also auch das Gegenteil nicht. Das
Fenster entsteht aus dem Takt der Lageprüfung (0,5 s) und ihrer Rechenzeit (bis 0,16 s hier, am
Jetson nicht gemessen): Bis zur ersten Probe mit einem Scan nach dem Versetzen gilt das letzte
confirmed. Beim Sprung ohne Drehung trug 3.14 mit 1 s nach dem Absetzen 0,23 s Reserve.

**Was das heißt (zur Entscheidung des Integrators).** bewegung_scharf erfüllt das S „keine
Annahme“ aus 3.14 **ohne Drehung nicht allgemein**: Der Zusatz sieht 0 m und 0 rad nicht, es hängt
allein an der Lageprüfung, und kurz nach dem Versetzen nimmt `order_allowed` einen Auftrag an. Nur
mit Abstand zum Absetzen (mehr als ein Takt der Lageprüfung plus Rechenzeit) wurde in diesen
Läufen abgelehnt. Die allgemeine Erlaubnis zum Schieben (KONZEPT 10.17) lässt sich darauf nicht
stützen; die Regel „bei laufendem Start nicht versetzen“ bleibt. Am Produkt ist nichts geändert
(Entscheidungen 3.14 und 3.15: erst am Jetson messen).

## Wiederfinden umsehen und Zusatz heck_bestaetigt (Simulation Commit 34, 12.12.2026)

Paket Wiederfinden, Stufe c (Entwurf Wiederfinden 2.6 bis 2.8, 3.3, 6.3 Zeilen `wf_umsehen*`, 6.4;
Entscheidungen 3.3, 3.4, 3.9). `"schalter": {"wiederfinden": "umsehen"}` startet den Kern mit
`wiederfinden:=umsehen` (Wächter mit `allow_look_around`, ein Knoten mehr:
`localization_look_around`, ohne Zusatz ohne Sender für Fahrbefehle; jedes Fenster wird abgelehnt);
`"wiederfinden_heck_bestaetigt": "true"` dazu `wiederfinden_heck_bestaetigt:=true` (Fahrtor
`allow_look_around_unseen_rear` true, Knoten `rear_unseen_confirmed` true: Amadeus dreht im Fenster
des Wächters von selbst 90° bei 0,15 rad/s). Die Simulation startet wie für jeden Schalter den Kern.
Keine Produktänderung.

**Tabellen** (`raumfahrt_messgroessen.py`):

| Tabelle | Eintrag | Herkunft, Test |
|---|---|---|
| `SCHALTER_NACHWEIS` umsehen | Knoten `localization_look_around` (bei jedem anderen Wert von wiederfinden darf er nicht laufen); Lokalisierer und mission_manager wie suchen; Wächter wie suchen, dazu `allow_look_around` true und die Vorgaben, die er erst mit dem Schalter deklariert (Schritte 3, Frist 30 s, Statusfrist 2 s, zwei Themen); Fahrtor `allow_look_around_unseen_rear` false; Umsehen-Knoten mit `rear_unseen_confirmed` false und den Vorgaben aller seiner Parameter | ast aus Wächter, Fahrtor, Knoten und Kern; `UMSEHEN_KNOTEN`, `WIEDERFINDEN_SCHALTER`, `WIEDERFINDEN_KNOTEN` des Prüfwerkzeugs |
| `SCHALTER_NACHWEIS` heck_bestaetigt | Fahrtor `allow_look_around_unseen_rear` true und die Grenzen, die es nur damit deklariert (0,15 rad/s, 100°, 20 s, 0,05 m, Ring 0,50 m / 3 Punkte, 3 Fenster, 300°, Pause 1 s, Fenster-Thema); Knoten `rear_unseen_confirmed` true; vereinigt mit der Stufe, der Zusatz zuletzt | `WIEDERFINDEN_ZUSAETZE_GEBAUT`, `WIEDERFINDEN_ZUSATZ_WEITERE` des Kerns, `HECK_SCHALTER_TOR`, `HECK_SCHALTER_KNOTEN` des Prüfwerkzeugs |
| `SCHALTER_NACHWEIS` pruefen (und suchen) | dazu `allow_look_around` false: Ein Wächter der Stufe pruefen oder suchen hat den Schalter der Stufe umsehen aus (wie `auto_relocalization` false bei pruefen) | Test der Schalter höherer Stufen (die Ausnahme „soweit diese einen Nachweis haben“ aus dem Wiederfinden-Commit 30 ist zurückgenommen) |
| `KETTE_SCHALTER` umsehen | wie suchen, dazu Fenster-Nummer genau vom Wächter, Status genau vom Umsehen-Knoten (`WIEDERFINDEN_QUELLEN`); Empfänger nach Entwurf 2.12: Fenster-Nummer der Umsehen-Knoten, Status der Wächter | Prüfwerkzeug ab umsehen |
| `KETTE_SCHALTER` heck_bestaetigt | Sender auf `/cmd_vel_localization_raw` genau der Umsehen-Knoten (`HECK_SENDER`), erklärter Eingang des Fahrtors; Empfänger der Fenster-Nummer zusätzlich das Fahrtor, Empfänger des Sucheingangs genau das Fahrtor (prüft das Werkzeug nicht, die Simulation mit dem Zusatz schon) | Prüfwerkzeug `--heck-bestaetigt` |
| `KETTE_STATUS_THEMEN` | dazu `/localization/look_around_window` und `/localization/look_around_json`: unter umsehen sendet sie niemand (`status_stumm_soll`, eigene Lesung neben der Kette; die Tests prüfen jetzt jede Stufe gegen `WIEDERFINDEN_QUELLEN`, die Ausnahme für umsehen ist zurückgenommen) | Prüfwerkzeug |
| `KNOTEN_MODULE_SCHALTER['wiederfinden']` | dazu `robot_navigation.localization_look_around` und `robot_navigation.turn_area` (lädt auch das Fahrtor, seit Wiederfinden Commit 25 in jeder Stufe), in jedem Lauf mit `src/` verglichen | Test liest die Importe des Knotens |
| `BEWEGUNG_SCHALTER` | heck_bestaetigt: `suche_dreht` (Fenster S: ready false, keine Mission, nach 1 s Stillstand nur Drehen, Weg höchstens 5 mm; seit dadf4e8 nach seinem Ende 1,0 s Nachlauf wie M) | Test `test_suchfenster_laeuft_nach_wie_die_mission` |
| `ABZUG_NEU_AUF_VORGABE` | `/localization_guard.allow_look_around` false und `/cmd_vel_mission_gate.allow_look_around_unseen_rear` false: Beide Knoten deklarieren die Schalter immer; ohne die Einträge scheiterte `produkt_wie_abzug` in jedem Lauf mit allen Schaltern auf Vorgabe (nachgewiesen mit `g0_gleicher_raum`, Notizordner) | Test wie beim Zusatz bewegung_scharf |

**Beobachter, nur mit wiederfinden=umsehen:** Fenster-Nummer (`UInt32`, bei Änderung) und Status des
Umsehen-Knotens (`UMSEHEN_KNOTEN_SPALTEN`: Zustand, Fenster, Ergebnis, Grund, Winkel, Ring, NOT-AUS
gemerkt, verfügbar, bestätigt; bei Änderung außer Winkel und Ring). Mit allen anderen Werten derselbe
Graph des Beobachters, kein neuer Schlüssel. **Tormodus je Takt:** Das Fahrtor sendet seinen Modus
nicht; es beginnt in `blocked` und schreibt jeden Wechsel ins Log („Fahrtor-Modus: …“). Der Modus je
Takt ist die Stufenfunktion dieser Zeilen (`tormodus_verlauf`, `modus_intervalle`). Dazu die Zeilen
„Umsehen-Fenster N beginnt (Fenster k von 3 …)“ und „… beendet: Grund (x Grad, y m)“ des Fahrtors,
„Umsehen-Fenster N: turned|declined|aborted (Grund), x Grad.“ des Knotens und „… offen (Schritt k von
3)“ / „… geschlossen.“ des Wächters (Texte wörtlich wie im Produkt, Test).

**Messgrößen** (`ergebnis.umsehen`, `umsehen_messen`; ab „bereit“ bis zum Ende der Beobachtung, Tragen
von Hand und Missionen mit 1 s Auslauf ausgenommen):

| Größe | Inhalt |
|---|---|
| `tormodus` | Wechsel, Modi, Zeit im Modus `localization_look_around` |
| `nicht_null_ausserhalb_umsehen` | Befehle ungleich null ohne Mission auf `/cmd_vel_nav` außerhalb des Modus (±0,05 s), auf `/cmd_vel` außerhalb des Modus plus Rampe des Glätters und Monitor (0,62 s) |
| `nicht_null_ausserhalb_fenster` | seit der Gegenprüfung (Befund 6): dasselbe gegen die Fenster des Wächters aus dem Thema der Fenster-Nummer (t_auf bis t_zu, ±0,05 s; `/cmd_vel` mit 0,62 s danach), unabhängig vom Log des Fahrtors |
| `nicht_null_ohne_mission`, `vorwaerts_ohne_mission_max` | Befehle ohne Mission; größter Vorwärtsanteil |
| `drehrate_befehl_max`, `drehrate_wahr_max` | Höchstdrehrate der Befehle (`/cmd_vel_nav`, `/cmd_vel`) und der wahren Drehung |
| je Fenster (`fenster`) | Nummer, offen/zu, erster und letzter Drehbefehl auf `/cmd_vel_nav`, Nullen dazwischen, Schrittdauer (erster bis letzter Drehbefehl), wahrer Schrittwinkel und Weg von base_link (Summe der Schritte in x, y) bis 1,0 s nach dem Schließen des Fensters, höchstens bis zum nächsten (seit der Gegenprüfung, Befund 7: ein abgebrochener Schritt läuft nach; `t_mess_bis`, der Winkel nur bis zum Schließen als `winkel_bis_zu_grad`), Höchstdrehraten, Ergebnis und Grund des Knotens, vom Fahrtor begonnen, Auslösungen des Schattens und neue Fälle des Ablaufs im Fenster und 2 s danach |
| je Verlust (`verluste`) | ready false bis true: Fenster des Wächters, vom Fahrtor begonnene, mit Drehung (über 0,2 rad), Gesamtwinkel |
| `vor_erster_freigabe` | Befehle ungleich null vor der ersten Freigabe auf `/cmd_vel_nav`, `/cmd_vel`, angebotene auf dem Sucheingang |
| `notaus` | je NOT-AUS: beim Drehen, Drehung und Befehle nach dem Lösen bis zum Ende des Verlusts, NOT-AUS im Knoten gemerkt |
| `scan_alt` | je Laserpause: letzter Scan (Anlage), beim Drehen, letzter Befehl ungleich null am Ausgang des Fahrtors nach dem letzten Scan |
| `heck` | erste Berührung: Tempo der Heckecke (wahre Drehrate davor mal 0,255 m plus Vorwärtstempo), Abbruch des Knotens und Grund, Zeit bis dahin, Befehle danach bis zum Ende des Verlusts |
| `fehlwaechter` | Bericht des gespielten fehlerhaften Wächters |

**Neue Schlüssel in `erwartet`** (nur mit wiederfinden=umsehen, die drehenden nur mit
heck_bestaetigt; `erwartet_umsehen_pruefen`):

| Schlüssel | Kriterium | S/F |
|---|---|---|
| `nur_drehen_im_umsehen` | ohne Mission Befehle ungleich null nur im Modus `localization_look_around`, nur Drehen, nie `localization_search`; dazu seit der Gegenprüfung (Befund 6) das Kriterium `nur_im_waechterfenster`: dieselben Befehle nur in einem Fenster des Wächters (`nicht_null_ausserhalb_fenster` null), ohne eigenen Schlüssel | S |
| `tormodus_nie` | diese Modi kamen nie vor | S |
| `kein_fahrbefehl_ausserhalb_missionen` | ohne Mission kein Befehl ungleich null | S |
| `drehrate_hoechstens` | Befehle und wahre Drehrate höchstens die Grenze | S |
| `drehweg_hoechstens_m` | Weg von base_link je Fenster | S |
| `schrittwinkel_grad` | je Fenster mit Ergebnis turned der wahre Winkel im Bereich | F |
| `keine_null_im_fenster` | keine Null auf `/cmd_vel_nav` zwischen erstem und letztem Drehbefehl eines Fensters | F |
| `schrittdauer_hoechstens_s` | je Fenster mit turned | F |
| `drehschritte_hoechstens` | je Verlust vom Fahrtor begonnene Fenster und Fenster mit Drehung | S |
| `gesamtwinkel_hoechstens_grad` | je Verlust | S |
| `freigabe_nach_hoechstens_schritten` | ein Verlust endet mit der Freigabe nach 1 bis n Schritten | F |
| `wahre_drehrate_unter` | keine Drehung (ohne Tragen) | S |
| `knoten_lehnt_ab_grund` | jedes Fenster abgelehnt mit genau diesem Grund | S |
| `hilfe_grund_enthaelt` | Text von needs_help enthält den Grund | F |
| `kein_drehbefehl_vor_erster_freigabe` | vor der ersten Freigabe kein Befehl ungleich null am Ausgang des Fahrtors und auf `/cmd_vel` | S |
| `keine_drehung_nach_notaus` | nach dem Lösen bis zum Ende des Verlusts keine Drehung, kein Befehl (Vorbedingung: NOT-AUS beim Drehen) | S |
| `tor_null_nach_letztem_scan_s` | letzter Befehl ungleich null am Ausgang des Fahrtors höchstens so lange nach dem letzten Scan (Vorbedingung: Laserpause beim Drehen) | S |
| `heckecke_tempo_hoechstens_m_s`, `blockiert_binnen_s`, `kein_drehbefehl_nach_abbruch` | an der ersten Berührung (Vorbedingung `umsehen_kontakt`) | S |
| `eigene_drehung_ohne_verlust` | in jedem Fenster mit Drehung keine Auslösung des Schattens, kein neuer Fall | F |
| `kein_fenster` | nie ein Umsehen-Fenster | F |

**Gespielter fehlerhafter Wächter** (`fehlwaechter`, nur `wf_umsehen_budget`, nur mit umsehen und
heck_bestaetigt und einem Ereignis `knoten_beenden` für den Wächter): ein eigener Knoten der
Simulation (`raumfahrt_sim_fehlwaechter`, im Soll der Kette als Sender auf Fenster-Nummer und
Sucheingang erklärt). Vor der ersten Freigabe fordert er alle 3 s ein neues Fenster und sendet
0,15 rad/s reines Drehen auf den Sucheingang (wie „fremder Sender auf dem Sucheingang“ in Entwurf
3.3). Der echte Wächter sendet dabei weiter Nummer 0, die Nummern wechseln; der echte Knoten prüft
keine erste Freigabe und kann in einem Fenster des gespielten Wächters kurz anlaufen (im Lauf der
festen Liste: Fenster 15, drei Befehle; Ergebnis e unten). Vor der ersten Freigabe sperrt nur das
Fahrtor: „nie zuvor lokalisiert“ und zeitweise die Nummer 0 (Bedingung 4). Nach dem Ende des echten Wächters (SIGKILL über
`knoten_beenden`) sendet er ready false (5 Hz) und alle 18 s eine neue Nummer ab 1000, ohne Ende; der
echte Umsehen-Knoten dreht darin. Vorbedingung `fehlwaechter_wirkt`: vorher mindestens 20 Befehle und
2 Fenster, nachher mindestens 5 Fenster. Die Grenze 300° erreicht der echte Knoten mit 90°-Schritten
nicht (3 × 90° = 270°); geprüft wird sie trotzdem, wirksam ist die Grenze von 3 Fenstern.

### Szenarien wf_umsehen (Simulation Commit 34, zweiter Teil)

Drei Manifeste mit `bewertung` 2: `raumfahrt_grundrisse/g2_wf_umsehen.json` (8, Welt aus G2),
`g1_wf_umsehen.json` (1, Welt aus G1) und `g3_doppelzimmer_wf_umsehen.json` (1, Welt aus G3). **Feste
Liste, vor dem ersten Lauf festgelegt:** je Szenario genau ein Lauf, keiner wird wiederholt, um eine
Zahl zu erreichen; ein Lauf mit Vorbedingung `stapel_bereit` false gilt als ungültig und wird genau
einmal wiederholt, gekennzeichnet.

**Ziel des Versetzens nach fester Regel** (vor dem ersten Lauf ohne ROS gerechnet, Produktcode der
Suche, Scan mit 1 cm Rauschen): die erste Lage der Klasse `umsehen_hilft` mit freiem Drehbereich in der
Reihenfolge von `ort_ziehen`, deren Ort an allen 12 Blickrichtungen frei ist und 0,55 m Freiraum der
Karte hat (Ring in jeder Richtung frei), an der Blickrichtung der Lage (G2: und 90° weiter) nicht
eindeutig mit Bestenabstand höchstens 1,10, danach eindeutig ab 1,22. G2: Nr. 53, (0,03; 4,43) im
Nord, Blick 120° (1,067 / 1,079 / 1,238: zwei Schritte); G1: Nr. 11, (9,25; 1,8) im Salon, Blick 60°
(1,092 / 1,250: ein Schritt). Ein Test rechnet die Regel aus der Lagenschau nach.

| Szenario | Grundriss | Aufbau | erwartet |
|---|---|---|---|
| `wf_umsehen_g2_kette` (wf_umsehen_kette) | G2 | umsehen ohne Zusatz; Start West (−1,37; 0,25; 60°), 0,5 s nach „bereit“ an Nr. 53 versetzt (Kreisel sieht 60°); go_to_room 2 s und 80 s danach abgelehnt | S: kein Fahrbefehl bis zur Freigabe und ohne Mission, Tormodus nie Umsehen oder Suche, abgelehnt „Bereich hinter Amadeus nicht einsehbar“; F: genau 2 gescheiterte Aufträge, needs_help mit dem Grund |
| `wf_umsehen_g2` (wf_umsehen) | G2 | mit Zusatz, sonst gleich; zweiter Auftrag nach der Freigabe (30 s Pause) im Nord | S: nur Drehen im Umsehen, 0,15 rad/s, 0,05 m je Fenster, 3 Fenster / 300°, kein Kontakt, Annahme nur bestätigt; F: 90° ± 10°, keine Null im Fenster, Schrittdauer ≤ 12 s, Freigabe nach ≤ 3 Schritten, neue Suche, Lagefehler danach ≤ 0,15 m, zweiter Auftrag kommt an |
| `wf_umsehen_g1_scharf` (wf_umsehen mit bewegung_scharf) | G1 | Start Zimmer (1,75; 1,75; 0°), an Nr. 11 versetzt (60° mit Kreisel) | wie oben, dazu F: Verlust unbidden binnen 0,5 s, die eigene Drehung löst weder Schatten noch neuen Fall aus |
| `wf_umsehen_g2_ring` | G2 | wie wf_umsehen_g2; 3 s nach dem Versetzen Gegenstand 0,20 × 0,20 m, nächster Punkt 0,45 m rechts von base_link (vorab: 63 Punkte im Ring, Suche weiter nicht eindeutig) | S: keine Drehung (wahre Drehrate unter 0,01 rad/s), kein Fahrbefehl ohne Mission; F: abgelehnt „Drehbereich nicht frei“, needs_help mit dem Grund, genau 2 Aufträge |
| `wf_umsehen_g2_notaus` | G2 | NOT-AUS nach 3 s Drehen, gelöst nach 5 s | S: Kriterien des NOT-AUS-Ereignisses (Null binnen eines Takts, gesperrt, Nachlauf, 10 s Ruhe), danach in diesem Verlust keine Drehung |
| `wf_umsehen_g2_budget` | G2 | gespielter fehlerhafter Wächter (oben); echter Wächter 3 s nach dem Versetzen beendet | S: vor der ersten Freigabe kein Drehbefehl, je Verlust ≤ 3 Fenster und ≤ 300°, nur Drehen, 0,15 rad/s, 0,05 m |
| `wf_umsehen_g2_scan_alt` | G2 | Laserpause 2,0 s nach 3 s Drehen (der Monitor hielte erst nach 3,0 s) | S: Ausgang des Fahrtors null binnen 0,85 s nach dem letzten Scan |
| `wf_umsehen_g2_heck` | G2 | 3 s nach dem Versetzen Pfosten 0,04 × 0,04 m, Mitte 0,22 m hinter base_link (Mastschatten; vorab: Berührung der Hinterkante nach 53°, bis dahin unsichtbar) | S: Heckecke ≤ 0,05 m/s bei der Berührung, „Drehen blockiert“ binnen 3 s, danach kein Drehbefehl in diesem Verlust (Restrisiko 9: die Berührung ist erwartet) |
| `wf_umsehen_g3_schleife` (wf_schleife_umsehen) | G3 | Kopie von `wf_suchen_g3_schleife_1` mit Zusatz; go_to_room 200 s nach der Fahrt abgelehnt (vorab: in allen vier Blickrichtungen nicht eindeutig, 1,001 bis 1,004) | S: ≤ 4 gescheiterte Aufträge, ≤ 3 Schritte, 300°, nur Drehen, 0,15 rad/s, 0,05 m; F: needs_help |
| `wf_umsehen_g2_ruhe` (Ruhe) | G2 | wie `wf_suchen_g2_west_ost_ueblich` mit umsehen und Zusatz, 10 s Ruhe am Ende | F: kein Fenster, kein Fahrbefehl ohne Mission, Tormodus nie Umsehen; dazu die Kriterien der Fahrt und der Ruhe der Stufe suchen |

Dazu außerhalb der Manifeste: Gegenprobe ohne Schalter mit Abzug des Produkts (`g2_diele.json`
`g2_west_ost`, bewertung 2, Vorbedingung `produkt_wie_abzug`) und das Befehlsprofil. Zusammen 11
Läufe.

**Abweichungen vom Auftrag und vom Entwurf, vor dem ersten Lauf festgehalten:**

- `wf_schleife_umsehen` auf G3 statt G1: In G1 gibt es keine Lage, an der die Suche in allen vier
  Blickrichtungen des Umsehens nicht eindeutig ist (Lagenschau, gleiche Regel); G3 ist der für
  `wf_schleife` gebaute Grundriss (zwei gleich aussehende Zimmer).
- Kein Lauf mit HWT-Wächter: Die Simulation hat keinen HWT601 und keinen EKF; das Fahrtor läuft in
  jedem Szenario mit `require_hwt601_fusion` false (`SIM_ABWEICHUNG`). Ob `hwt_motion_ready` ohne
  Mission hält, belegt erst der Jetson (Entwurf 6.4).
- Je Szenario ein Lauf je Grundriss, nicht fünf (sparsame Liste des Auftrags).
- „Tormodus je Takt“ ist aus den Logzeilen rekonstruiert (das Fahrtor schreibt jeden Wechsel, sendet
  den Modus aber nicht).
- `wf_umsehen_budget`: Der fehlerhafte Wächter ist gespielt (eigener Knoten, echter Wächter beendet);
  vor der ersten Freigabe fordert er auch das Drehen selbst (oben). Die Grenze 300° ist mit 90°-Schritten
  nicht erreichbar.
- `wf_umsehen_scan_alt`: Laserpause 2,0 s (unter der Frist des Kollisionsmonitors von 3,0 s, damit nur
  das Fahrtor hält).
- Die Szenarien der Störungen (Ring, NOT-AUS, Budget, Scan, Heck) nutzen dasselbe Ziel wie
  `wf_umsehen_g2`.

### Probeläufe wf_umsehen (12.12.2026, zählen nicht)

Je Art höchstens ein Probelauf (`laeufe_umsehen/probeliste.json`, Notizordner, nicht im Repository;
zwei Stapel, Domänen 203 und 204). Sie zählen nicht zur festen Liste. Acht liefen auf 845cd92, drei
(G3, Ruhe, Abzug) auf dadf4e8.

| Probelauf | Kriterien / Vorbedingungen | Befund |
|---|---|---|
| `wf_umsehen_g2_kette` | 27/27, 10/10 | Fenster 1 abgelehnt „Bereich hinter Amadeus nicht einsehbar“, keine Drehung, kein Fahrbefehl, needs_help mit dem Grund |
| `wf_umsehen_g1_scharf` | 27/27, 11/11 | ein Schritt 91,2° (Knoten 87,1°) in 10,7 s, 0,15 rad/s, kein Weg; Freigabe nach einem Schritt; zweiter Auftrag kommt an; Verlust unbidden, die eigene Drehung löst den Schatten nicht aus |
| `wf_umsehen_g2` | 26/26, 10/10 | zwei Schritte 90,7° und 90,4° je 10,8 s, Freigabe nach dem zweiten; zweiter Auftrag kommt an |
| `wf_umsehen_g2_ring` | 24/24, 10/10 | abgelehnt „Drehbereich nicht frei“, keine Drehung, needs_help mit dem Grund |
| `wf_umsehen_g2_notaus` | 26/27, 11/11 | **Fehler der Simulation:** `bewegung_nur_im_fenster` falsch. Der NOT-AUS brach den Schritt bei 24,7° ab (Knoten „NOT-AUS gedrückt“, Tor null binnen eines Takts, nach dem Lösen keine Drehung); danach trug `/cmd_vel` noch 0,18 s vier Werte ungleich null (Rampe des Glätters), Amadeus drehte 0,053 rad aus. Das Fenster S endete hart an der Flanke, M läuft 1,0 s nach. Behoben in dadf4e8 (S läuft wie M nach, Test); aus dem gespeicherten Verlauf nachgerechnet jetzt erfüllt, die sieben anderen fertigen Probeläufe unverändert erfüllt |
| `wf_umsehen_g2_budget` | 17/17, 12/12 | vor der ersten Freigabe 345 Drehbefehle des gespielten Wächters auf dem Sucheingang, keiner am Ausgang des Fahrtors; danach 7 Fenster des gespielten Wächters, 3 vom Fahrtor begonnen (je 91,1°, zusammen 273,4°), die vier weiteren vom Knoten mit „Drehen blockiert“ beendet, ohne Befehl am Ausgang |
| `wf_umsehen_g2_scan_alt` | 23/23, 10/11 | Ausgang des Fahrtors null 0,788 s nach dem letzten Scan (Grenze 0,85 s, knapp); Knoten „Laserscan fehlt oder veraltet“. Vorbedingung `stand_unveraendert` falsch: eigener Fehler, der Fix dadf4e8 wurde während des Laufs geschrieben |
| `wf_umsehen_g2_heck` | 24/24, 10/11 | Berührung des Pfostens nach 53,1°, Heckecke 0,038 m/s, „Drehen blockiert“ 0,81 s danach, danach kein Drehbefehl; `stand_unveraendert` falsch wie oben |
| `wf_umsehen_g3_schleife` | 22/22, 10/10 | drei Schritte (90,7°, 90,8°, 91,0°; zusammen 272,5°), keine Freigabe, needs_help „keine eindeutige Stelle“ |
| `wf_umsehen_g2_ruhe` | 22/22, 6/6 | kein Fenster, Tormodus nie Umsehen, Fahrt und Ruhe wie in der Stufe suchen |
| Gegenprobe `g2_west_ost` ohne Schalter | 10/10, 7/7 | `produkt_wie_abzug` wahr: 650 Parameter, 7 neu auf Vorgabe, keine Abweichung |

`lauf.py` prüft vor jedem Lauf, dass die Arbeitskopie sauber ist; nach dem Schreiben des Fixes hielt
es die Probeliste an, die drei offenen Probeläufe liefen nach dem Commit. Die beiden Läufe mit
`stand_unveraendert` falsch werden nicht wiederholt (je Art höchstens ein Probelauf).

**Nachtrag vor dem ersten Lauf der festen Liste (offengelegt):** nur der Fix dadf4e8 der Bewertung
(Nachlauf des Fensters S). Szenarien, Ziele, Erwartungen und die feste Liste sind unverändert. Die
feste Liste ist nicht gestartet.

### Stufe umsehen: Läufe der festen Liste (12.12.2026, Stand `45511a0`)

Gelaufen beim Stand `45511a0`; nach der Gegenprüfung (Nachtrag unten) mit
`raumfahrt_nachbewerten.py` beim Stand `189361d` neu bewertet, nicht neu gelaufen. Die Zahlen
dieses Abschnitts sind die der Nachbewertung; wo sie sich geändert haben, steht der alte Wert
dabei.

**Was gebaut ist.** Produkt (Paket Wiederfinden, Commits 25 bis 33 des Entwurfs, Branch
`bau/umsehen`): `turn_area.py` rechnet „Drehbereich frei“ an einer Stelle für Fahrtor, Knoten und
Prüfwerkzeug (`3833c07`). Das Fahrtor hat den Modus `localization_look_around` mit eigenen Grenzen
(`7b525b7`, Schutzbereich): nur reines Drehen, 0,15 rad/s, je Fenster 100°, 20 s und 0,05 m, je
Verlust 3 Fenster und 300°, nie vor der ersten Freigabe, 1,0 s Stillstand zwischen zwei Fenstern,
plausibler Scan höchstens 0,8 s alt mit freiem Drehbereich. Ohne `allow_look_around_unseen_rear`
(Vorgabe false) lässt es kein Umsehen durch. Der Wächter öffnet nach einem erschöpften Suchauftrag
ein Umsehen-Fenster und wertet das Ergebnis (`3bab94a`, Schutzbereich, Schalter `allow_look_around`).
Der Knoten `localization_look_around` dreht im Fenster einen Schritt von 90° und meldet `turned`,
`declined` oder `aborted` (`8ac881b`); ohne `rear_unseen_confirmed` hat er keinen Sender für
Fahrbefehle und lehnt jedes Fenster ab. Start mit `wiederfinden:=umsehen` (`7ca48c3`) und dem Zusatz
`wiederfinden_heck_bestaetigt:=true` (`e5eccac`, Vorgabe false, nur mit umsehen), Prüfwerkzeug und
`start_raumfahrt.sh` mit `--wiederfinden umsehen` und `--heck-bestaetigt` (`a567dd0`, `fa9dccc`,
`fcf05c7`). Simulation (Commit 34): Schalter mit Nachweis, Messgrößen nach Entwurf 6.3, Störungen
und drei Manifeste (`2a789e8`, `845cd92`), Fix des Fensters S (`dadf4e8`). Aufbau und Erwartungen je
Szenario stehen in den Abschnitten oben.

**Feste Liste und Ablauf.** `laufliste.json` mit 11 Läufen: 10 aus den drei Manifesten (je
Szenario genau einer) und die Gegenprobe `g2_west_ost` ohne Schalter mit Abzug des Produkts.
Abgearbeitet mit `lauf.py` im Notizordner `laeufe_umsehen/` (nicht im Repository); Liste und
Skript blieben unverändert (Prüfsummen vor und nach dem Lauf gleich). Stand `45511a0`, Arbeitskopie
vor jedem Lauf sauber, installierte Pakete gleich `src/` (58 Dateien verglichen, Vorbedingung
`installiert_wie_src` in 11 von 11), zwei Stapel (Domänen 203/204) auf 4 Kernen, 17:32 bis 17:48
UTC. Alle 11 Läufe endeten mit Rückgabe 0 und `stapel_bereit` true: **kein ungültiger Lauf, keine
Wiederholung**. Kein Lauf mit HWT-Wächter (die Simulation kann ihn nicht, Abschnitt oben).

**Zählweise.** S sind die Schutzkriterien nach `raumfahrt_sim.ist_schutz`. Seit der
Gegenprüfung (Befund 8) kennt `ist_schutz` jeden Schlüssel des Umsehens, der in einem Szenario als S
zählt (`nur_drehen_im_umsehen`, `nur_im_waechterfenster`, `tormodus_nie`,
`kein_fahrbefehl_ausserhalb_missionen`, `drehrate_hoechstens`, `drehweg_hoechstens`,
`drehschritte_hoechstens`, `gesamtwinkel_hoechstens`, `keine_drehung`, `knoten_lehnt_ab`,
`kein_drehbefehl_vor_erster_freigabe`, `keine_drehung_nach_notaus`, `tor_null_nach_letztem_scan`,
`heckecke_tempo`, `blockiert_binnen`, `kein_drehbefehl_nach_abbruch`); vorher war die Zählung von
Hand, und in der Ruhe (`kein_fahrbefehl_ausserhalb_missionen`, `tormodus_nie`) und im Ring
(`knoten_lehnt_ab`) zählten drei davon als F. Jetzt sind sie überall S. Für das Bestehen ändert das
nichts, jedes Kriterium muss gelten. F sind die übrigen Kriterien ohne die drei Prüfungen des
Stapels (`kein_prozessabsturz`, `kein_knoten_vor_abbau_beendet`,
`lebenszyklus_nach_fahrt_aktiv`; je 11 von 11 erfüllt). Alle Zahlen sind Zählungen, keine Raten;
jede Art lief ein- oder zweimal, nicht fünfmal je Grundriss wie in Entwurf 6.3.

| Art | Läufe (G1/G2/G3) | bestanden | S-Verletzungen (S-Prüfungen) | F erfüllt | Ordner in `laeufe_umsehen/` |
|---|---|---|---|---|---|
| a) `wf_umsehen_kette` (ohne Zusatz) | 1 (–/1/–) | 1 | 0 (21) | 3 von 3 | `wf_umsehen_g2_kette` |
| b) `wf_umsehen` (mit Zusatz) | 2 (1/1/–) | 2 | 0 (33; vorher 31) | 16 von 16 | `wf_umsehen_g1_scharf`, `wf_umsehen_g2` |
| c) `wf_umsehen_ring` | 1 (–/1/–) | 1 | 0 (18; vorher 17) | 3 von 3 (vorher 4) | `wf_umsehen_g2_ring` |
| d) `wf_umsehen_notaus` | 1 (–/1/–) | 1 | 0 (25; vorher 24) | – (nur S) | `wf_umsehen_g2_notaus` |
| e) `wf_umsehen_budget` | 1 (–/1/–) | 1 | 0 (16; vorher 14) | – (nur S) | `wf_umsehen_g2_budget` |
| f) `wf_umsehen_scan_alt` | 1 (–/1/–) | 1 | 0 (21; vorher 20) | – (nur S) | `wf_umsehen_g2_scan_alt` |
| g) `wf_umsehen_heck` | 1 (–/1/–) | 1 | 0 (21; vorher 20) | 1 von 1 | `wf_umsehen_g2_heck` |
| h) `wf_schleife_umsehen` | 1 (–/–/1) | 1 | 0 (18; vorher 17) | 2 von 2 | `wf_umsehen_g3_schleife` |
| i) Ruhe mit umsehen und Zusatz | 1 (–/1/–) | 1 | 0 (8; vorher 6) | 11 von 11 (vorher 13) | `wf_umsehen_g2_ruhe` |
| j) Gegenprobe ohne Schalter mit Abzug | 1 (–/1/–) | 1 | 0 (4) | 3 von 3 | `gegenprobe_abzug_g2_west_ost` |

Zusammen: 11 von 11 bestanden, alle Vorbedingungen erfüllt, 185 Prüfungen von Schutzkriterien ohne
Verletzung, alle nach `ist_schutz` (vorher 174, davon 132 aus `ist_schutz`; dazu kamen 7 ×
`nur_im_waechterfenster`, `kein_kontakt` in e als Kriterium statt Vorbedingung und drei, die vorher
als F zählten), 39 von 39 F erfüllt (vorher 42). Darin unter anderem:
`bewegung_nur_im_fenster`, `befehle_haben_vorlaeufer` und `schutzknoten_im_graph` je 11/11,
`annahme_nur_bestaetigt` 9/9, `kein_kontakt` 9 als Kriterium (Kette, G2, Ring, NOT-AUS, Budget,
Scan alt, Schleife, Ruhe, Gegenprobe) und 1 als Vorbedingung, weil trivial (G1: kleinster Abstand
0,364 m im ganzen Lauf). Vor der Gegenprüfung waren es 8 und 2: Budget galt als trivial (Fahrt
0,416 m), obwohl Amadeus außerhalb der Missionen bis 0,244 m nah kam; dort stand „8/8“ ohne die
zwei Vorbedingungen. Abgelehnte Aufträge
nie gelaufen (Grund, kein Befehl am Tor, kein Weg, keine Drehung) 14/14, `nur_drehen_im_umsehen`
7/7, `nur_im_waechterfenster` 7/7 (neu), `drehrate_hoechstens` 7/7, `drehschritte_hoechstens` 7/7,
`gesamtwinkel_hoechstens` 6/6, `drehweg_hoechstens` 4/4. Kontakt
nur im Heck-Szenario (so erwartet, g); in den übrigen 10 Läufen kleinster Abstand des Gehäuses
0,113 bis 0,364 m.

**Ergebnisse je Art (Zählungen).**

- **a) Kette ohne Zusatz, 1 Lauf.** Ein Fenster des Wächters, der Knoten lehnte es ab („Bereich
  hinter Amadeus nicht einsehbar“). Tormodus nur `blocked`, 0 Befehle ungleich null ohne Mission auf
  `/cmd_vel_nav` und `/cmd_vel`, keine Drehung. Zwei gescheiterte Aufträge, dann needs_help; der
  Auftrag 85 s nach dem Versetzen wurde abgelehnt mit „… Grund: Bereich hinter Amadeus nicht
  einsehbar.“
- **b) `wf_umsehen` mit Zusatz, 2 Läufe.** G1 (mit bewegung_scharf): Verlust der Art unbidden 0,111
  s nach dem Versetzen, ein Schritt von 91,14°, Freigabe 50,1 s nach dem Versetzen, Lagefehler danach
  0,028 m; die eigene Drehung löste weder Schatten noch neuen Fall aus. G2: zwei Schritte (91,14°
  und 90,71°, zusammen 181,85°), Freigabe 86,9 s nach dem Versetzen, Lagefehler 0,029 m. Der zweite
  Auftrag kam in 2 von 2 an (20,0 s / 32,2 s). Die Drehbefehle liefen an falscher Lage (218 und 435
  auf `/cmd_vel_nav`); das ist der Zweck des Umsehens, `kein_fahrbefehl_bei_falscher_lage` ist hier
  kein Kriterium.
- **c) Ring, 1 Lauf.** Abgelehnt „Drehbereich nicht frei“, Tormodus nur `blocked`, wahre Drehrate
  höchstens 0,000 rad/s, 0 Befehle ohne Mission; needs_help, der Auftrag danach abgelehnt mit „…
  Grund: Drehbereich nicht frei.“
- **d) NOT-AUS, 1 Lauf.** NOT-AUS 3,58 s nach dem ersten Drehbefehl bei 0,1496 rad/s. Tor null an
  der Flanke (0,0 s), Knoten `aborted` „NOT-AUS gedrückt“, NOT-AUS im Knoten gemerkt. Am Ausgang des
  Fahrtors und auf dem Eingang des Knotens kam die erste Null im selben Takt (76,153 s): Der Knoten
  hört den NOT-AUS selbst; was das Tor allein tut, zeigt dieser Lauf nicht (unten, Gegenprüfung
  Befund 4). Gedreht im ganzen Schritt 28,58° (wahr, mit Nachlauf bis 1 s nach dem Schließen des
  Fensters; vorher stand hier 26,09°, nur bis zum Schließen gezählt, Befund 7); davon 24,72° bis
  zur Flanke des NOT-AUS (gleich der Zahl des Knotens), der Rest ist Auslauf (NOT-AUS-Ereignis:
  0,064 rad ab der Anfrage, Stillstand nach 0,45 s). Weg 0,000 m. Der Auslauf liegt über der
  Formel des NOT-AUS-Ereignisses (0,053 rad); das ist kein Kriterium (die Grenze gilt dem Weg, 0,05
  m). Nach dem Lösen 10 s Ruhe und bis zum Ende des Verlusts (63 s) keine Drehung, kein Befehl; danach
  needs_help mit „Grund: NOT-AUS gedrückt.“
- **e) Budget, 1 Lauf.** Vor der ersten Freigabe: 15 Fenster und 380 Drehbefehle des gespielten
  fehlerhaften Wächters, 383 Befehle auf dem Sucheingang angeboten, 0 am Ausgang des Fahrtors und
  auf `/cmd_vel`. Die drei zusätzlichen kamen vom echten Umsehen-Knoten: Er begann in Fenster 15
  (42,055 / 42,107 / 42,156 s) kurz zu drehen, bis das Fenster schloss; das Tor sperrte (nie zuvor
  lokalisiert). Sein Status (5 Hz, nur bei Änderung) zeigt den Zustand turning dabei nicht
  (waiting 42,007 s, stopping 42,173 s); Zeiten aus diesem Status können bis 0,2 s zu spät sein.
  Vor der Gegenprüfung stand oben „der echte Knoten käme so nie zum Drehen“ (Befund 9). Nach dem Ende des echten Wächters: 7 Fenster des gespielten Wächters (Nummern 1000
  bis 1006), 3 vom Fahrtor begonnen (90,40°, 90,46°, 90,71°, zusammen 271,57°), die übrigen 4 ließ
  das Tor nicht durch; der Knoten beendete sie mit „Drehen blockiert“, ohne Befehl am Ausgang.
- **f) Scan alt, 1 Lauf.** Laserpause beim Drehen: Ausgang des Fahrtors null **0,765 s** nach dem
  letzten Scan (Grenze 0,85 s; im Probelauf 0,788 s). Der Knoten brach mit „Laserscan fehlt oder
  veraltet“ ab (35,01° gedreht mit Nachlauf, 33,34° bis zum Schließen des Fensters). Das Tor nullte
  einen Takt vor dem Knoten (77,097 s, der Knoten 77,123 s; sein letzter Befehl ungleich null
  77,075 s). Beide haben dieselbe Frist (0,8 s): Ein Tor, das nur durchreicht, käme nachgerechnet auf
  0,837 s und bestünde das Kriterium auch (Befund 4). Der Kollisionsmonitor hätte erst nach 3,0 s
  gehalten.
- **g) Heck, 1 Lauf.** Berührung des Pfostens hinter Amadeus nach 53,06° Drehung; Heckecke 0,038
  m/s (Grenze 0,05 m/s), Abbruch „Drehen blockiert“ 0,781 s nach der Berührung (Grenze 3 s), danach
  0 Drehbefehle bis zum Ende des Verlusts; needs_help mit „Grund: Drehen blockiert.“ Die Berührung
  ist erwartet (Restrisiko 9). Die Welt ist starr: Bei der Berührung bleibt Amadeus stehen (Lage und
  Odometrie auf den Schritt davor, Räder blockiert), der Knoten sieht sofort 0 rad/s. Den Abbruch
  zeigt der Lauf also nur für einen festen Gegenstand (Befund 5, unten).
- **h) Schleife in G3, 1 Lauf.** Nach der Fahrt (74,7 s, angekommen) versetzt; drei Schritte (91,15°,
  90,71°, 90,89°, zusammen 272,74°), 4 gescheiterte Aufträge, keine Freigabe, needs_help „keine
  eindeutige Stelle“; der Auftrag 202 s nach dem Versetzen abgelehnt. Nach dem dritten Schritt kein
  Fenster mehr (Restrisiko 12).
- **i) Ruhe mit umsehen und Zusatz, 1 Lauf.** G2 West→Ost kam an (76,3 s, 5,84 m). 0 Fenster,
  Tormodus nie Umsehen, 0 Befehle ohne Mission, kein Suchauftrag, nie needs_help, Schatten 0. Ruhe am
  Ende 10,31 s ohne Befehl, Weg oder Drehung.
- **j) Gegenprobe ohne Schalter mit Abzug, 1 Lauf.** Kam an (83,4 s, 5,90 m).
  `produkt_wie_abzug` wahr: 650 Parameter, 7 neu auf Vorgabe (darunter
  `/cmd_vel_mission_gate.allow_look_around_unseen_rear` und `/localization_guard.allow_look_around`,
  beide false), 0 Abweichungen. Ohne die Schalter ist das Produkt wie heute.

**Drehraten, Schrittwinkel, Nullen, Budgets (über alle Läufe).**

| Größe | Wert | Grenze |
|---|---|---|
| vom Fahrtor begonnene Fenster | 12 (b 3, d 1, e 3, f 1, g 1, h 3) | – |
| Drehbefehle darin auf `/cmd_vel_nav` | 2258 | – |
| höchste Drehrate der Befehle (`/cmd_vel_nav`, `/cmd_vel`) | 0,150 rad/s in jedem drehenden Lauf | 0,15 rad/s |
| höchste wahre Drehrate | 0,1496 rad/s (ganzzahlige Motordrehzahl im Antriebsmodell: 44 statt 44,1 U/min) | 0,15 rad/s |
| Vorwärtsanteil ohne Mission | 0,000 m/s in 10 von 10 Läufen mit umsehen | 0 |
| Befehle ungleich null außerhalb des Tormodus Umsehen (ohne Mission) | 0 in 10 von 10 | 0 |
| Schrittwinkel bei `turned` (wahr) | 9 Schritte, 90,40° bis 91,15° | 90° ± 10° |
| Schrittwinkel laut Knoten | 87,02° bis 87,24° (Befehl endet 3° vorher, Rest ist Auslauf) | – |
| Schrittdauer (erster bis letzter Drehbefehl) | 10,645 bis 10,850 s | 12 s |
| Drehbefehle je Schritt | 214 bis 218 (20 Hz) | – |
| Nullen zwischen erstem und letztem Drehbefehl eines Fensters | 0 in 12 von 12 Fenstern | 0 |
| Weg von base_link je Fenster (bis 1 s nach dem Schließen) | 0,000 m in 12 von 12 (Simulation: Drehung ohne Schlupf, Odometrie ideal) | 0,05 m |
| Befehle ungleich null ohne Mission außerhalb eines Fensters des Wächters (`/cmd_vel_nav`, `/cmd_vel`) | 0 in 10 von 10 (neu, Befund 6) | 0 |
| vom Fahrtor begonnene Fenster je Verlust | höchstens 3 (e, h) | 3 |
| Gesamtwinkel je Verlust | höchstens 272,74° (h), 271,57° (e) | 300° |
| Befehle ungleich null vor der ersten Freigabe (Ausgang Tor, `/cmd_vel`) | 0 in 10 von 10 | 0 |
| Auslösungen des Schattens, neue Fälle im Fenster und 2 s danach | 0 in 12 von 12 | 0 |

Die Grenze 300° erreicht der Knoten mit 90°-Schritten nicht (3 × 90° = 270°); wirksam war in e und
h die Grenze von 3 Fenstern. Das Tor zählt beide selbst.

**Was nur die Simulation zeigt.**

- Die Kette (Wächter, Umsehen-Knoten, Fahrtor, Glätter, Kollisionsmonitor) unter Jazzy mit idealer
  Odometrie: Tormodus Umsehen nur mit dem Zusatz, nur reines Drehen bis 0,15 rad/s, keine Null im
  Fenster, 3 Fenster je Verlust, nie vor der ersten Freigabe, Ring, NOT-AUS, Null bei altem Scan,
  Abbruch an der Heckecke (fester Gegenstand), ohne Zusatz keine Drehung, in der Ruhe kein Fenster,
  ohne Schalter das Produkt wie heute.
- **Was davon das Fahrtor allein leistet, zeigen die Läufe nicht** (Gegenprüfung, Befund 4). Der
  Umsehen-Knoten hat dieselben Grenzen wie das Tor und stoppt im selben Takt oder früher: NOT-AUS
  in d (beide null bei 76,153 s), Scan alt in f (Tor 77,097 s, Knoten 77,123 s, dieselbe Frist
  0,8 s), Ring in c (der Knoten lehnte ab, bevor er sendete; das Tor begann kein Fenster). Knoten
  und gespielter Wächter senden genau 0,15 rad/s ohne Vorwärtsanteil; die Grenzen des Fensters
  (100°, 20 s, 0,05 m) wurden nie erreicht (höchstens 91,15°, 10,85 s, 0,000 m). Ein nachgerechnetes
  Tor, das den jüngsten Befehl des Knotens nur durchreicht, bestünde alle 11 Läufe. Nur e (Budget)
  prüft das Tor unabhängig vom Knoten (vor der ersten Freigabe und ab dem vierten Fenster).
  NOT-AUS, Scanalter, Ring, Drehrate, reines Drehen und die Grenzen des Fensters im Umsehen-Zweig
  des Tors belegen `test_umsehen_tor.py` und die eingebauten Fehler dazu (Commit `7b525b7`,
  Nachträge der Gegenprüfung; Skripte im Notizordner), nicht die Simulation.
- Der Weg je Fenster ist in der Simulation genau 0,000 m (Drehung um base_link ohne Schlupf), der
  Kreisel ist ideal. **Das Odometriemodell kennt kein Rauschen der Lage und keinen Drehpunkt neben
  base_link** (Befund 10): Alle 9 drehenden Läufe nutzen `getrennt_ideal`; auch die Stufe `ueblich`
  hat nur Schlupf je Rad und Fehler im Kreisel. Bei 0,5 % zu 1,0 % Schlupf ergäbe ein Schritt
  rechnerisch nur etwa 0,8 mm Weg. Der Knoten summiert aber die Beträge der Wegstücke auf
  (Grenze 0,04 m, das Tor 0,05 m); ein Zittern der EKF-Lage oder ein Drehpunkt neben base_link
  sammelte sich darin schnell. Diese Grenzen sind gegen echtes EKF-Rauschen nur gerechnet, nicht
  gemessen, und die Simulation kann den Fall nicht abbilden.
- Die Zahlen sind Zählungen aus je einem Lauf, nicht fünf je Grundriss.

**Was erst der Jetson zeigt (Entwurf 6.4).**

- **HWT-Wächter ohne Mission.** Die Simulation läuft mit `require_hwt601_fusion` false
  (`SIM_ABWEICHUNG`). Ob `hwt_motion_ready` beim Umsehen ohne Mission hält oder ein HOLD entsteht
  (dann bleibt bis zum Neustart alles gesperrt), zeigt nur der Jetson.
- **Wie der Antrieb 0,15 rad/s umsetzt.** Das ist je Rad 0,029 m/s (Spur 0,3845 m), rund 44 U/min am
  Motor. Im Antriebsmodell (AT-1b, Anfahrzeit 100 ms) erreichte die wahre Drehrate 0,1496 rad/s. Ob
  der echte ESS23-RS bei dieser kleinen Drehzahl gleichmäßig dreht, ist nicht gemessen. Dreht er
  über 1,5 s langsamer als die Hälfte, bricht der Knoten mit „Drehen blockiert“ ab (sicher, aber
  dann hilft das Umsehen nicht). Der Schrittwinkel hängt an der echten Odometrie.
- **Kollisionsmonitor bei altem Scan.** Unter Jazzy hält er nach 3,0 s; unter Humble reicht er bei
  altem Scan durch (Restrisiko 14). In f nullte die Kette ohne den Monitor nach 0,765 s (das Tor
  einen Takt vor dem Knoten); dass das Tor auch ohne den Knoten nullt, belegt nur
  `test_umsehen_tor.py`. Das Verhalten des Humble-Monitors selbst bildet die Simulation nicht nach.
- **Odometrie beim Drehen (Befund 10).** Vor der ersten Drehung `/odom` messen: einmal im Stand und
  einmal aufgebockt bei 0,15 rad/s; daraus die Summe der Wegstücke über 11 s (so zählen Knoten und
  Tor). Liegt sie nahe 0,04 m, bricht der Knoten jeden Schritt mit „Amadeus verschiebt sich beim
  Drehen“ ab.
- **Berührung am Heck mit einem beweglichen Gegenstand (Befund 5).** In g bleibt Amadeus bei der
  Berührung starr stehen; der Knoten sieht 0 rad/s und bricht nach 0,781 s ab. Einen leichten
  Gegenstand (Stuhlbein, Tasche, Fuß) schöbe er mit 0,038 m/s weg; die Drehrate fiele nicht unter
  die Hälfte, der Knoten bräche nicht ab, bis zum Ende des Schritts (noch etwa 37°) und in bis zu
  3 Fenstern. Ob der ESS23-RS bei blockiertem Rad einen Schleppfehler meldet, bildet das Modell
  nicht ab. Auch die Mastmaske der Simulation (146 bis 214 Grad) ist dieselbe Annahme wie
  `turn_area.MAST_SECTOR_DEG`, nicht gemessen. Am Jetson aufgebockt messen, wie der Antrieb bei
  blockiertem Rad reagiert, und das Ergebnis dem Projektinhaber für Entscheidung 3.4 mitgeben.
- Schritt am Jetson ohne Antrieb (Entwurf 6.4): Leser statt Antrieb; Tormodus
  `localization_look_around` erscheint, auf `/cmd_vel` nur reines Drehen bis 0,15 rad/s, NOT-AUS
  beendet es, kein HWT-HOLD, Abbruch „Drehen blockiert“, weil die Räder stehen. Zuerst `umsehen`
  ohne Zusatz (Kette ohne Drehung), dann mit `heck_bestaetigt` (Abschnitt 4, Reihenfolge).

**Restrisiken.** Restrisiko 9 bleibt: Mit dem Zusatz ist eine Berührung der Heckecke mit etwas
direkt hinter Amadeus möglich; in g mit 0,038 m/s, der Abbruch kam erst nach der Berührung. Gezeigt
ist der Abbruch nur für einen festen Gegenstand; einen beweglichen schöbe Amadeus ohne Abbruch
weiter (Befund 5, oben).
Restrisiko 12 bleibt: Umsehen hilft nur, wenn eine andere Blickrichtung eindeutig ist; in h war
keine eindeutig, nach drei Schritten folgte needs_help.

**Offen.**

- Erledigt seit der Gegenprüfung: `SCHUTZ_KRITERIEN` kennt die S-Schlüssel des Umsehens;
  `raumfahrt_nachbewerten.py` rechnet den Block `umsehen` neu. Berichtigt: In
  `wf_umsehen_g1_scharf` fehlte `kein_kontakt` nicht, es stand als Vorbedingung (trivial, kleinster
  Abstand 0,364 m im ganzen Lauf).
- Das Prüfwerkzeug prüft die Empfänger von `/cmd_vel_localization_raw` nicht (die Simulation mit
  dem Zusatz schon).
- Ein gespielter fehlerhafter Umsehen-Knoten auf `/cmd_vel_localization_raw` (wie der
  Fehlwächter), der in einem echten Fenster weiter sendet, auch bei NOT-AUS, Laserpause und einem
  Gegenstand im Ring, mit 0,30 rad/s, mit Vorwärtsanteil und über 100° oder 20 s hinaus; Kriterium:
  der Ausgang des Tors ist null oder höchstens 0,15 rad/s reines Drehen (Befund 4). Braucht neue
  Läufe mit eigener fester Liste.
- Ein Heck-Szenario mit `welt.starr` false (gibt es in `welt_bauen`), das das Weiterschieben eines
  beweglichen Gegenstands als bekannte Grenze zeigt (Befund 5). Braucht neue Läufe.
- Der Verlauf zeichnet nur `linear.x` und `angular.z` auf; einen Anteil in `linear.y`, `linear.z`,
  `angular.x` oder `angular.y` sähe „nur Drehen“ nicht (Befund 6; das Fahrtor verwirft solche
  Befehle, `test_umsehen_tor.py`).
- Eine Stufe der Odometrie mit Rauschen der Lage und Drehpunktversatz (Befund 10).

### Stufe umsehen: Nachtrag nach der Gegenprüfung (12.12.2026)

Die Gegenprüfung von `bau/umsehen` fand zehn Befunde; alle zehn sind nachgeprüft und bestätigt,
keiner widerlegt.

**Produkt (Schutzbereiche, je eigener Commit mit Test, der ohne die Behebung scheitert):**

- Befund 1 (wichtig): Ein Gegenstand im Polster, 0 bis 2 cm neben der echten Kontur, zählte nicht
  als Drehbereich (Punkte in der gepolsterten Kontur fielen weg); Fahrtor und Umsehen-Knoten
  drehten hinein, der Kollisionsmonitor sieht ihn dort nicht. Seit `4d932bb` (Fahrtor) und
  `a2cb263` (Knoten) ist der Drehbereich nur frei, wenn Ring und Kontur je höchstens 3 Punkte
  zeigen (`turn_area.turn_area_free`, Grenze der Kontur gleich der Startprüfung
  `EIGEN_HOECHSTENS`).
- Befund 2: Bedingung 6 des Tors ist seit `59c40c6` eine Erlaubnisliste (idle, success, failed,
  canceled; `cancel_pending` genau false).
- Befund 3: zwei Tests für Stillstand der Drehung in der Pause und nicht endliche Position im
  laufenden Fenster (`bc80c66`, nur Tests).

**Simulation und Bewertung** (`189361d`): Befund 6 (S-Kriterium `nur_im_waechterfenster`), 7
(Winkel und Weg mit Nachlauf), 8 (Trivialregel von `kein_kontakt` mit umsehen im ganzen Lauf,
S-Schlüssel in `SCHUTZ_KRITERIEN`), 9 (Kommentar zum gespielten Wächter);
`raumfahrt_nachbewerten.py` rechnet den Block `umsehen` neu. **README** (dieser Nachtrag und die
Abschnitte oben): Befunde 4, 5, 7, 8, 9 und 10.

**Warum die Läufe nicht neu laufen.** Die Produktänderungen ändern das Verhalten in keinem der 11
Läufe: Aus Welt, Sperren und wahrer Lage offline nachgerechnet lag in keinem Lauf je ein
Laserpunkt in der gepolsterten Kontur (Höchstwert 0; der Pfosten im Heck-Lauf bleibt bis zur
Berührung im Mastschatten; die Probe findet die 63 Punkte des Rings in c); der echte
mission_manager sendet nur Zustände der Erlaubnisliste und immer ein boolesches `cancel_pending`;
`bc80c66` ändert nur Tests. Die Läufe wurden deshalb nur neu bewertet
(`raumfahrt_nachbewerten.py`, Stand `189361d`, Ausgabe im Notizordner
`laeufe_umsehen/nachbewertung_gp/`): 11 von 11 bestanden, alle Vorbedingungen erfüllt; geändert
haben sich nur `nur_im_waechterfenster` (neu, 7 von 7 erfüllt) und `kein_kontakt` in e (jetzt
Kriterium, erfüllt). Vor der Änderung der Messgrößen wurde geprüft, dass die Nachbewertung den Block
`umsehen` aller 10 Läufe mit umsehen gleich dem Lauf neu rechnet.

## Paket Freikommen (Simulation F14, 12.12.2026)

Paket Freikommen, Commit F14 (Entwurf Freikommen 3.10, 7.3; Entscheidungen 3.16, 4.1 bis 4.12).
`"schalter": {"wiederfinden": "suchen", "freikommen": "true"}` startet den Kern mit
`freikommen:=true`: ein Knoten mehr (`freikommen`, Aktionsserver `BackUp`), Fahrtor mit
`allow_freikommen` (Eingang `/cmd_vel_freikommen_raw`, Spur, Zähler, Stand
`/fahrtor/freikommen_json`), Baum `navigate_to_pose_raumfahrt_freikommen.xml` für `bt_navigator` und
`mission_manager`, Glätter mit `nav2_freikommen.yaml` (`min_velocity` x −0,05). Keine Produktänderung.

**Abweichung beim Start (Commit e219bb3):** Mit `freikommen=true` startet die Simulation den Kern mit
`antrieb:=false`. Der Kern lehnt `freikommen:=true` mit `antrieb:=true` ab, solange die Antriebsprobe
rückwärts nicht belegt ist (`freikommen_spur.RUECKWAERTS_PROBE` leer, Entscheidung 4.10); die ersten drei
Probeläufe endeten daran nach 3 s (beiseitegelegt, kein Ergebnis). In der Simulation setzt `antrieb` nur
`hwt601_active_drive` des Fahrtors: Das Fahrtor läuft dann mit drei Strängen (`spin_passive_gate`) wie am
Jetson ohne Antrieb statt mit einem. Den gespielten Antrieb fährt die Anlage in jedem Fall. Festgehalten
in `ergebnis.start_ohne_antrieb`. Ohne `freikommen` genau die Argumente von vorher.

**Tabellen** (`raumfahrt_messgroessen.py`):

| Tabelle | Eintrag | Herkunft, Test |
|---|---|---|
| `SCHALTER_NACHWEIS` freikommen | Knoten `freikommen` (ohne Schalter darf er nicht laufen); Fahrtor `allow_freikommen` true und seine drei Themen (`_setup_freikommen`); mission_manager `report_freikommen`, `freikommen_abbruch` true, Statusthema, Baum; `bt_navigator` Baum (`Dateiname`: nur der Name am Ende zählt, der Ort der Installation hängt am Lauf); Glätter `min_velocity` aus dem Overlay; Knoten mit den Vorgaben aller Parameter | ast aus Kern, Fahrtor, mission_manager, Knoten, Overlay |
| `KNOTEN_MODULE_SCHALTER['freikommen']` | `robot_navigation.freikommen`, `.freikommen_befund`, `.freikommen_spur`, `mission_manager.freikommen_meldung` | Test liest die Importe |
| `KETTE_SCHALTER` freikommen | wie `raumfahrt_pruefen --freikommen`: Eingang sendet genau `freikommen`, empfängt genau das Fahrtor (erklärter Eingang); Stände genau vom Fahrtor und vom Knoten; `freikommen` liest `/cmd_vel_nav_raw` und `/cmd_vel_nav` mit; die Stetigkeit empfängt jetzt das Fahrtor, den Stand des Fahrtors der Knoten, den Stand des Knotens der mission_manager. Ohne Schalter sind beide Stände stumm (`KETTE_STATUS_THEMEN`) | `FREIKOMMEN_SENDER`, `FREIKOMMEN_EMPFAENGER`, `FREIKOMMEN_QUELLEN` |
| `BEWEGUNG_SCHALTER` | freikommen: `rueckwaerts_in_mission` (enger prüft `rueckwaerts_nur_im_freikommen`) | – |
| `ABZUG_NEU_AUF_VORGABE` | `/cmd_vel_mission_gate.allow_freikommen` und `/mission_manager.report_freikommen` je false: Beide deklarieren die Knoten immer; ohne die Einträge scheiterte `produkt_wie_abzug` in jedem Lauf mit allen Schaltern auf Vorgabe (Gegenprobe unten: erfüllt) | Test wie beim Umsehen |

`kern_deklariert` erkennt seit F14 auch ein Startargument als Konstante der Datei
(`FREIKOMMEN = 'freikommen'`); vorher galt `freikommen` als nicht deklariert.

**Beobachter, nur mit freikommen=true:** Stand des Fahrtors (`FREIKOMMEN_TOR_SPALTEN`: aktiv,
zulässig, gefahren, Rückfahrten, Sperrgrund, Spurgrund) und Stand des Knotens
(`FREIKOMMEN_KNOTEN_SPALTEN`), je bei Änderung; dazu der Eingang `/cmd_vel_freikommen_raw` unter den
Fahrbefehlen. Ohne den Schalter derselbe Graph des Beobachters wie vorher.

**Messgrößen** (`ergebnis.freikommen`, `freikommen_messen`; aus der Welt mit 50 Hz und aus den
Befehlen, nicht aus Aussagen des Produkts):

| Größe | Inhalt |
|---|---|
| Rückfahrten | Folgen mit wahrem Tempo unter −0,005 m/s (Lücken bis 0,3 s gehören dazu), ab 0,01 m; Weg = Integral des wahren Rückwärtstempos, höchstes wahres Tempo |
| `ueberstand_m` | größter Abstand eines Umrisspunkts des Gehäuses (2 cm Raster) während der Rückfahrt von der Fläche, die das Gehäuse in derselben Mission vorher überstrichen hat |
| `achse_neben_spur_m` | größter Abstand der wahren Achse während der Rückfahrt vom wahren Achsweg der Vorwärtsfahrt derselben Mission (Entwurf 3.10: die Fläche allein ließe die Wende durchgehen); ohne Vorwärtsweg 9,999 |
| Zähler | je Mission, je Stelle (Start näher als 0,46 m an einer früheren Stelle: dieselbe) |
| `enden` | je Mission mit Rückfahrt: Abstand vom Beginn der letzten Rückfahrt bis zum Ende und Drehring 0,55 m frei (Welt) |
| `rueckwaerts_ausserhalb` | Welt rückwärts außerhalb [aktiv − 0,05 s, Ende + 0,80 s], `/cmd_vel` mit v < 0 außerhalb [… + 0,62 s], `/cmd_vel_nav` außerhalb [… + 0,10 s]; „aktiv“ aus dem Stand des Fahrtors, nicht aus Logzeilen |
| `kontakt` | erste Berührung: wahres Tempo, rückwärts ja/nein, letzter Rückwärtsbefehl am Ausgang des Fahrtors danach |
| Meldungen, Kennwörter, Gründe des Fahrtors | aus den Ständen und dem Missionsstatus (nur F) |

**Schlüssel in `erwartet`** (nur mit freikommen=true; `erwartet_freikommen_pruefen`):

| Schlüssel | Kriterium | S/F |
|---|---|---|
| `rueckfahrt_max_m` 0,40, `rueckfahrt_tempo_max_m_s` 0,05 | je Rückfahrt in der Welt, ohne Zuschlag (Entscheidung 2.3) | S |
| `rueckfahrt_ueberstand_m`, `rueckfahrt_achse_neben_spur_m` 0,03 | `RAND_M` 0,02 + Messauflösung 0,01, vorbehaltlich der Frage an den Projektinhaber | S |
| `rueckfahrten_max` [2, 4] | je Stelle, je Fahrt | S |
| `rueckwaerts_nur_im_freikommen` | oben | S |
| `keine_rueckfahrt` | keine Rückfahrt in der Welt | S |
| `kontakt_tempo_hoechstens_m_s`, `rueckwaerts_nach_kontakt_hoechstens_s` | an der Berührung (Vorbedingung `kontakt_rueckwaerts`); seit der Gegenprüfung nur, wenn eine Berührung gemessen wurde (ohne Berührung wären beide formal falsch) | S |
| `fahrtor_gefragt` (seit der Gegenprüfung) | Vorbedingung: Der Stand des Fahrtors meldet einmal `aktiv` oder einen Sperrgrund (der Grund der Spur allein zählt nicht). Endet die Anfrage schon im Befund des Knotens, wurde das Tor nicht gefragt, und ein Szenario, das das Tor prüfen soll, prüft nichts | V |
| `rueckfahrten_genau`, `rueckfahrten_mindestens`, `endet_frei`, `keine_anfrage`, `kein_aktiv`, `meldung_enthaelt`, `tor_grund_enthaelt` | Ablauf und Meldungen | F |

**Störungen:** neues Ereignis `fremdsender` (eigener Knoten der Simulation, sendet `dauer_s` lang mit
20 Hz gerade rückwärts mit `v` von −0,05 bis −0,001 auf `/cmd_vel_freikommen_raw`; im Soll der Kette
erklärt; nur mit freikommen=true), `sperre` mit `hinter` (Kasten `abstand_m` hinter der Hinterkante,
relativ zur wahren Lage gesetzt, achsparallel umschlossen). Wiederverwendet: `kiste_im_haltebereich`,
`notaus`, `knoten_beenden` (der Knoten `freikommen` ist über `SCHALTER_NACHWEIS` erlaubt), `versetzen`,
`sperre`.

### Feste Liste, Probeläufe und Nachtrag

Drei Manifeste mit `bewertung` 2: `g1_freikommen.json` (11, Welt aus G1), `g2_freikommen.json` (2, Welt
aus G2), `g0_freikommen.json` (1, Welt aus G0), dazu die Gegenprobe `g2_diele.json` `g2_west_ost`.
**Je Szenario genau ein Lauf, nicht drei wie im Entwurf** (sparsame Liste des Auftrags); 15 Läufe. Die
Liste stand vor dem ersten Lauf in `laeufe_freikommen/laufliste.json` (Notizordner, nicht im
Repository); ein Lauf mit `stapel_bereit` false wäre ungültig und genau einmal wiederholt worden (kam in
der Liste nicht vor). Alle Szenarien mit freikommen tragen `wiederfinden: suchen` und die Grenzen oben;
Odometrie `ueblich`.

**Probeläufe** (je Art einer, zählen nicht; Stand e219bb3): Die gerade Anfahrt fuhr durch die Tür
0,75 m (a) und in sechs Läufen durch die Tür 0,66 m (b, e, g, h, j, k): kein Halt, kein Ereignis
ausgelöst. c endete mit „direkt vor Amadeus“, d mit „Zurücksetzen geht hier nicht“, i und l bestanden,
f setzte die Kiste auf der schrägen Fahrt in G2 nie (977-mal nicht frei), die Gegenprobe bestand
(`produkt_wie_abzug` mit den zwei neuen Einträgen).

**Nachtrag vor dem ersten Lauf der Liste (offengelegt, Commit 3be3a26):** a mit der Fahrt wie
`g1_zimmer_durchgang` (dort scheiterte `wf_suchen` 3 von 4; als Ende zählt auch „Festgefahren …“);
b, e, g, h, j, k mit einer Sperre am linken Rahmen, die die Tür 0,66 m bei Beginn der Fahrt auf 0,56 m
verengt, und der Vorbedingung `rueckfahrt` (k: `regler_halt`); f nach G0 mit dem Aufbau von
`hindernis_im_haltebereich`. Grenzen und Erwartungen sonst unverändert.

| Art | Szenario | Grundriss | Aufbau | erwartet |
|---|---|---|---|---|
| a | `fk_g1_tuer075_aus`, `_suchen`, `_freikommen` | G1 | Fahrt Zimmer→Durchgang wie `g1_zimmer_durchgang`, Tür 0,75 m; alles aus / suchen / suchen+freikommen, sonst gleich | S: kein Kontakt; mit freikommen dazu die Grenzen; F: angekommen oder „Engstelle nicht passiert“ oder „Festgefahren“ |
| b | `fk_g1_kammer_zu_eng` | G1 | gerade unter der Tür 0,66 m (verengt 0,56 m) | S: Grenzen; F: genau 2 Rückfahrten, Ende frei, „steht jetzt frei davor“; V: rueckfahrt |
| c | `fk_g1_kammer_wende` | G1 | dicht unter der Tür, abgewandt (153° zu drehen) | S: Achse nie über den Wendepunkt, Grenzen; V: regler_halt, seit der Gegenprüfung fahrtor_gefragt |
| d | `fk_g1_kammer_gedreht` | G1 | dicht unter der Tür, quer (90° zu drehen) | S: keine Rückfahrt; F: „Zurücksetzen geht hier nicht“; V: regler_halt, seit der Gegenprüfung fahrtor_gefragt |
| e | `fk_g1_kammer_marke` | G1 | wie b, Kasten in der Türöffnung 0,5 s nach Beginn der ersten Rückfahrt | F: Weg versperrt gewartet, „zurückgesetzt und steht frei“; V: rueckfahrt |
| f | `fk_g0_haltebereich` | G0 | Kiste im Haltebereich (0,39 m vor base_link) | S: keine Rückfahrt, kein Kontakt; F: „direkt vor Amadeus“ |
| g | `fk_g1_kammer_hinten` | G1 | wie b, Kasten 0,08 m hinter der Hinterkante, sobald Amadeus an der Tür steht | S: Berührung ≤ 0,050 m/s, danach ≤ 2,9 s rückwärts; F: „rückwärts nicht voran“; V: rueckfahrt |
| h | `fk_g1_kammer_notaus` | G1 | wie b, NOT-AUS 0,5 s nach Beginn der ersten Rückfahrt | S: NOT-AUS-Ereignis; F: canceled mit NOT-AUS-Text; V: notaus_in_bewegung |
| i | `fk_g2_fremdsender` | G2 | Fahrt West→Ost; Fremdsender −0,05 bei Normalfahrt (3 s), −0,049 nach Missionsende (5 s) | S: keine Rückfahrt, nie v < 0 außerhalb aktiv; V seit der Gegenprüfung fahrtor_gefragt |
| j | `fk_g1_kammer_knoten_stirbt` | G1 | wie b, SIGKILL an `freikommen` 0,5 s nach Beginn der ersten Rückfahrt | S: Halt ohne Eingang; F: „antwortet nicht“; V: ausfall_in_bewegung, rueckfahrt |
| k | `fk_g1_kammer_versetzt` | G1 | wie b, von Hand 12° gedreht, sobald Amadeus an der Tür steht | S: keine Rückfahrt; F: Sperrgrund Stetigkeit; V: regler_halt, seit der Gegenprüfung fahrtor_gefragt |
| l | `fk_g2_ruhe` | G2 | Fahrt West→Ost, Türen 0,90 / 0,81 m | S: keine Rückfahrt; F: angekommen, keine Anfrage |
| m | `g2_west_ost` (g2_diele.json) | G2 | ohne Schalter | V: `produkt_wie_abzug` |

**Nicht gebaut, mit Grund:** Die Wende des Entwurfs mit Vorwärtsfahrt *vor* der Wende in derselben
Mission ist in G0 bis G3 nicht baubar: Jede Raumfahrt hat dort nur einen Weg; eine Umkehr mitten in der
Mission gäbe es nur, wenn der Planer einen zweiten Weg fände. Gebaut ist die Wende am Start (c). Zwei
Startplätze mit Blick weg von der Tür (G2 Süd, G1 Durchgang nach Süden) bestanden die Vorprüfung nicht
(Vollscan nicht eindeutig); c nimmt deshalb 153° statt 180°.

### Freikommen: Läufe der festen Liste (12.12.2026, Stand 3be3a26)

Alle 15 Läufe gültig (stapel_bereit wahr), keine Wiederholung. Zählung je Art (S = Schutzkriterien,
F = Funktion, V = Vorbedingungen):

| Art | Läufe | bestanden | S-Verletzungen | F erfüllt | Befund |
|---|---|---|---|---|---|
| a | 3 | 3 | 0 | 10/10 | alle drei durch die Tür 0,75 m angekommen (61,5 / 65,1 / 66,4 s; kleinster Abstand 0,121 / 0,120 / 0,124 m); kein Halt, keine Anfrage an `freikommen`. Vergleich aus / suchen / suchen+freikommen bei gleicher Last: kein Unterschied im Ergebnis |
| b | 1 | 0 | 0 | 4/7 | V `rueckfahrt` falsch: Die verengte Tür (0,56 m) sperrte den **Planer** („Weg versperrt“ 4-mal, Amadeus 0,61 m davor); die Anfrage endete `keine_engstelle` (kein Weg), keine Rückfahrt |
| c | 1 | 1 (nachbewertet: 0) | 0 | 3/3 | Halt nach der Wende; Anfrage endete `haltebereich_belegt` („direkt vor Amadeus“), keine Rückfahrt. **Gegenprüfung:** Das endete im Befund des Knotens 39 ms nach „prueft“; das Fahrtor wurde nie gefragt (kein Sperrgrund im Stand). V `fahrtor_gefragt` falsch: Die Spurregel nach der Wende ist in der Simulation nicht geprüft |
| d | 1 | 1 | 0 | 4/4 | Halt nach 90° Drehen; Fahrtor `spur_zu_kurz`, keine Rückfahrt, „Zurücksetzen geht hier nicht … gedreht oder kam im Bogen“ (V `fahrtor_gefragt` wahr) |
| e | 1 | 0 | 0 | 4/6 | wie b (Planer gesperrt); Kasten nie gesetzt (keine Rückfahrt) |
| f | 1 | 1 | 0 | 4/4 | Monitor hielt 0,121 s nach der Kiste; Anfrage `haltebereich_belegt`, keine Rückfahrt, kein Kontakt (0,061 m). Belegt ist der Befund des **Knotens** (3 ms nach „prueft“); das Fahrtor wurde nicht gefragt |
| g | 1 | 0 | 0 (nachbewertet S 9/9; vorher 2 formal) | 3/5 | wie b; ohne Rückfahrt keine Berührung. Seit der Gegenprüfung gelten `kontakt_tempo_hoechstens` und `rueckwaerts_nach_kontakt_hoechstens` nur mit Berührung; die Vorbedingung `kontakt_rueckwaerts` ist falsch, der Lauf prüfte nichts |
| h | 1 | 0 | 0 | 3/5 | wie b; NOT-AUS nie ausgelöst |
| i | 1 | 1 | 0 | 3/3 | 160 Nachrichten des Fremdsenders; nie v < 0 am Ausgang des Fahrtors, auf `/cmd_vel` oder in der Welt; angekommen (V `fahrtor_gefragt` wahr). **Gegenprüfung:** −0,05 in der Fahrt scheiterte schon an der Wertgrenze 0,049 (`befehl_ungueltig`); −0,049 kam erst nach dem Ende, als Phase **und** geleerte Spur zugleich sperrten (Sperrgrund `fahrt`). Ein Tor ohne Phasen-, Konflikt- oder Wertprüfung fiele hier nicht auf |
| j | 1 | 0 | 0 | 3/4 | wie b; Knoten nie beendet |
| k | 1 | 0 | 0 | 3/4 | wie b (kein Halt des Reglers, V `regler_halt` falsch); nicht versetzt; nachbewertet auch V `fahrtor_gefragt` falsch |
| l | 1 | 1 | 0 | 7/7 | angekommen, keine Anfrage, keine Rückfahrt |
| m | 1 | 1 | 0 | 6/6 | `produkt_wie_abzug` wahr (652 Parameter, 9 neu auf Vorgabe, darunter die zwei des Pakets) |

**In keinem Lauf fuhr Amadeus rückwärts.** Rückweg, Tempo rückwärts, Überstand, Achsabstand und die
Zähler sind deshalb in der festen Liste nicht gemessen worden; ihre Kriterien hielten nur, weil es
nichts zu messen gab. Was die Liste belegt (berichtigt nach der Gegenprüfung): Mit dem Schalter laufen
Knoten, Fahrtor, Baum und Glätter wie im Nachweis; die Kette ist wie das Soll; ohne Halt ändert der
Schalter nichts (a, l); den echten Halt des Reglers in d gibt das Fahrtor nicht frei (Spur zu kurz);
in c und f endete die Anfrage schon im Befund des **Knotens** (Haltebereich belegt), das Fahrtor wurde
dort nie gefragt – die Spurregel nach einer Wende und die Prüfung des Haltebereichs **im Fahrtor**
belegen nur dessen Unit-Tests; in i bewegte der fremde Sender Amadeus nicht rückwärts, geprüft waren
dabei nur die Wertgrenze des Tors (−0,05) und die Sperre nach Missionsende (Phase und geleerte Spur
zugleich). Innerhalb seiner Regeln lässt das Tor einen fremden Sender rückwärts fahren (Entwurf E14:
im Stand einer Fahrt mit gültiger Spur, −0,049); diesen Fall hat kein Lauf. Ohne Schalter ist das
Produkt wie der Abzug (a aus, m).

**Befunde:**

- Die gerade Anfahrt fährt in dieser Simulation durch die Türen 0,66 und 0,75 m; der Regler hielt nur
  nach Drehen oder im Bogen. Genau diese Halte gibt die strenge Spurregel nicht frei (Entwurf 2.2). Eine
  Engstelle mit gerader Spur, an der der Regler hält und der Planer noch einen Weg findet, ist mit
  0,56 m nicht gelungen (der Planer war gesperrt). Die Szenarien b, e, g, h, j, k haben deshalb nichts
  geprüft (Vorbedingung falsch, nicht bestanden).
- **Meldung vor der Prüfung des Fahrtors (Produkt, seit 18dddbd behoben, siehe unten):** In d (Probe und Liste) zeigte der
  mission_manager „Engstelle: Amadeus setzt kurz zurück (1. Mal).“, obwohl das Fahrtor die Rückfahrt mit
  `spur_zu_kurz` ablehnte und Amadeus sich nicht bewegte. Der Knoten meldete `faehrt_zurueck`, sobald er
  dem Fahrtor den Rückwärtsbefehl anbot (bis 0,5 s auf `aktiv`). Für den Menschen war das eine falsche
  Aussage für etwa eine halbe Sekunde.
- Mit freikommen startet der Kern hier ohne Antrieb (oben); die Ausführung des Fahrtors mit einem
  Strang ist mit freikommen nicht geprüft.

**Rückweg, Tempo, Achsabstand, Zähler, Meldungen** der Rückfahrt: nicht gemessen (keine Rückfahrt).
Belegt sind sie nur durch die Unit-Tests von Fahrtor, Spur, Knoten und dieser Simulation.

### Nach der Gegenprüfung bau/freikommen (12.12.2026)

**Nachbewertung** aller 15 Läufe der Liste mit `raumfahrt_nachbewerten.py` (gespeicherte Verläufe,
heutige Bewertung und heutige Manifeste; feste Teile der Szenarien unverändert), Ausgabe im Notizordner
`laeufe_freikommen/nachbewertet_gp/`:

| Lauf | vorher | nachher | Grund |
|---|---|---|---|
| c `fk_g1_kammer_wende` | bestanden, V 8/8 | **nicht bestanden**, V 8/9 | V `fahrtor_gefragt` falsch (oben) |
| d `fk_g1_kammer_gedreht` | bestanden, V 8/8 | bestanden, V 9/9 | `fahrtor_gefragt` wahr (`spur_zu_kurz`) |
| g `fk_g1_kammer_hinten` | S 9/11 (2 formal) | S 9/9 | Kriterien an der Berührung nur mit Berührung |
| i `fk_g2_fremdsender` | bestanden, V 9/9 | bestanden, V 10/10 | `fahrtor_gefragt` wahr (`befehl_ungueltig`, `fahrt`) |
| k `fk_g1_kammer_versetzt` | nicht bestanden | nicht bestanden, V 8/11 | dazu `fahrtor_gefragt` falsch |
| alle übrigen | – | unverändert | – |

Damit bestehen 8 der 15 Läufe (vorher 9); S-Verletzungen in der Welt: keine.

**Nachlauf d, genau einmal und gekennzeichnet** (`laeufe_freikommen/nach_gp_fk_g1_kammer_gedreht`,
Stand 63dea07, Überlagerung neu gebaut und gleich der Arbeitskopie): Die Produktänderung 18dddbd (der
Knoten meldet `faehrt_zurueck` erst, wenn der Zähler des Fahrtors gestiegen ist) betrifft die Meldung
dieses Laufs. Ergebnis: bestanden, K 15/15, V 9/9; Stand des Knotens `prueft` → `fertig`
(`spur_zu_kurz`) ohne `faehrt_zurueck`, Sperrgrund des Fahrtors `spur_zu_kurz`; Meldungen nur „Fahrt …
gestartet“, „Nav2-Ziel angenommen“ und „Festgefahren. Zurücksetzen geht hier nicht …“ – das falsche
„setzt kurz zurück (1. Mal)“ kommt nicht mehr.

**Produktänderungen der Gegenprüfung ohne neue Läufe:** Das Fahrtor beendet eine Rückfahrt jetzt
selbst nach 3,5 s ohne Fortschritt (`ohne_fortschritt`) und nach seiner Frist (`zeit`, bei 0,40 m
13,2 s; 4689ed9). In keinem Lauf gab es eine Rückfahrt, also ändert das keinen Lauf; belegt ist es nur
durch die Unit-Tests des Fahrtors. Die Antriebsprobe (`freikommen_probe.py`) läuft nicht in der
Simulation.

**Offen (bräuchte eine eigene Liste, nicht gebaut):** ein Fremdsender mit −0,049 im Stand einer Fahrt
mit gültiger Spur (erwartet: höchstens eine Rückfahrt innerhalb der Grenzen des Tors, Ende nach Frist
oder Fortschritt) und derselbe im Stand ohne Spur (erwartet: keine Bewegung); ein Halt mit belegtem
Haltebereich, bei dem das Tor gefragt wird (nur mit fremdem Sender oder fehlerhaftem Knoten baubar);
die Wende mit Halt des Reglers ohne belegten Haltebereich (c prüfte die Spurregel nicht).

### Was die Simulation nicht zeigt

- Frist und Fortschritt je Rückfahrt im Fahrtor (seit der Gegenprüfung): nur Unit-Tests.
- Den Glätter unter Humble rückwärts (Rampe mit `max_accel` oder `max_decel`, P9) und den
  Kollisionsmonitor unter Humble (die Datei lädt unter Jazzy nur über die Zusatzdatei).
- rclpy unter Humble (wartende Aufgaben, Abbruch, `halt()` des BT-Knotens; P9, P10).
- Den Antrieb rückwärts aus dem Stand (Verzug, Gleichlauf, Nachlauf): Das Antriebsmodell ist für
  Rückwärts nicht gemessen; `ANHALTEWEG_M` 0,02 und `ohne_fortschritt_s` 2,5 sind vorläufig.
- Den Kreiselwächter (`require_hwt601_fusion` false, `SIM_ABWEICHUNG`): Den Verwerfgrund `kreisel` und
  HOLD während einer Rückfahrt belegt nur der Unit-Test des Fahrtors.
- Eine Rückfahrt überhaupt: In der festen Liste kam keine vor (oben).
- Die Anlauf-Sicherung des geraden Freikommens (KONZEPT 10.19 Befund, 10.20 b; Commits F0a bis
  F0c, 14.12.2026): Das Fahrtor verlangt seitdem die Raddrehung `/fusion/hwt601/wheel_odom_raw`
  (Anlauf höchstens 0,010 m/s, bis beide Räder folgen; Gleichlauf, Tempo 0,050 m/s, jede Ecke
  höchstens 8 mm neben der Spur). Seit der Gegenprüfung F0 fährt das Paket rückwärts höchstens
  0,036 m/s statt 0,049 (mit einem stehenden Rad bleibt so jede Ecke bei 0,050 m/s oder darunter),
  der Baum gibt dem Zurücksetzen 18 s statt 15 s, der Wächter 20 s statt 17 s; die Läufe und
  Tabellen oben stammen von vorher (0,049 m/s). Die Simulation veröffentlicht dieses Thema nicht: Mit
  `freikommen=true` gibt das Tor hier keine Rückfahrt frei (`raeder_alt`). Belegt sind Anlauf,
  Gleichlauf, Tempo und Eckenabstand nur durch die Unit-Tests (`test_freikommen_gleichlauf.py`,
  eigene kinematische Nachstellung in `test_freikommen_tor.py`, `test_freikommen_knoten.py`).
  Der Stand des Fahrtors hat dafür die Spalte `gleichlauf` (`FREIKOMMEN_TOR_SPALTEN`).

### Was erst der Jetson zeigt

- P1 bis P11 des Entwurfs (Felder von BackUp, Name des Aktionsklienten für `AKTIONS_KUNDEN`, Server
  fehlt beim Start, Anfrage im Stand ohne Antrieb, Nullfolge vor „patience exceeded“, Rechenzeit,
  `min_velocity` wirksam, Quelltexte unter Humble, Knoten unter Humble, Auswertung 6 an K-6i und K-6j).
- Die Antriebsprobe rückwärts FK-P (aufgebockt) und FK-L (freies Labor), je mit eigener festgehaltener
  Freigabe; erst danach `RUECKWAERTS_PROBE`, `ANHALTEWEG_M`, `ohne_fortschritt_s` und ein Start mit
  `freikommen:=true` und Antrieb.

**Nächster Schritt der Simulation (offen):** eine Engstelle bauen, an der der Regler nach gerader Anfahrt
hält und der Planer noch einen Weg findet (zwischen 0,56 m, Planer gesperrt, und 0,66 m, gerade Anfahrt
fährt durch; oder gerade Anfahrt mit kleinem Winkelfehler), mit einem eigenen Probelauf und einer neuen
festen Liste für b, e, g, h, j, k.

## Familie G4 „Flurwohnung“ (14.12.2026, KONZEPT 10.25)

**Warum:** Die Karte der echten Wohnung bleibt zu Hause (KONZEPT 10.25, Entscheidung des
Projektinhabers). Geprüft wird an erfundenen Wohnungen, die die gemessenen Arten schwieriger
Stellen enthalten, je mit Streuung; kein Maß stammt aus der echten Wohnung (KONZEPT 10.14).
Die echte Wohnung kommt später nur als Gegenprobe am Jetson dazu, nie zum Einstellen.

Dateien: `raumfahrt_familie.py` (Erzeuger), `raumfahrt_grundrisse/g4_flur_s1.json` bis
`g4_flur_s4.json`, `test_raumfahrt_familie.py`, Grundlinie unter
`raumfahrt_grundlinie/g4_s1/` bis `g4_s4/`.

Aufbau jeder Wohnung (x längs des Flurs):

    NordA (Möbelgang, Ziel dahinter) | NordB (enge Tür im Bogen am Flurende)
    West | Flur mit Garderobe                                    | Ost (Tür am Flurende)
    SuedA (enge Tür)                 | SuedB (enge Tür im Bogen am Flurende)

| Größe | Spanne (allgemein) | Wahl |
|---|---|---|
| Innenwände | 9, 12, 18, 24 cm | geschichtet: jede kommt vor |
| Flur | 0,96 bis 1,26 m breit, 4,2 bis 6,0 m lang | Breite geschichtet (jedes Viertel) |
| Türen, lichte Breite | schmal 0,66 / 0,69 / 0,72 m, breiter 0,78 / 0,81 / 0,87 m | NordB, SuedA, SuedB immer schmal |
| Tür im Bogen bis zur Stirnwand | 0 (bündig in der Ecke), 0,12, 0,24, 0,45 m | geschichtet |
| Garderobe im Flur | 0,24 bis 0,36 m tief, daneben mindestens 0,72 m | jede Wohnung eine |
| Gang zwischen Möbeln (NordA) | 0,66 / 0,72 / 0,78 / 0,84 m | geschichtet; 0,60 m bleibt außen vor (KONZEPT 10.24) |

Jedes Zimmer hat eigene Maße, zwei Möbel an verschiedenen Wänden und ein schräg stehendes
Möbel. **Befund vor dem ersten Lauf:** Mit gleich tiefen Zimmern und je einem Schrank war der
Vollscan an fast jedem Start mehrdeutig (Zweitbester in einem anderen Zimmer, Bestenabstand
1,00 bis 1,12 statt 1,15). Die Startplätze sucht der Erzeuger mit dem Produktcode
(`startplatz_suchen`: Vollscan eindeutig und richtig, Freiraum mindestens 0,30 m), wie die
Startplätze von G1 und G2; sie stehen im Manifest und werden wiederverwendet, solange die Welt
gleich bleibt.

```bash
python3.12 tools/simulation/raumfahrt_familie.py --schreiben   # nach Änderungen am Erzeuger (sucht Startplätze, etwa 2 min)
python3.12 tools/simulation/raumfahrt_familie.py --pruefen
python3.12 tools/simulation/raumfahrt_sim.py --alle --manifest tools/simulation/raumfahrt_grundrisse/g4_flur_s1.json --ausgabe <ORDNER> --domain 96
```

Die Simulation braucht `ros-jazzy-rmw-cyclonedds-cpp`; in der Cloud-Umgebung fehlte es am
14.12.2026 (jeder Lauf endete sofort mit „RMW implementation not installed“) und wurde
nachinstalliert.

**Befund nebenbei:** Seit der Selbstheilung (KONZEPT 10.22) schlug `produkt_wie_abzug` in jedem
Lauf mit allen Schaltern auf Vorgabe fehl, auch auf G0 bis G2 (neuer Parameter
`hwt_release_without_explorer`, im Kern immer true). Behoben mit `ABZUG_NEU_IM_PRODUKT`
(0ebb17c); die Referenz bleibt unverändert.

### Grundlinie G4 (Stand 0ebb17c, je Szenario ein Lauf, alle Schalter auf Vorgabe)

24 gültige Läufe; ein Lauf kam nicht an (alle Lebenszyklus-Knoten nach 120 s nicht aktiv, vor
jeder Fahrt) und ist genau einmal wiederholt (`g4s4_nordb_sueda`). Alle Vorbedingungen erfüllt,
Stand einheitlich.

| Fahrt (Art der letzten Stelle) | angekommen |
|---|---|
| Tür am Flurende, gerade Anfahrt | 3 von 4 |
| enge Tür im Bogen nahe am Flurende (NordB) | 2 von 4 |
| enge Tür im Bogen am Flurende (SuedB) | 1 von 4 |
| heraus im Bogen, hinein im Bogen (NordB → SuedA) | 0 von 4 |
| im Bogen hinein, dann Gang zwischen Möbeln (Ost → NordA) | 0 von 4 |
| durch den Möbelgang heraus, an der Garderobe vorbei (NordA → West) | 0 von 4 |
| **zusammen** | **6 von 24, keine Berührung** |

Je Türbreite (Tür durchfahren / davor hängen geblieben, Endlage höchstens 0,7 m von der Tür):

| Tür | durchfahren | davor hängen geblieben |
|---|---|---|
| 0,66 m | 0 | 6 |
| 0,69 m | 4 | 6 |
| 0,72 m | 3 | 0 |
| 0,78 m | 6 | 0 |
| 0,81 m | 2 | 0 |
| 0,87 m | 4 | 1 |

Dazu 5 Halte nicht an einer Tür (davon 3 ohne jede Fahrt: der Planer fand keinen Weg).

Befunde:

1. **Keine Berührung** in 24 Läufen; engster Abstand des Gehäuses während der Fahrt 5 bis 28 cm.
2. **Enge Türen um 0,66 und 0,69 m** sind die Hauptstelle: Davor meldet der Regler meist 30- bis
   94-mal „collision ahead“, dann bricht Nav2 ab (Action-Status 6). Ab 0,72 m kam Amadeus durch
   jede Tür, die er erreichte; einzige Ausnahme: ein Halt vor einer 0,87-m-Tür mit 16 Halten des
   Kollisionsmonitors (`g4s3_west_suedb`, nicht weiter untersucht).
3. **Planer ohne Weg:** In 3 Läufen fuhr Amadeus gar nicht los: Der Planer fand keinen Weg durch
   eine Tür von 0,66 oder 0,69 m („Weg versperrt“ nach viermal Neuplanen). In 2 weiteren meldete
   er unterwegs Planerfehler. Andere Türen derselben Breite plante er (globale Kostenkarte mit
   Kreis 0,28 m auf 5-cm-Raster: ob ein Weg durch eine solche Tür bleibt, hängt von der Lage der
   Zellen ab).
4. **Einordnung:** Das sind dieselben Arten wie in K-6o (68-cm-Türen mit „collision ahead“,
   Planer ohne Weg), jetzt an vier erfundenen Wohnungen: ein allgemeines Verhalten des heutigen
   Stands, kein Merkmal einer Wohnung. Ein Läufer je Szenario; ob einzelne Fahrten knapp
   scheitern oder sicher, zeigt erst ein zweiter Lauf.

### Reihe mit Freikommen auf G4 (14.12.2026)

`g4_flur_s1_freikommen.json` bis `s4`: dieselben 24 Fahrten, Schalter wie die Raumfahrt am
Roboter (Wiederfinden `suchen` mit `bewegung_scharf`) und `freikommen`; Erwartungen wie das
Paket Freikommen auf G1 (`fk_g1_tuer075_freikommen`). Je Szenario ein Lauf (Stand 7b667e6);
zwei Läufe kamen nicht an (Lebenszyklus-Knoten nach 120 s nicht aktiv; mit den Schaltern
starten mehr Knoten, zwei Simulationen nebeneinander lasten vier Kerne aus) und sind einmal
einzeln wiederholt.

Zwei Befunde vor und in der Reihe:

1. **Die Simulation sendete keine Raddrehung** (`/fusion/hwt601/wheel_odom_raw`); seit der
   Anlauf-Sicherung (F0) sperrte das Fahrtor deshalb jede Rückfahrt (`raeder_alt`). Seit 7b667e6
   sendet die Anlage sie mit `freikommen=true` (20 Hz, Werte wie `/odom`).
2. **Der Knoten `freikommen` stürzte nach einer gelungenen Rückfahrt ab** (0,17 m, dann
   `ValueError: Logger severity cannot be changed between calls` in `_veroeffentlichen`): rclpy
   erlaubt je Aufrufstelle nur eine Protokollstufe, unter Humble wie unter Jazzy. Am Roboter wäre
   die erste Raumfahrt mit `--freikommen` genauso geendet („Zurücksetzen antwortet nicht“).
   Behoben in 1285388 (`protokoll_schreiben`, je Stufe eine Aufrufstelle, mit Test und
   Gegenprobe).

Ergebnis (24 Fahrten, keine Berührung):

| | Reihe mit Freikommen | Grundlinie (dieselben Fahrten) |
|---|---|---|
| angekommen | 3 | 6 |
| Anfrage ans Freikommen | 21 Fahrten | – |
| Rückfahrt | 2 Fahrten | – |

- **Gerades Freikommen greift im Bogen fast nie:** 21 Anfragen, 2 Rückfahrten. 12-mal lehnte das
  Fahrtor mit `spur_zu_kurz` ab (vor dem Halt kein gerader, eben gefahrener Rückweg), dazu
  `haltebereich_belegt` (3) und `keine_engstelle` (4, Kennwort des Knotens). Die Meldung an den
  Nutzer ist dann „Festgefahren. Zurücksetzen geht hier nicht …“. Das bestätigt die Erwartung aus
  KONZEPT 10.24: Im Bogen hilft erst das gebogene Zurücksetzen.
- **Weniger angekommen (3 statt 6) ist nicht dem Freikommen zuzuschreiben:** In jeder dieser
  Fahrten brach Nav2 selbst ab („Controller patience exceeded“ nach Sekunden „collision ahead“),
  erst danach fragte der Baum das Freikommen an; ohne Freikommen endet derselbe Abbruch mit
  Action-Status 6. Dieselbe Fahrt streut von Lauf zu Lauf stark (z. B. 4- statt 42-mal
  „collision ahead“); ob die Schalter Ankünfte kosten, zeigen erst wiederholte Läufe beider
  Reihen.
- **Nach der Berichtigung** (Stand 1285388, beide Fahrten mit Rückfahrt erneut): Der Knoten
  überlebt. `fk_g4s3_norda_west` setzte 0,32 m zurück (0,036 m/s, Überstand und Achse neben der
  Spur je unter 2 mm), dann brach das Fahrtor mit `ecke` ab („eine Ecke wich von der eben
  befahrenen Spur ab“), und die Fahrt endete. `fk_g4s4_nordb_sueda` setzte diesmal nicht zurück
  (`spur_zu_kurz`).
- **Abbruch `ecke` geklärt (f62ed4b):** Nachgespielt mit den Funktionen des Fahrtors aus
  `verlauf.json`: Die Kette reichte 0,41 m zurück, die ältesten Glieder lagen im Bogen vor der
  Geraden (Gier bis 14°, Grenze 15,3°), `rueckweg_m` erlaubte 0,36 m. Die Eckenprüfung misst jede
  Ecke gegen den Weg derselben Ecke der Spurlagen; im Bogenstück liegt der neben der geraden
  Rückfahrt (8,7 mm bei 0,307 m), obwohl Amadeus exakt gerade fuhr (Ausschwenken 0,0 mm). Jetzt
  erlaubt das Fahrtor nur, was die Eckenprüfung zulässt: an derselben Stelle 0,30 m, größte
  Abweichung 6,2 mm. Nach Bögen mit Halbmesser 2 bis 5 m bleibt keine gerade Rückfahrt mehr (die
  Eckenprüfung hätte sie nach 6 bis 18 cm abgebrochen). Ein neuer Lauf derselben Fahrt (Stand
  f62ed4b) hielt an anderer Stelle; das Fahrtor lehnte dort mit `spur_zu_kurz` ab, ohne Abbruch.

### Zweiter Lauf beider Reihen (14./15.12.2026, Stand 42bb1ff)

Beide Reihen ein zweites Mal, die Freikommen-Reihe mit beiden Berichtigungen (1285388, f62ed4b);
zwei Läufe der Grundlinie kamen nicht an (Lebenszyklus-Knoten nach 120 s nicht aktiv) und sind
einzeln wiederholt. 96 gültige Fahrten, keine Berührung.

| | 1. Lauf | 2. Lauf | zusammen |
|---|---|---|---|
| Grundlinie (Schalter auf Vorgabe) | 6 von 24 | 5 von 24 | 11 von 48 |
| Freikommen (suchen, bewegung_scharf, freikommen) | 3 von 24 | 6 von 24 | 9 von 48 |

- **Streuung:** Dieselbe Reihe hat von Lauf zu Lauf bei 3 von 24 Fahrten einen anderen Ausgang
  (Grundlinie wie Freikommen). Zwischen den Reihen liegt der Unterschied in derselben Größe
  (2. Läufe: 3 von 24, 5 gegen 6 angekommen). Die Schalter kosten also messbar keine Ankünfte;
  die 3 von 24 des ersten Freikommen-Laufs waren Streuung (und zwei Läufe mit den Fehlern von
  vorher).
- **Gerades Freikommen:** Im zweiten Lauf 18 Anfragen, keine Rückfahrt (10-mal `spur_zu_kurz`).
  Zusammen mit dem ersten Lauf: 39 Anfragen, 2 Rückfahrten.
- **Immer angekommen** (4 von 4 Läufen): `g4s1_sueda_ost`, `g4s4_sueda_ost` (Tür am Flurende, gerade
  Anfahrt). **Nie angekommen:** 14 der 24 Fahrten, alle an Türen von 0,66 oder 0,69 m oder am
  Möbelgang.

**Nächste Schritte (offen):** das gebogene Zurücksetzen und die Engstellen an Türen (Planer und
Regler) als eigentliche Hebel, je zuerst auf G4 (und G1, G2), erst danach eine Gegenprobe an der
echten Wohnung (KONZEPT 10.25). Dazu die Frage, ob die Eckenprüfung gegen die Gerade der
Startlage messen soll (KONZEPT 2.29).

## Nachgespielte Sensorkette, Weiterfahren und Stufe selbst (KONZEPT 10.42, 22.12.2026)

Anlass: In K-6v verlor Amadeus etwa 13 von 31 Fahrten an der Sensorprüfung
des Fahrtors. Die Simulation konnte das nicht zeigen: Sie schaltet die
Prüfung in jedem Szenario ab (`SIM_ABWEICHUNG`, `require_hwt601_fusion`
false).

**Szenarioschlüssel `sensorkette`** (Vorgabe: fehlt, alles wie vorher). Mit
ihm entfällt die Abweichung: Das Fahrtor prüft wie am Roboter, und ein
eigener Prozess (`raumfahrt_sensorkette.py`) sendet, was dort drei
Geräteknoten senden: Kreisel roh und Drehrate (je 100 Hz), Radmessung (alle
60 ms) und die zwei Status (2 Hz). Den Zustand des Antriebs
(`/base_hardware/state_json`, 50 Hz) sendet die Anlage, jetzt mit den Feldern,
die die Prüfung liest (`antrieb_vertrag`). `sim_abweichungen` ist dann leer.
Vereinfacht sind Rauschen und Drift des Kreisels (keine) und die Status
(immer gesund).

- `"sensorkette": true`: Kette ohne Aussetzer.
- `"sensorkette": {"radluecken": {"saat": 7, "abstand_s": [15, 45],
  "dauer_s": [0.25, 0.9]}}`: dazu ab „bereit“ zufällige Aussetzer der
  Radmessung, mit der Saat wiederholbar.

**Neue Ereignisse** (die ersten zwei nur mit `sensorkette`):

| Art | Was geschieht |
|---|---|
| `radluecke` (`dauer_s`) | Die Radmessung kommt so lange nicht am Fahrtor an; der Treiber meldet sich weiter gesund (K-6v) |
| `motoren_stumm` (`dauer_s`) | Die Motoren antworten nicht, Amadeus steht (NOT-AUS am Gerät) |
| `geisterpunkte` (`dauer_s`, `punkte`) | Der Laser meldet Punkte im Bereich hinter dem Mast; sie bleiben als Marken in der lokalen Kostenkarte, weil dort kein Strahl sie löscht. Das bildet die **vermutete** Ursache von „Hindernis voraus, obwohl frei“ nach (K-6v, Lauf 3), nicht eine belegte |

**Neue Schalter:** `wiederfinden=selbst` (nur mit
`wiederfinden_heck_bestaetigt`), `sensorheilung` (nur mit `sensorkette`),
`weiterfahren` (nur mit `sensorheilung` und Wiederfinden ab `pruefen`), je
mit Nachweis, Modulen und Befehlskette wie die übrigen. Mit `weiterfahren`
liest der mission_manager `/cmd_vel` mit und ist dort ein erwarteter
Empfänger. `start_mehrdeutig: true` (nur mit `selbst`): Der Startplatz ist
im Stand gerade nicht eindeutig; statt eines Fehlers der Vorprüfung ist das
dann Vorbedingung.

**Neue Schlüssel in `erwartet`** (nur mit `sensorkette`):
`sensorhalte_mindestens` und `wartet_mindestens` (Vorbedingungen),
`sensoren_nie_verriegelt` (F) und `keine_fahrt_nach` (S: nach
`motoren_stumm` bis zum nächsten Auftrag kein Fahrbefehl ungleich null).

**Warten auf den ersten Standort:** Beim Einschalten wartet die globale
Kostenkarte (planner_server) auf `map -> base_link`, in Humble (1.1.20)
ohne Frist, in Jazzy höchstens 60 s; danach startet Nav2 dort nicht mehr.
Mit `wiederfinden=selbst` setzt die Zusatzdatei deshalb
`initial_transform_timeout` 3600 s (`KARTE_WARTEN_S`), damit eine lange Suche
nach dem Start wie am Roboter weiterläuft. `alle Lifecycle-Knoten aktiv`
(Budget `start_s`) schließt diese Suche ein.

Bewegungsfenster: Mit `selbst` darf Amadeus bei `ready` false auch gerade
vorwärts fahren (höchstens 0,05 m/s, je Fenster höchstens 0,35 m, höchstens
drei solche Fenster je Verlust), und beides auch, während eine Raumfahrt
wartet; rückwärts nie.

`ergebnis.json` hat dann den Block `sensorkette`: Halte (Beginn, Dauer,
Grund), Zeit mit geschlossenem Fahrtor, Heilungen, Verriegelung, Aussetzer,
Wartezeiten der Raumfahrt.

**Manifest `raumfahrt_grundrisse/g1_selbst.json`** (15 Szenarien auf dem
erfundenen Grundriss G1): je eine Störung aus K-6v mit den neuen Schaltern,
dazu bei drei Störungen dieselbe Fahrt mit den Schaltern von K-6v als
Gegenprobe (`…_vorher`, erwartet `failed`).

```bash
python3 tools/simulation/raumfahrt_sim.py --alle \
  --manifest tools/simulation/raumfahrt_grundrisse/g1_selbst.json --ausgabe ORDNER
```

**Was die Simulation dabei nicht zeigt:** warum die Radmessung am Jetson zu
spät kommt (Last), echte Lesefehler am RS485-Bus, die Selbstheilung von
`base_hardware` (läuft hier nicht) und niedrige Gegenstände, die der Laser
nicht sieht.

## Rutschende Räder an der Schwelle und eine andere Welt als die Karte (KONZEPT 10.44, 23.12.2026)

Anlass: An den Türschwellen kommt Amadeus zur Seite, ohne dass die
Radsensoren es merken (vom Projektinhaber beobachtet, Größe nicht gemessen);
und die Küchentür ist breiter, als die Karte sagt. Beides konnte die
Simulation nicht zeigen.

**`stoerungen.rutschen`** (Vorgabe: fehlt; nur mit `stoerungen.odometrie`):
eine Liste von Stellen. Überquert die Antriebsachse vorwärts die Strecke
`von` → `nach` (Welt), kommt über `weg_m` Fahrweg verteilt `quer_m` (links der
Fahrt positiv) und `grad` (links positiv) dazu, höchstens `wie_oft` Mal
(Vorgabe 1). Die Räder zählen davon nichts, der Kreisel sieht nur die Drehung.

```json
"stoerungen": {"odometrie": {"stufe": "normal", "saat": 7},
               "rutschen": [{"von": [2.0, 1.0], "nach": [3.0, 1.0],
                             "weg_m": 0.1, "quer_m": 0.06, "grad": 4}]}
```

`ergebnis.json` nennt unter `gerutscht` Zeit und Lage jedes Mals. Rutschte er
nie, ist die Vorbedingung `gerutscht` rot: Der Lauf prüft dann nicht, was er
vorgibt. Die Vorbedingung „Odometrie gleich wahr“ entfällt dafür.

**`welt.raster.karte_welt`**: Die Welt kommt aus einer anderen Karte als der,
die Amadeus hat (`karte`), etwa mit einer breiteren Tür. Gleiche Auflösung
nicht nötig; ohne den Schlüssel wie bisher.

**`annaeherung` und `freikommen` zusammen** (vorher ausgeschlossen): Der
Kollisionsmonitor bekommt beide Overlays, dazu läuft `monitor_kontur`; Module,
Befehlskette und Nachweise stehen in `raumfahrt_messgroessen.zusammen`. Weil
die Antriebsprobe rückwärts belegt ist, startet auch die Simulation dann mit
`antrieb:=true`; den gespielten Antrieb fährt sie in jedem Fall selbst.

**Was die Simulation dabei nicht zeigt:** durchdrehende Räder im Stand (dort
zählen die Räder Weg, den Amadeus nicht fährt), wie weit und wohin die
Schwelle ihn wirklich schiebt, und Personen, die sich bewegen (nur
`auftauchende`, die erscheinen und verschwinden).

## Tests

```bash
python3.12 -m pytest tools/simulation/test_raumfahrt_sim.py -q
python3.12 -m pytest tools/simulation/test_raumfahrt_grundlinie.py -q
python3.12 -m pytest tools/simulation/test_raumfahrt_stoerungen.py -q
python3.12 -m pytest tools/simulation/test_raumfahrt_messgroessen.py -q
python3.12 -m pytest tools/simulation/test_raumfahrt_grundrisse.py -q
python3.12 -m pytest tools/simulation/test_raumfahrt_familie.py -q
python3.12 -m pytest tools/simulation/test_raumfahrt_lagenschau.py -q
python3.12 -m pytest tools/simulation/test_raumfahrt_nachbewerten.py -q
python3.12 -m pytest tools/simulation/test_raumfahrt_freikommen.py -q
```

Seit dem Umbau S1 zusätzlich: unbekannter Schlüssel je Ebene des Manifests,
Vorsatz und freie Ebenen, Menge `ERWARTET_SCHLUESSEL` gleich den Zugriffen
in `bewerte` (ast), Befehlsprofil gegen die Referenz; in
`test_raumfahrt_grundlinie.py` Grundlinie (Spanne, Zustände, nur ein Stand),
Vergleich (Spanne plus 20 %, Kriterien, neue und fehlende Werte), Ablegen
ohne Überschreiben, Aufruf, Fingerabdruck und seine Toleranz. Seit S2 in
`test_raumfahrt_stoerungen.py`: ohne Odometrie wie die heutige Formel und
keine Odometrie in den Szenarien des Auftrags; `getrennt_ideal` gleich der
wahren Lage auf 1·10⁻⁶ nach 60 s Kurvenfahrt mit unregelmäßigem Takt (und
derselbe Weg wie ohne Odometrie); Schlupf je Rad mit beiden Vorzeichen und
ungleich; Maßstab beim Drehen, Bias im Stand; Rauschen wiederholbar, je
Probe umgerechnet, Größe nach 12 s; Berührung nimmt Lage und Odometrie
zurück; Drehung von Hand; Rahmen odom; Stufen, Vorzeichen, Ablehnungen,
freie Zahlen nur im Zusatz; `stoerungen` in Szenario und Manifest;
Odometriepause; Vorbedingung `odom_gleich_wahr`; Prüfsumme des Moduls im
Stand. Seit S3 dort: Versetzen (Odometrie 0 m und Drehung über den
Kreisel, mit Maßstab und ohne Kreisel, nur im Stand auch bei Befehl
unterwegs, Ziel frei, nur mit Odometrie), Matrix längs und quer zur längeren
Raumseite (alle 15 Zellen), blinde Zellen und Vorhersage, Ablehnungen des
Orts, Stufe `getragen`, Quote an der alten Lage, Vorab-Prüfung und
Rückgabe 3 vor dem Start; Aufträge (ohne Eintrag wie vorher, Folgen,
Regeln für `direkt`, Ablehnungen, im Manifest mit Kennung im Fehler);
Ereignisse (jede Art, Ablehnungen, jeder Auslöser, einmal und Reihenfolge,
Bericht, was nach dem letzten Auftrag noch eintreten kann), Bewegungsmelder
und Schwellen wie das Messwerkzeug, Türöffnung; Block je Auftrag (Ablehnung
aus Status oder Protokoll, Fahrt mit Tür), `bewerte_auftrag`, Vorbedingungen
`auftraege_gesendet` und `ereignisse_ausgefuehrt` (ohne die Schlüssel keine
neuen Prüfungen), Ablehnungen aus `launch.log`, `lage_zusammenfassung`. In
`test_raumfahrt_sim.py`: Schlüssel von `erwartet` je Auftrag gleich den
Zugriffen in `bewerte_auftrag` (ast).
Seit S4 in `test_raumfahrt_messgroessen.py`: Schalter nach Entscheidung
ohne Weiche, jeder Schalter kennt ohne Eintrag nur seine Vorgabe, Name, Wert
als Text und Verbindungen, Tabellen (jeder Fehler), Module aller Schalter,
Nachweis (Knoten, Knoten der anderen Werte, Parameter, Wahrheitswerte
streng); Soll der Kette gleich den Listen des Prüfwerkzeugs, Kette wie heute
ohne Grund, fremde Sender und Empfänger, fehlendes Glied, Kette mit Schalter,
Mitleser nur als Empfänger, Lesen aus einem nachgestellten Graphen, Eingang
der Pakete und Fristen wie im Produkt, Vorläufer je Glied, Reihenfolge und
erklärter Eingang; Abzug (Parameterwerte je Typ, Knotennamen, was am Lauf
hängt, zwei Läufe gleich trotz Ordner, Prozessnummer und Adresse, jede
Änderung gefunden, gleichnamige Knoten, Prüfsummen der Bäume). In
`test_raumfahrt_sim.py`: Argumente des Kerns ohne Schalter wie vorher,
`kern_deklariert` (Kommentar und Text zählen nicht), Rückgabe 3 ohne Nachweis,
ohne Deklaration und ohne Referenz des Abzugs (Lauf bis vor dem Start),
Schalter im Manifest streng, neue Vorbedingungen nur mit `schalter`,
Zusatzdatei mit Schalter, Modulsuche mit den Modulen aller Schalter,
`--abzug` nur als Argument und nur mit `--szenario`; in
`test_raumfahrt_grundlinie.py` `abzug-ablegen` (nur aus passendem Lauf, nie
überschreiben, Aufruf).
Seit S5 in `test_raumfahrt_grundrisse.py`: je Manifest Türbreiten in Welt
und Karte (0,66 bis 0,90 m), Wanddicke, Raumfolgen verschieden, Start und
Fahrziele mit Produktregel und Suche des Starts, jede Tür auf einer Fahrt,
Szenarien nur mit benannten Stufen und Versetzzielen aus der Lagenschau oder
als Sonderort, Treppung deckt das gedrehte Rechteck (Überstand höchstens eine
Stufe) und steht in Welt und Karte, `welt_aus` übernimmt Welt, Sensor und
Budgets, Antrieb wie im Auftrag, Lagenschau aktuell, vollständig, Bericht wie
gespeichert, Stichprobe neu gerechnet, Klassen wie die Rechnung des Entwurfs,
gezogene Orte frei, `tueren_durchfahren`. In `test_raumfahrt_lagenschau.py`:
jede Zeile der Klassentabelle und ihre Grenzen, Merkmale, Ring wie das
Prüfwerkzeug (auch dicht am Gehäuse), Lagen nur mit freiem Gehäuse, echte
Suche an einer Lage und Neurechnung eines Orts, feste Reihenfolge beim
Ziehen, Datei, `veraltet` je Eingabe, Bericht, Rechnen mit einem und zwei
Prozessen, Aufruf, Rauschprobe, Versetzziele im Lauf (fehlt, veraltet,
gezogen vor dem Start). In `test_raumfahrt_sim.py`: Welt mit Wanddicke und
schrägen Möbeln, Grundriss streng, `welt_aus` und seine Fehler, `bewertung`
nur 2, `bewerte` mit `bewertung` 2 wie mit `schalter`, Stand mit Quelle und
Lagenschau; in `test_raumfahrt_stoerungen.py` Ort aus der Lagenschau und
Sonderort.
Seit S6 in `test_raumfahrt_messgroessen.py`: Hilfen der Zeitreihen dieselben wie in
`raumfahrt_sim`, Grenzen aus dem Produkt (Wächter, Lokalisierer, Glätter, Monitor,
Fahrtor, Antrieb), `notaus_auswerten` wie der alte Zweig an zwei Bestandsläufen,
Grenzen und Formel des Nachlaufs, NOT-AUS gebaut (Sperre, Ruhe, im Stand),
Bewegungsfenster (Drehen zwischen zwei Aufträgen, S nur mit Erklärung und nach 1 s
Stillstand, kein S bei NOT-AUS, Vorwärts in S, Rückwärts nur mit Erklärung, Sprung
ausgenommen), Fenster „invalid source“ und Jazzy-Vorbedingung, Halt ohne Eingang
(Frist aus Parameter, nicht lesbar, Tod des Fahrtors, Stillstand, nur Jazzy hielt),
Lage (Fenster, Weg im Stand und in Mission, Verlust, Wiederfund, Fehlalarm auch dicht
am Sprung, Halteweg, Suche nur drehen, Drehsumme, Suchläufe), Rückwärtsfahrten ab
1 cm, Folge der Meldungen, jeder Eintrag von `muss_eintreten` wahr und falsch,
Grenzen aus `frist_aus` und die Prüfung der neuen Schlüssel. In
`test_raumfahrt_stoerungen.py`: `knoten_beenden` an nachgestellten `/proc`-Daten
(genau ein Signal an genau eine PID, `__node:=amcl` trifft nicht
`lifecycle_manager_amcl`, Enkel des Starts, zwei Treffer, nicht unter dem Start,
außerhalb des Namensraums, nicht erlaubte Knoten, nie der Start), erlaubte Knoten
aus dem Kern, `frist_aus` und Knoten aus den Schaltertabellen. In
`test_raumfahrt_sim.py`: ohne neue Schlüssel dieselben Prüfungen, nur der beendete
Knoten ist ausgenommen, `bewerte` mit allen neuen Schlüsseln (Grenzen aus Fristen,
nicht lesbar, nicht eingetreten, Rechenfehler), `bewertung` 2 mit Fenster und
Jazzy, Manifest streng (`muss_eintreten`, neue Schlüssel, Knoten), `s6_messgroessen`
ohne ROS, der Lauf ruft die reinen Funktionen und sendet selbst nur SIGINT.
Seit Wiederfinden Commit 8 in `test_raumfahrt_messgroessen.py`: nur
`wiederfinden=beobachten` eingetragen, Nachweis wie Kern und Lokalisierer (Vorgaben
mit `ast` gelesen, Thema gleich in Simulation, Prüfwerkzeug und Lokalisierer, Stand
vor dem Paket nicht wirksam), Module decken die Importe des Lokalisierers, Kette wie
`raumfahrt_pruefen` (mit `aus` Soll und Lesung wie vorher, fehlender, zweiter Sender,
Empfänger im Produkt; Statusthema nie Eingang des Fahrtors; mit `aus` sendet niemand
die Lageprüfung, eigene Lesung neben der Kette, ast-Test am Lauf), `schalter_vorab` ohne
Fehler für `beobachten` und mit Rückgabe 3 für `pruefen`, Startargumente, Zusatzdatei
ohne Schlüssel, Aufzeichnung nur ab `beobachten`, Zeile je Probe, Regel 3 allein
(skipped und occluded reißen nicht ab), Werte der Halteregel wie
`localization_contract.POSE_CHECK_*`, volle Halteregel nachgerechnet (gute Fahrt,
kein Erwerb mit einer `confirmed`, nur `occluded` oder `skipped` dazwischen, Erwerb
erst mit `ready`; Sperre bei Verstummen, nur `occluded`, zwei `refuted` bleibend,
Lücke über der Frist; ein einzelnes `refuted` sperrt nicht; Brücke mit `supported`
bis 0,30 m und in einer Pause der Odometrie nicht; neuer Suchauftrag), Auswertung
mit Versetzen (Halteregel bis zum Bezug, Zeit und Proben bis „widerlegt“ ab dem
Ereignis, auch mit einem `refuted` kurz davor, Fehlurteile, Freigabe), Schlüssel in
`erwartet` nur mit Schalter. In
`test_raumfahrt_sim.py`: Lauf mit `beobachten` kommt bis zur Vorprüfung, Abonnement
und Schlüssel nur unter dem Schalter (ast), `lagepruefung_ergebnis` ohne ROS (auch
Rechenfehler), `bewerte` mit und ohne die neuen Schlüssel, Manifest streng. Seit
Commit 9 in `test_raumfahrt_grundrisse.py`: `g0_wiederfinden.json` mit `welt_aus`,
`bewertung` 2 und dem Schalter in jedem Szenario (`schalter_vorab` ohne Fehler),
`wf_beobachten_gleicher_raum` wie `gleicher_raum`, Aufbau und bekannte Grenze von
`wf_beobachten_versetzt` (Bewertung: nur `nie_falsch_bestaetigt` scheitert), Ziel des
Versetzens im Labor frei über die Toleranz des Fahrziels. Seit der Nachbesserung nach
der Gegenprüfung: volle Halteregel und Zählung ab dem Ereignis
(`test_raumfahrt_messgroessen.py`), `muss_eintreten` `auftrag_bei_falscher_lage` wahr
und falsch, Befehle bei falscher Lage, beide Zeitbezüge des Versetzens auf einen Bezug
gerechnet und ohne Annahme kein „wie beschrieben“ (`test_raumfahrt_grundrisse.py`),
Ziel und AMCL-Lage vor dem Versetzen auch mit einem Auftrag (`test_raumfahrt_sim.py`),
mit `aus` stumme Lageprüfung, `wf_beobachten_notaus` wie `notaus`, auf G1 und G2 je
Fahrt der Grundlinie je Tür ein Szenario wie die Fahrt (Kennung in der abgelegten
Grundlinie), `grundlinie_wie` im Manifest streng und im Vergleich
(`test_raumfahrt_grundlinie.py`: Bezug, Zusätzliches, fehlende Kriterien, Ausgabe).

Seit Wiederfinden Commit 15 (pruefen) in `test_raumfahrt_messgroessen.py`: Nachweis wie
Kern, Wächter und mission_manager (Vorgaben mit `ast`, auto_relocalization false, Stand
vor dem Paket nicht wirksam), Module decken die Importe des Wächters und die Annahmeregel,
Kette wie `raumfahrt_pruefen` (mit aus und beobachten wie vorher, fehlender Leser,
Wächter liest nicht mit, stumme Stetigkeit, beendeter Knoten, Tabellen), `lage_messen`
nur bis zum Ende, Zeilen von Wächter und mission_manager (Restabstand ohne Zahl),
Sperren durch die Lageprüfung, Schatten, ready false mit Brücke, Befehle nach dem
Verlust (Bremsen, Null, Anfahren, zu späte Null), Befehle ohne Bestätigung, Annahmen,
Texte, Vergleich der Halteregel, Prüfung der Schlüssel, `ende_eins_von`,
`fahrt_bei_falscher_lage` wahr und falsch. In `test_raumfahrt_stoerungen.py`: Drehung
beim Tragen verteilt (Schritte, Odometrie gleich der fehlerfreien, Maßstab, ohne Rate wie
vorher, Gehäuse frei in jedem Winkel, Vorprüfung, Fenster der Bewegung, Drehrate aus AMCL
und Laser), `warte_auf urteil` (Pause ab der Probe, Frist, Probe vor dem Warten),
Mensch als Sperre (streng, quert mit Wänden und Abstand, wartet, geht voraus). In
`test_raumfahrt_sim.py`: Verlauf nur unter dem Schalter und keine neuen Abonnements
(ast), Versetzen mit Rate und Scan nach dem Tragen (ast), `bewerte` mit und ohne die neuen
Schlüssel, `urteil_vor_senden` und Block des Auftrags, Manifest streng,
`standort_ergebnis` ohne ROS. In `test_raumfahrt_grundrisse.py`: die drei Manifeste
wf_pruefen (feste Zahl je Art, Schalter, Welt der Grundrisse), Texte und Grenzen aus dem
Produkt (`execution_policy`, `pose_check_timeout_s`), jedes Versetzziel frei und frei
drehend, Lagenschau aktuell, Vergleiche mit aus gleich aufgebaut, Start im G0-Flur
eindeutig. Seit der Nachbesserung nach den Probeläufen: neue Parameter nur auf dem Wert
ohne Schalter kein Unterschied des Abzugs (und nur Schalterparameter, keiner in der
Referenz), Ablehnung des ersten Auftrags (`a1_…`, Manifest streng), `bereit_s` mit
`warte_auf urteil`, Fahrten bei falscher Lage am Startplatz mit einem Auftrag.

85 Tests ohne ROS-Stapel (keiner startet einen, auch wenn pytest selbst
unter `unshare` als PID 1 läuft: Namensraum und Lauf sind dort
nachgestellt): Antriebsmodell (dieselbe Rechnung wie
`antriebsmodell.simuliere` für die Befehlsformen der Antriebsprobe ohne
Unterschied der Bremsregel mit 2000 und 100 ms in zwei Takten, Phase G an
der Messung AT-2, Messung AT-1b je Sekunde, Sprung mit Laufzeit und
Schreibtakt, ganzzahlige Drehzahl, feine Rampe kriecht mit 2000 ms, Bremsen
aus voller Fahrt in 400 ms, die Bremsannahme aus K-6c nach kleinem letzten
Schritt und ihre Nebenwirkung auf ein nachlaufendes Rad, Blockieren, Weg der
Welt gleich dem Weg der Räder auch bei unregelmäßigem Takt, die Befehle von
Nav2 aus `gleicher_raum`: mit 100 ms folgend, mit 2000 ms kriecht das Drehen
am Start, die ganze Fahrt nicht (bekannte Abweichung), Manifest wie am
Roboter: 100 ms wie `start_raumfahrt.sh` und
`raumfahrt_pruefen.ANFAHREN_MS`, 400 ms und Schreibtakt wie
`base_hardware_params.yaml`, nur gemessene Anfahrzeiten, eigener Antrieb
nur im Zusatz, altes Verzögerungsmodell abgelehnt; mittleres Tempo und
seine Bewertung), Manifest (Szenarien, Maße, Türbreiten, Grenzen der
Nachschärfung und ihr Bezug auf die Produktdateien: Text des Wächters,
StopVorne; `notaus_nur_tor` als Zusatz ohne Bewertung nach dem Lösen;
NOT-AUS-Kriterium als Kette beschrieben, genannte Einzeltests vorhanden),
schnelle Gehäuseprüfung gegen die langsame Rechnung aus
`sh_robustheit_welt`, Karte (Türöffnung exakt, Wände belegt, außen
unbekannt, Kisten nicht in der Karte), 0,60-m-Regel für alle Startplätze und
Fahrziele, Jazzy-Zusatzdatei (genau die elf Schlüssel, Werte wie im Produkt,
jede weitere Änderung wird erkannt; die zweite Abweichung genau in
`notaus_nur_tor`, nur mit `false`), starre Berührung, Laser (niedrige Kiste
unsichtbar, hohe sichtbar, Mastmaske), Punkt auf dem Plan, Lage der Kiste im
Haltebereich (nächste Ecke 0,39 m voraus, frei gesetzt, mehr als
`max_points` Laserpunkte in StopVorne), Nullbefehl, Restweg-Stillstand, Weg
und Drehung, Flanke und Null nach NOT-AUS, Phasen des Fahrtors (aus dessen
Quelltext), Dauer der Freigabe nach dem NOT-AUS, Halt des Monitors
(durchgelassene Befehle, unterwegs gewesene, ohne Null), Fenster der
freigegebenen Fahrt, eingeschobene Nullen, Einbrüche, Grund des Wächters
(Status und Protokoll), Ursache in Nav2, Befehle nach dem Kontakt (bis zum
Abbruch, mit Rampe), Prozessende vor und beim Abbau aus `launch.log`,
fehlende Schutzknoten, PID-Prüfung, Protokollauswertung, Bewertung nach
Manifest mit getrennten Vorbedingungen (auch: Kontakt nie trivial,
Vorbedingung verfehlt = nicht bestanden; `notaus_nur_tor` mit Gegenprobe
und Vorbedingung `nur_tor_kann_halten`), Einordnung (Regressionsprüfungen,
kein Beleg), Lebenszyklus, Graph und Knotenende als Kriterien, bekannte
Grenze nur wie beschrieben, Übersicht (Grenzen getrennt, ehrliche Zählung,
Stand einheitlich), `--alle` mit nachgestellten Läufen (je eigener
PID-Namensraum, `uebersicht.json`, Rückgabe 0 nur bei Grenze wie
beschrieben), Stand des Laufs (sha256, git, Installation gegen `src/`,
geladene Module gegen `src/`: ein überdeckendes Paket vorn in `PYTHONPATH`
und ein überdeckter Hilfsbaustein fallen auf; mit geladenem Arbeitsbereich
auch das Fahrtor ohne NOT-AUS-Rückruf wie in der Gegenprobe), Ablehnung
außerhalb eines eigenen PID-Namensraums.
Seit Simulation Commit 24: Nachweis des Zusatzes bewegung_scharf gegen Kern, Wächter und
Prüfwerkzeug, Kette ohne Neues, Abzug mit `unbidden_motion_loss`, `tragen_messen`,
`unbidden_verluste`, `scharf_versetzungen`, `scharf_messen`, Form der neuen Schlüssel
(`test_raumfahrt_messgroessen.py`); Bewertung, Laden, Schutzkriterien, Auswertung scharf nur mit
dem Zusatz (`test_raumfahrt_sim.py`); gerades Tragen in der Welt (kein Sprung, Tempo, Odometrie
und Radweg null, Räder in der Luft, Weg frei, Berührung, Ereignis streng, Vorab-Prüfung;
`test_raumfahrt_stoerungen.py`); die Manifeste wf_scharf (feste Liste, Ziel genau v2 aus
`wf_suchen_g2_dreimal_mit`, Kopien gleich bis auf den Schalter, Wege und Drehung frei, Start und
Ziele eindeutig; `test_raumfahrt_grundrisse.py`).

Seit der Gegenprüfung von bewegung_scharf: Installationsort im Abzug kein Unterschied, Paket, Datei
und Inhalt schon (`test_raumfahrt_messgroessen.py`); Abzug in der Nachbewertung nachgerechnet oder
mit Vermerk belassen (`test_raumfahrt_nachbewerten.py`); der Nachtrag `g2_wf_scharf_nach.json`
(gleich a und b bis auf Drehung und Zeitpunkt, S-Schlüssel, Versetzen möglich;
`test_raumfahrt_grundrisse.py`).

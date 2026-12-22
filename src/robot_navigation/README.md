# robot_navigation — Nav2 real, zuerst ohne Hardware

Echter Nav2-Stack (Planer, Regler, Recovery, BT-Navigator) für den Roboter.
Der Clou: **läuft komplett ohne Hardware** — die Dry-Run-Basis (`base_hardware`)
integriert `cmd_vel` zu `/odom` + TF, dazu eine statische Testkarte. Nav2 plant
wirklich, die virtuelle Basis „fährt", das Ziel wird erreicht.

```
Nav2 (planner/controller/behaviors/bt_navigator)
   -> /cmd_vel -> base_hardware (dry_run, publish_tf) -> /odom + TF -> Nav2
Karte: maps/testwohnung (12x10 m) | map->odom: statische Identitaet
```

## Testwohnung (map-Frame)

| Bereich | Koordinaten | Ablageorte (Pose-Katalog) |
|---|---|---|
| Wohnzimmer | x < 3 | Tisch (1.5, 2.0) · Regal (0, 6.5) · Start (0,0) |
| Flur (rechts unten) | x 3..10, y < 4 | Benutzer (4.5, 0.5) |
| Küche (rechts oben) | x 3..10, y > 4 | Arbeitsplatte (5.0, 6.0) |

Türen: Wohnzimmer→Flur bei y≈2, Flur→Küche bei x≈7. Karte neu erzeugen/ändern:
Generator-Aufruf steht in der Git-/Chat-Historie; einfacher: PGM direkt malen.

## Nutzung

```bash
sudo apt install ros-humble-navigation2        # einmalig

# Nav2 allein (Prüfstufe N1):
ros2 launch robot_navigation nav_test.launch.py
ros2 action send_goal /navigate_to_pose nav2_msgs/action/NavigateToPose \
  "{pose: {header: {frame_id: map}, pose: {position: {x: 1.5}, orientation: {w: 1.0}}}}"

# Komplette Mission mit echtem Nav2 (Prüfstufe N2):
ros2 launch mock_servers dry_run_nav_mission.launch.py
```

## Weg zur echten Navigation (wenn Hardware da ist)

1. **SLAM** (RTAB-Map mit OAK bzw. Lidar): liefert `/map` + `map->odom` —
   ersetzt `map_server` + statische TF in `nav_test.launch.py`. Die
   Nav2-Parameter hier bleiben gültig.
2. **Sensor-Layer**: VL53-Wolken in die Costmaps (Vorlage liegt in
   `vl53_near_field/config/costmap_vl53_obstacle_layer.snippet.yaml`),
   `use_collision_detection` im Regler aktivieren.
3. **cmd_vel-Kette scharf**: Nav2 -> collision_monitor -> base_hardware
   (Prüfplan C4), `dry_run: false` erst nach aufgebocktem Test.
4. Pose-Katalog (`mission_manager`) mit der echten SLAM-Karte neu einmessen.

## Reale Nav2-Fahrt

Die reale Startdatei verwendet eine bewusst gestufte Befehlskette:

```text
Nav2 -> /cmd_vel_nav_raw -> mission_cmd_vel_gate -> /cmd_vel_nav
     -> velocity_smoother -> /cmd_vel_smoothed -> collision_monitor
     -> /cmd_vel -> base_hardware
```

Der Geschwindigkeitsglätter begrenzt die Regleränderungen passend zur real
gemessenen 2000-ms-Anfahrtsrampe. Er liegt vor dem `collision_monitor`, damit
ein VL53-Sicherheitsstopp nicht weichgezeichnet oder verzögert wird. Encoder-
Odometrie, Motorvorzeichen und Motorregister bleiben dabei unverändert.
Der Glätter arbeitet bewusst `OPEN_LOOP`: Im Realtest koppelte `CLOSED_LOOP`
die Encoder-Rückmeldung mit der bereits vorhandenen Motorrampe doppelt und
reduzierte den Sollwert nach drei Sekunden noch auf etwa 0,007 m/s. Die
Encoder-Odometrie bleibt davon unberührt und wird weiterhin von Nav2 genutzt.

Der `PoseProgressChecker` akzeptiert innerhalb von 20 s entweder 0,10 m
Translation oder 0,05 rad Encoder-Drehung. Das ist auf die gemessene
2000-ms-Hardware-Rampe abgestimmt: Der reine Positionspruefer brach eine real
laufende Drehung nach 20 s faelschlich als festgefahren ab. Die
Winkelbeschleunigung des Reglers liegt bewusst ueber der Komfortgrenze; der
nachgeschaltete `velocity_smoother` begrenzt weiterhin verbindlich auf
0,30 rad/s², danach folgt die Motor-Hardwarerampe. So wird die
Encoder-Rueckmeldung nicht durch eine zweite gleich niedrige Regler-Rampe
erneut ausgebremst. Ein echter Stillstand wird weiterhin zeitlich begrenzt
erkannt.

Das `mission_cmd_vel_gate` arbeitet fail-closed. Es gibt Nav2-Befehle nur bei
einem frischen Missionsstatus `running` für `go_to_room` frei. Ein fehlender,
veralteter oder terminaler Status erzwingt null. Damit kann auch ein von Nav2
verspätet angenommenes Unterziel nach einem Missionsfehler nicht weiterfahren.

Ohne Motorstrom prüfen:

```bash
ros2 launch robot_navigation nav_real.launch.py oak:=false \
  static_map_odom_x:=0.045 static_map_odom_y:=0.005
```

`active_drive:=true` aktiviert RS485 und darf nur nach der Hardware-
Startprüfung, mit freier Fahrfläche und erreichbarem Not-Aus verwendet werden.
Die drei `static_map_odom_*`-Werte sind ausschließlich eine vermessene
Startpose für kurze Tests ohne Lokalisierung. Sobald RTAB-Map oder AMCL läuft,
muss `static_map_odom:=false` gesetzt werden.

## Globale Lokalisierung auf einer gespeicherten LiDAR-Karte

`nav_localized.launch.py` verbindet die aktuelle gespeicherte OccupancyGrid-
Karte mit dem normalisierten STL-27L-Scan und AMCL. Es übernimmt absichtlich
weder die letzte Pose noch einen geratenen Ursprung. Nach identischer
Fingerprint-Bindung von metrischer und semantischer Karte startet der
`localization_guard` einen kartenfesten Vollscan-Zyklus. Der eindeutige
Vollscan-Treffer setzt `/initialpose`; AMCL muss genau diese Pose danach
rueckbestaetigen. Der native AMCL-Global-Reset wird nicht verwendet, weil sein
Humble-Dienst bereits erreichbar sein kann, bevor AMCL intern eine Karte hat.
Zwei frische, separat berechnete Vollscans muessen dabei innerhalb 0,20 m und
8 Grad dieselbe Pose liefern. Ein einzelner knapp eindeutiger Fehlkandidat
erhaelt dadurch keine Wirkung. AMCL und Guard starten auf dem Jetson zeitlich
gestaffelt nach Karte/Basis/LiDAR, um die real beobachteten
Fast-DDS-Lifecycle-Timeouts beim gleichzeitigen Prozessstart zu vermeiden.

Die Freigabe `/localization/ready` bleibt `false`, bis alle Bedingungen
gleichzeitig gelten:

- genau ein `/map`- und ein `/amcl_pose`-Publisher;
- metrische und semantische Karte haben denselben SHA-256-Fingerprint;
- frischer normalisierter LiDAR-Scan;
- AMCL-Standardabweichung zum erstmaligen Freigeben höchstens 0,20 m in x/y
  und 10 Grad in yaw;
- dynamisches `map -> odom` bleibt über mindestens rund 2,4 s innerhalb
  0,08 m und 5 Grad stabil.

Nach einer bestaetigten Freigabe verhindern zwei Hysteresen Flattern waehrend
normaler Bewegung: Die Kovarianz darf beim Halten der Freigabe bis 0,30 m oder
15 Grad steigen, und die Bewegung des dynamischen `map -> odom` im
Messfenster darf bis 0,20 m oder 12 Grad betragen. Die strengeren
Erstfreigabegrenzen bleiben unveraendert 0,20 m/10 Grad fuer die Kovarianz und
0,08 m/5 Grad fuer `map -> odom`. Die Haltegrenzen wurden aus 640 realen
TF-Proben einer langsamen Kurvenfahrt abgeleitet; dabei wurden im
Drei-Sekunden-Fenster maximal 0,1601 m und 8,32 Grad gemessen. Der Status nennt
unter `map_to_odom_window` die aktuelle Messung und unter
`transform_stability_limits` die gerade aktive Acquire- oder Maintain-Grenze.

Diese Hysteresen gelten nicht fuer andere Fehler. Falsche Kartenbindung,
fehlende oder veraltete Scans/TF, eine fehlende AMCL-Pose nach der
Vollscan-Initialisierung
oder eine falsche Publisherzahl sperren weiterhin sofort; danach gelten zur
erneuten Freigabe wieder die strengeren Acquire-Grenzen. `/amcl_pose` ist
ereignisgesteuert und wird im Stillstand nicht periodisch erneuert; ihre
Gueltigkeit wird deshalb ueber den frischen dynamischen TF statt ueber einen
pauschalen Nachrichten-Timeout abgesichert. Die Kovarianz-Erstfreigabe von
10 Grad wird nicht gelockert:
Mehrdeutige globale Hypothesen in der realen, teilweise offenen Raumkarte
duerfen nicht durch eine groessere Schwelle als lokalisiert gelten.

Der beaufsichtigte Suchhelfer kann nach seiner begrenzten Bewegung im
garantierten Stillstand bis zu 20 AMCL-No-motion-Updates anfordern. Das sind
reine LiDAR-Nachmessungen ueber den Standarddienst
`/request_nomotion_update`; sie umgehen weder Fahrtor noch Grenzwerte. Real
reduzierten sie die verbliebene Winkelstreuung von 64,49 auf 7,83 Grad.

Mission Manager und `cmd_vel_mission_gate` prüfen diese Freigabe unabhängig.
Ein fehlendes, falsches oder älter als eine Sekunde gewordenes Signal sperrt
den Geschwindigkeitsausgang sofort. Eine bereits aktive `go_to_room`-Mission
wird erst verworfen, wenn die Lokalisierung 0,8 s durchgehend fehlt; eine
kurze AMCL-Korrektur stoppt dadurch den Roboter, zerstoert aber nicht sofort
den Action-Zustand. Die erste Zielannahme verlangt weiterhin ohne Nachfrist
eine gueltige Freigabe. `loss_age_seconds` und
`mission_cancel_grace_seconds` machen diesen Zustand im Missionsstatus
sichtbar.

Der Kartenpfad ist Pflicht und bleibt lokal; eine Test-/Leerkarte wird nie als
Default angenommen. Vor dem ROS-Start prueft der Helfer ausserdem die
PGM/YAML-Interpretation und bricht ab, falls ein zu hoher `free_thresh` die
von `map_saver` als 205 gespeicherten unbekannten Zellen in freien Raum
umwandeln wuerde. Der Starthelfer sourct auch den getrennten gepinnten
STL-27L-Treiber:

```bash
bash tools/kartierung/start_lidar_lokalisierung.sh /absolut/map.yaml \
  oak:=false

ros2 topic echo --once --full-length --qos-durability transient_local \
  /localization/status_json --field data
```

Der erste Befehl ist motorlos (`active_drive:=false`). Eine scharfe
Lokalisierungsdrehung ist ein eigener beaufsichtigter Hardwaretest; der Helfer
verlangt dafür zusätzlich `AMADEUS_FAHRFREIGABE=JA` und einen expliziten
Launch-Wert `active_drive:=true`.

## Laufende Lageprüfung (Paket Wiederfinden, Schalter, Vorgabe aus)

`global_scan_localizer` mit `continuous_pose_check:=true` prüft nach seiner
eigenen Annahme alle `pose_check_period_s` (0,5 s) die Lage, mit der Nav2
fährt (jüngste `map -> odom`, nie interpoliert, mit der Odometrie zum
Scanstempel; nur wenn `map -> odom` zur jüngsten `/amcl_pose` gehört), gegen
den Laser, mit Maß und Grenzen des Starts (`pose_check.py`): Score und
Wandtrefferquote 0,85, 400 Punkte, Toleranz 0,30 m / 12 Grad. Strahlen, die im
kartierten Freiraum an etwas Neuem enden, zählen nicht gegen die Lage;
verdeckt etwas Neues mehr, als die sichtbaren Wände stützen, und gelten an
ihnen die Grenzen (etwa Menschen dicht um Amadeus), heißt das `occluded`,
nie `refuted`. Eine Lage in einer belegten Kartenzelle gilt als widerlegt. Das Urteil
(`confirmed`, `supported`, `occluded`, `refuted` oder `skipped` mit Grund)
steht auf `/localization/pose_check_json`. Der Knoten sendet dabei keine
Fahrbefehle, und noch handelt niemand nach dem Urteil. Mit der Vorgabe
`false` abonniert, sendet und rechnet er wie bisher; neu ist dann nur der
Parameter selbst.

Für die Stufe `suchen` meldet jede gewertete Probe zusätzlich
`search_possible_here`: ob die Vollscan-Suche die geprüfte Lage zuließe
(freie Zelle mit mindestens `ROBOT_CLEARANCE_M` = 0,40 m Freiraum, dieselbe
Grenze wie die Suche; `false` etwa in einer engen Tür; `null`, wenn die Lage
nicht in einer freien Zelle liegt und deshalb nichts über den Standort sagt),
dazu `search_clearance_m`. Der Status der Suche nennt mit Schalter in
`result_attempt` den Versuch, aus dem `score` und Wandtrefferquote stammen:
Scheitert ein Versuch mit einer Ausnahme (zu wenige Punkte, TF fehlt),
bleiben die Werte eines früheren Versuchs stehen.

### Wächter: Lageprüfung als Freigabebedingung (Stufe `pruefen`)

`localization_guard` mit `continuous_pose_check:=true` nimmt diese Urteile als
zusätzliche Bedingung (`localization_contract.PoseCheckHold`). Die Bedingung
kann die Freigabe nur entziehen oder verweigern; jeder heutige Grund bleibt
und steht in `reasons` davor. Gezählt werden nur Proben, die an Karte,
Generation und ID des Suchauftrags gebunden sind und deren AMCL-Pose nicht
älter ist als die, mit der der Wächter den Vollscan-Treffer bestätigt hat.

- Erwerb: zwei Proben `confirmed` in Folge, zusätzlich zu Kovarianz und
  ruhigem `map -> odom`.
- Halten: eine Probe `confirmed` höchstens `pose_check_timeout_s` (2,0 s) alt;
  `supported` überbrückt nur bei bestehender Freigabe und frischer `/odom`,
  bis seit der letzten Bestätigung `pose_check_bridge_distance_m` (0,30 m,
  höchstens die Toleranz des Starts) gefahren sind; erwirbt nie.
- Verlust: zwei Proben `refuted` in Folge (oder die Brücke überschritten).
  `ready false` geht sofort im Callback hinaus; die Freigabe bleibt weg, bis
  ein neuer Suchauftrag beginnt (Neustart, Kartenwechsel). Logzeile
  `Laufende Lagepruefung: Standort verloren; …` und beim Fallen der Freigabe
  `Lokalisierung GESPERRT: Laser passt nicht mehr zur Karte: Standort verloren`.
  Ist nur die Brücke überschritten (Neues im Blick, Lage nicht widerlegt),
  heißt die Logzeile `Laufende Lagepruefung: Standort nicht mehr streng
  bestaetigt; …`, nie „verloren“ (Entscheidung 3.12 a); die Sperre ist
  dieselbe.
- `occluded` (Sicht verdeckt), fehlende oder nur ausgesetzte Proben sperren
  nach der Frist, ohne Verlust; zwei Proben `confirmed` geben wieder frei.

Neue Statusblöcke auf `/localization/status_json` nur mit Schalter: `phase`
(`start`, `localized`, `unchecked`, `occluded`, `lost`), `loss`
(`kind`: `none`, `refuted`, `unconfirmed`, `stale`, `occluded`, `unchecked`,
`other`; `reason`), `pose_check` (Art der Freigabe in `kind`: `confirmed` oder
`supported`, jüngste Probe, Alter, Weg seit der letzten Bestätigung) und
`continuity`. Die Kennung der Stetigkeit (Entwurf 2.13) steht im Takt und bei
jeder Änderung auf `/localization/continuity_epoch` (Kennung oder leer).
Mit der Vorgabe `false` abonniert, sendet und entscheidet der Wächter wie
bisher; neu ist dann nur der Parameter selbst.

### Wächter: Bewegung ohne Befehl als Schatten (Stufe `pruefen`)

Mit zusätzlich `unbidden_motion_watch:=true` (nur zusammen mit
`continuous_pose_check:=true`; sonst startet der Wächter nicht) liest der
Wächter den Ausgang des Fahrtors (`/cmd_vel_nav`, nur lesend) und rechnet mit
`relocalization_policy.UnbiddenMotion` aus `/odom` nach, ob sich Amadeus ohne
Befehl bewegt hat: 0,02 m oder 0,05 rad über dem Totband der Odometrie, mehr
als 2,0 s nach dem letzten Befehl ungleich null, auch wenn das Fahrtor danach
schweigt. Kam mehr als 1,5 s keine Odometrie an, stockte der Rechner; Bewegung
zählt dann 2,0 s lang nicht (`ODOM_GAP_S`). Eine Auslösung steht im
Statusblock `unbidden_motion` (Zähler,
Bewegungen, letzte Auslösung) und in der Logzeile
`Bewegung ohne Befehl erkannt (nur Schatten, Freigabe unveraendert)` und
beendet die Epoche der Stetigkeit. **Die Freigabe berührt das nicht**
(Entscheidung 3.5); scharf geschaltet wird sie erst mit einem eigenen
Zusatzschalter nach der Nachrechnung an Aufzeichnungen.

### Wächter: im Stand neu suchen (Stufe `suchen`)

Mit zusätzlich `auto_relocalization:=true` (nur zusammen mit
`continuous_pose_check` und `unbidden_motion_watch`; sonst startet der
Wächter nicht) folgt der Wächter dem ROS-freien Ablauf
`relocalization_policy.RelocalizationPolicy` (Entwurf 2.5, 3.2). Er sendet
nie Fahrbefehle; er führt nur zwei Aktionen aus:

- **Suchauftrag:** Nach einem Verlust (zwei Proben `refuted` oder Brücke
  „gestützt“ überschritten) und 1,0 s Stillstand laut `/odom` verwirft er den
  Auftrag (`_restart_global_initialization`, wie beim Kartenwechsel) und
  startet einen neuen Vollscan-Auftrag: neue Generation, fünf Versuche wie beim
  Start, gleiche Grenzen, zwei übereinstimmende Scans, AMCL bestätigt, dann zwei
  Proben `confirmed`. Logzeilen `Wiederfinden: Suchauftrag n von m (Fall k): …`
  und wie beim Start `Kartenfeste Vollscan-Initialisierung gestartet; …`.
  Gezählt werden nur gescheiterte Aufträge (erschöpft, Frist
  `relocalization_order_timeout_s` 60 s, gleich widerlegt, Rückfall), höchstens
  `relocalization_orders_without_turn` (2) je Fall, dazwischen
  `relocalization_pause_s` (5 s); dann Phase `needs_help` („braucht Hilfe“).
  Bewegung ohne Befehl (Schieben, Drehen von Hand) verwirft einen laufenden
  Auftrag, beginnt einen neuen Fall und führt aus `needs_help` heraus. Bei
  Freigabe (oder in `unchecked`, `occluded`) merkt der Ablauf sie bis zum
  nächsten Verlust: Die Proben setzen nach dem Schieben oft erst aus, der
  Verlust kommt Takte später, und dann gilt Amadeus als bewegt (keine Regel
  „hier kann ich nicht suchen“ an der geglaubten Lage). Aufgehoben wird das
  nur durch eine Probe `confirmed` bei Freigabe mehr als die Frist der
  Lageprüfung nach der Bewegung. Der erste Fund beim Start heißt nie
  „wiedergefunden“, auch nach einem gescheiterten ersten Auftrag.
  Wechselt die Karte, während ein Suchauftrag auf seinen Start wartet
  (Zustand `waiting`), beginnt ein neuer Fall wie nach dem Start (Logzeile
  `Wiederfinden: Kartenwechsel, waehrend ein Suchauftrag auf seinen Start
  wartet: …`).
- **Lokale Kostenkarte leeren** (Entscheidung 3.12 b) über den vorhandenen
  Nav2-Dienst `local_costmap_clear_service`
  (`/local_costmap/clear_entirely_local_costmap`, `nav2_msgs/ClearEntireCostmap`):
  sofort nach dem Verlust, nachdem `ready false` gesendet ist, und noch einmal,
  wenn der neue Suchtreffer bestätigt ist (vor der Freigabe; Marken, die beim
  Schieben an der falschen Stelle entstanden). Asynchron; ein Fehlschlag
  (Dienst fehlt, Fehler, keine Antwort in `status_timeout_s`) steht als
  `Lokale Kostenkarte nicht geleert (…): … Der Halt bleibt davon unberuehrt.`
  im Log und im Status und hält nichts auf.

Eigene Gründe statt verbrauchter Versuche: An einer Stelle, die die Suche nicht
zulässt (Lageprüfung meldet `search_possible_here false`, etwa in einer engen
Tür), heißt es „hier kann ich nicht suchen“ (`needs_help`, Grund
`cannot_search_here`), ohne Auftrag (Entscheidung 3.11). Verdeckt etwas Neues
die Sicht und spricht nichts für ein Versetzen, wartet der Wächter vom Verlust
an (auch noch ausrollend) in Phase `view_blocked`, nie `lost`, und eine daran
gescheiterte Suche heißt „Sicht verdeckt“, nie „verloren“ (3.12 a). Ein erschöpfter Auftrag wird nur am Ergebnis seines
letzten Versuchs eingeordnet (`global_scan_exhaustion`).

Der Ablauf kann die Freigabe nur zusätzlich halten (Phasen `lost`,
`view_blocked`, `pausing`, `looking_around`, `needs_help`), nie erteilen;
jeder heutige Grund geht vor. In diesen Phasen sieht er keine Freigabe: Die
späte Annahme eines verworfenen Auftrags gibt nie frei. Status mit Schalter:
`phase` aus dem Ablauf und der Block `relocalization` (Fall, gescheiterte
Aufträge, Grund, `help_text`, Leerung der Kostenkarte), den der
`mission_manager` liest. Mit der Vorgabe `false` keine weiteren Parameter,
kein Dienstnutzer, kein neuer Statusschlüssel.

### Standort selbst suchen (Stufe `selbst`, KONZEPT 10.42, 22.12.2026)

Alle Schalter Vorgabe `false`; gesetzt nur vom Start mit
`wiederfinden:=selbst` und `wiederfinden_heck_bestaetigt:=true`.

- `global_scan_localizer`: `several_views` rechnet die Laserbilder nach
  Drehungen zusammen und nutzt den letzten bestätigten Ort
  (`multi_view_match.py`; eine Annahme verlangt, dass nichts widerspricht,
  `search_proof.py`). `settle_pose` rückt im Stand eine verrutschte Lage nach
  (ab 8 cm oder 4°, höchstens dreimal je Halt, `pose_settle.py`). Er sendet
  nie Fahrbefehle.
- `localization_guard`: `persistent_search` wechselt Suchen im Stand und kurze
  Bewegungen ab, auch vor der ersten Freigabe; nach höchstens drei Fenstern
  jeder Art sucht er im Stand alle 30 s weiter. Er öffnet nur Fenster.
- `localization_look_around`: `forward_step` erlaubt neben der Vierteldrehung
  0,15 bis 0,30 m gerade vor mit 0,05 m/s, nur wo der Laser die Spur frei
  sieht (`turn_area.py`, `free_ahead`). Strahlen ohne Echo zählen dabei nicht
  als frei (schwarze oder spiegelnde Flächen, Glas): In jedem Stück von 10°
  der Spur braucht mindestens die Hälfte der Strahlen ein Echo.
- `cmd_vel_mission_gate`: `allow_look_around_step` lässt genau das durch
  (eigene Grenzen 0,35 m, 10°, 10 s, drei von jeder Art), auch vor der ersten
  Freigabe und während eine Raumfahrt wartet. Rückwärts nie.
- Das Kontingent (drei Drehungen, drei Schritte) füllt sich erst wieder auf,
  wenn der Standort 30 s am Stück freigegeben war. Tor, Wächter und Knoten
  zählen je für sich (`LOOK_AROUND_REFILL_S`, `STEPS_REFILL_S`).
- Hat ein Mensch angehalten, bewegt sich **nichts von selbst, bis ein neuer
  Auftrag läuft**; gesucht wird dann nur im Stand. Das gilt nach einem NOT-AUS
  in der App, nach „Fahrt abbrechen“ und wenn die Motoren länger als 3 s
  schwiegen (Not-Halt am Gerät), auch schon ab dem Start. Ein bestätigter
  Standort hebt die Sperre nicht auf. Status des Tors: `umsehen_gesperrt` und
  `umsehen_gesperrt_grund` (`notaus`, `abbruch`, `motoren_stumm`), auch ohne
  `hwt_selbstheilung`. Der Umsehen-Knoten reicht den Grund als `locked`
  weiter; der Wächter kündigt dann keine Bewegung an und öffnet kein Fenster.
  Den neuen Auftrag erkennt das Tor an `auftrag_nr` im Missionsstatus. Einen
  Auftrag, den ein NOT-AUS getroffen hat, lässt es in jeder Stufe nie
  weiterfahren, auch wenn der Missionsdienst den NOT-AUS verpasst hat.
- Schiebt jemand Amadeus, während er sich selbst bewegt oder bis 2,5 s
  danach, merkt es der Umsehen-Knoten (`OwnMotionWatch`): mehr als 10° oder
  4 cm weiter als befohlen, zurück oder quer. Er bricht den Schritt ab und
  zählt `pushed` hoch; der Wächter wertet das wie jede Bewegung ohne Befehl.
  Klemmen oder ein hängendes Rad zählen nicht als Schieben.

### Fahrtor: Selbstheilung der Sensorprüfung (`hwt_selbstheilung`)

Vorgabe `false`. Die Prüfung hält wie bisher sofort an (Altersgrenzen 0,20,
0,35 und 0,18 s). Mit `true` gibt es keine Höchstzahl von Erholungen: Nach 1 s
ununterbrochen gesunder Quellen (ab dem dritten Halt in 60 s: 5 s) geht das
Tor wieder auf, eine laufende Raumfahrt geht weiter. Ein Befehl aus der Zeit
des Halts gilt danach nicht mehr. Schwieg die Radmessung länger als 3 s,
fährt nur ein neuer Auftrag. Vor jeder Entscheidung holt das Tor die neueste
Radmessung selbst ab. Schweigen die Motoren schon beim Start, zählt die Zeit,
die `base_hardware` meldet. Bleibend gesperrt wird nur, was keine Pause heilt
(falsche Quelle, verlorene Kalibrierung). Status: Block `selbstheilung` auf
`/fusion/hwt601/status_json`. Tests: `test/test_hwt_selbstheilung_tor.py`.

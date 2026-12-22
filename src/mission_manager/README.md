# mission_manager (WP-4)

Sichere Zwischenschicht zwischen Smartphone-GUI und Robotik-Logik.

## Aktueller Stand
Der Node nimmt JSON-Auftraege auf `/mission_manager/command_json` entgegen und publiziert Status auf `/mission_manager/status_json`.

`pick_and_place` und `explore` werden als echte `RunMission`-Action an den
`bt_orchestrator` weitergegeben. `pick_object` simuliert seine Phasen weiterhin.
`go_to_room` loest ein konkretes Ziel aus der manuellen semantischen Raumkarte
auf und bleibt standardmaessig eine reine Vorbereitungssimulation. Nur der
separate Launch-Opt-in `enable_real_go_to_room:=true` gibt das Ziel an Nav2
weiter. Dabei ist ein expliziter Behavior Tree Pflicht; das Launchfile setzt
den mitgelieferten Baum `navigate_to_pose_no_recovery.xml`, der bei einem
Planungs- oder Regelfehler abbricht und weder selbststaendig dreht noch
rueckwaerts faehrt. Ein versehentlicher Eintrag von `go_to_room` in
`real_mission_types` wird weiterhin ignoriert. Ein Abbruch waehrend der
asynchronen Goal-Annahme wird vorgemerkt und nach Annahme sofort
serverseitig weitergegeben. Die Cancel-Antwort wird fuer genau diese Goal-ID
geprueft; erst der terminale Action-Status `SUCCEEDED`, `CANCELED` oder
`ABORTED` beendet die Mission. Bis dahin wird kein neuer Auftrag angenommen.

## Topic-Vertrag

### Eingang
`/mission_manager/command_json` (`std_msgs/String`)

Beispiele:
```json
{"type":"go_to_room","room":"Wohnzimmer"}
{"type":"go_to_room","room_id":"room-wohnzimmer","room":"Wohnzimmer"}
{"type":"pick_object","object":"Tasse"}
{"type":"pick_and_place","object":"Tasse","room":"Kueche","target":"Tisch"}
{"type":"explore"}
{"type":"cancel"}
```

### Ausgang
`/mission_manager/status_json` (`std_msgs/String`)

Enthaelt Zustand, Phase, Meldung, Raum-/Objektlisten, aktiven Auftrag und das
additive Bool-Feld `cancel_pending`. Fuer die Raumvorbereitung kommen additiv
hinzu:

- `semantic_map`: Verfuegbarkeit, Fehler, Fingerprint, Revision und Frame des
  zuletzt vollstaendig validierten Snapshots;
- `resolved_room_goal`: kanonische Raum-ID/-Name, Kartenbindung und endliche
  Pose `{x,y,yaw}` oder `null`;
- `go_to_room_execution`: `simulation_only_no_navigation` oder nach dem
  ausdruecklichen Opt-in `nav2_explicit_opt_in`.
- `pick_and_place_rooms`: die unveränderte statische Raum-Allowlist der
  bestehenden realen Pick-and-Place-Mission;
- `semantic_map.status_age_seconds` und `stale_timeout_seconds`: Frische des
  ausschließlich vorbereitenden Raumziels.

## Standortzustand (Paket Wiederfinden, Stufe `pruefen`)

Schalter `report_localization_state` (Vorgabe `false`). Mit `false` abonniert,
meldet und entscheidet der Dienst wie vor dem Paket; neu ist nur dieser
Parameter (Referenz `test_referenz_stand_missionsdienst.py`). Mit `true`
(verlangt `require_localization_for_real_go_to_room:=true`):

- liest der Dienst `/localization/status_json` des `localization_guard`
  (Parameter `localization_status_topic`, Frist `localization_status_timeout_s`
  2,0 s = Frist der laufenden Lageprüfung; flüchtig abonniert). Gelesen wird
  nur ein Status mit den Blöcken der Stufe `pruefen` (`phase`, `loss`,
  `pose_check`); jeder andere Status heißt „Standort unbekannt“.
- nimmt er eine neue echte Raumfahrt nur an, wenn der Status frisch ist, die
  Phase `localized`, die Art der Freigabe `confirmed` und auch die jüngste
  gewertete Probe `confirmed` (`pose_check.verdict`; die Art bleibt im
  Wächter bis zur Frist nach der letzten Bestätigung `confirmed`); sonst Ablehnung
  „Raumfahrt gesperrt: “ mit dem Standorttext. Das kommt zu allen heutigen
  Prüfungen hinzu (NOT-AUS zuerst, `/localization/ready` weiter Pflicht) und
  erlaubt nie, was eine von ihnen verweigert. Nur gestützt überbrückt eine
  laufende Fahrt; aus dem Stand fährt Amadeus damit nicht los.
- endet eine Raumfahrt, die der Takt nach `localization_loss_grace_s` ohne
  Freigabe abbricht, nach dem Grund des Wächters beim Abbruch: „Raumfahrt
  beendet: Standort verloren.“ (widerlegt oder ohne Fahrbefehl bewegt),
  „… Standort nicht mehr bestätigt (Neues im Blick).“ (Lage nicht widerlegt,
  Entscheidung 3.12 a: nie „verloren“), „… Standort nicht prüfbar (Sicht
  verdeckt).“, „… Lageprüfung ausgefallen.“ oder „… Standortfreigabe fehlt
  (Grund).“; kein „Weg versperrt“ in dieser Fahrt. Mit Stufe `suchen` gilt in
  einer Verlustphase die Ursache des Falls (`relocalization.cause`), nicht
  der technische Grund eines schon gestarteten Suchauftrags. Ein NOT-AUS
  derselben Fahrt behält immer seine heutigen Texte.
- hängt er ohne laufende Mission den Standorttext an `message` an
  (`… | Standort verloren: …`); `self.message` bleibt unverändert. Der Block
  `localization` bekommt `phase`, `release_kind`, `text`,
  `report_age_seconds`, `report_timeout_seconds`, `report_error`.

Die Texte stehen wörtlich in `execution_policy.py`. Phasen der Stufen `suchen`
und `umsehen` (`searching`, `pausing`, `looking_around`, `needs_help`,
`view_blocked`) liest der Dienst schon; ihre Zähler erwartet er im Block
`relocalization` des Wächters (`failed_orders`, `orders_max`,
`look_around_step`, wahlweise `look_around_steps`, `help_text`, `cause`).
Nach einem Verlust „Neues im Blick“ (`cause` bzw. `loss.kind` `unconfirmed`)
heißt es „Standort nicht mehr bestätigt (Neues im Blick) …“, nie „Standort
verloren“ oder „Der Laser passt nicht mehr zur Karte“. Scheitert beim ersten
Start der erste Suchauftrag (`cause` `start`), heißt es „Standort beim Start
noch nicht gefunden. Amadeus sucht (Suche n von m).“, und die spätere
Freigabe heißt nicht „wiedergefunden“. „Braucht Hilfe“ rät wie `AGENTS.md`
(Ausnahme vom 12.12.2026, KONZEPT 10.17) und das Prüfwerkzeug: „… an eine
freie Stelle schieben (etwa in die Mitte des Raums) und dabei etwas drehen,
dann sucht er von selbst neu. Sucht er nicht neu: Start beenden und neu
starten.“ Die Odometrie sieht beim Schieben nur die Drehung (K-6k).
Tests: `test/test_standort_meldungen.py`.

## Von selbst weiterfahren (KONZEPT 10.42, 22.12.2026)

Schalter `weiterfahren` (Vorgabe `false`; dann wie vorher). Regeln und Texte
stehen ohne ROS in `weiterfahrt.py`. Mit `true` (verlangt
`enable_real_go_to_room`, `cancel_go_to_room_on_estop`,
`report_localization_state` und den Namen `antriebsbefehl_topic`) behält der
Dienst eine echte Raumfahrt, wenn Nav2 aufgibt:

- Phase `wartet` (Zustand bleibt `running`; das Fahrtor lässt in dieser Phase
  keinen Nav2-Befehl durch). Sobald Sensoren (`sensorstand_topic`), Standort
  (dieselbe Regel wie für einen neuen Auftrag) und Nav2 bereit sind, leert er
  die lokale Kostenkarte um Amadeus (`naehe_leeren_dienst`, 0,6 m nach jeder
  Seite), wartet 1 s und schickt dasselbe Ziel neu. Pausen 2, 4, 6, 8, dann
  10 s; nach einem Halt der Sensoren oder des Standorts 0,5 s.
- **Endgültig zu Ende** ist die Fahrt bei Ankunft, NOT-AUS, „Fahrt
  abbrechen“, geänderter Karte, Bewegung ohne Fahrbefehl (auch während er
  seinen Standort sucht), „braucht Hilfe“,
  bleibend gesperrten Sensoren, Motoren, die länger als 3 s schwiegen,
  Rädern, die trotz Befehl stehen, nach 180 s ohne Fortschritt (0,30 m), 15
  Minuten, 40 Versuchen oder dem vierten Standortverlust. Die 180 s gelten
  auch, während Nav2 das Ziel verfolgt, ab dem jüngsten Losschicken: Drehen
  auf der Stelle zählt Nav2 selbst als Fortschritt.
- `antriebsbefehl_topic` (im Start `/cmd_vel`) wird nur gelesen; der Dienst
  sendet nie Fahrbefehle.
- Solange die Sensorprüfung seit dem Start noch nie gesund war (Not-Halt am
  Gerät gedrückt, Kreisel rechnet sich noch ein), nimmt er keinen Auftrag an
  und nennt die Sensoren, die fehlen.
- Der Status bekommt den Block `weiterfahrt` (ohne laufende Raumfahrt
  `null`).

Mit `report_localization_state` stehen im Status außerdem `auftrag_nr` (zählt
angenommene Aufträge) und `vom_nutzer_beendet` (`true` ab „Fahrt abbrechen“
oder einem NOT-AUS bis zum nächsten angenommenen Auftrag, auch im Leerlauf).
Das Fahrtor sperrt damit das Umsehen, auch wenn es den NOT-AUS selbst
verpasst hat.
Nach „Fahrt abbrechen“ öffnet auch dann keine Rückmeldung das Fahrtor wieder,
wenn Nav2 den Abbruch ablehnt.

`status_sparsam` (Vorgabe `false`): Rückmeldungen von Nav2 senden den ganzen
Status höchstens fünfmal je Sekunde statt bis zu 100-mal; Zustands- und
Phasenwechsel weiter sofort. Tests: `test/test_weiterfahrt.py`,
`test/test_weiterfahren_knoten.py`.

## Read-only Vertrag zur semantischen Karte

Der Manager abonniert transient-local:

```text
/semantic_map/status_json   std_msgs/String
/semantic/catalog_json      std_msgs/String
```

Ein Raumziel wird nur aus einem Status dieser Form vorbereitet:

```json
{
  "schema_version": 1,
  "ok": true,
  "semantic_map": {
    "map_ref": {
      "fingerprint": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
      "frame_id": "map"
    },
    "revision": 7,
    "rooms": [{
      "id": "room-wohnzimmer",
      "name": "Wohnzimmer",
      "polygon": [
        {"x":0.0,"y":0.0},{"x":4.0,"y":0.0},
        {"x":4.0,"y":3.0},{"x":0.0,"y":3.0}
      ],
      "navigation_goal": {"x":2.0,"y":1.5,"yaw":1.57}
    }],
    "editable": true
  }
}
```

Fail-closed geprueft werden `ok`, Fingerprint, erwarteter Frame,
nichtnegative Revision, eindeutige Raum-ID/-Name, endliche Pose, gueltiges
Raumpolygon, `editable:true` und eine Zielposition strikt innerhalb dieses
Polygons. Ein neuer ungueltiger Status invalidiert den vorherigen Cache. Bleibt
der Status länger als `semantic_map_status_stale_timeout_s` (Standard sechs
Sekunden) aus, wird der Cache anhand einer monotonic clock ebenfalls verworfen;
eine laufende `go_to_room`-Vorbereitung endet ohne Fahrt als Fehler. Optional kann
`semantic_map_expected_fingerprint` in `config/mission_catalog.yaml` auf eine
bestimmte metrische Karte verriegelt werden.

Der dynamische Auswahlkatalog akzeptiert ausschließlich Räume vom Vertrag
`schema_version:1`, `source:"semantic_map_manager"`. Namenslisten und
Raumobjekte mit `name` sind kompatibel; Fehler, Leereinträge, mehr als 256
Räume oder mehr als 512 KiB ersetzen den statischen Fallback nicht. Objekte,
Ablageziele und die echte `pick_and_place`-Raum-Allowlist bleiben statisch und
können über dieses Topic nicht erweitert werden. `go_to_room` verlangt
unabhängig vom Auswahlkatalog das passende Ziel im frischen, gültigen Snapshot.
Eine gültige leere Raumliste stellt bewusst die konfigurierte Fallbackliste
wieder her, statt zuvor gelöschte dynamische Namen festzuhalten.

Das Missionskommando selbst ist auf 64 KiB begrenzt. Nicht-UTF-8-kompatible,
zu tief verschachtelte und übergroße JSON-Nachrichten werden abgefangen und
ändern weder Mission noch Freigabelisten.

Der kanonische Polygonvertrag verwendet Punktobjekte `{"x":...,"y":...}`.
Zweierlisten `[x,y]` bleiben nur fuer bereits erzeugte lokale Test-/Altdaten
read-only kompatibel.

## Lokale Tests

Ohne laufendes ROS:

```bash
cd /Volumes/64GB/roboter_ws
PYTHONPATH=src/mission_manager \
  python3 -m unittest discover -s src/mission_manager/test -v
```

Die Tests pruefen neben den vorhandenen Action-/JSON-Vertraegen insbesondere
Fingerprint-/Revisionsbindung, endliche und innerhalb des Raums liegende
Zielposen, Status-Frische, Katalog-Fallback, getrennte reale Allowlists und die
unverrueckbare Simulationsbarriere fuer `go_to_room`.

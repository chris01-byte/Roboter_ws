# K-6p – Antriebsprobe rückwärts (aufgebockt): zurückgestellt, nicht ausgeführt

Stand 16.12.2026. Der Auftrag K-6p wurde am 14.12.2026 festgehalten
(Christopher: „Ja, schreibe K-6p“) und danach einmal berichtigt
(`73c5ece`). Ein Bericht dazu liegt der Cloud-Sitzung nicht vor.

Am 16.12.2026 entschied Christopher: „Wir ziehen einparken vor!“ (KONZEPT
10.33). Seither liegen die feinen Felder und der Schalter `einparken` auf
dem Branch; sie ändern `src/robot_bringup`. K-6p war „ohne Build“ auf dem
Release von K-6o geschrieben und hält in Schritt 1 an, sobald sich
`src/robot_bringup` gegenüber `23b2492` geändert hat. Der Text hier ist
darum **kein Auftrag mehr**.

- [AUFTRAG.md](AUFTRAG.md): der Wortlaut von K-6p, wie er zuletzt galt, mit
  dem Vermerk in der Überschrift.
- Was die Probe messen soll, bleibt gültig (KONZEPT 10.24): beide Räder
  rückwärts durch Glätter und Kollisionsmonitor, Anlaufunterschied,
  Nachlauf, Vorschlag für den Beleg `RUECKWAERTS_PROBE`.
- Wiederaufnahme: nach K-6q als neuer Auftrag auf dem Release von K-6q
  (`k6q.env`); Schritt 1 vergleicht dann mit dem Stand jenes Builds. Bis
  dahin startet die Raumfahrt mit `--freikommen` und Antrieb nicht (die
  Vorprüfung verlangt den Beleg).
- Hat ein Jetson-Agent K-6p doch schon ausgeführt, den Bericht
  `~/handkartierung_bericht_k6p.md` der Cloud-Sitzung geben: Die Messung
  bleibt verwertbar, weil die Teile der Probe am Release von K-6o
  unverändert sind.

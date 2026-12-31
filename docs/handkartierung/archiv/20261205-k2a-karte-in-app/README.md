# K-2a – die Wohnungskarte in der App (05.12.2026, ohne Antrieb)

Auftrag: diese `AUFTRAG.md`. Ausgeführt am 05.12.2026 ab 11:15 auf dem Jetson
mit `1a7ee37`; Bericht `~/handkartierung_bericht_k2a.md`, von Christopher
hochgeladen und hier ausgewertet. Kein Antrieb, kein Laser, keine Kamera,
kein Build. Gestartet wurden nur die Probe und zweimal „Karte ansehen“ mit
der Fassung `amadeus/20260828T132746575589Z-0f8c38e2c9ad`.

## Ergebnis

1. **Die Kette läuft unter Humble.** 16 Tests bestanden. Probe mit
   künstlicher Karte und echtem Kartenserver: „ERGEBNIS: wie erwartet“
   (Fingerabdruck gespeichert = gesehen = aus `/map` berechnet; Raum angelegt;
   nach dem Neustart ohne neues Speichern wieder da; bei Gier 0,7 trifft die
   Vorhersage).
2. **Die Wohnungskarte vom 24.08. wird unverändert veröffentlicht.** Die
   Vorprüfung sagte „Fingerabdruck: 0f8c38e2c9ad – der Kartenserver
   veröffentlicht genau diese Fassung“; Kartenspeicher und Raumspeicher
   meldeten in allen drei Lesungen denselben Fingerabdruck, 437 × 575 Zellen,
   Raumspeicher bearbeitbar, Revision 0, keine Räume. Es liefen genau
   Kartenserver, Lebenszyklus-Verwalter, Kartenspeicher, Raumspeicher und die
   Verbindung zur App; kein Antrieb. `Traceback` 0, `[ERROR]` 0.
3. **Die App war verbunden** (11:32 bis 11:36, laut Protokoll der Verbindung,
   bis zu zwei gleichzeitig; nach dem Neustart wieder).
4. **Christophers Urteil, wörtlich:** „es gibt noch keine richtige karte von
   der Wohnung“. Räume hat er nicht angelegt. Damit fällt die Augustkarte als
   Grundlage aus; die Wohnung muss neu kartiert werden.
5. **Beenden:** je ein SIGINT an den Start, danach lief nichts mehr, ohne
   SIGTERM-Nachhilfe (zweimal 0); in der Probe beendete der Start 4 Knoten
   nach 5 s per SIGTERM. Ursache (berichtigt nach der Gegenprüfung von K-1
   Teil B, nicht Humble gegen Jazzy): Der Auftrag startete ohne Terminal
   (`nohup … < /dev/null &`), dann reicht `ros2 launch` das SIGINT selbst an
   die Knoten weiter; die Probe startete den Launch-Dienst interaktiv. Beides
   endet sauber.

## Was offen bleibt

- Frage 3 (Räume einer echten Karte überleben den Neustart) ließ sich nicht
  prüfen, weil keine Räume angelegt wurden; geprüft ist sie nur in der Probe.
- Ob die App die Karte vollständig gezeigt hat und woran die Karte scheitert
  (Wände, Lücken, verschobene Räume), steht nicht im Bericht.

## Abweichungen

Wartezeiten als Zählschleife statt `sleep 20`; zusätzlich gelesen nur die
Zahl der App-Verbindungen und Fehlerzeilen in den Startprotokollen. Neu am
Jetson nur `~/handkartierung_k2a/` (mit dem Berichtsgenerator `make_k2a.py`)
und der Bericht; keine Räume, keine Kartenfassung geändert.

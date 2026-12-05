# Handkartierung in der App – aktueller Status

**05.12.2026: K-1 Teil A gebaut – gespeicherte Karte in der App zeigen,
ohne Antrieb.** Auf Christophers „ja baue so“. Neu, nichts Bestehendes
geändert: `app_dienste.launch.py` (Kartenspeicher, Raumspeicher, Verbindung
zur App), `karte_ansehen.launch.py` (Kartenserver mit einer Fassung aus dem
Kartenspeicher), Vorprüfung `karte_ansehen_pruefen.py`, Startskript
`start_karte_ansehen.sh`, Probe `karte_ansehen_probe.py`.
- **Hier gemessen** (ROS Jazzy, echter Kartenserver, abgeschirmt):
  Fingerabdruck nach dem Laden gleich; Raumspeicher bindet; Raum angelegt;
  ein SIGINT an den Start beendet alles (die Knoten beendet der Start nach
  5 s selbst per SIGTERM, das steht als Fehlerzeile im Protokoll und ist
  erwartet); nach Neustart ist der Raum ohne neues Speichern wieder da; bei
  Gier 0,7 trifft die Vorhersage.
- **Gegenprüfung** (drei Blickwinkel, jeder Befund nachgeprüft): fünf echte
  Befunde, behoben. Der wichtigste: Die erste Fassung der Probe nahm beim
  Neustart eine alte Statusnachricht an und hat ihn gar nicht gemessen; jetzt
  frischer Beobachter je Lauf, gemessen und bestanden. Dazu: Ursprung „-0“
  verlor sein Vorzeichen in der Vorhersage; Kameracontainer und weitere Knoten
  wurden von `--laeuft` nicht erkannt; im Auftrag fehlte zweimal die
  ROS-Umgebung; das Beenden über SIGTERM ist jetzt als erwartet beschrieben.
- **Gefunden:** Die Rasterweite reist in der ROS-Nachricht als float32. Eine
  Karte mit „glatter“ Rasterweite als double bekäme beim Neuladen einen
  anderen Fingerabdruck; die Vorprüfung rundet jetzt genauso und lehnt solche
  Fassungen ab. Echte Fassungen entstehen aus Nachrichten und sind nicht
  betroffen (am Jetson zu bestätigen).
- **Tests:** 12 Werkzeugtests, 4 Startdatei-Verträge, flake8, `bash -n`.
- **Nicht geprüft:** Humble, rosbridge, die App, die echte Wohnungskarte.
**Offener Auftrag: K-2a** ([AUFTRAG.md](AUFTRAG.md)): am Jetson ohne Antrieb.

**05.12.2026: K-0 ausgewertet – die Wohnung ist schon einmal von Hand
kartiert worden** (Archiv [20261205-k0-nachsehen](archiv/20261205-k0-nachsehen/);
Jetson ab 09:39 auf `703b439`, nur gelesen):
- **Wohnungskarte vom 24.08.2026** auf dem Jetson: Arbeitszimmer, Flur, Bad,
  Küche, Wohnzimmer nacheinander in gut einer Stunde, mit berichtigtem
  Laser und Radsensoren, 3 cm; Graph und Protokoll vorhanden. Die berichtigte
  Fassung besteht die Kartenprüfung (115,97 m² frei, eine Kennzahl, kein
  Gütebeleg; angesehen hat sie in diesem Projekt noch niemand). Räume gibt
  es darauf keine.
- **Alles Nötige ist installiert** (Fernbedienung, Verbindung zur App,
  Kartenserver, `slam_toolbox`); alle installierten Stände haben die
  berichtigte Laser-Richtung.
- **Fernbedienung:** gekoppelt, aber Bluetooth am Jetson war aus und der
  Controller nicht verbunden.
- **Folge für das Konzept (0.4):** Die Kette Karte → App → Räume lässt sich
  ohne Fahrt an der echten Wohnungskarte vom 24.08. zuerst prüfen (K-2
  beginnt damit). Die Befehle von damals stehen nirgends im Klartext.
**Kein offener Auftrag.**

**02.12.2026 (abends): K-0 beauftragt, Entscheidung zu Fernbedienung und
Nahbereichssensoren.** Christopher: „Totmannschalter und Nahbereichssensoren brauchen wir nicht. Handfahrt mit dem DualShock hat bisher gut funktioniert, habe ich die Taste los gelassen ist der Roboter auch gestoppt! Das verkomplizieren wir nicht weiter. Beginne nun mit K-0.“
- Die Fernbedienung bleibt, wie sie ist (keine Totmann-Taste, Schnellgang
  mit R1); die Kartiersitzung startet keine Nahbereichssensoren und keinen
  Kollisionsmonitor (Konzept 0.3, Abschnitt 7 und 10).
- Für den Funkabriss mit gedrückter Taste bleibt in K-2 eine kurze Probe
  ohne scharfen Antrieb und ohne neue Software; das Loslassen ist erprobt.
- Auftrag K-0 ausgeführt am 05.12.2026 (oben).

**02.12.2026: Konzept als Entwurf 0.2, nichts gebaut, kein Auftrag.**
Entscheidung des Projektinhabers vom 02.12.2026: automatisches Erkennen von
Türen und automatisches Kartieren auf Eis; stattdessen das Werkzeug „Wohnung
kartografieren“ in der App ([KONZEPT.md](KONZEPT.md), MASTERPLAN §11).

- **Bestand gelesen** (sieben Durchgänge, eine Gegenprüfung) und **Konzept
  gegengeprüft** (drei Durchgänge, 40 Befunde, eingearbeitet in 0.2).
- **Am Roboter belegt** (August 2026, ein Zimmer): Laser-Karte bei Handfahrt,
  Raum darauf, Wiederfinden, Fahrt zum Raum; Raumeditor der App an der
  Testkarte.
- **Seither geändert und von Hand nie gefahren:** berichtigte
  Laser-Drehrichtung (16.08.), Kreisel HWT601 gegen das Schwanken auf
  Fliesen.
- **Am Roboter ist für diese Linie nichts gelaufen.**

## Was nicht geprüft ist

Alles in KONZEPT.md Abschnitt 13: kein Lauf mit dem heutigen Softwarestand;
Verhalten der Fernbedienung bei Funkabriss; Wirkung und Reichweite des
Halts; wie die Wohnungskarte vom August entstand.

## Genau ein nächster Schritt

K-2a am Jetson ausführen ([AUFTRAG.md](AUFTRAG.md), ohne Antrieb): Probe
unter Humble, dann die Wohnungskarte vom 24.08. in der App; Christopher
benennt die Räume und beschreibt, wie die Karte aussieht.

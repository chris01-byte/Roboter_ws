# Zwischenstand vor K-6n (Patches, noch nicht eingespielt)

Diese Patches sind fertig gebaut, getestet und gegengeprüft, aber bewusst
noch nicht auf den Arbeitszweig eingespielt: Der Fahrauftrag K-6n fährt mit
dem Release von K-6l und prüft in Schritt 1, dass sich unter `src/` und in
`tools/kartierung/*.py` seit `da15e53` nichts geändert hat. Die Patches
liegen hier nur, damit sie einen Wechsel der Cloud-Umgebung überstehen.

- `freikommen_f0/` (13 Commits, Basis `c016134`): Anlauf-Sicherung im
  geraden Freikommen (KONZEPT 10.19 Befund, 10.20): Anlauf und Gleichlauf
  je Rad, gemessenes Tempo, Eckenabstand 8 mm, Rückfahrt höchstens
  0,036 m/s, Zeitrahmen 18 s / Wächter 20 s; Schalter weiter aus, mit
  Antrieb weiter gesperrt bis zur Antriebsprobe.
- `messung_teilc/` (6 Commits, Basis `c016134`): Auswertung 6 Teil C
  (Reglerbefehle vor seiner Aufgabe, Auslöser zu diesem Zeitpunkt) und die
  berichtigte Nachrechnung der Lageprüfung im Stand; Stand der Auswertung 8.

Nach K-6n: mit `git am` in dieser Reihenfolge einspielen (beide ändern
`tools/kartierung/raumfahrt_messung.py`), Tests laufen lassen, dann diesen
Ordner löschen.

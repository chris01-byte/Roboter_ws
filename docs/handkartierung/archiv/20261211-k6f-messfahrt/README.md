# K-6f – Messfahrt zum Drehen, mit Aufzeichnung (11.12.2026)

Auftrag: diese `AUFTRAG.md` (Überschrift beim Archivieren um „– ausgeführt
am 11.12.2026, archiviert“ ergänzt, damit sie keine Fahrt mehr freigibt;
sonst unverändert). Ausgeführt am 11.12.2026 von 01:41 bis 02:15 auf dem
Jetson mit `2787c2b`, **ohne Build** (Release `k6e-20261210_2326`, `k6e.env`
unverändert); Tests unter Humble 780 bestanden, 13 übersprungen, der
Aufzeichner in eigener Domäne 1 bestanden. Freigabe 01:54:39, wörtlich
„fahrt freigegeben“, **ohne „Flur auch“** – also nur die Laborfahrt.
Bericht `~/handkartierung_bericht_k6f.md`, von Christopher hochgeladen und
hier ausgewertet.

## Ergebnis

- **Ablauf:** ein Start, BEREIT; der Aufzeichner störte die Prüfung nicht
  („Unbekannte Knoten: keine“, Kunden der Action nur bt_navigator und
  mission_manager); 11 von 11 Themen, 136,5 MB, 36 020 Nachrichten; Ende mit
  einem SIGINT, Aufzeichnung und Beobachtung endeten selbst, Auswertung
  ohne Fehler. Last bis 12,1 (1 min), einmal „Planner loop missed its
  desired rate“.
- **Fahrt 1 (Labor): angekommen** nach 114,9 s, ohne Berührung, kein
  StopVorne, kein „Weg versperrt“, höchstens 0,07 m/s. Christopher stand
  etwa 2 m entfernt und bewegte sich nicht.
- **Drehen:** 1253° auf 2,19 m (Beobachtung: 1255° auf 2,44 m), davon 75 s
  (66 %) auf der Stelle, **nur links herum** (881°).
- **Keine einzige Neuplanung:** ein Weg für die ganze Fahrt, IsPathValid
  scheiterte nie, kein Warten. Trotzdem lag der Zielpunkt des Reglers 33 %
  der Zeit mehr als 20° rechts, 48 % mehr als 20° links und **40 % hinter
  Amadeus**.
- **Muster aus „Noch … m“:** viermal fährt Amadeus 0,2 bis 0,6 m voran,
  bleibt dann 10 bis 20 s stehen und dreht (Restabstand gleich oder leicht
  steigend: 19 Anstiege bei 82 Meldungen), dann fährt er weiter.
- **Lokalisierung ruhig:** 370 Korrekturen, kein Sprung über 2 cm oder 1°
  (größter 1,6 cm / 0,8°). Laser zur Karte 3,4 bis 4,5 cm, beim Drehen
  nicht schlechter; kein Zeitversatz gegen die Karte. Laser gegen
  Odometrie: Zeitversatz −0,11 s (deutlich; AMCL gleicht ihn aus), die
  Odometrie zählt die Drehung richtig (0,1 %).
- **Nach der Ankunft** zeigte die App nicht „Amadeus steht schon am
  Fahrziel“, obwohl Nav2 „Raumziel erreicht“ meldete.
- Beim Beenden ein Traceback im Kreiselknoten (`hwt601_imu`, nach dem
  SIGINT); kein HOLD (die Fahrt kam an).

## Was daraus folgt

- **Das Neuplanen ist nicht die Ursache des Drehens.** In K-6e war „der
  Restabstand stieg 24-mal“ als Neuplanung gedeutet worden; das war falsch.
  Der Restabstand steigt auch, wenn Amadeus auf der Stelle dreht oder vom
  Weg abkommt.
- Das Drehen entsteht beim **Folgen des einen Wegs** (Regler RPP): Der
  Zielpunkt gerät wiederholt neben oder hinter Amadeus, und er dreht sich
  erst danach zu ihm. Warum, ist offen. K-6d (gleiche Anfahrzeit, alte
  Planung nur auf der Karte, ebenfalls ein Weg) fuhr 4,40 m mit 186°.
- Nächster Schritt: dieselbe Aufzeichnung mit der erweiterten Auswertung
  neu rechnen (K-6g, ohne Antrieb): je Drehphase, wo der Zielpunkt vorher
  lag, wie Amadeus zum Weg stand, Form des Wegs und sein Abstand zu
  Hindernissen, ob er zum Zielpunkt hin dreht, ob die Drehrate der
  Odometrie zur Lage passt, Takt des Reglers.

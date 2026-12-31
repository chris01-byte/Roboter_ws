# Archiv: Auftrag KI-F11 „das neue Sehen am Roboter“ – ausgeführt am 28.11.2026

Hier liegt der Auftrag [AUFTRAG.md](AUFTRAG.md) in der Fassung, in der er
ausgeführt wurde (`9cddf94`). Er ist **nicht mehr aktuell**.

Jetson, mit Christopher, 13:12 bis 15:12. **Kein Build:** Release
`kif8-20261123_2138` mit `kif8.env`, beide unverändert; unter `src/` seit
`d61453c` nichts geändert. Gefahren wurde nur über `ki_lauf.py antwort` nach
Christophers „ja“. Der Bericht liegt nicht im Repository.

## Was lief

| Versuch | Wahl der KI | Fahrt | Grund ohne Durchfahrt |
|---|---|---|---|
| Vorlauf (Stand) | Tür (0,76 m, 2,5 m geradeaus) | nur gemessen: „Durchfahrt“; Beleg geschrieben | – |
| Lauf 1 | Nr. 2, 1,19 m, laut Christopher „ein Heizkörper unter einem Fenster“ („offene Tür“); die Tür Nr. 1 nannte sie „Wand“ | keine | Antwort kam nach der Frist; die Wahl war nicht türbreit (der Fahrteil hätte abgelehnt) |
| Lauf 2 (Fensterplatz) | Tür, „ja“ | Anfahrt 1,22 m, Tür wiedergefunden (0,08 m), Durchfahrt nach 0,16 m angehalten | Nahbereichs-Halt an der Türblattkante: belegt 0,23 m vor der Vorderkante, 0,25 m links; die Fahrlinie ließ links 0,27 m (Grenze 0,26 m) |
| 2w | Tür, „ja“ | Anfahrt 1,37 m | nicht wiedergefunden: 0,37 m (Grenze 0,35 m) |
| 2w2 | – | keine | Rundblick lief nicht an („no_progress“), kein Fahrbefehl an den Motoren |
| 2w3 | Nr. 2, 1,12 m, laut Christopher die Wand („Durchgang“); die Tür Nr. 1 nannte sie „Wand“; „ja“ | keine | an der gewählten Stelle keine türbreite Öffnung, nichts gesendet |
| 2w4 | Tür, „ja“ | Anfahrt 1,41 m | nicht wiedergefunden: 0,38 m |
| 2w5 | Tür, „ja“ | Anfahrt 1,46 m | nicht wiedergefunden: 0,39 m |
| Lauf 3 | – | nicht gefahren (Christopher wollte den Bericht) | – |

Voraussetzungen T-1 (433 Tests), U-1, V-0, V-1 und B-1 treffen zu (B-1 zum
ersten Mal: `messen` und Beleg am Jetson). **G-1 (Sehen) und G-2 (Fahren)
treffen nicht zu.** Keine Berührung gemeldet. Die Wiederholungen 2w3 bis 2w5
liefen über den Auftrag hinaus auf ausdrückliche Anordnung des
Projektinhabers.

**Christophers Platz:** Er war bei den Läufen in einem anderen Raum, „Not-Halt
in der Hand“; der Not-Halt sei eine Funkbedienung. In KI-F9N (O-4) hatte er
geantwortet, der Not-Aus sei im Gehäuse montiert.

## Was daraus folgt

- **Das neue Sehen hat seinen Teil getan:** Die Tür hatte in allen sechs
  Rundblicken eine Nummer (in KI-F9, Lauf 2, nicht). Die KI wählte sie
  viermal. Zweimal (Lauf 1, 2w3) nannte sie die Tür „Wand“ und die 1,1 bis
  1,2 m breite Lücke unter dem Fenster „Tür“ oder „Durchgang“. Diese Lücke
  bietet die Vermessung an, weil der Laser dort offenbar durch die Scheibe
  sieht (der alte Befund „3,5 bis 3,9 m frei hinter dem Fenster“). Der
  Fahrteil fährt solche Breiten nicht (in 2w3 lehnte er ab).
- **Das Fahren scheiterte an zwei bekannten Schwächen, nicht an Schritt 3:**
  - Wiederfinden (2w, 2w4, 2w5): Die schräge erste Messung (zweite Kante
    „linie“, etwa 25° schräg, gut 1 m seitlich) legt die Tür jedes Mal 0,36
    bis 0,38 m zu nah; die starre Grenze von 0,35 m lehnt die echte Tür dann
    ab. Genau so in KI-F9, 2w3, vom selben Platz. Diese erste Messung ist mit
    altem und neuem Stand gleich (KI-F9R, Runden 2w2 und 2w3). In Lauf 2,
    0,77 m seitlich und mit „sprung“ gemessen, fand er die Tür wieder.
  - Türblatt (Lauf 2): Das Werkzeug verlangt neben der Fahrlinie 0,26 m frei
    (am Laser), der Erkunder hält aber schon, wenn in seinem Streifen von
    0,255 m Halbbreite eine Zelle belegt ist. 1,5 cm Spielraum sind wenig:
    Beim Halt lag die Blattkante in der Karte 0,25 m neben der Mitte, im
    Laserbild vor dem Senden 0,27 m, also 2 cm näher. Dazu legt das Werkzeug
    die Linie durch die Türmitte, auch wenn links 0,27 m und rechts 0,39 m
    frei sind. Die Grenzen stammen aus KI-F8. *(Berichtigt am 28.11.2026,
    abends: Hier stand zuerst, der Spielraum sei kleiner als eine Zelle der
    Kostenkarte von 5 cm. Die Kostenkarte übernimmt aber die 1-cm-Karte des
    SLAM; das zeigt die Simulation („Resizing costmap … at 0.010000
    m/pix“).)*
- **2w2:** Der Rundblick lief nicht an; an den Motoren kam kein Fahrbefehl
  an. Ursache offen (Hauptlinie oder ausgelöster Not-Halt).
- **Lauf 1 passt nicht zum Vorlauf am selben Platz:** Im Vorlauf lag die Tür
  2,5 m geradeaus, im Rundblick 11 s später laut Christopher hinter Amadeus
  in 1,7 m. Das ist an den gespeicherten Runden nachzurechnen.
- Christophers Antwort in Lauf 1 („ja nr.1 ist die offne Tür, er darf
  hindurch fahren“) widersprach der Wahl der KI (Nr. 2). Die Ablaufhilfe
  kennt nur Ja oder Nein zur Wahl der KI; eine Korrektur durch den Menschen
  gibt es nicht.

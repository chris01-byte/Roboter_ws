# KI-R0N – warum die Türen vor ihm keine Nummer bekamen (Jetson, 29.11.2026, ab 17:17)

Auftrag: diese `AUFTRAG.md`. Ausgeführt auf `166951f`, nur
`vermessung_pruefen.py --alle` an den sieben Runden von KI-R0; kein Stack,
kein Sensor, kein Motor, keine KI. Bericht auf dem Jetson
(`~/ki_erkundung_bericht_kir0n.md`), von Christopher hochgeladen.

## Ergebnis

**Schlafzimmer (p6, p7): an der Tiefenregel gescheitert.** Die beiden
Lücken dort (0,67 m in 0,84 m und 0,88 m in 1,05 m) wurden verworfen mit
„dahinter zu wenig freie Tiefe“: frei 0,47 m und 0,37 m (verlangt 0,5 m bei
85 % der Strahlen und 0,6 m im Median). Christopher: Der Kleiderschrank
steht „ca. 20cm“ hinter der Schwelle, „in einer Linie bei einer 90 Grad
geöffneten Türblatt“. Genau der Fall aus der Vereinbarung vom 29.11.:
eine echte Tür, die die Schutzregel gegen falsche Öffnungen unsichtbar
macht.

**Die Tiefenregel trennt allein nicht.** In den sieben Runden wurden 28
Lücken wegen zu wenig Tiefe verworfen. 15 davon hatten 0,26 m oder weniger
frei (Wandstücke, Möbel). 13 lagen zwischen 0,34 und 0,63 m; darunter die
Schlafzimmertür, aber auch Lücken, die niemand als Tür benannt hat. Eine
andere Schwelle für die Tiefe würde also entweder die Schlafzimmertür
weiter verlieren oder Unbekanntes hereinlassen. Es braucht zusätzliche
Merkmale einer Tür.

**Tür A (p2) und Küchentür (p4, p5): nicht im Protokoll, auch nicht als
verworfen.** Die Vermessung lässt zwei Fälle ohne Zeile fallen: eine Lücke,
die schmaler als 0,55 m oder breiter als die Höchstbreite gemessen wird
(`lotse/kandidaten.py`, `messe`), und eine Kante, zu der keine zweite
gefunden wird. Die Küchentür ist 68,5 cm breit; echte Türen werden 2 bis
13 cm zu schmal gemessen; sie läge damit bei 0,55 bis 0,67 m, also an der
Grenze. **Das ist eine Vermutung**, das Protokoll kann es heute nicht
zeigen.

Zu den Maßen des Flurs: „Flur kann ich derzeit nicht vermessen“.

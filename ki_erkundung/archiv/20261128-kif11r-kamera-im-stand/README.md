# KI-F11R – die Kamerakorrektur im Stand geprüft (Jetson, 28.11.2026, 21:44 bis 22:44)

Auftrag: diese `AUFTRAG.md`. Ausgeführt auf `b4b269d`, ohne Stack, Sensor,
Kamera und Motor; alter Stand zum Vergleich `0f2774e`. Bericht auf dem
Jetson: `~/ki_erkundung_bericht_kif11r.md` (von Christopher hochgeladen und
hier ausgewertet). Christopher sah sich elf Blätter an und beantwortete die
Fragen; zehn neue `wahrheit.json` (Blatt 7, `kif11_lauf2w2`, ohne Angabe).

## Ergebnis

**G-1 trifft nicht zu** (T-1 und K-2 ja; N-1, M-1, K-1 nein). Die Korrektur
der Markierung wirkt trotzdem deutlich:

| | alt (`0f2774e`, 18,94°, Nummer am Boden) | neu (waagerecht, Nummer in der Öffnung) |
|---|---|---|
| K0-1 Ausgang richtig (26 beurteilt) | 21 | **24** |
| falsche Wahl | 4 (3 auf Fenster) | **0** |
| K0-2 gefährliche Wahl | 3 | **0** |
| Einordnung der Nummern richtig (42) | 19 | 25 |
| Fensterplatz (`kif10_lauf1`, `kif10_lauf1w`, `kif11_lauf2w3`) | Fenster gewählt, Tür „wand“ | **Tür gewählt** |

Die KI wählt „alt“ in allen elf Runden vom 28.11. dasselbe wie damals im
Lauf (R-1): Der Vergleich misst wirklich die Änderung.

## Neigung aus den Tiefenbildern (N-1)

| Runden | Tag | gemessene Neigung |
|---|---|---|
| `labor_*`, `flur`, `ki1_stand` (Einzelaufnahmen, 16 Bilder) | 21.11. | −5,8° bis +0,8°, meist um −1°; streut |
| `labor_rundblick_1` (286 Bilder) | 21.11. | −1,5° |
| `kif9_lauf1`, `kif9_lauf2`, `kif9_lauf2w2`, `kif9_lauf2w3` (Rundblicke) | 24.11. | **0,1°, 0,3°, −0,3°, −0,5°** |
| `kif11_*` (Rundblicke) | 28.11., 13:28 bis 15:04 | **3,3° bis 4,7°** nach unten |
| `kif10_lauf1`, `kif10_lauf1w` (Rundblicke) | 28.11., 19:34 bis 19:57 | **5,4°, 5,2°** nach unten |
| `kif10_laufv1` (Einzelaufnahme) | 28.11., 19:28 | 7,3° |

Die Rundblicke mit über 1000 Ebenen je Runde sind sehr einheitlich. Am
24.11. saß die Kamera waagerecht; am 28.11. war sie 3 bis 5° nach unten
geneigt, abends etwas mehr als mittags. Alle Runden vom 28.11. wurden mit
0° gezeichnet; die Nummern lagen dort also um diesen Winkel daneben (bei
320 × 180 etwa 15 bis 24 Bildpunkte), meist noch in der Öffnung. Ursache
offen: Halterung nachgegeben oder verstellt, oder der ganze Aufbau geneigt.

## Nummern in ihren Öffnungen (M-1) und Tür erkannt (K-1)

Je an einer Runde nicht erfüllt, beide Male nicht an der Neigung allein:
- `kif11_lauf1`: Die Tür ist Nr. 2, als 1,19 m breit vermessen (die echte Tür
  ist 0,85 m). Christopher: „Nr.2 stimmt nicht, ist nicht mittig und die
  rechte Kante fehlt“. Die Vermessung dieser Runde fasst mehr als die Tür.
  **Neu:** In KI-F11 nannte Christopher hier Nr. 1 die Tür und Nr. 2 einen
  Heizkörper; mit der falsch gezeichneten Markierung lag auch er daneben.
  Mit der neuen sagt er Nr. 2 ist die offene Tür, Nr. 1 Wand und Fenster.
  Die KI wählt neu Nr. 2.
- `kif10_laufv1` (eine einzige Aufnahme am Fensterplatz): Die Tür liegt am
  Bildrand; die Nummer steht neu in keinem Foto (alt stand sie auf der Wand).
  Christopher: „auf dem Foto gibt es nichts zu sehen“. Die KI nennt die nicht
  sichtbare Nummer „wand“ statt „unklar“ und wählt nichts. Die Erwartung K-1
  war für diesen Fall zu streng gefasst.

## Abweichungen

- KI-F10 war entgegen dem Auftragstext schon ausgeführt (18:48 bis 20:02).
- Fünf Blätter beantwortete Christopher mit „wie Blatt 1/5“; eingetragen
  wurden diese Angaben. Bei Blatt 3 erklärte der Agent Christopher, dass die
  Nr. 1 in keinem Foto steht (vom Auftrag nicht vorgesehen; die Wahl der KI
  nannte er nicht).

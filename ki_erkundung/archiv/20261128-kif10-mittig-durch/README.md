# KI-F10 – zurückgestellt (28.11.2026, spät)

Der Auftrag KI-F10 („mittig durch die Tür, die Tür in Stufen
wiederfinden“) wurde am 28.11.2026 abends erteilt und **nicht übergeben**.

Grund: Am selben Abend stellte sich heraus, dass die Kamera waagerecht
sitzt, die Software aber mit 18,94° nach unten rechnete (STATUS, Abschnitt
„Kamera waagerecht“). Die Korrektur liegt auf demselben Branch; KI-F10 hätte
sie mit `git pull` ungenannt mitgenommen, also zwei Verhaltensänderungen in
einem Realtest. Christopher hat entschieden („Okay, dann würde ich gerne
Vorschlag 1 und 2 so umsetzen.“): zuerst die Korrektur im Stand prüfen
(Auftrag KI-F11R), danach KI-F10 mit nachgeführtem Auftrag.

Diese Fassung ist **nicht auszuführen**. Vor einer neuen Erteilung sind
nachzuführen: die Kamerakorrektur in Frage F0 und in der Istbasis, die
erwarteten Testzahlen (T-1), Teil A3 (die KI an den KI-F11-Runden fragt
schon KI-F11R) und was KI-F11R ergibt.

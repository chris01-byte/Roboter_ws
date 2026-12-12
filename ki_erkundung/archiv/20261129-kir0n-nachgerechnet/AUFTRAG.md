# Aktueller Auftrag der KI-Linie: KI-R0N – warum die Türen vor ihm keine Nummer bekamen (nur rechnen)

**Erteilt am 29.11.2026** nach dem Bericht von KI-R0 (Christopher: „Warum der
Eingang nicht erkannt wurde muss geklärt werden.“). Er wird aktiv, sobald
der Projektinhaber ihn übergibt. Er läuft auf dem **Jetson**, **ohne Stack,
ohne Sensoren, ohne Motoren, ohne KI-Rechner**; Christopher wird nur einmal
am Ende gefragt.

**Warum es ihn gibt:** In KI-R0 bekamen offene Türen direkt vor Amadeus
keine Nummer: Tür A an p2, die Küchentür (68,5 cm) an p4 und p5, die
Schlafzimmertür an p6 und p7 ([Archiv](archiv/20261129-kir0-flur-im-stand/)).
Die Vermessung schreibt zu jeder verworfenen Lücke einen Grund (zum Beispiel
„dahinter zu wenig freie Tiefe“, „zu nah oder zu weit“). Diese Gründe stehen
nur auf dem Jetson; `vermessung_pruefen.py` gibt sie mit Maßen vom Roboter
aus, ohne Bilder und Scans.

**Frage dieses Auftrags:** An welcher Regel der Vermessung scheiterte jede
dieser Türen?

| | |
|---|---|
| Plan | [RAUM_FUER_RAUM.md](RAUM_FUER_RAUM.md) Fassung 0.2, Abschnitt 5 und 6 (S2); Archiv KI-R0 |
| Istbasis | Branch `claude/blissful-pasteur-s1eivj`, mindestens der Commit, der diesen Auftrag enthält; kein Build; `vermessung_pruefen.py` unverändert seit KI-R0 |
| Erwartetes Ergebnis | Bericht `~/ki_erkundung_bericht_kir0n.md`: die ganze Ausgabe von `vermessung_pruefen.py --alle` für die sieben Runden von KI-R0; Christophers Antwort auf die eine Nachricht wörtlich |
| Nicht-Ziele | kein Stack, keine Kamera, kein Motor, keine KI-Frage; keine Code- oder Parameteränderung; keine Deutung im Bericht |
| Rückfall | Nichts Neues am Jetson außer `~/ki_trockenlauf_kir0n/` |
| Bereich und Freigabe | nur Rechnen an gespeicherten Runden; keine Aktoren |

## Regeln

- **Nichts starten außer den Befehlen unten.** Kein `ros2 launch`, kein
  `topic pub`, kein `param set`, `lifecycle set` oder `service call`.
- Keine eigene Code- oder Parameteränderung, kein Commit oder Push, kein
  Build; nichts in `~/roboter_ws`, an Umgebungsdateien, Releases oder an den
  gespeicherten Runden.
- **Keine Bilder, Scans, Karten, Koordinaten oder Adressen im Chat oder im
  Bericht**; Wahl-Dateien nie anzeigen. Die Ausgabe von
  `vermessung_pruefen.py` enthält nur Maße einzelner Lücken und darf in den
  Bericht.
- Signale nur als **genau ein** SIGINT an eine einzelne, geprüfte PID; kein
  `pkill -f`, kein `killall`, kein `kill -9`.

## Schritt 0 – Bestand

```bash
date -Iseconds
python3 ~/roboter_worktrees/selbstheilung-v2/tools/kartierung/roboterknoten.py; echo "exit=$?"
ls -d ~/.local/share/amadeus/ki_erkundung/blickrunden/kir0_lauf* | wc -l
ls -d ~/ki_trockenlauf_kir0n 2>/dev/null && echo "KIR0N-ORDNER GIBT ES SCHON"
```

Erwartet: 7 Runden. Läuft ein Robotik-Stack: nichts beenden, nichts
starten, weiter (dieser Auftrag braucht keinen). Gibt es
`~/ki_trockenlauf_kir0n` schon: nicht löschen, berichten, Ende.

## Schritt 1 – Stand holen und rechnen

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git status --short && git pull --ff-only && git rev-parse HEAD
O=~/ki_trockenlauf_kir0n; mkdir -p "$O"; R=~/.local/share/amadeus/ki_erkundung/blickrunden
for r in "$R"/kir0_lauf*; do
  echo "=== $(basename "$r")"
  python3 ki_erkundung/werkzeuge/vermessung_pruefen.py --runden "$r" --alle 2>&1
done | tee "$O/vermessung.txt"; grep -c "^===" "$O/vermessung.txt"
```

Erwartet: `7`. Fehlt eine Runde oder bricht das Werkzeug ab: berichten, mit
den übrigen weiter.

## Schritt 2 – eine Nachricht an Christopher

Wörtlich:

> „Die Vermessung von gestern ist nachgerechnet; den Grund je Tür schicke
> ich mit dem Bericht. Zwei Dinge kann nur der Laser nicht wissen, bitte in
> einer Nachricht: (1) Schlafzimmer: Wie weit hinter der Türschwelle steht
> der Kleiderschrank etwa (in cm), und steht er gerade hinter der Tür oder
> seitlich davon? (2) Der Flur: etwa wie lang und wie breit an der
> schmalsten Stelle, welche Türen der Reihe nach von der Labortür aus (mit
> Seite und Breite, soweit du sie weißt), und wie tief Jacken- und
> Schuhregal sind.“

Fehlt eine Angabe: **genau einmal** nur danach fragen; fehlt sie dann noch:
„keine Angabe“.

## Abbruch

- Hängt das Werkzeug (keine neue Zeile über 5 Minuten): genau ein SIGINT an
  seine PID, kein zweites; berichten, mit der nächsten Runde weiter.

## Bericht

Datei `~/ki_erkundung_bericht_kir0n.md`, ohne Bilder, Scans, Karten,
Koordinaten und Adressen:

1. Stand (HEAD), Zahl der Runden.
2. **`vermessung.txt` ganz.**
3. Die Nachricht an Christopher und seine Antwort wörtlich (mit einer
   Nachfrage, falls gestellt).
4. Alles, was nicht lief oder abwich. Keine Deutung.

## Ende

Kein Commit, kein Push. Bericht an Christopher.

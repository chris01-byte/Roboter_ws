# Mit dem iPhone ausprobieren, ohne Roboter

Du sagst der App in Worten, wohin Amadeus soll. Die KI auf dem KI-Rechner
versteht den Satz. Statt des Roboters fährt ein Punkt durch eine erfundene
Wohnung auf der Karte. Der echte Amadeus bleibt aus.

```
   iPhone mit der App   ◄──── WLAN ────►   KI-Rechner
   du tippst den Auftrag                   1. der Dienst mit qwen3.5:9b versteht ihn
   und danach auf „Fahren“                 2. ein gespielter Amadeus fährt als Punkt
```

Die KI ist dafür gemessen: 98 % der Testsätze versteht sie richtig
([STATUS.md](STATUS.md), 27.12.2026).

## 1. Die neue App aufs iPhone (am Mac, einmal)

1. Im Terminal diese beiden Zeilen, eine nach der anderen:

   ```bash
   git clone --depth 1 --branch claude/ki-auftraege https://github.com/chris01-byte/Roboter_ws.git ~/Desktop/Amadeus-App
   ```

   ```bash
   open ~/Desktop/Amadeus-App/ios/Robotersteuerung/Robotersteuerung.xcodeproj
   ```

   Meldet die erste, dass es den Ordner schon gibt, stattdessen
   `git -C ~/Desktop/Amadeus-App pull`.

2. In Xcode links oben das Projekt anklicken, **Signing & Capabilities**, bei
   **Team** dein Apple-Konto wählen.
3. iPhone anschließen, oben als Ziel wählen, auf **▶** drücken.

Die App vorher nicht vom iPhone löschen. Was sie bisher kann, bleibt; neu ist nur
„Auftrag in Worten“.

## 2. Auf dem KI-Rechner starten (macht der lokale Agent)

Sag ihm: „Starte die Probe aus `ki_auftraege/AUSPROBIEREN.md`, Abschnitt 2.“

```bash
cd ~/roboter_ws_auftraege && mkdir -p ~/ki_auftraege_probe
nohup python3 -u ios/Robotersteuerung/Tools/mit_auftragsdienst.py --raumfahrt --im-wlan --modell lokal:qwen3.5:9b --protokoll ~/ki_auftraege_probe/protokoll.jsonl > ~/ki_auftraege_probe/probe.log 2>&1 &
```

```bash
sleep 5; cat ~/ki_auftraege_probe/probe.log
```

Dort stehen drei Angaben für die App: eine Adresse für „Steuerung“, eine
Adresse und ein Kopplungscode für „Karte“. Die bekommt Christopher.

Für den Agenten: Belegt schon etwas Port 8765 oder 9090, melde es und beende
nichts. An der Firewall nur etwas ändern, wenn Christopher Ja sagt. Der Code
gilt nur für diesen Lauf und gehört nicht ins Repository.

## 3. In der App eintragen

1. Reiter **Steuerung**: Schreib dir die Adresse auf, die dort steht; das ist
   der echte Amadeus. Trag die Adresse vom KI-Rechner ein und tippe auf den
   Power-Knopf.
2. Reiter **Karte**, ganz unten **Auftrag in Worten**: Adresse und
   Kopplungscode eintragen, **Speichern und prüfen**. Dort muss stehen:
   „KI bereit (qwen3.5:9b)“.

## 4. Ausprobieren

| Das tippst du | Das soll kommen |
|---|---|
| Fahr erst ins Bad, dann in die Küche | Bad, nach „Fahren“ dann Küche |
| Bevor du in die Küche fährst, fahr noch ins Wohnzimmer | erst Wohnzimmer, dann Küche |
| Im Bad ist gerade geputzt, fahr in die Küche | Küche; darunter steht „kein Ziel: Bad“ |
| In alle Räume außer der Küche | ein Raum nach dem anderen, nie die Küche |
| Fahr in die Garage | eine Rückfrage, keine Fahrt |
| Hol mir ein Glas Wasser aus der Küche | „Geht nicht“, keine Fahrt |

Unter jedem Vorschlag steht, was die KI verstanden hat: was danach kommt und
welche Räume sie nur nebenbei erwähnt fand. Stimmt das nicht, tippe auf „Nein“.

Danach so, wie du wirklich redest. Versteht sie etwas falsch, schreib dir den
Satz auf. Der Agent findet dazu in `~/ki_auftraege_probe/protokoll.jsonl`, was die
KI verstanden hat; darin stehen nur die erfundenen Räume, die Datei darf also in
die Cloud-Sitzung.

## 5. Danach

1. Im Reiter **Steuerung** wieder die aufgeschriebene Adresse eintragen.
2. Dem Agenten sagen: „Beende die Probe.“

   ```bash
   pkill -f '[m]it_auftragsdienst.py'
   ```

Am echten Roboter wurde nichts geändert.

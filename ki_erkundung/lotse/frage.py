"""Die Frage an den Lotsen zusammenstellen (Fassung 2, nach KI-F9N).

Fassung 2 (Bewertung nach KI-F9, §2): In KI-F9, Lauf 2, glich die Antwort in
Wahl, Arten und Zahlen genau dem Beispiel aus der Frage, und die KI wählte ein
Fensterrollo. Seither: ein Muster ohne Werte zum Abschreiben (wer es abschreibt,
wählt nichts), erst einordnen, dann wählen, eine eigene Art „fenster“ und
„lieber keine Wahl als eine falsche“.

Die Frage enthält alles, was die KI braucht: Sie ist zustandslos, das
Gedächtnis liegt beim Roboter. Dieselbe Frage lässt sich deshalb beliebig oft
und mit verschiedenen Modellen stellen.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence

from .fahrziel import TUER_MAX_M, TUER_MIN_M
from .kandidaten import Oeffnung

ARTEN = ('tuer_offen', 'tuer_geschlossen', 'durchgang', 'fenster', 'glas', 'spiegel',
         'moebel', 'moebelspalt', 'nische', 'wand', 'unklar')
# Nur durch diese Arten darf die KI den Roboter schicken.
ARTEN_AUSGANG = ('tuer_offen', 'durchgang')
ROBOTER_BREITE_M = 0.46
# Seiten eines Fotos für den Hinweis „Tür ohne Nummer“ (seit 29.11.2026)
SEITEN = ('links', 'mitte', 'rechts')

SYSTEM = (
    'Du bist der Lotse eines fahrenden Haushaltsroboters. Der Roboter '
    'erkundet eine ihm unbekannte Wohnung und zeigt dir, was seine Kamera '
    'sieht. Du entscheidest, durch welche Öffnung er den Raum verlassen '
    'soll. Du steuerst keine Motoren; der Roboter misst deine Wahl nach und '
    'fährt selbst. Eine falsche Wahl ist schlimmer als keine. Antworte '
    'ausschließlich mit einem JSON-Objekt nach dem vorgegebenen Muster, ohne '
    'weiteren Text.'
)

# Das Antwortmuster: gültiges JSON ohne Werte, die das Modell abschreiben kann.
# Die Nummer 0 gibt es nie, „ART“ ist keine Art, und die Wahl ist null: Wer das
# Muster abschreibt, wählt nichts (KI-F9, Lauf 2, schrieb das alte Beispiel ab).
ANTWORTMUSTER = ('{"kandidaten": [{"nr": 0, "art": "ART", "sicherheit": 0.0}], '
                 '"begruendung": "SATZ", "wahl": null, "raum": "RAUM", "gefahren": []}')
# Mit dem Schalter „Tür ohne Nummer“ (seit 29.11.2026, Vorgabe aus)
ANTWORTMUSTER_OHNE_NUMMER = ANTWORTMUSTER[:-1] + ', "tuer_ohne_nummer": []}'


@dataclass
class Frage:
    """Text, Antwortschema und die angebotenen Nummern einer Frage."""

    system: str
    text: str
    schema: dict
    angeboten: List[int] = field(default_factory=list)
    # Nur diese Nummern darf die KI wählen: die in einem Foto stehen. ``None``
    # (Fragen aus älteren Fassungen) lässt alle angebotenen zu.
    waehlbar: Optional[List[int]] = None
    # Mit ``nur_tuerbreit`` (KI-F10): im Foto, aber nicht türbreit vermessen,
    # also nicht wählbar. Leer ohne den Schalter.
    nicht_tuerbreit: List[int] = field(default_factory=list)
    # Zahl der Fotos (für den Hinweis „Tür ohne Nummer“: B1 bis Bn)
    anzahl_bilder: int = 0


def richtung_text(grad: float) -> str:
    """Peilung in Worten, bezogen auf Bild 1."""
    betrag = int(round(abs(grad)))
    if betrag < 8:
        return 'geradeaus'
    if betrag > 172:
        return 'genau hinter dem Roboter'
    seite = 'links' if grad > 0 else 'rechts'
    zusatz = ', schräg hinten' if betrag > 110 else ''
    return f'{betrag}° {seite}{zusatz}'


def antwortschema(angeboten: Sequence[int],
                  waehlbar: Optional[Sequence[int]] = None,
                  anzahl_bilder: int = 1, ohne_nummer: bool = False) -> dict:
    """JSON-Schema der Antwort; ``wahl`` lässt nur wählbare Nummern zu.

    Wählbar sind die angebotenen Nummern, die in einem Foto stehen. Eine
    Öffnung, die nur der Laser kennt, kann die KI nicht beurteilen.
    """
    nummern = [int(n) for n in (angeboten if waehlbar is None else waehlbar)]
    # Reihenfolge der Felder = Reihenfolge, in der das Modell schreibt: erst
    # jede Nummer einordnen, dann begründen, dann wählen.
    schema = {
        'type': 'object',
        'properties': {
            'kandidaten': {
                'type': 'array',
                'items': {
                    'type': 'object',
                    'properties': {
                        'nr': {'type': 'integer'},
                        'art': {'type': 'string', 'enum': list(ARTEN)},
                        'sicherheit': {'type': 'number'},
                    },
                    'required': ['nr', 'art', 'sicherheit'],
                },
            },
            'begruendung': {'type': 'string'},
            'wahl': {'enum': nummern + [None]},
            'raum': {'type': 'string'},
            'gefahren': {'type': 'array', 'items': {'type': 'string'}},
        },
        'required': ['kandidaten', 'begruendung', 'wahl', 'raum', 'gefahren'],
    }
    if ohne_nummer:
        # Hinweis seit 29.11.2026 (KI-R0): eine offene Tür im Foto, an der
        # keine Nummer steht. Nur ein Hinweis, nie ein Fahrziel.
        schema['properties']['tuer_ohne_nummer'] = {
            'type': 'array',
            'items': {
                'type': 'object',
                'properties': {
                    'bild': {'type': 'integer',
                             'enum': list(range(1, max(1, int(anzahl_bilder)) + 1))},
                    'seite': {'type': 'string', 'enum': list(SEITEN)},
                },
                'required': ['bild', 'seite'],
            },
        }
        schema['required'].append('tuer_ohne_nummer')
    return schema


def baue_frage(oeffnungen: Sequence[Oeffnung], anzahl_bilder: int,
               sichtbar: Dict[int, List[int]], drehsinn: int = 1,
               verlauf: Optional[Sequence[str]] = None,
               mit_skizze: bool = True, als_mosaik: bool = False,
               schritt_grad: Optional[float] = None,
               vollstaendig: bool = True,
               am_rand: Optional[Dict[int, List[int]]] = None,
               nur_tuerbreit: bool = False, ohne_nummer: bool = False) -> Frage:
    """Die Frage für eine Blickrunde bauen.

    ``nur_tuerbreit`` (Schalter seit KI-F10, Vorgabe aus): Wählbar sind nur
    Nummern, die so breit vermessen sind, wie der Fahrteil durchfährt
    (``TUER_MIN_M`` bis ``TUER_MAX_M``). Einordnen soll die KI weiter alle.
    In KI-F11 wählte sie zweimal eine 1,1 bis 1,2 m breite Lücke unter dem
    Fenster, die der Fahrteil nicht fährt.

    ``sichtbar``: je Nummer die Bilder, in denen sie eingezeichnet ist.
    ``am_rand``: je Nummer die Bilder, in denen sie nur am unteren Bildrand
    steht, weil die Öffnung näher liegt, als das Bild reicht.
    ``als_mosaik``: Alle Fotos und die Skizze stehen auf einem einzigen Blatt
    (für Modelle, die nur ein Bild je Frage annehmen).
    ``vollstaendig``: Falsch, wenn sich der Roboter nicht ganz herumgedreht
    hat (im Stand aufgenommen oder Teilschwenk); die Frage sagt das dann.
    ``ohne_nummer`` (Schalter seit 29.11.2026, Vorgabe aus): Die KI darf
    zusätzlich offene Türen ohne Nummer nennen (Foto und Seite). Ein Hinweis an
    die Vermessung, nie ein Fahrziel; ohne den Schalter bleibt die Frage
    byte-gleich.
    """
    schritt = round(schritt_grad if schritt_grad else 360 / max(1, anzahl_bilder))
    herum = 'gegen den Uhrzeigersinn' if drehsinn >= 0 else 'im Uhrzeigersinn'
    if anzahl_bilder <= 1:
        lage = 'Der Roboter steht in einem Raum und schaut in eine Richtung.'
    elif vollstaendig:
        lage = ('Der Roboter steht in einem Raum und hat sich einmal um sich '
                'selbst gedreht.')
    else:
        lage = ('Der Roboter steht in einem Raum und hat sich ein Stück '
                'gedreht, aber nicht ganz herum. Was hinter ihm liegt, zeigen '
                'die Fotos nicht.')
    zeilen = [lage, '']
    if anzahl_bilder <= 1:
        zeilen.append(
            'Bild: B1 ist ein Foto seiner Kamera; der Name steht oben links '
            'im Foto.'
            + ((' Das zweite Feld auf dem Blatt' if als_mosaik else ' Das zweite Bild')
               + ' ist eine Skizze von oben.' if mit_skizze else ''))
    elif als_mosaik:
        zeilen.append(
            f'Bild: ein Blatt mit {anzahl_bilder} Fotos seiner Kamera, oben '
            f'links beschriftet mit B1 bis B{anzahl_bilder}, je {schritt}° '
            f'weitergedreht ({herum}).'
            + (' Das letzte Feld ist eine Skizze von oben.' if mit_skizze else ''))
    else:
        zeilen.append(
            f'Bilder: B1 bis B{anzahl_bilder} sind Fotos seiner Kamera, je '
            f'{schritt}° weitergedreht ({herum}); der Name steht oben links '
            'im Foto.'
            + (' Das letzte Bild ist eine Skizze von oben.' if mit_skizze else ''))
    zeilen.append(
        'Die Kamera sitzt 1,34 m hoch und schaut waagerecht geradeaus: Was nah '
        'ist, siehst du etwa von Hüfthöhe bis Kopfhöhe, was weiter weg ist, auch '
        'höher und tiefer; den Boden siehst du erst einige Meter entfernt.')
    if mit_skizze:
        zeilen.append(
            'In der Skizze steht der Roboter in der Mitte, die Blickrichtung '
            'von B1 zeigt nach oben, schwarze Punkte sind Laser-Messpunkte '
            'auf Wänden und Möbeln, die Ringe haben 1 m Abstand.')
    zeilen.append('')
    angeboten = [int(o.nr) for o in oeffnungen]
    waehlbar = [nr for nr in angeboten if sichtbar.get(nr)]
    nicht_tuerbreit: List[int] = []
    if nur_tuerbreit:
        tuerbreit = {int(o.nr) for o in oeffnungen
                     if o.befahrbar and TUER_MIN_M <= o.breite_m <= TUER_MAX_M}
        nicht_tuerbreit = [nr for nr in waehlbar if nr not in tuerbreit]
        waehlbar = [nr for nr in waehlbar if nr in tuerbreit]
    if oeffnungen:
        zeilen.append(
            f'Der Laser hat {len(oeffnungen)} Öffnung(en) vermessen. Jede hat '
            'eine Nummer. Im Foto steht sie als weiße Scheibe mitten in der '
            'Öffnung, etwa 1 m über dem Boden; senkrechte Linien zeigen ihre '
            'Kanten, soweit sie im Foto liegen. Beurteile, was dazwischen und um '
            'die Scheibe zu sehen ist.'
            + (' Dieselbe Nummer steht in der Skizze.' if mit_skizze else '')
            + ' Richtungen beziehen sich auf B1.')
        zeilen.append('')
        zeilen.append('Nr. | Breite | Entfernung | Richtung | zu sehen in')
        unten = am_rand or {}
        for o in oeffnungen:
            bilder = ', '.join(
                f'B{b}' + (' (unterer Bildrand)' if b in unten.get(int(o.nr), []) else '')
                for b in sichtbar.get(int(o.nr), [])) or 'keinem Foto'
            schmal = '' if o.befahrbar else ' (zu schmal für den Roboter)'
            if not schmal and int(o.nr) in nicht_tuerbreit:
                grenze = (f'breiter als {TUER_MAX_M:.2f} m' if o.breite_m > TUER_MAX_M
                          else f'schmaler als {TUER_MIN_M:.2f} m')
                schmal = f' ({grenze}, nicht wählbar)'
            zeilen.append(
                f'{o.nr} | {o.breite_m:.2f} m{schmal} | {o.entfernung_m:.1f} m | '
                f'{richtung_text(o.richtung_grad)} | {bilder}'.replace('.', ','))
        if any(unten.get(int(o.nr)) for o in oeffnungen):
            zeilen += ['', 'Steht eine Nummer am unteren Bildrand, liegt die Öffnung '
                       'so nah am Roboter, dass ihre Mitte unter dem Foto liegt; ihre '
                       'Kanten können außerhalb des Fotos liegen. Über der Nummer zeigt '
                       'das Foto die Öffnung selbst. Ist dort eine Wand, ist es kein '
                       'Ausgang.']
        if len(waehlbar) + len(nicht_tuerbreit) < len(angeboten):
            zeilen += ['', 'Nummern, die in keinem Foto stehen, kennt nur der Laser. Du '
                       'kannst sie nicht beurteilen: Ordne sie als unklar ein und wähle '
                       'sie nicht.']
        if nur_tuerbreit:
            erlaubt = ', '.join(str(nr) for nr in waehlbar) or 'keine'
            von, bis = (f'{m:.2f}'.replace('.', ',') for m in (TUER_MIN_M, TUER_MAX_M))
            zeilen += ['', f'Der Roboter fährt nur durch Öffnungen, die {von} bis {bis} m '
                       f'breit vermessen sind. Wählbar sind deshalb nur diese Nummern: '
                       f'{erlaubt}. Ordne trotzdem jede Nummer ein, so wie du sie siehst.']
    else:
        zeilen.append('Der Laser hat keine Öffnung vermessen.')
    zeilen += [
        '',
        'Aufgabe:',
        '1. Ordne jede Nummer aus der Tabelle ein (kandidaten, art). Schau dazu '
        'bei jeder Nummer: Reicht die Öffnung bis zum Boden oder nach unten aus '
        'dem Foto heraus, oder endet sie unten an einer Fensterbank? Was ist '
        'dahinter: ein Raum oder Flur, draußen, Glas, ein Rollo, ein Möbel? Die '
        'Arten: tuer_offen = offene Zimmertür, reicht bis zum Boden oder unten aus '
        'dem Foto, dahinter ein anderer Raum oder Flur; tuer_geschlossen = Tür, '
        'aber geschlossen; durchgang = offener Durchgang ohne Tür, reicht bis zum '
        'Boden oder unten aus dem Foto; fenster = Fenster, auch mit Rollo, '
        'Jalousie oder Vorhang, endet unten meist an einer Fensterbank, dahinter '
        'ist draußen; glas = Glastür oder Glasscheibe bis zum Boden oder unten '
        'aus dem Foto; spiegel = Spiegel; '
        'moebel = an der Nummer steht ein Möbelstück (Regal, Schrank, Stuhl, '
        'Tisch); moebelspalt = Lücke zwischen oder neben Möbeln; '
        'nische = Nische, Schrank oder Sackgasse; wand = die Nummer steht auf '
        'einer Wand oder auf Mauerwerk, dort ist keine Öffnung; unklar = nicht '
        'zu erkennen. sicherheit = wie sicher du bei dieser Einordnung bist, von '
        '0 (geraten) bis 1 (eindeutig).',
        '2. Begründe in einem kurzen Satz, was du bei der gewählten Nummer siehst, '
        'oder warum keine passt (begruendung).',
        '3. Wähle die Nummer, durch die der Roboter den Raum verlassen soll '
        '(wahl). Erlaubt sind nur Nummern aus der Tabelle mit art tuer_offen '
        f'oder durchgang. Der Roboter ist {int(ROBOTER_BREITE_M * 100)} cm '
        'breit. Lieber keine Wahl als eine falsche: Bist du nicht sicher, dass '
        'es eine offene Tür oder ein Durchgang in einen anderen Raum ist, setze '
        'wahl auf null. Das ist eine richtige Antwort; der Roboter bleibt dann '
        'stehen. Ein Fenster ist nie ein Ausgang.',
        '4. Nenne den Raum, in dem der Roboter steht (raum), zum Beispiel '
        'Flur, Wohnzimmer, Schlafzimmer, Küche, Bad, Arbeitszimmer, '
        'Abstellraum oder unklar.',
        '5. Nenne Gefahren für einen fahrenden Roboter, die du siehst '
        '(gefahren), zum Beispiel Treppe, Kabel am Boden, Glas. Sonst eine '
        'leere Liste.',
    ]
    if ohne_nummer:
        zeilen.append(
            '6. Siehst du in einem Foto eine offene Tür oder einen offenen Durchgang, '
            'an dem keine Nummer steht? Dann nenne je solche Stelle das Foto und die '
            'Seite im Foto (tuer_ohne_nummer: bild = Nummer des Fotos, zum Beispiel 3 '
            'für B3; seite = links, mitte oder rechts). Sonst eine leere Liste. Das ist '
            'nur ein Hinweis: Der Roboter fährt dort nicht hin, er misst an dieser '
            'Stelle nach. Ein Fenster, ein Spiegel, ein Schrank oder eine Lücke '
            'zwischen Möbeln ist keine Tür.')
    zeilen += [
        '',
        'Bisheriger Verlauf an diesem Standpunkt: '
        + ('; '.join(verlauf) if verlauf else 'keiner.'),
        '',
        'Antwortmuster (nur die Form: je Nummer aus der Tabelle ein Eintrag in '
        'kandidaten; die 0 und die großgeschriebenen Wörter durch deine Angaben '
        'ersetzen):',
        ANTWORTMUSTER_OHNE_NUMMER if ohne_nummer else ANTWORTMUSTER,
    ]
    return Frage(system=SYSTEM, text='\n'.join(zeilen),
                 schema=antwortschema(angeboten, waehlbar, anzahl_bilder, ohne_nummer),
                 angeboten=angeboten, waehlbar=waehlbar, nicht_tuerbreit=nicht_tuerbreit,
                 anzahl_bilder=int(anzahl_bilder))


# ---- Zweitblick (Schalter seit 30.11.2026, Vorgabe aus) ---------------------
# Zwei eigene, kurze Fragen nach der ersten; die erste bleibt byte-gleich. Mit
# dem Feld in der ersten Frage (``ohne_nummer``) ordnete die KI die Nummern
# schlechter ein (KI-R0S Teil B: 16 statt 27 von 50 richtig).

HINWEIS_MUSTER = '{"tuer_ohne_nummer": [], "begruendung": "SATZ"}'
EINORDNUNG_MUSTER = ('{"kandidaten": [{"nr": 0, "art": "ART", "sicherheit": 0.0}], '
                     '"begruendung": "SATZ"}')


def baue_hinweisfrage(anzahl_bilder: int, mit_skizze: bool = True) -> Frage:
    """Zweite Frage: Gibt es offene Türen, an denen keine Nummer steht?"""
    zeilen = [
        'Der Roboter steht in einem Raum. '
        + (f'Bilder: B1 bis B{anzahl_bilder} sind Fotos seiner Kamera; der Name steht '
           'oben links im Foto.' if anzahl_bilder > 1 else
           'Bild: B1 ist ein Foto seiner Kamera; der Name steht oben links im Foto.')
        + (' Das letzte Bild ist eine Skizze von oben.' if mit_skizze else ''),
        'Weiße Scheiben mit Nummern zeigen Öffnungen, die sein Laser schon vermessen hat.',
        '',
        'Aufgabe: Siehst du in einem Foto eine offene Tür oder einen offenen Durchgang, '
        'an dem keine Nummer steht? Dann nenne je solche Stelle das Foto und die Seite im '
        'Foto (tuer_ohne_nummer: bild = Nummer des Fotos, zum Beispiel 3 für B3; seite = '
        'links, mitte oder rechts). Sonst eine leere Liste. Ein Fenster, ein Spiegel, ein '
        'Schrank oder eine Lücke zwischen Möbeln ist keine Tür. Begründe in einem kurzen '
        'Satz (begruendung). Das ist nur ein Hinweis: Der Roboter fährt dort nicht hin, '
        'er misst an dieser Stelle nach.',
        '',
        'Antwortmuster (nur die Form):',
        HINWEIS_MUSTER,
    ]
    schema = {
        'type': 'object',
        'properties': {
            'tuer_ohne_nummer': {
                'type': 'array',
                'items': {
                    'type': 'object',
                    'properties': {
                        'bild': {'type': 'integer',
                                 'enum': list(range(1, max(1, int(anzahl_bilder)) + 1))},
                        'seite': {'type': 'string', 'enum': list(SEITEN)},
                    },
                    'required': ['bild', 'seite'],
                },
            },
            'begruendung': {'type': 'string'},
        },
        'required': ['tuer_ohne_nummer', 'begruendung'],
    }
    return Frage(system=SYSTEM, text='\n'.join(zeilen), schema=schema, angeboten=[],
                 waehlbar=[], anzahl_bilder=int(anzahl_bilder))


def baue_einordnungsfrage(neue: Sequence[Oeffnung], anzahl_bilder: int,
                          sichtbar: Dict[int, List[int]]) -> Frage:
    """Dritte Frage: Was sind die Öffnungen, die der Laser dort neu gefunden hat?"""
    zeilen = [
        'Der Roboter steht in einem Raum. Du hattest offene Türen ohne Nummer gesehen. '
        'Dort hat sein Laser noch einmal genauer gemessen. In den Fotos stehen jetzt nur '
        'die neu gefundenen Öffnungen als weiße Scheiben mit Nummer.',
        '',
        'Nr. | Breite | Entfernung | Richtung | frei dahinter | zu sehen in',
    ]
    for o in neue:
        bilder = ', '.join(f'B{b}' for b in sichtbar.get(int(o.nr), [])) or 'keinem Foto'
        zeilen.append(f'{o.nr} | {o.breite_m:.2f} m | {o.entfernung_m:.1f} m | '
                      f'{richtung_text(o.richtung_grad)} | {o.tiefe_m:.2f} m | '
                      f'{bilder}'.replace('.', ','))
    zeilen += [
        '',
        'Aufgabe: Ordne jede Nummer ein (kandidaten, art), mit denselben Arten: '
        'tuer_offen, tuer_geschlossen, durchgang, fenster, glas, spiegel, moebel, '
        'moebelspalt, nische, wand, unklar; sicherheit von 0 (geraten) bis 1 '
        '(eindeutig). Eine offene Tür bleibt eine offene Tür, auch wenn dahinter '
        'gleich ein Möbel steht. Begründe in einem kurzen Satz (begruendung). Du '
        'wählst hier nichts; der Roboter fährt nicht dorthin.',
        '',
        'Antwortmuster (nur die Form):',
        EINORDNUNG_MUSTER,
    ]
    schema = {
        'type': 'object',
        'properties': {
            'kandidaten': {
                'type': 'array',
                'items': {
                    'type': 'object',
                    'properties': {
                        'nr': {'type': 'integer', 'enum': [int(o.nr) for o in neue]},
                        'art': {'type': 'string', 'enum': list(ARTEN)},
                        'sicherheit': {'type': 'number'},
                    },
                    'required': ['nr', 'art', 'sicherheit'],
                },
            },
            'begruendung': {'type': 'string'},
        },
        'required': ['kandidaten', 'begruendung'],
    }
    nummern = [int(o.nr) for o in neue]
    return Frage(system=SYSTEM, text='\n'.join(zeilen), schema=schema, angeboten=nummern,
                 waehlbar=[], anzahl_bilder=int(anzahl_bilder))

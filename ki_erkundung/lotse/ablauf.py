"""Ablauf des Trockenlaufs für eine Blickrunde.

    Blickrunde laden -> Drehwinkel bestimmen -> Bilder wählen
    -> Rundum-Profil -> Öffnungen vermessen -> Nummern einzeichnen, Skizze
    -> Frage bauen -> (KI fragen) -> Antwort prüfen -> Wahl nachmessen

Bis einschließlich „Frage bauen“ braucht der Ablauf keinen KI-Rechner.
"""
from __future__ import annotations

import dataclasses
import math
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np
from PIL import Image

from .antwort import pruefe, pruefe_einordnung, pruefe_hinweise, wahl_nachmessen
from .blickrunde import (Blickrunde, bilder_waehlen, gier_schaetzen,
                         profil_der_runde)
from .frage import Frage, baue_einordnungsfrage, baue_frage, baue_hinweisfrage
from .kandidaten import MITTEN_GLEICH_M, Oeffnung, oeffnungen
from .ki_rechner import STANDARD_URL, Rohantwort, frage_stellen
from .markierung import (als_jpeg, marken_fuer_bild, markiere, sichtbar_in,
                         skizze, uebersicht)


@dataclass
class Vorbereitung:
    """Alles, was für eine Blickrunde vor der Frage an die KI entsteht."""

    name: str
    auswahl: dict                       # Ergebnis von bilder_waehlen
    guete_min: float                    # schwächste Zuordnung der Drehwinkel
    oeffnungen: List[Oeffnung]
    sichtbar: Dict[int, List[int]]
    frage: Frage
    fotos: List[Image.Image] = field(default_factory=list)     # markiert
    skizze: Optional[Image.Image] = None
    blatt: Optional[Image.Image] = None                        # alles auf einem Blatt
    kamera_winkel_grad: Sequence[float] = (0.0, 0.0)
    # Von wo aus vermessen wurde (Standpunktrahmen) und was dabei geprüft wurde
    ursprung: Sequence[float] = (0.0, 0.0)
    protokoll: List[dict] = field(default_factory=list)
    # Drehwinkel der letzten Aufnahme gegen die erste (aus den Scans): So steht
    # der Roboter am Ende der Runde zum Standpunktrahmen.
    gier_ende_rad: Optional[float] = None
    # Neigung der Kamera laut Aufnahme und die, mit der gezeichnet wurde
    # (``Blickrunde.kamera_neigung``)
    kamera_neigung: Optional[dict] = None
    # Kanten, von denen aus keine Lücke geprüft wurde (``oeffnungen(stumm=…)``);
    # nur für die Erklärung eines Hinweises „Tür ohne Nummer“
    stumm: List[dict] = field(default_factory=list)
    # Für den Zweitblick: Profil, Runde und Kamera, um im Bereich eines
    # Hinweises nachzumessen und neue Nummern einzuzeichnen (nicht gespeichert)
    nachmessbar: Optional[dict] = field(default=None, repr=False, compare=False)

    def bilder_fuer_ki(self, mosaik: bool = False) -> List[bytes]:
        if mosaik:
            return [als_jpeg(self.blatt)] if self.blatt is not None else []
        bilder = [als_jpeg(f) for f in self.fotos]
        if self.skizze is not None:
            bilder.append(als_jpeg(self.skizze))
        return bilder

    def als_dict(self) -> dict:
        return {
            'name': self.name,
            'vollstaendig': bool(self.auswahl['vollstaendig']),
            'gedreht_grad': self.auswahl['gedreht_grad'],
            'drehsinn': self.auswahl['drehsinn'],
            'guete_min': round(self.guete_min, 2),
            'bilder': [{'bild': b['bild'], 'aufnahme': b['aufnahme'],
                        'gier_grad': round(math.degrees(b['gier_rad']), 1),
                        'abweichung_grad': b['abweichung_grad']}
                       for b in self.auswahl['bilder']],
            'oeffnungen': [o.als_dict() for o in self.oeffnungen],
            'sichtbar_in': {str(k): v for k, v in sorted(self.sichtbar.items())},
            'kamera_winkel_grad': [round(v, 1) for v in self.kamera_winkel_grad],
            'vermessen_von': ('antriebsmitte' if not any(self.ursprung) else 'lidar'),
            'protokoll': list(self.protokoll),
            'kamera_neigung': self.kamera_neigung,
        }


def bereite_vor(runde: Blickrunde, anzahl_bilder: int = 8,
                mosaik: bool = False,
                verlauf: Optional[Sequence[str]] = None,
                nur_tuerbreit: bool = False, ohne_nummer: bool = False) -> Vorbereitung:
    """Eine Blickrunde bis zur fertigen Frage aufbereiten.

    ``nur_tuerbreit``: die KI darf nur türbreit vermessene Nummern wählen
    (``baue_frage``; Schalter seit KI-F10, Vorgabe aus).
    ``ohne_nummer``: die KI darf offene Türen ohne Nummer nennen (Hinweis,
    nie Fahrziel; Schalter seit 29.11.2026, Vorgabe aus).
    """
    scans = [runde.scan(i) for i in range(len(runde.aufnahmen))]
    if not scans or any(s is None for s in scans):
        raise ValueError(f'{runde.name}: Blickrunde ohne LiDAR-Scans; '
                         'ohne sie gibt es weder Drehwinkel noch Vorschläge')
    boden_lidar = runde.boden_lidar()
    boden_kamera = runde.boden_kamera()
    kamera = runde.kamera()
    gier, guete = gier_schaetzen(scans, boden_lidar, runde.vorgabe_gier())
    auswahl = bilder_waehlen(gier, anzahl_bilder)
    # Im Stand vom Ort des LiDAR aus und direkt aus den Messungen, nach einer
    # Drehung über das Raster von der Antriebsmitte aus (siehe blickrunde).
    winkel, entfernung, ursprung = profil_der_runde(scans, gier, boden_lidar)
    protokoll: List[dict] = []
    stumm: List[dict] = []
    gefunden = oeffnungen(winkel, entfernung, ursprung=ursprung, protokoll=protokoll,
                          mitten_gleich_m=MITTEN_GLEICH_M, stumm=stumm)

    marken_je_bild = {}
    fotos = []
    for eintrag in auswahl['bilder']:
        marken = marken_fuer_bild(gefunden, eintrag['gier_rad'], boden_kamera, kamera)
        marken_je_bild[eintrag['bild']] = marken
        fotos.append(markiere(runde.bild_bytes(eintrag['aufnahme']), marken,
                              schild=f'B{eintrag["bild"]}'))
    sichtbar = sichtbar_in(marken_je_bild)
    am_rand = sichtbar_in({bild: [m for m in marken if m['am_rand']]
                           for bild, marken in marken_je_bild.items()})
    skizze_bild = skizze(winkel, entfernung, gefunden,
                         [b['gier_rad'] for b in auswahl['bilder']],
                         ursprung=ursprung)
    frage = baue_frage(gefunden, len(auswahl['bilder']), sichtbar,
                       drehsinn=auswahl['drehsinn'], verlauf=verlauf,
                       als_mosaik=mosaik, schritt_grad=360.0 / anzahl_bilder,
                       vollstaendig=auswahl['vollstaendig'], am_rand=am_rand,
                       nur_tuerbreit=nur_tuerbreit, ohne_nummer=ohne_nummer)
    return Vorbereitung(
        name=runde.name, auswahl=auswahl,
        guete_min=float(np.min(guete)) if len(guete) else 0.0,
        oeffnungen=gefunden, sichtbar=sichtbar, frage=frage, fotos=fotos,
        skizze=skizze_bild, blatt=uebersicht(fotos, skizze_bild),
        kamera_winkel_grad=kamera.oeffnungswinkel_grad(),
        ursprung=(float(ursprung[0]), float(ursprung[1])), protokoll=protokoll,
        gier_ende_rad=float(gier[-1]) if len(gier) else None,
        kamera_neigung=runde.kamera_neigung(), stumm=stumm,
        nachmessbar={'winkel': winkel, 'entfernung': entfernung, 'ursprung': ursprung,
                     'runde': runde, 'boden_kamera': boden_kamera, 'kamera': kamera})


# Anteil der Bildbreite je Seite, von der Bildmitte aus (links = positive Richtung)
SEITE_ANTEIL = {'links': (1.0 / 6.0, 0.5), 'mitte': (-1.0 / 6.0, 1.0 / 6.0),
                'rechts': (-0.5, -1.0 / 6.0)}
GRUND_KURZ = {
    'zu_flach': 'dahinter zu wenig freie Tiefe', 'blick_zu_flach': 'Blick zu flach',
    'entfernung': 'zu nah oder zu weit', 'ueberdeckt': 'von einer anderen Lücke überdeckt',
    'verkehrt': 'Kanten verkehrt herum',
    'schmalere_gewaehlt': 'von derselben Kante aus gab es eine schmalere',
    'nur_bis_zur_blattspitze': 'reicht nur bis zur Spitze eines Türblatts',
    'blatt_im_weg': 'das Türblatt steht im Weg', 'zu_viele': 'zu viele Öffnungen',
    'zu_schmal': 'jede Gegenkante zu schmal', 'zu_breit': 'jede Gegenkante zu breit',
    'keine_zweite_kante': 'keine Gegenkante gefunden',
    'in_einer_oeffnung': 'liegt in einer schon gefundenen Öffnung',
}


def _im_bereich(grad: float, von: float, bis: float) -> bool:
    mitte = (von + bis) / 2.0
    return abs((grad - mitte + 180.0) % 360.0 - 180.0) <= (bis - von) / 2.0


def hinweis_erklaeren(vorbereitung: Vorbereitung, hinweis: dict,
                      rand_grad: float = 5.0, hoechstens: int = 3) -> Optional[dict]:
    """Was die Vermessung dort sah, wo die KI eine Tür ohne Nummer sieht.

    Nur zur Diagnose: Der Hinweis wird nie zu einem Fahrziel. Rückgabe:
    Richtungsbereich (Grad im Standpunktrahmen, wie die Nummern), Nummern, die
    dort schon liegen, und die nächsten dort verworfenen Lücken und Kanten
    mit Grund; ``None``, wenn es das Foto nicht gibt.
    """
    eintrag = next((b for b in vorbereitung.auswahl['bilder']
                    if int(b['bild']) == int(hinweis.get('bild', -1))), None)
    anteil = SEITE_ANTEIL.get(hinweis.get('seite'))
    if eintrag is None or anteil is None:
        return None
    breite = float(vorbereitung.kamera_winkel_grad[0] or 63.9)
    mitte = math.degrees(eintrag['gier_rad'])
    von = mitte + anteil[0] * breite - rand_grad
    bis = mitte + anteil[1] * breite + rand_grad
    # in dieselbe Zählweise wie die Nummern (±180°)
    von, bis = (von + 180.0) % 360.0 - 180.0, (von + 180.0) % 360.0 - 180.0 + (bis - von)
    angeboten = [int(o.nr) for o in vorbereitung.oeffnungen
                 if _im_bereich(o.richtung_grad, von, bis)]
    verworfen = sorted(
        ({'breite_m': z['breite_m'], 'richtung_grad': z['richtung_grad'],
          'entfernung_m': z['entfernung_m'], 'grund': z['ergebnis'],
          'tiefe_m': z.get('tiefe_m')}
         for z in vorbereitung.protokoll
         if z.get('ergebnis') != 'angeboten'
         and z.get('richtung_grad') is not None
         and _im_bereich(z['richtung_grad'], von, bis)),
        key=lambda z: z['entfernung_m'])
    ohne_luecke = sorted(
        ({'richtung_grad': z['kante'][0], 'entfernung_m': z['kante'][1], 'grund': z['grund'],
          'breiteste_zu_schmal_m': (z['zu_schmal'] or {}).get('breite_m')}
         for z in vorbereitung.stumm if _im_bereich(z['kante'][0], von, bis)),
        key=lambda z: z['entfernung_m'])
    # dieselbe Lücke (beide Durchlaufrichtungen, mehrere Gründe) nur einmal, und
    # keine, die schon als Nummer angeboten ist
    einmal, gesehen = [], set()
    for z in verworfen:
        schluessel = (round(z['richtung_grad'] / 2.0), round(z['breite_m'], 1))
        doppelt = any(abs((z['richtung_grad'] - o.richtung_grad + 180.0) % 360.0 - 180.0) <= 2.0
                      and abs(z['breite_m'] - o.breite_m) <= 0.05
                      for o in vorbereitung.oeffnungen)
        if not doppelt and schluessel not in gesehen:
            gesehen.add(schluessel)
            einmal.append(z)
    return {'bild': int(hinweis['bild']), 'seite': hinweis['seite'],
            'von_grad': round(von, 1), 'bis_grad': round(bis, 1),
            'angeboten': angeboten, 'verworfen': einmal[:hoechstens],
            'ohne_luecke': ohne_luecke[:hoechstens]}


def hinweis_text(h: dict) -> str:
    """Eine Zeile zu einem Hinweis „Tür ohne Nummer“ (nur Maße vom Roboter aus)."""
    def zahl(wert, stellen=2):
        return f'{wert:.{stellen}f}'.replace('.', ',')
    teile = [f'Tür ohne Nummer laut KI: B{h["bild"]} {h["seite"]} '
             f'(Richtung {h["von_grad"]:+.0f}° bis {h["bis_grad"]:+.0f}°).']
    if h['angeboten']:
        teile.append('Dort liegt schon Nr. ' + ', '.join(map(str, h['angeboten'])) + '.')
    if h['verworfen']:
        teile.append('Dort verworfen: ' + '; '.join(
            f'{zahl(z["breite_m"])} m breit in {zahl(z["entfernung_m"], 1)} m, '
            f'{z["richtung_grad"]:+.0f}° ({GRUND_KURZ.get(z["grund"], z["grund"])}'
            + (f', frei {zahl(z["tiefe_m"])} m' if z.get('tiefe_m') is not None
               and z['grund'] == 'zu_flach' else '') + ')'
            for z in h['verworfen']) + '.')
    if h['ohne_luecke']:
        teile.append('Kanten ohne Lücke: ' + '; '.join(
            f'{z["richtung_grad"]:+.0f}° in {zahl(z["entfernung_m"], 1)} m '
            f'({GRUND_KURZ.get(z["grund"], z["grund"])}'
            + (f', breiteste {zahl(z["breiteste_zu_schmal_m"])} m'
               if z.get('breiteste_zu_schmal_m') is not None else '') + ')'
            for z in h['ohne_luecke']) + '.')
    if not (h['angeboten'] or h['verworfen'] or h['ohne_luecke']):
        teile.append('Dort hat die Vermessung keine Kante gefunden.')
    return ' '.join(teile)


def nachmessen_im_bereich(vorbereitung: Vorbereitung, bereiche: Sequence[dict]
                          ) -> Tuple[List[Oeffnung], List[Image.Image], Dict[int, List[int]]]:
    """Im Richtungsbereich von Hinweisen mit ``tuer_belegt`` nachmessen.

    Rückgabe: die dort neu gefundenen Öffnungen (fortlaufend nach den
    vorhandenen nummeriert), die Fotos nur mit diesen Nummern und je Nummer
    die Fotos, in denen sie steht. Die vorhandenen Nummern bleiben, wie sie sind.
    """
    d = vorbereitung.nachmessbar
    if not d or not bereiche:
        return [], [], {}
    # ohne Höchstzahl: sonst verdrängen Öffnungen anderswo im Raum die gesuchte
    # (belegte Lücken sind flach und würden beim Kürzen zuerst gestrichen)
    alle = oeffnungen(d['winkel'], d['entfernung'], ursprung=d['ursprung'],
                      mitten_gleich_m=MITTEN_GLEICH_M, tuer_belegt=True,
                      max_anzahl=10_000)
    vorhanden = vorbereitung.oeffnungen
    naechste = max([int(o.nr) for o in vorhanden] + [0]) + 1
    neu: List[Oeffnung] = []
    for o in alle:
        if any(math.hypot(o.mitte[0] - v.mitte[0], o.mitte[1] - v.mitte[1]) < MITTEN_GLEICH_M
               for v in vorhanden):
            continue
        if not any(_im_bereich(o.richtung_grad, b['von_grad'], b['bis_grad'])
                   for b in bereiche):
            continue
        neu.append(dataclasses.replace(o, nr=naechste))
        naechste += 1
    if not neu:
        return [], [], {}
    marken_je_bild, fotos = {}, []
    for eintrag in vorbereitung.auswahl['bilder']:
        marken = marken_fuer_bild(neu, eintrag['gier_rad'], d['boden_kamera'], d['kamera'])
        marken_je_bild[eintrag['bild']] = marken
        fotos.append(markiere(d['runde'].bild_bytes(eintrag['aufnahme']), marken,
                              schild=f'B{eintrag["bild"]}'))
    return neu, fotos, sichtbar_in(marken_je_bild)


def zweitblick(vorbereitung: Vorbereitung, modell: str, url: str = STANDARD_URL,
               zeitgrenze_s: float = 60.0,
               optionen: Optional[dict] = None, denken: Optional[bool] = None,
               weg: Optional[Callable[..., Rohantwort]] = None) -> dict:
    """Zweitblick (Schalter seit 30.11.2026): nach der ersten Frage zwei eigene.

    1. Hinweisfrage: offene Türen ohne Nummer (Foto, Seite).
    2. Im Bereich jedes Hinweises mit ``tuer_belegt`` nachmessen.
    3. Einordnungsfrage nur zu den dort neu gefundenen Öffnungen.
    Nur Bericht: Wahl, Wahl-Datei und Fahrwerkzeug bekommen nichts davon.
    Immer einzelne Fotos (die Hinweisfrage nennt B1 bis Bn und die Skizze;
    die Einordnung zeigt nur Fotos mit den neuen Nummern), auch wenn die erste
    Frage als ein Blatt gestellt wurde.
    """
    stellen = weg or frage_stellen
    anzahl = len(vorbereitung.auswahl['bilder'])
    frage = baue_hinweisfrage(anzahl, mit_skizze=vorbereitung.skizze is not None)
    roh = stellen(frage, vorbereitung.bilder_fuer_ki(False), modell, url=url,
                  zeitgrenze_s=zeitgrenze_s, optionen=optionen, denken=denken)
    ergebnis: dict = {'hinweisfrage': roh.als_dict(), 'hinweise': [], 'neu': []}
    if roh.fehler is not None:
        return ergebnis
    pruefung = pruefe_hinweise(roh.text, anzahl)
    ergebnis['hinweis_pruefung'] = pruefung.als_dict()
    if not pruefung.gueltig:
        return ergebnis
    bereiche = [e for e in (hinweis_erklaeren(vorbereitung, h)
                            for h in pruefung.ohne_nummer or []) if e]
    ergebnis['hinweise'] = bereiche
    ergebnis['nachgemessen'] = bool(bereiche and vorbereitung.nachmessbar)
    neu, fotos, sichtbar = nachmessen_im_bereich(vorbereitung, bereiche)
    ergebnis['neu'] = [dict(o.als_dict(), sichtbar_in=sichtbar.get(int(o.nr), []))
                       for o in neu]
    if not neu:
        return ergebnis
    einordnung = baue_einordnungsfrage(neu, anzahl, sichtbar)
    roh2 = stellen(einordnung, [als_jpeg(f) for f in fotos], modell, url=url,
                   zeitgrenze_s=zeitgrenze_s, optionen=optionen, denken=denken)
    ergebnis['einordnungsfrage'] = roh2.als_dict()
    if roh2.fehler is None:
        ergebnis['einordnung'] = pruefe_einordnung(
            roh2.text, [int(o.nr) for o in neu]).als_dict()
    return ergebnis


def _komma(wert: float, stellen: int = 2) -> str:
    return f'{wert:.{stellen}f}'.replace('.', ',')


def zweitblick_zeilen(z: Optional[dict]) -> List[str]:
    """Zeilen zum Zweitblick (nur Maße vom Roboter aus und Arten)."""
    if not z:
        return []
    fehler = (z.get('hinweisfrage') or {}).get('fehler')
    if fehler:
        return [f'Zweitblick: keine Antwort auf die Hinweisfrage ({fehler}).']
    pruefung = z.get('hinweis_pruefung') or {}
    if not pruefung.get('gueltig'):
        return ['Zweitblick: Antwort auf die Hinweisfrage unlesbar ('
                + ', '.join(pruefung.get('fehler') or ['ohne Grund']) + ').']
    zeilen = ['Zweitblick: ' + hinweis_text(h) for h in z.get('hinweise') or []]
    if not z.get('hinweise'):
        zeilen.append('Zweitblick: Die KI sieht keine offene Tür ohne Nummer.')
    arten = (z.get('einordnung') or {}).get('arten') or {}
    fehler3 = (z.get('einordnungsfrage') or {}).get('fehler')
    if fehler3:
        zeilen.append(f'Zweitblick: keine Antwort auf die Einordnungsfrage ({fehler3}).')
    for o in z.get('neu') or []:
        art = arten.get(str(o['nr']), 'nicht eingeordnet')
        zeilen.append(
            f'Zweitblick: neu vermessen Nr. {o["nr"]}: {_komma(o["breite_m"])} m breit, '
            f'{_komma(o["entfernung_m"], 1)} m entfernt, {o["richtung_grad"]:+.0f}°, '
            f'frei dahinter {_komma(o["tiefe_m"])} m'
            + (' (belegt)' if o.get('belegt') else '')
            + f'; laut KI: {art}. Nicht wählbar, keine Fahrt.')
    if z.get('hinweise') and not z.get('neu'):
        zeilen.append('Zweitblick: Im Bereich der Hinweise hat das Nachmessen nichts '
                      'Neues gefunden.' if z.get('nachgemessen') else
                      'Zweitblick: nicht nachgemessen (Profil der Runde fehlt).')
    return zeilen


def neigung_text(neigung: Optional[dict]) -> str:
    """Eine Zeile zur Neigung der Kamera, mit der die Nummern gezeichnet sind."""
    if not neigung:
        return 'Kameraneigung: unbekannt.'
    gerechnet = f'{round(neigung["gerechnet_grad"], 1) + 0.0:.1f}° nach unten'.replace('.', ',')
    if neigung['ersetzt']:
        aufnahme = f'{round(neigung["aufnahme_grad"], 1) + 0.0:.1f}'.replace('.', ',')
        return (f'Kameraneigung: in der Aufnahme {aufnahme}° nach unten (alte Vorgabe der '
                f'Hauptlinie); gezeichnet mit {gerechnet} (waagerecht).')
    herkunft = 'aus der Aufnahme' if neigung['aufnahme_grad'] is not None else 'Vorgabe'
    return f'Kameraneigung: {gerechnet} ({herkunft}).'


def befrage(vorbereitung: Vorbereitung, modell: str, url: str = STANDARD_URL,
            zeitgrenze_s: float = 60.0, wiederholung: int = 0,
            mosaik: bool = False, optionen: Optional[dict] = None,
            denken: Optional[bool] = None,
            weg: Optional[Callable[..., Rohantwort]] = None,
            mit_zweitblick: bool = False) -> dict:
    """Den KI-Rechner fragen, die Antwort prüfen und die Wahl nachmessen.

    ``mit_zweitblick``: danach zwei eigene Fragen zu Türen ohne Nummer
    (``zweitblick``; Schalter seit 30.11.2026, Vorgabe aus). Die erste Frage,
    ihre Prüfung und das Nachmessen der Wahl bleiben, wie sie sind.

    ``weg``: Übertragungsweg mit derselben Aufrufform wie
    ``ki_rechner.frage_stellen``. Ohne Angabe wird Ollama unter ``url``
    direkt gefragt (auf dem KI-Rechner selbst); der Roboter setzt hier den
    Weg über ROS zum KI-Rechner ein.
    """
    roh = (weg or frage_stellen)(
        vorbereitung.frage, vorbereitung.bilder_fuer_ki(mosaik), modell, url=url,
        zeitgrenze_s=zeitgrenze_s, optionen=optionen, denken=denken)
    eintrag = {'modell': modell, 'wiederholung': wiederholung}
    eintrag.update(roh.als_dict())
    if roh.fehler is None:
        mit_hinweis = 'tuer_ohne_nummer' in vorbereitung.frage.schema.get('properties', {})
        pruefung = pruefe(roh.text, vorbereitung.frage.angeboten,
                          vorbereitung.frage.waehlbar,
                          getattr(vorbereitung.frage, 'nicht_tuerbreit', ()),
                          anzahl_bilder=len(vorbereitung.auswahl['bilder']),
                          ohne_nummer=mit_hinweis)
        eintrag['pruefung'] = pruefung.als_dict()
        if mit_hinweis:
            # Hinweise „Tür ohne Nummer“ mit dem, was die Vermessung dort sah;
            # sie ändern nichts an Wahl und Nachmessen.
            eintrag['ohne_nummer'] = [e for e in (hinweis_erklaeren(vorbereitung, h)
                                                  for h in pruefung.ohne_nummer) if e]
        eintrag['nachmessen'] = (wahl_nachmessen(pruefung.wahl, vorbereitung.oeffnungen)
                                 if pruefung.gueltig else None)
    if mit_zweitblick and roh.fehler is None:
        # nur nach einer Antwort auf die erste Frage (nicht nach Abbruch oder
        # ohne KI-Rechner noch zweimal warten)
        eintrag['zweitblick'] = zweitblick(vorbereitung, modell, url=url,
                                           zeitgrenze_s=zeitgrenze_s,
                                           optionen=optionen, denken=denken, weg=weg)
    return eintrag

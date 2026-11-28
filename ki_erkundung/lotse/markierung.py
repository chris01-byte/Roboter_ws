"""Nummern ins Foto zeichnen und die Kartenskizze bauen.

Bild-Sprach-Modelle sind unzuverlässig bei Meterangaben, aber gut darin,
zwischen markierten Stellen zu wählen. Deshalb bekommt jede vermessene
Öffnung eine Nummer: im Foto als weiße Scheibe mitten in der Öffnung, etwa
1 m über dem Boden, zwischen zwei senkrechten Linien an ihren Kanten, und an
derselben Stelle in einer Skizze von oben.

Bis 28.11.2026 stand die Scheibe am Boden der Öffnung, gerechnet mit einer
18,94° nach unten geneigten Kamera. Die Kamera sitzt aber waagerecht; dann
liegt der Boden naher Öffnungen unter dem Bild (siehe ``geometrie``).
"""
from __future__ import annotations

import io
import math
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .geometrie import Kamera, standpunkt_nach_kamera
from .kandidaten import Oeffnung

_SCHRIFTEN = (
    'DejaVuSans-Bold.ttf',
    '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
    '/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf',
    'LiberationSans-Bold.ttf',
)


def _schrift(groesse: int):
    for name in _SCHRIFTEN:
        try:
            return ImageFont.truetype(name, groesse)
        except OSError:
            continue
    try:                                  # Pillow ab 10.1: skalierbare Vorgabe
        return ImageFont.load_default(size=groesse)
    except TypeError:
        return None


def _text_bild(text: str, hoehe: int, farbe=(0, 0, 0)) -> Image.Image:
    """Text als freigestelltes Bild der Höhe ``hoehe`` (ohne feste Schriftdatei)."""
    schrift = _schrift(hoehe)
    if schrift is not None:
        kasten = schrift.getbbox(text)
        bild = Image.new('RGBA', (kasten[2] - kasten[0] + 2, kasten[3] - kasten[1] + 2),
                         (0, 0, 0, 0))
        ImageDraw.Draw(bild).text((1 - kasten[0], 1 - kasten[1]), text,
                                  font=schrift, fill=farbe + (255,))
        return bild
    klein = ImageFont.load_default()      # alte Pillow-Fassung: Rasterschrift
    kasten = ImageDraw.Draw(Image.new('RGBA', (1, 1))).textbbox((0, 0), text, font=klein)
    bild = Image.new('RGBA', (kasten[2] + 2, kasten[3] + 2), (0, 0, 0, 0))
    ImageDraw.Draw(bild).text((1, 1), text, font=klein, fill=farbe + (255,))
    faktor = max(1, int(round(hoehe / max(1, kasten[3]))))
    return bild.resize((bild.width * faktor, bild.height * faktor), Image.NEAREST)


def _scheibe(bild: Image.Image, u: float, v: float, nr: int, radius: int) -> None:
    """Weiße Scheibe mit schwarzem Rand und schwarzer Zahl."""
    zeichner = ImageDraw.Draw(bild)
    zeichner.ellipse([u - radius, v - radius, u + radius, v + radius],
                     fill=(255, 255, 255), outline=(0, 0, 0),
                     width=max(2, radius // 6))
    zahl = _text_bild(str(nr), int(radius * 1.25))
    bild.paste(zahl, (int(round(u - zahl.width / 2)), int(round(v - zahl.height / 2))), zahl)


def auseinander(stellen: Sequence[Sequence[float]], abstand: float,
                grenzen: Optional[Tuple[float, float, float, float]] = None,
                runden: int = 200) -> List[Tuple[float, float]]:
    """Stellen so verschieben, dass je zwei mindestens ``abstand`` auseinander liegen.

    In KI-F9, Lauf 2, lagen zwei Nummernscheiben 4 bis 23 Bildpunkte
    auseinander, jede 22 Bildpunkte breit: Die spätere deckte die frühere fast
    ganz zu (Bewertung nach KI-F9, §2). Liegen zwei Stellen gleich, weicht die
    frühere nach links, die spätere nach rechts aus. ``grenzen``: (u0, v0, u1, v1).

    Alle Schübe einer Runde wirken gemeinsam (nicht Paar für Paar), damit eine
    dichte Gruppe ihre Reihenfolge behält; geprüft wird immer der Stand nach
    dem Zurückholen an die Grenzen (Gegenprüfung Schritt 3).
    """
    p = np.array(stellen, dtype=float).reshape(-1, 2)

    def an_die_grenzen(q: np.ndarray) -> np.ndarray:
        if grenzen is not None:
            q[:, 0] = np.clip(q[:, 0], grenzen[0], grenzen[2])
            q[:, 1] = np.clip(q[:, 1], grenzen[1], grenzen[3])
        return q

    p = an_die_grenzen(p)
    for _ in range(runden):
        schub = np.zeros_like(p)
        for i in range(len(p)):
            for j in range(i + 1, len(p)):
                d = p[j] - p[i]
                laenge = float(np.hypot(d[0], d[1]))
                if laenge >= abstand - 1e-6:
                    continue
                richtung = d / laenge if laenge > 1e-6 else np.array([1.0, 0.0])
                s = (abstand - laenge) / 2.0 + 1e-3
                schub[i] -= richtung * s
                schub[j] += richtung * s
        if not schub.any():
            break
        p = an_die_grenzen(p + schub)
    return [(float(u), float(v)) for u, v in p]


def _scheiben(bild: Image.Image, stellen: Sequence[Sequence[float]],
              nummern: Sequence[int], radius: int) -> None:
    """Nummernscheiben, die sich nie verdecken; eine verschobene Scheibe zeigt mit
    einem dünnen Strich auf ihre Stelle."""
    neu = auseinander(stellen, 2.2 * radius,
                      (radius, radius, bild.width - 1 - radius, bild.height - 1 - radius))
    zeichner = ImageDraw.Draw(bild)
    for (u0, v0), (u, v) in zip(stellen, neu):
        if math.hypot(u - u0, v - v0) > 0.5 * radius:
            zeichner.line([u0, v0, u, v], fill=(0, 0, 0), width=max(3, radius // 5))
            zeichner.line([u0, v0, u, v], fill=(255, 255, 255), width=max(1, radius // 10))
    for (u, v), nr in zip(neu, nummern):
        _scheibe(bild, u, v, nr, radius)


def _schild(bild: Image.Image, text: str, hoehe: int) -> None:
    """Bildname oben links (zum Beispiel „B3“), damit die KI Bilder benennen kann."""
    schrift = _text_bild(text, hoehe, farbe=(255, 255, 255))
    rand = max(2, hoehe // 4)
    ImageDraw.Draw(bild).rectangle(
        [0, 0, schrift.width + 2 * rand, schrift.height + 2 * rand], fill=(0, 0, 0))
    bild.paste(schrift, (rand, rand), schrift)


# Höhe der Nummer über dem Boden: mitten in einer Türöffnung. Die waagerechte
# Kamera (1,34 m hoch, senkrecht 38,7° Bildwinkel) sieht diese Höhe ab etwa
# 1 m Abstand; den Boden erst ab etwa 4 m.
MARKE_HOEHE_M = 1.0
# Die Kanten einer Öffnung werden vom Boden bis zu dieser Höhe gezeichnet
# (etwa der Türsturz); was außerhalb des Bildes liegt, fällt weg.
KANTE_OBEN_M = 2.0


def _kante(pfosten: Sequence[float], gier_rad: float, boden_kamera: np.ndarray,
           kamera: Kamera) -> Optional[List[List[float]]]:
    """Die senkrechte Kante an einem Pfosten als Linienzug im Bild (oder ``None``)."""
    hoehen = np.linspace(0.0, KANTE_OBEN_M, 21)
    punkte = np.column_stack([np.full_like(hoehen, float(pfosten[0])),
                              np.full_like(hoehen, float(pfosten[1])), hoehen])
    im_kamerarahmen = standpunkt_nach_kamera(punkte, gier_rad, boden_kamera)
    uv, vorn = kamera.projiziere(im_kamerarahmen)
    if int(vorn.sum()) >= 2:
        return [[float(a), float(b)] for a, b in uv[vorn]]
    ideal, davor = kamera.projiziere_ideal(im_kamerarahmen[[0, -1]])
    if not davor.all():
        return None
    return [[float(a), float(b)] for a, b in ideal]


def marken_fuer_bild(oeffnungen: Sequence[Oeffnung], gier_rad: float,
                     boden_kamera: np.ndarray, kamera: Kamera,
                     rand_px: int = 12) -> List[dict]:
    """Wo die Nummern in einem Foto stehen, das bei ``gier_rad`` entstand.

    Eine Öffnung zählt als „im Bild“, wenn ihre Mitte in ``MARKE_HOEHE_M``
    Höhe waagerecht im Bild liegt. Liegt diese Stelle unterhalb des Bildes
    (die Öffnung ist näher als etwa 1 m vor der Kamera), wird die Nummer an
    den unteren Bildrand gesetzt und als ``am_rand`` vermerkt. ``kanten_uv``: die beiden
    senkrechten Kanten als Linienzüge (je ``None``, wenn nicht abzubilden).
    """
    marken = []
    for o in oeffnungen:
        # Verdeckt ein Türblatt die Mitte, steht die Nummer über dem sichtbaren
        # Stück der Schwelle.
        stelle = o.marke_oder_mitte
        punkt = np.array([[stelle[0], stelle[1], MARKE_HOEHE_M]])
        im_kamerarahmen = standpunkt_nach_kamera(punkt, gier_rad, boden_kamera)
        uv, vorn = kamera.projiziere(im_kamerarahmen)
        u, v = float(uv[0, 0]), float(uv[0, 1])
        if not vorn[0]:
            # Außerhalb des Bildkegels: Liegt die Stelle nur unterhalb des
            # Bildes (sehr nahe Öffnung), zählt die Spalte der idealen Abbildung.
            ideal, davor = kamera.projiziere_ideal(im_kamerarahmen)
            u, v = float(ideal[0, 0]), float(ideal[0, 1])
            if not davor[0] or v <= kamera.hoehe - 1:
                continue
        if not (rand_px <= u <= kamera.breite - 1 - rand_px):
            continue
        # Nur, wenn die Stelle wirklich unter dem Bild liegt; die Scheibe wird
        # trotzdem mit ``rand_px`` Abstand zum Rand gezeichnet (Gegenprüfung
        # 28.11.2026: vorher galt schon 12 Bildpunkte vor dem Rand „am Rand“).
        am_rand = v > kamera.hoehe - 1
        marken.append({
            'nr': o.nr, 'u': u,
            'v': min(max(v, rand_px), kamera.hoehe - 1 - rand_px),
            'am_rand': bool(am_rand),
            'kanten_uv': [_kante(p, gier_rad, boden_kamera, kamera) for p in o.pfosten],
        })
    return marken


def markiere(bild_bytes: bytes, marken: Sequence[dict],
             schild: Optional[str] = None) -> Image.Image:
    """Ein Foto mit Nummern und Bildname versehen."""
    bild = Image.open(io.BytesIO(bild_bytes)).convert('RGB')
    radius = max(11, bild.width // 32)
    zeichner = ImageDraw.Draw(bild)
    for marke in marken:
        for kante in marke.get('kanten_uv') or []:
            if not kante or len(kante) < 2:
                continue
            zug = [wert for punkt in kante for wert in punkt]
            zeichner.line(zug, fill=(0, 0, 0), width=max(5, radius // 3))
            zeichner.line(zug, fill=(255, 255, 255), width=max(2, radius // 6))
    _scheiben(bild, [(m['u'], max(min(m['v'], bild.height - 1 - radius), radius))
                     for m in marken], [m['nr'] for m in marken], radius)
    if schild:
        _schild(bild, schild, max(14, bild.height // 14))
    return bild


def skizze(winkel_rad, entfernung_m, oeffnungen: Sequence[Oeffnung],
           bildrichtungen_rad: Sequence[float], groesse: int = 640,
           reichweite_m: Optional[float] = None,
           ursprung: Sequence[float] = (0.0, 0.0)) -> Image.Image:
    """Kartenskizze von oben: Roboter in der Mitte, Blick von Bild 1 nach oben.

    ``ursprung``: Punkt im Standpunktrahmen, von dem aus das Profil
    gemessen ist (im Stand der Ort des LiDAR).

    Ohne Angabe richtet sich der Ausschnitt nach dem Raum (zwischen 2,5 und
    6 m Halbmesser), damit ein kleines Zimmer das Blatt füllt.
    """
    bild = Image.new('RGB', (groesse, groesse), (255, 255, 255))
    zeichner = ImageDraw.Draw(bild)
    mitte = groesse / 2.0
    rand = groesse * 0.09
    if reichweite_m is None:
        gemessen = np.asarray(entfernung_m, dtype=float)
        gemessen = gemessen[np.isfinite(gemessen)]
        weit = float(np.percentile(gemessen, 97)) if gemessen.size else 4.0
        for o in oeffnungen:
            weit = max(weit, o.entfernung_m + 0.5 * o.breite_m)
        reichweite_m = min(6.0, max(2.5, 1.15 * weit))
    massstab = (mitte - rand) / reichweite_m

    def px(x: float, y: float):
        return (mitte - y * massstab, mitte - x * massstab)

    for meter in range(1, int(math.ceil(reichweite_m)) + 1):   # Entfernungsringe
        r = meter * massstab
        zeichner.ellipse([mitte - r, mitte - r, mitte + r, mitte + r],
                         outline=(215, 215, 215))
    w = np.asarray(winkel_rad, dtype=float)
    r = np.asarray(entfernung_m, dtype=float)
    ok = np.isfinite(r) & (r <= reichweite_m)
    dick = max(1, groesse // 320)
    for x, y in zip(ursprung[0] + r[ok] * np.cos(w[ok]),
                    ursprung[1] + r[ok] * np.sin(w[ok])):
        u, v = px(x, y)
        zeichner.rectangle([u - dick, v - dick, u + dick, v + dick], fill=(0, 0, 0))
    aussen = mitte - rand * 0.45
    for j, richtung in enumerate(bildrichtungen_rad):       # Blickrichtungen
        x, y = math.cos(richtung), math.sin(richtung)
        u, v = mitte - y * aussen, mitte - x * aussen
        name = _text_bild(f'B{j + 1}', max(11, groesse // 36), farbe=(90, 90, 90))
        bild.paste(name, (int(u - name.width / 2), int(v - name.height / 2)), name)
    spitze, links, rechts = px(0.35, 0.0), px(-0.2, 0.2), px(-0.2, -0.2)
    zeichner.polygon([spitze, links, rechts], fill=(120, 120, 120), outline=(0, 0, 0))
    radius = max(11, groesse // 34)
    for o in oeffnungen:
        zeichner.line([px(*o.pfosten[0]), px(*o.pfosten[1])], fill=(0, 0, 0),
                      width=max(3, groesse // 160))
    _scheiben(bild, [px(*o.marke_oder_mitte) for o in oeffnungen],
              [o.nr for o in oeffnungen], radius)
    return bild


def als_jpeg(bild: Image.Image, guete: int = 88) -> bytes:
    puffer = io.BytesIO()
    bild.convert('RGB').save(puffer, format='JPEG', quality=guete)
    return puffer.getvalue()


def uebersicht(bilder: Sequence[Image.Image], skizze_bild: Image.Image,
               spalten: int = 3, min_feldbreite: int = 640) -> Image.Image:
    """Alle Fotos und die Skizze auf einem Blatt (für den Menschen).

    Kleine Fotos werden ganzzahlig vergrößert, bis ein Feld mindestens
    ``min_feldbreite`` breit ist: Die Kamera lieferte am 21.11.2026 Bilder
    von 320 × 180, auf dem Blatt war damit kaum etwas zu erkennen.
    """
    if not bilder:
        return skizze_bild.copy()
    faktor = max(1, math.ceil(min_feldbreite / bilder[0].width))
    if faktor > 1:
        bilder = [b.resize((b.width * faktor, b.height * faktor), Image.BICUBIC)
                  for b in bilder]
    breite, hoehe = bilder[0].size
    felder = list(bilder) + [skizze_bild.resize(
        (int(skizze_bild.width * hoehe / skizze_bild.height), hoehe), Image.BILINEAR)]
    spalten = min(spalten, len(felder))
    zeilen = math.ceil(len(felder) / spalten)
    blatt = Image.new('RGB', (spalten * breite, zeilen * hoehe), (255, 255, 255))
    for i, feld in enumerate(felder):
        x = (i % spalten) * breite + (breite - feld.width) // 2
        blatt.paste(feld, (x, (i // spalten) * hoehe))
    return blatt


def sichtbar_in(marken_je_bild: Dict[int, Sequence[dict]]) -> Dict[int, List[int]]:
    """Je Nummer die Bilder, in denen sie eingezeichnet ist."""
    ergebnis: Dict[int, List[int]] = {}
    for bild_nr in sorted(marken_je_bild):
        for marke in marken_je_bild[bild_nr]:
            ergebnis.setdefault(int(marke['nr']), []).append(int(bild_nr))
    return ergebnis

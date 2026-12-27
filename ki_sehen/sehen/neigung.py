"""Neigung der Mastkamera aus der Bodenebene im Tiefenbild (Stufe S-2).

Wie am 27.07.2026 (oak.launch.py, CAM_PITCH): Amadeus steht auf ebenem
Boden. Aus dem unteren Teil des Tiefenbilds wird die Bodenebene gesucht; ihre
Lage zur Kamera ergibt Neigung, Rollwinkel und Kamerahöhe.

Der Raum muss nicht leer sein. Als Boden gilt eine ungefähr waagerechte Ebene,
die so tief unter der Kamera liegt, wie es das Maßband sagt, unter der nichts
mehr liegt und von der ein genügend großes Stück zu sehen ist. Wie viel daneben
an Möbeln im Bild steht, zählt nicht (27.12.2026: Die frühere Regel „mindestens
die Hälfte der Punkte“ scheiterte in einem normalen Raum an 42 %).

Aus derselben Messung folgt der Maßstab der Tiefe: Liegt der Boden laut Kamera
3,6 % tiefer als laut Maßband, misst sie alle Entfernungen 3,6 % zu weit. So war
es am 27.12.2026, und so weit lagen auch die Tassen daneben. Die Neigung hängt
vom Maßstab nicht ab.

Kamerakoordinaten (optischer Rahmen): x nach rechts, y nach unten, z nach
vorn. Ist die Kamera um θ nach unten geneigt, zeigt „oben“ in diesen
Koordinaten nach (0, −cos θ, −sin θ). Daraus θ = atan2(−n_z, −n_y) für die
nach oben zeigende Bodennormale n; ein Rollen φ um die Blickachse kippt n
zusätzlich zur Seite (``neigung_aus_ebene``).

Braucht numpy. Bilder verlassen den Rechner nicht; heraus kommen nur Zahlen.
"""
from __future__ import annotations

import math
from typing import List, Optional, Sequence, Tuple

KAMERAHOEHE_M = 1.34         # oak.launch.py: 1,25 m über base_link + 0,09 m
CAM_PITCH_EINGETRAGEN = 0.3306   # oak.launch.py (18,94°)
TOLERANZ_M = 0.02            # Abstand eines Bodenpunkts zur Ebene
MIN_NY = 0.5                 # cos 60°: steiler geneigte Ebenen sind kein Boden
MAX_ROLL_GRAD = 15.0         # stärker verkippte Ebenen sind kein Boden
HOEHE_SPANNE_M = 0.10        # so weit darf der Boden vom Maßband abweichen
DARUNTER_M = 0.05            # Punkte so weit unter der Ebene sprechen gegen den Boden
MAX_DARUNTER = 0.2           # … höchstens so viele je Bodenpunkt (Spiegelungen, Rauschen)
MIN_ANTEIL = 0.25            # Anteil der Bodenpunkte im unteren Bildteil (720 erfundene Zimmer:
                             # Neigung und Rollwinkel höchstens 0,9° daneben, bei 0,15 bis 5°)
MIN_WEITE_M = 0.8            # so viel Boden muss zu sehen sein, nach vorn …
MIN_BREITE_M = 0.6           # … und quer dazu


def punkte_aus_tiefe(tiefe, k: Sequence[float], schritt: int = 4, zeilen_ab: float = 0.5,
                     z_min: float = 0.4, z_max: float = 4.5, skala: float = 0.001):
    """3D-Punkte (N×3, Meter, optischer Rahmen) aus dem unteren Bildteil."""
    import numpy as np

    fx, fy, cx, cy = k[0], k[4], k[2], k[5]
    hoehe, breite = tiefe.shape[:2]
    v0 = int(hoehe * zeilen_ab)
    vs, us = np.mgrid[v0:hoehe:schritt, 0:breite:schritt]
    z = tiefe[v0:hoehe:schritt, 0:breite:schritt].astype(float) * skala
    gueltig = np.isfinite(z) & (z >= z_min) & (z <= z_max)
    z, us, vs = z[gueltig], us[gueltig], vs[gueltig]
    return np.column_stack(((us - cx) * z / fx, (vs - cy) * z / fy, z))


def ebene_ransac(punkte, versuche: int = 1500, toleranz: float = TOLERANZ_M, kern: int = 1,
                 min_ny: float = MIN_NY, hoehe: Optional[Tuple[float, float]] = None):
    """Ebene n·p + d = 0 mit |n| = 1 durch die meisten Punkte, danach mit
    allen Inliern ausgeglichen. Rückgabe (n, d, Inlier-Maske) oder None.

    Nur ungefähr waagerechte Ebenen zählen (|n_y| ≥ ``min_ny``, Rollwinkel bis
    ``MAX_ROLL_GRAD``): Bei einer Neigung bis 60° zeigt die Bodennormale deutlich
    entlang der Bild-y-Achse, eine Wand dagegen nicht. Mit ``hoehe`` (von, bis)
    wird der Boden gesucht: Die Ebene muss so weit unter der Kamera liegen, und
    Punkte darunter zählen gegen sie. Sonst gewinnt in vollen Zimmern manchmal
    eine schiefe Ebene durch Möbel und Boden."""
    import numpy as np

    if len(punkte) < 50:
        return None

    def erlaubt(n, d):
        gut = (np.abs(n[:, 1]) >= min_ny) & (
            np.abs(n[:, 0]) <= math.tan(math.radians(MAX_ROLL_GRAD)) * np.abs(n[:, 1]))
        return gut if hoehe is None else gut & (np.abs(d) >= hoehe[0]) & (np.abs(d) <= hoehe[1])

    ecken = punkte[np.random.default_rng(kern).integers(0, len(punkte), size=(versuche, 3))]
    n = np.cross(ecken[:, 1] - ecken[:, 0], ecken[:, 2] - ecken[:, 0])
    laenge = np.linalg.norm(n, axis=1)
    ecken, n = ecken[laenge > 1e-9], n[laenge > 1e-9] / laenge[laenge > 1e-9, None]
    d = -np.einsum('ij,ij->i', n, ecken[:, 0])
    gut = erlaubt(n, d)
    n, d = n[gut], d[gut]
    if not len(n):
        return None
    oben = -np.sign(n[:, 1])                    # Normale zur Kamera hin ausrichten (y zeigt nach unten)
    n, d = n * oben[:, None], d * oben
    wertung = []
    for i in range(0, len(n), 200):
        abstand = punkte @ n[i:i + 200].T + d[i:i + 200]
        punkte_darauf = (np.abs(abstand) < toleranz).sum(axis=0)
        wertung.append(punkte_darauf if hoehe is None else punkte_darauf - (abstand < -DARUNTER_M).sum(axis=0))
    beste = int(np.concatenate(wertung).argmax())
    n, d = n[beste], float(d[beste])
    for _ in range(3):
        inlier = np.abs(punkte @ n + d) < toleranz
        if inlier.sum() < 3:
            return None
        mitte = punkte[inlier].mean(axis=0)
        n = np.linalg.svd(punkte[inlier] - mitte, full_matrices=False)[2][-1]
        d = -float(n @ mitte)
    if not erlaubt(n[None, :], np.array([d]))[0]:
        return None
    return n, d, np.abs(punkte @ n + d) < toleranz


def ausdehnung(punkte, n) -> Tuple[float, float]:
    """Wie weit nach vorn und wie breit die Punkte auf der Ebene liegen (m).

    Ohne die äußersten 5 % je Seite, damit einzelne Ausreißer nicht zählen."""
    import numpy as np

    vorn = np.array([0.0, 0.0, 1.0]) - n[2] * n
    vorn = vorn / np.linalg.norm(vorn)

    def spanne(richtung):
        unten, oben = np.percentile(punkte @ richtung, (5, 95))
        return float(oben - unten)
    return spanne(vorn), spanne(np.cross(n, vorn))


def neigung_aus_ebene(n, d) -> Tuple[float, float, float]:
    """(Neigung nach unten in rad, Rollwinkel in rad, Kamerahöhe in m)."""
    nx, ny, nz = (float(v) for v in n)
    if ny > 0:                                  # Normale nach oben ausrichten
        nx, ny, nz, d = -nx, -ny, -nz, -d
    # Wie in der URDF erst die Neigung, dann das Rollen um die Blickachse:
    # n = (cos θ · sin φ, −cos θ · cos φ, −sin θ).
    neigung = math.atan2(-nz, math.hypot(nx, ny))
    roll = math.atan2(nx, -ny)
    return neigung, roll, abs(d)


def ein_bild(tiefe, k: Sequence[float], kamerahoehe: float = KAMERAHOEHE_M, **zusatz) -> Optional[dict]:
    """Bodenebene eines Tiefenbilds.

    ``klar`` ist wahr, wenn genug Boden zu sehen war, in der Höhe, die das
    Maßband sagt. Sonst sagt das Ergebnis, woran es lag: Es ist der zu knappe
    Boden oder, wenn eine andere waagerechte Fläche weit überwiegt, diese. Ganz
    ohne waagerechte Fläche: None."""
    punkte = punkte_aus_tiefe(tiefe, k, **zusatz)

    def als_daten(ergebnis, klar):
        n, d, inlier = ergebnis
        neigung, roll, hoehe = neigung_aus_ebene(n, d)
        weite, breite = ausdehnung(punkte[inlier], n)
        nach_oben = -1.0 if n[1] > 0 else 1.0
        darunter = int(((punkte @ n + d) * nach_oben < -DARUNTER_M).sum())
        genug = (inlier.mean() >= MIN_ANTEIL and weite >= MIN_WEITE_M and breite >= MIN_BREITE_M
                 and darunter <= MAX_DARUNTER * inlier.sum())
        return {'neigung': neigung, 'roll': roll, 'hoehe': hoehe, 'anteil': float(inlier.mean()),
                'punkte': int(len(punkte)), 'weite': weite, 'breite': breite,
                'darunter': darunter / max(int(inlier.sum()), 1), 'klar': bool(klar and genug)}

    boden = ebene_ransac(punkte, hoehe=(kamerahoehe - HOEHE_SPANNE_M, kamerahoehe + HOEHE_SPANNE_M))
    boden = None if boden is None else als_daten(boden, True)
    if boden is not None and boden['klar']:
        return boden
    groesste = ebene_ransac(punkte)
    groesste = None if groesste is None else als_daten(groesste, False)
    if boden is not None and (groesste is None or boden['anteil'] >= 0.5 * groesste['anteil']):
        return boden
    return groesste


def zusammenfassen(einzelne: List[Optional[dict]]) -> dict:
    """Median über die Bilder, in denen der Boden klar zu sehen war."""
    import statistics

    def mitte(bilder, feld):
        return statistics.median(e[feld] for e in bilder)

    gute = [e for e in einzelne if e is not None and e['klar']]
    if not gute:
        z = {'bilder': len(einzelne), 'gute': 0}
        rest = [e for e in einzelne if e is not None]
        if rest:
            z.update({'flaeche_' + feld: mitte(rest, feld)
                      for feld in ('hoehe', 'anteil', 'weite', 'breite', 'darunter')})
            z['flaeche_neigung_grad'] = math.degrees(mitte(rest, 'neigung'))
        return z
    neigung, roll = mitte(gute, 'neigung'), mitte(gute, 'roll')
    return {
        'bilder': len(einzelne), 'gute': len(gute),
        'neigung_rad': neigung, 'neigung_grad': math.degrees(neigung),
        'streuung_grad': (max(math.degrees(e['neigung']) for e in gute)
                          - min(math.degrees(e['neigung']) for e in gute)),
        'roll_grad': math.degrees(roll),
        'hoehe_m': mitte(gute, 'hoehe'), 'anteil': mitte(gute, 'anteil'),
        'weite_m': mitte(gute, 'weite'), 'breite_m': mitte(gute, 'breite'),
        # Startangaben der Kamera. Die URDF des Treibers dreht das Rollen um die
        # Blickachse andersherum als ``neigung_aus_ebene`` (dort x nach rechts).
        'cam_pitch': neigung, 'cam_roll': -roll,
    }


def tiefe_massstab(z: dict, kamerahoehe: float = KAMERAHOEHE_M) -> float:
    """Damit ist jede Tiefe malzunehmen, damit der Boden so tief liegt wie laut Maßband."""
    return kamerahoehe / z['hoehe_m']


def _ohne_boden(z: dict, kamerahoehe: float, de) -> str:
    text = f'Kein Boden erkannt (0 von {z.get("bilder", 0)} Bildern).'
    if 'flaeche_hoehe' not in z:
        return text + ' Im unteren Bildteil ist gar keine waagerechte Fläche. Steht etwas dicht vor der Kamera?'
    text += (f' Gefunden: eine waagerechte Fläche {de(z["flaeche_hoehe"])} m unter der Kamera (Maßband '
             f'{de(kamerahoehe)} m), {de(z["flaeche_anteil"] * 100, 0)} % der Punkte, '
             f'{de(z["flaeche_weite"], 1)} m weit und {de(z["flaeche_breite"], 1)} m breit, '
             f'Neigung {de(z["flaeche_neigung_grad"], 1)}°.\n')
    if abs(z['flaeche_hoehe'] - kamerahoehe) > HOEHE_SPANNE_M:
        return text + ('Die Höhe passt nicht zum Maßband. Entweder ist das ein Möbel und kaum Boden zu sehen, '
                       'oder die Kenndaten der Kamera gehören nicht zum Tiefenbild.')
    if z['flaeche_darunter'] > MAX_DARUNTER:
        return text + (f'Die Höhe passt, aber viele Punkte liegen noch tiefer ({de(z["flaeche_darunter"] * 100, 0)} je 100 '
                       'Bodenpunkte). Spiegelt der Boden, oder ist da eine Stufe? Andere Stelle versuchen.')
    return text + (f'Das ist wohl der Boden, aber zu wenig davon. Nötig sind {de(MIN_WEITE_M, 1)} m nach vorn, '
                   f'{de(MIN_BREITE_M, 1)} m quer und {de(MIN_ANTEIL * 100, 0)} % der Punkte.')


def bericht(z: dict, kamerahoehe: float = KAMERAHOEHE_M,
            eingetragen: float = CAM_PITCH_EINGETRAGEN) -> str:
    def de(x, n=2):
        return f'{x:.{n}f}'.replace('.', ',')

    if not z.get('gute'):
        return _ohne_boden(z, kamerahoehe, de)
    massstab = tiefe_massstab(z, kamerahoehe)
    zuviel = 100 * (1 / massstab - 1)
    zeilen = [
        f'Neigung: {de(z["neigung_grad"])}° nach unten ({z["neigung_rad"]:.4f} rad), '
        f'Streuung über {z["gute"]} Bilder {de(z["streuung_grad"])}°',
        f'Eingetragen sind {de(math.degrees(eingetragen))}° ({eingetragen:.4f} rad); '
        f'Unterschied {de(z["neigung_grad"] - math.degrees(eingetragen))}°',
        f'Rollwinkel: {de(z["roll_grad"])}°',
        f'Kamerahöhe über dem Boden: {de(z["hoehe_m"], 3)} m (Maßband {de(kamerahoehe, 2)} m)',
        f'Maßstab der Tiefe: {de(massstab, 3)} (die Kamera misst {de(abs(zuviel), 1)} % zu '
        f'{"weit" if zuviel >= 0 else "nah"}; 1 cm am Maßband macht 0,7 % aus)',
        f'Boden zu sehen: {de(z["weite_m"], 1)} m weit und {de(z["breite_m"], 1)} m breit, '
        f'{de(z["anteil"] * 100, 0)} % der Punkte im unteren Bildteil',
        f'Kamera für S-2 so starten: cam_pitch:={z["cam_pitch"]:.4f} cam_roll:={z["cam_roll"]:.4f}',
        f'Sucher für S-2 so starten: -p depth_scale:={massstab / 1000:.6f}',
    ]
    if abs(z['roll_grad']) > 5.0:
        zeilen.append('Achtung: Die Kamera ist seitlich stark verkippt (mehr als 5°). Halterung prüfen.')
    if abs(z['hoehe_m'] - kamerahoehe) > 0.05:
        zeilen.append('Achtung: Die gemessene Höhe weicht mehr als 5 cm vom Maßband ab. '
                      'Kamerahöhe nachmessen.')
    if z['streuung_grad'] > 1.0:
        zeilen.append('Achtung: Die Neigung schwankt um mehr als 1° zwischen den Bildern.')
    if z['gute'] < z['bilder'] / 2:
        zeilen.append('Achtung: In weniger als der Hälfte der Bilder war der Boden klar zu sehen.')
    return '\n'.join(zeilen)

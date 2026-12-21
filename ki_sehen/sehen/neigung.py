"""Neigung der Mastkamera aus der Bodenebene im Tiefenbild (Stufe S-2).

Wie am 27.07.2026 (oak.launch.py, CAM_PITCH): Amadeus steht auf ebenem
Boden, vor ihm ist der Boden frei. Aus dem unteren Teil des Tiefenbilds
wird eine Ebene gesucht; ihre Lage zur Kamera ergibt Neigung, Rollwinkel und
Kamerahöhe.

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


def punkte_aus_tiefe(tiefe, k: Sequence[float], schritt: int = 4, zeilen_ab: float = 0.5,
                     z_min: float = 0.4, z_max: float = 6.0, skala: float = 0.001):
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


def ebene_ransac(punkte, versuche: int = 300, toleranz: float = TOLERANZ_M, kern: int = 1,
                 min_ny: float = MIN_NY):
    """Ebene n·p + d = 0 mit |n| = 1 durch die meisten Punkte, danach mit
    allen Inliern ausgeglichen. Rückgabe (n, d, Inlier-Maske) oder None.

    Nur ungefähr waagerechte Ebenen zählen (|n_y| ≥ ``min_ny``): Bei einer
    Neigung bis 60° zeigt die Bodennormale deutlich entlang der Bild-y-Achse,
    eine Wand dagegen nicht."""
    import numpy as np

    if len(punkte) < 50:
        return None
    zufall = np.random.default_rng(kern)
    beste = None
    for _ in range(versuche):
        a, b, c = punkte[zufall.choice(len(punkte), 3, replace=False)]
        n = np.cross(b - a, c - a)
        laenge = np.linalg.norm(n)
        if laenge < 1e-9:
            continue
        n = n / laenge
        if abs(n[1]) < min_ny:
            continue
        d = -float(n @ a)
        inlier = np.abs(punkte @ n + d) < toleranz
        if beste is None or inlier.sum() > beste.sum():
            beste = inlier
    if beste is None or beste.sum() < 3:
        return None
    auswahl = punkte[beste]
    mitte = auswahl.mean(axis=0)
    _, _, vt = np.linalg.svd(auswahl - mitte)
    n = vt[-1]
    if abs(n[1]) < min_ny:
        return None
    d = -float(n @ mitte)
    inlier = np.abs(punkte @ n + d) < toleranz
    return n, d, inlier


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


def ein_bild(tiefe, k: Sequence[float], **zusatz) -> Optional[dict]:
    punkte = punkte_aus_tiefe(tiefe, k, **zusatz)
    ergebnis = ebene_ransac(punkte)
    if ergebnis is None:
        return None
    n, d, inlier = ergebnis
    neigung, roll, hoehe = neigung_aus_ebene(n, d)
    return {'neigung': neigung, 'roll': roll, 'hoehe': hoehe,
            'anteil': float(inlier.mean()), 'punkte': int(len(punkte))}


def zusammenfassen(einzelne: List[Optional[dict]], mindestanteil: float = 0.5) -> dict:
    """Median über die Bilder, in denen der Boden klar zu sehen war."""
    import statistics

    gute = [e for e in einzelne if e is not None and e['anteil'] >= mindestanteil]
    if not gute:
        return {'bilder': len(einzelne), 'gute': 0}
    neigung = statistics.median(e['neigung'] for e in gute)
    return {
        'bilder': len(einzelne), 'gute': len(gute),
        'neigung_rad': neigung, 'neigung_grad': math.degrees(neigung),
        'streuung_grad': (max(math.degrees(e['neigung']) for e in gute)
                          - min(math.degrees(e['neigung']) for e in gute)),
        'roll_grad': math.degrees(statistics.median(e['roll'] for e in gute)),
        'hoehe_m': statistics.median(e['hoehe'] for e in gute),
        'anteil': statistics.median(e['anteil'] for e in gute),
    }


def bericht(z: dict, kamerahoehe: float = KAMERAHOEHE_M,
            eingetragen: float = CAM_PITCH_EINGETRAGEN) -> str:
    def de(x, n=2):
        return f'{x:.{n}f}'.replace('.', ',')

    if not z.get('gute'):
        return (f'Kein Boden erkannt (0 von {z.get("bilder", 0)} Bildern). Steht vor Amadeus 1,5 bis 3 m '
                'freier, ebener Boden im Bild? Teppichkanten und Gegenstände stören.')
    zeilen = [
        f'Neigung: {de(z["neigung_grad"])}° nach unten ({z["neigung_rad"]:.4f} rad), '
        f'Streuung über {z["gute"]} Bilder {de(z["streuung_grad"])}°',
        f'Eingetragen sind {de(math.degrees(eingetragen))}° ({eingetragen:.4f} rad); '
        f'Unterschied {de(z["neigung_grad"] - math.degrees(eingetragen))}°',
        f'Rollwinkel: {de(z["roll_grad"])}°',
        f'Kamerahöhe über dem Boden: {de(z["hoehe_m"], 3)} m (eingetragen {de(kamerahoehe, 2)} m)',
        f'Bodenpunkte im unteren Bildteil: {de(z["anteil"] * 100, 0)} %',
        f'Kamera für S-2 so starten: cam_pitch:={z["neigung_rad"]:.4f}',
    ]
    if abs(z['roll_grad']) > 1.5:
        zeilen.append('Achtung: Die Kamera ist seitlich verkippt (mehr als 1,5°). Halterung prüfen.')
    if abs(z['hoehe_m'] - kamerahoehe) > 0.03:
        zeilen.append('Achtung: Die gemessene Höhe weicht mehr als 3 cm von der eingetragenen ab. '
                      'Ist der Boden eben und frei?')
    if z['streuung_grad'] > 1.0:
        zeilen.append('Achtung: Die Neigung schwankt um mehr als 1° zwischen den Bildern.')
    if z['gute'] < z['bilder'] / 2:
        zeilen.append('Achtung: In weniger als der Hälfte der Bilder war der Boden klar zu sehen.')
    return '\n'.join(zeilen)

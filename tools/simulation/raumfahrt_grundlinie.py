#!/usr/bin/env python3
"""„Aus bleibt wie heute“ prüfen: Grundlinie des Bestands und Befehlsprofil (ohne ROS).

Entwurf „Simulation der Raumfahrt anpassen“, Abschnitt 3.13. Zwei Bezüge,
gegen die jeder Umbau der Simulation mit allen neuen Schaltern auf „aus“
verglichen wird:

1. Grundlinie des Bestands (geschlossene Läufe). Der Integrator lässt das
   heutige Manifest mehrfach laufen (``raumfahrt_sim.py --alle``) und legt
   die Ergebnisse mit ``ablegen`` als ``raumfahrt_grundlinie/bestand_<HEAD>.json``
   ab: je Szenario die beobachteten Werte jedes Kriteriums und jeder
   Vorbedingung, je Kennzahl (``raumfahrt_sim.kennzahlen``) kleinster und
   größter Wert. Alle Läufe einer Grundlinie haben denselben Stand; verschiedene
   git HEADs nur, wenn sich src/, tools/kartierung und tools/simulation darin
   nicht unterscheiden. ``vergleichen`` prüft spätere Läufe: jedes Kriterium wie in
   der Grundlinie, jede Kennzahl in deren Spanne plus 20 % der Spanne;
   sonst wird berichtet (Rückgabe 1), nicht nachgestellt. Ein Lauf eines Szenarios
   mit ``grundlinie_wie`` (seit der Nachbesserung zu Wiederfinden beobachten: dieselbe
   Fahrt mit einem Schalter) wird mit dem genannten Szenario der Grundlinie
   verglichen; Kriterien, Vorbedingungen und Kennzahlen, die nur der Lauf hat (die
   des Schalters), stehen dann unter ``zusaetzlich`` und sind keine Abweichung;
   was er mit Absicht nicht hat (ENTFAELLT_MIT_SCHALTER: der Abzug des Produkts gilt nur
   für „aus“), steht unter ``entfaellt``.

2. Befehlsprofil (deterministisch, ohne Läufe). Die 585 Befehle, die Nav2 in
   ``gleicher_raum`` an die Anlage sandte
   (``raumfahrt_nav2_befehle_gleicher_raum.json``), laufen mit festem Schritt
   (0,01 s, Takt der Anlage, Befehlswächter 0,25 s wie die Anlage) durch die
   Welt des Szenarios, die veröffentlichte Odometrie und den Laser (jeder
   zehnte Schritt, Saat 7 wie ``sensor.rauschen_saat``). Die Werte wurden vor
   dem Umbau aus dem unveränderten Stand gerechnet
   (``raumfahrt_grundlinie/befehlsprofil_referenz.npz``) und werden nach jedem
   Commit auf 1e-9 verglichen (test_raumfahrt_sim.py,
   test_aus_unveraendert_befehlsprofil).

   Gespeichert sind je Schritt Zeit, wahre Lage, Geschwindigkeit, Weg,
   Gehäuseabstand und die Odometrie (x, y, Gier, v, w), je Scan ein
   Fingerabdruck (Zahl der endlichen, NaN- und inf-Strahlen, Summe, Summe
   der Quadrate, Summe mit Strahlindex gewichtet, kleinster und größter
   Wert; Summen exakt gerundet mit math.fsum) und drei Scans vollständig
   (erster, mittlerer, letzter). Alle 293 Scans vollständig wären etwa 5 MB.
   Die Toleranz des Fingerabdrucks ist die auf ihn fortgepflanzte Toleranz
   von 1e-9 je Strahl. Gerechnet wird mit dem Schreibtakt der Referenz (0,05 s,
   PROFIL_SCHREIBTAKT_S), nicht mit dem der Fahrten (0,07 s seit K-7).

3. Abzug des Produkts bei „aus“ (seit S4, Entwurf 3.13). Ein Lauf von
   ``gleicher_raum`` mit ``raumfahrt_sim.py --abzug`` schreibt nach „bereit“
   ``produkt_abzug.json`` (alle Knoten, je Knoten alle Parameter, alle Themen
   mit Sendern und Empfängern, Prüfsumme der Bäume; was am Lauf hängt, steht
   ersetzt oder weggelassen in einer festen Ausnahmeliste,
   raumfahrt_messgroessen.ABZUG_AUSNAHMEN). ``abzug-ablegen`` legt ihn als
   ``raumfahrt_grundlinie/produkt_abzug_aus.json`` ab (überschreibt nie). Jeder
   Lauf mit dem Szenarioschlüssel ``schalter`` und allen Schaltern auf Vorgabe
   vergleicht damit (Vorbedingung ``produkt_wie_abzug``).

Aufruf:
    python3.12 tools/simulation/raumfahrt_grundlinie.py ablegen --laeufe DIR [DIR ...]
    python3.12 tools/simulation/raumfahrt_grundlinie.py vergleichen \
        --grundlinie raumfahrt_grundlinie/bestand_<HEAD>.json --laeufe DIR [DIR ...]
    python3.12 tools/simulation/raumfahrt_grundlinie.py befehlsprofil
    python3.12 tools/simulation/raumfahrt_grundlinie.py abzug-ablegen --lauf DIR
``--laeufe`` nimmt Laufordner (mit ``ergebnis.json``) oder Ausgabeordner von
``--alle`` (je Szenario ein Unterordner). Rückgabe: 0 wie Grundlinie bzw.
Referenz, 1 Abweichung (berichtet), 3 Aufruf oder Daten falsch.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import subprocess
import sys
from collections import Counter
from pathlib import Path

import numpy as np

HIER = Path(__file__).resolve().parent
REPO = HIER.parents[1]
GRUNDLINIE_ORDNER = HIER / 'raumfahrt_grundlinie'
BEFEHLSPROFIL = HIER / 'raumfahrt_nav2_befehle_gleicher_raum.json'
BEFEHLSPROFIL_REFERENZ = GRUNDLINIE_ORDNER / 'befehlsprofil_referenz.npz'
# Befehlsprofil: Szenario, aus dem die Befehle stammen (Start und Welt), fester
# Schritt wie der 100-Hz-Takt der Anlage, Scan jeden zehnten Schritt (10 Hz wie
# sensor.laser_hz), Saat wie sensor.rauschen_saat des Manifests
PROFIL_SZENARIO = 'gleicher_raum'
PROFIL_SCHRITT_S = 0.01
PROFIL_SCAN_JEDER = 10
PROFIL_SAAT = 7
# So schrieb der Antrieb, als die Referenz entstand. K-7 hat nur den Takt der Fahrten
# geändert (0,07 s, gemessen); das Profil prüft die Rechnung und behält deshalb den alten.
PROFIL_SCHREIBTAKT_S = 0.05
TOLERANZ = 1e-9
BAHN_SPALTEN = ('t_s', 'x', 'y', 'gier', 'v', 'w', 'weg_m', 'koerper_m',
                'odom_x', 'odom_y', 'odom_gier', 'odom_v', 'odom_w')
FINGERABDRUCK_SPALTEN = ('endlich', 'nan', 'inf', 'summe', 'summe_quadrate',
                         'summe_index', 'minimum', 'maximum')
# Grundlinie: „in der Spanne plus 20 % der Spanne“ (Entwurf 3.13)
SPIELRAUM_ANTEIL = 0.20
FEHLT = '<fehlt>'
# Pfade, deren Inhalt das Verhalten eines Laufs bestimmt: Läufe mit verschiedenem
# git HEAD gehören nur dann zu einer Grundlinie, wenn sich darin nichts unterscheidet
# (etwa ein Commit nur an docs/ während der Grundlinie)
VERHALTEN_PFADE = ('src', 'tools/kartierung', 'tools/simulation')
# Pfade, die ein Lauf mit Schalter (grundlinie_wie) gegenüber der Grundlinie der Fahrt
# ohne Schalter mit Absicht nicht hat, mit Grund (keine Abweichung, unter „entfaellt“)
ENTFAELLT_MIT_SCHALTER = {
    'vorbedingungen.produkt_wie_abzug': 'nur mit allen Schaltern auf Vorgabe geprüft (der Abzug '
                                        'des Produkts gilt für „aus“)',
}
# Kennzahlen ohne Vergleich, mit Grund: Prozessnummern ändern sich in jedem Lauf
NICHT_VERGLICHEN = {
    'kennzahlen.uebrig_im_namensraum': 'enthält Prozessnummern, die jeder Lauf neu vergibt',
}


def _sim():
    """raumfahrt_sim als Rechenmodell laden (ohne ROS)."""
    if 'raumfahrt_sim' in sys.modules:
        return sys.modules['raumfahrt_sim']
    if str(HIER) not in sys.path:
        sys.path.insert(0, str(HIER))
    spec = importlib.util.spec_from_file_location('raumfahrt_sim', HIER / 'raumfahrt_sim.py')
    modul = importlib.util.module_from_spec(spec)
    sys.modules['raumfahrt_sim'] = modul
    spec.loader.exec_module(modul)
    return modul


def datei_sha256(pfad: Path) -> str:
    return hashlib.sha256(Path(pfad).read_bytes()).hexdigest()


# ---------------------------------------------------------------------------
#  Befehlsprofil
# ---------------------------------------------------------------------------

def _odometrie_heute(welt) -> tuple:
    """Veröffentlichte Odometrie wie Anlage.odometrie im unveränderten Stand.

    Wörtlich die Rechnung aus raumfahrt_sim.py (Anlage.odometrie, Stand 3149d3d):
    Lage im Rahmen des Starts, Gier ohne Umbruch, Geschwindigkeit der Welt.
    """
    lokal = welt.local([welt.pose[:2]])[0]
    gier = float(welt.pose[2] - welt.start[2])
    v, w_ = float(welt.velocity[0]), float(welt.velocity[1])
    return float(lokal[0]), float(lokal[1]), gier, v, w_


def fingerabdruck(entfernung) -> np.ndarray:
    """Fingerabdruck eines Scans (FINGERABDRUCK_SPALTEN); Summen mit math.fsum."""
    r = np.asarray(entfernung, dtype=float)
    endlich = np.isfinite(r)
    werte = r[endlich]
    index = np.nonzero(endlich)[0].astype(float)
    return np.array([
        float(endlich.sum()), float(np.isnan(r).sum()), float(np.isinf(r).sum()),
        math.fsum(werte.tolist()), math.fsum((werte * werte).tolist()),
        math.fsum((werte * index).tolist()),
        float(werte.min()) if werte.size else math.nan,
        float(werte.max()) if werte.size else math.nan])


def fingerabdruck_toleranz(fingerabdruecke, volle_toleranz: float = TOLERANZ) -> np.ndarray:
    """Toleranz je Wert des Fingerabdrucks, fortgepflanzt aus ``volle_toleranz`` je Strahl.

    Weicht jeder endliche Strahl um höchstens t ab, ändern sich: Zählungen
    nicht (exakt verglichen); die Summe um höchstens n·t; die Summe der
    Quadrate um höchstens Σ 2|r|·t = 2·Summe·t (ohne t²); die Summe mit Index
    um höchstens Σ i·t ≤ n·N·t (N Strahlen des Scans); kleinster und größter
    Wert um t.
    """
    f = np.asarray(fingerabdruecke, dtype=float)
    t = np.zeros_like(f)
    n = f[..., 0]
    t[..., 3] = n * volle_toleranz
    t[..., 4] = 2.0 * np.abs(f[..., 3]) * volle_toleranz
    gesamt = f[..., 0] + f[..., 1] + f[..., 2]             # N: alle Strahlen des Scans
    t[..., 5] = n * gesamt * volle_toleranz
    t[..., 6] = volle_toleranz
    t[..., 7] = volle_toleranz
    return t


def befehlsprofil_rechnen(rs=None, odometrie=None) -> dict:
    """Befehle von Nav2 aus gleicher_raum offen durch Welt, Odometrie und Laser.

    ``odometrie``: Funktion welt -> (x, y, gier, v, w); Vorgabe die der Anlage
    (``raumfahrt_stoerungen.odometrie_werte``, seit S2). Die Referenz ist mit
    ``_odometrie_heute`` gerechnet, der Rechnung des unveränderten Stands; der
    Vergleich belegt so, dass ``odometrie_werte`` ohne Störung genau sie liefert.
    -> {'bahn', 'scans', 'volle_scans', 'winkel', 'meta'}
    """
    rs = rs or _sim()
    odometrie = odometrie or rs.odometrie_werte
    manifest = rs.lade_manifest()
    manifest['welt']['antrieb']['schreibtakt_s'] = PROFIL_SCHREIBTAKT_S
    szenario = rs.szenario_holen(manifest, PROFIL_SZENARIO)
    sensor = manifest['sensor']
    welt = rs.welt_bauen(manifest, szenario['start'], szenario)
    daten = json.loads(BEFEHLSPROFIL.read_text(encoding='utf-8'))
    befehle, ende = daten['befehle'], float(daten['damals']['auftrag_bis_ende_s'])
    schritte = int(round(ende / PROFIL_SCHRITT_S))
    zufall = np.random.default_rng(PROFIL_SAAT)
    bahn = np.empty((schritte, len(BAHN_SPALTEN)))
    scans, roh = [], []
    winkel = None
    i = -1
    for n in range(schritte):
        t = n * PROFIL_SCHRITT_S
        while i + 1 < len(befehle) and befehle[i + 1][0] <= t:
            i += 1
        # Befehlswächter wie base_hardware und die Anlage
        befehl = ((0.0, 0.0) if i < 0 or t - befehle[i][0] > rs.BEFEHLSWAECHTER_S
                  else (float(befehle[i][1]), float(befehle[i][2])))
        welt.integrate(befehl, PROFIL_SCHRITT_S)
        bahn[n] = (t, *(float(v) for v in welt.pose), *(float(v) for v in welt.velocity),
                   float(welt.travel), float(welt.letzter_koerper), *odometrie(welt))
        if n % PROFIL_SCAN_JEDER == 0:
            winkel, entfernung = welt.scan(int(sensor['strahlen']), bool(sensor['mastmaske']),
                                           float(sensor.get('laser_rauschen_m', 0.0)), zufall)
            scans.append(fingerabdruck(entfernung))
            roh.append(np.asarray(entfernung, dtype=float))
    voll = sorted({0, len(roh) // 2, len(roh) - 1})
    meta = {'szenario': PROFIL_SZENARIO, 'start': list(szenario['start']),
            'schritt_s': PROFIL_SCHRITT_S, 'schritte': schritte,
            'scan_jeder': PROFIL_SCAN_JEDER, 'saat': PROFIL_SAAT,
            'strahlen': int(sensor['strahlen']), 'mastmaske': bool(sensor['mastmaske']),
            'laser_rauschen_m': float(sensor.get('laser_rauschen_m', 0.0)),
            'befehlsprofil_sha256': datei_sha256(BEFEHLSPROFIL), 'volle_scans': voll,
            'bahn_spalten': list(BAHN_SPALTEN),
            'fingerabdruck_spalten': list(FINGERABDRUCK_SPALTEN)}
    return {'bahn': bahn, 'scans': np.array(scans), 'volle_scans': np.array([roh[k] for k in voll]),
            'winkel': np.asarray(winkel, dtype=float), 'meta': meta}


def befehlsprofil_schreiben(pfad: Path, profil: dict, erzeugt_aus: dict) -> None:
    """Referenz speichern (nur einmal, vor dem Umbau; überschreibt nie)."""
    pfad = Path(pfad)
    if pfad.exists():
        raise FileExistsError(f'{pfad} existiert; die Referenz wird nie überschrieben')
    pfad.parent.mkdir(parents=True, exist_ok=True)
    meta = dict(profil['meta'], erzeugt_aus=erzeugt_aus)
    np.savez_compressed(pfad, bahn=profil['bahn'], scans=profil['scans'],
                        volle_scans=profil['volle_scans'], winkel=profil['winkel'],
                        meta=np.array(json.dumps(meta, ensure_ascii=False, sort_keys=True)))


def befehlsprofil_laden(pfad: Path = BEFEHLSPROFIL_REFERENZ) -> dict:
    with np.load(pfad, allow_pickle=False) as d:
        return {'bahn': d['bahn'], 'scans': d['scans'], 'volle_scans': d['volle_scans'],
                'winkel': d['winkel'], 'meta': json.loads(str(d['meta']))}


def _ungleich(neu, ref, toleranz) -> np.ndarray:
    """Maske der Werte, die mehr als ``toleranz`` abweichen (NaN gleich NaN, inf gleich inf)."""
    neu, ref = np.asarray(neu, dtype=float), np.asarray(ref, dtype=float)
    beide_nan = np.isnan(neu) & np.isnan(ref)
    with np.errstate(invalid='ignore'):
        nah = np.abs(neu - ref) <= toleranz
    return ~(beide_nan | (neu == ref) | nah)


def befehlsprofil_vergleichen(neu: dict, referenz: dict, toleranz: float = TOLERANZ) -> list:
    """Abweichungen des Profils von der Referenz (leer: gleich auf ``toleranz``)."""
    abweichungen = []
    for schluessel in ('befehlsprofil_sha256', 'schritt_s', 'schritte', 'scan_jeder', 'saat',
                       'start', 'strahlen', 'mastmaske', 'laser_rauschen_m', 'volle_scans'):
        if neu['meta'].get(schluessel) != referenz['meta'].get(schluessel):
            abweichungen.append(f'meta.{schluessel}: {neu["meta"].get(schluessel)!r} statt '
                                f'{referenz["meta"].get(schluessel)!r}')
    toleranzen = {'bahn': toleranz, 'volle_scans': toleranz, 'winkel': toleranz,
                  'scans': fingerabdruck_toleranz(referenz['scans'], toleranz)}
    for name, grenze in toleranzen.items():
        a, b = neu[name], referenz[name]
        if a.shape != b.shape:
            abweichungen.append(f'{name}: Form {a.shape} statt {b.shape}')
            continue
        schlecht = _ungleich(a, b, grenze)
        if schlecht.any():
            stelle = tuple(int(k) for k in np.argwhere(schlecht)[0])
            with np.errstate(invalid='ignore'):
                groesste = float(np.nanmax(np.where(schlecht, np.abs(a - b), np.nan)))
            abweichungen.append(f'{name}: {int(schlecht.sum())} Werte weichen ab, erste an '
                                f'{stelle} ({a[stelle]!r} statt {b[stelle]!r}), größte '
                                f'Abweichung {groesste:.3g}')
    return abweichungen


# ---------------------------------------------------------------------------
#  Grundlinie des Bestands (geschlossene Läufe)
# ---------------------------------------------------------------------------

def laeufe_finden(pfade) -> list:
    """Laufordner (mit ergebnis.json) aus Laufordnern oder Ordnern darüber (beliebig tief)."""
    gefunden = []
    for pfad in (Path(p) for p in pfade):
        if (pfad / 'ergebnis.json').is_file():
            gefunden.append(pfad)
        elif pfad.is_dir():
            gefunden += sorted(d.parent for d in pfad.rglob('ergebnis.json'))
    return gefunden


def flach(wert, vorsatz: str) -> dict:
    """Verschachtelte Kennzahlen -> {'a.b.c': Wert}; Listen bleiben ein Wert."""
    if isinstance(wert, dict):
        aus = {}
        for k, v in wert.items():
            aus.update(flach(v, f'{vorsatz}.{k}'))
        return aus
    return {vorsatz: wert}


def stand_kurz(stand) -> dict:
    """Was einen Stand ausmacht (ohne Zeit und Pfade): HEAD, Prüfsummen, Installation."""
    stand = stand or {}
    git = stand.get('git') or {}
    return {'head': git.get('head'),
            'git_sauber': git.get('status_porcelain') == [],
            'aenderungen_sha256': git.get('aenderungen_sha256'),
            'sha256_raumfahrt_sim': stand.get('sha256_raumfahrt_sim'),
            # seit S2: Module der Simulation (raumfahrt_stoerungen.py); fehlt vorher
            'sha256_module_sim': stand.get('sha256_module_sim'),
            'sha256_szenarien': stand.get('sha256_szenarien'),
            'installiert_wie_src': (stand.get('install') or {}).get('wie_src'),
            'module_wie_src': (stand.get('module') or {}).get('wie_src')}


def lauf_lesen(ordner: Path, rs=None) -> dict:
    """Ein Lauf -> {'szenario', 'grundlinie_wie', 'ordner', 'werte': {Pfad: Wert}, 'stand'}."""
    rs = rs or _sim()
    ordner = Path(ordner)
    e = json.loads((ordner / 'ergebnis.json').read_text(encoding='utf-8'))
    beschrieben = e.get('szenario') if isinstance(e.get('szenario'), dict) else {}
    szenario = beschrieben.get('id') if beschrieben else e.get('szenario')
    werte = {'rueckgabe': 2 if e.get('fehler') else (0 if e.get('bestanden') else 1),
             'bestanden': bool(e.get('bestanden')), 'lauf_gescheitert': bool(e.get('fehler')),
             'bekannte_grenze_wie_beschrieben': (e.get('bekannte_grenze') or {}).get(
                 'wie_beschrieben')}
    for gruppe in ('kriterien', 'vorbedingungen'):
        werte.update(flach(e.get(gruppe) or {}, gruppe))
    werte.update(flach(rs.kennzahlen(e), 'kennzahlen'))
    return {'szenario': szenario or ordner.name,
            'grundlinie_wie': beschrieben.get('grundlinie_wie'), 'ordner': str(ordner),
            'werte': werte, 'stand': stand_kurz(e.get('stand'))}


def _zahl(wert) -> bool:
    return (isinstance(wert, (int, float)) and not isinstance(wert, bool)
            and math.isfinite(float(wert)))


def _text(wert) -> str:
    return json.dumps(wert, ensure_ascii=False, sort_keys=True)


# Pfade, deren ganze Zahlen Zustände sind, keine Messgrößen (kein Band, nur gleich)
ZUSTAENDE = ('rueckgabe', 'kennzahlen.anfahr_ms')


def git_pfade_gleich(a: str, b: str, repo: Path = REPO, pfade=VERHALTEN_PFADE) -> bool:
    """Gleicher Inhalt von ``pfade`` in den Commits a und b (git diff --quiet; nur lesen)?"""
    r = subprocess.run(['git', '--no-optional-locks', '-C', str(repo), 'diff', '--quiet', a, b,
                        '--', *pfade], stdin=subprocess.DEVNULL, capture_output=True)
    return r.returncode == 0


def stand_der_laeufe(laeufe: list, pfade_gleich=git_pfade_gleich) -> dict:
    """Gemeinsamer Stand aller Läufe; ValueError, wenn sie nicht denselben Stand haben.

    Alles außer dem git HEAD muss gleich sein (Prüfsummen von Simulation und
    Manifest, Änderungen gegen HEAD, Installation und Module wie src/).
    Verschiedene HEADs sind zulässig, wenn ``pfade_gleich`` für jeden gegen den
    häufigsten HEAD in VERHALTEN_PFADE keinen Unterschied findet. Der häufigste
    HEAD (bei Gleichstand der erste) benennt die Grundlinie; alle stehen unter
    ``heads`` mit der Zahl ihrer Läufe.
    """
    kerne = {_text({k: v for k, v in l['stand'].items() if k != 'head'}) for l in laeufe}
    if len(kerne) != 1:
        raise ValueError('Läufe mit verschiedenem Stand: ' + '; '.join(sorted(kerne)))
    reihenfolge = [l['stand'].get('head') for l in laeufe]
    if None in reihenfolge:
        raise ValueError('Lauf ohne git HEAD im Stand')
    zaehlung = Counter(reihenfolge)
    head = max(zaehlung, key=lambda h: (zaehlung[h], -reihenfolge.index(h)))
    for anderer in zaehlung:
        if anderer != head and not pfade_gleich(head, anderer):
            raise ValueError(f'Läufe mit verschiedenem Stand: HEAD {anderer} unterscheidet sich '
                             f'von {head} in {", ".join(VERHALTEN_PFADE)} (oder git fehlt)')
    return dict(laeufe[0]['stand'], head=head, heads=dict(sorted(zaehlung.items())))


def grundlinie_bauen(laeufe: list, pfade_gleich=git_pfade_gleich) -> dict:
    """Grundlinie aus Läufen eines Stands -> {'stand', 'szenarien': {id: {...}}}.

    Je Szenario und Pfad: ``zahlen`` (kleinster, größter Wert, Zahl der Läufe
    mit Zahl) und ``andere`` (alle anderen beobachteten Werte als JSON-Text,
    FEHLT für Läufe ohne den Pfad). Alle Läufe müssen denselben Stand haben
    (``stand_der_laeufe``).
    """
    if not laeufe:
        raise ValueError('keine Läufe')
    stand = stand_der_laeufe(laeufe, pfade_gleich)
    szenarien = {}
    for sid in sorted({l['szenario'] for l in laeufe}):
        eigene = [l for l in laeufe if l['szenario'] == sid]
        pfade = sorted({p for l in eigene for p in l['werte']})
        eintrag = {}
        for pfad in pfade:
            zahlen = [l['werte'][pfad] for l in eigene
                      if pfad in l['werte'] and _zahl(l['werte'][pfad]) and pfad not in ZUSTAENDE]
            andere = sorted({FEHLT if pfad not in l['werte'] else _text(l['werte'][pfad])
                             for l in eigene
                             if pfad not in l['werte'] or pfad in ZUSTAENDE
                             or not _zahl(l['werte'][pfad])})
            eintrag[pfad] = {'andere': andere}
            if zahlen:
                eintrag[pfad]['zahlen'] = {'min': min(zahlen), 'max': max(zahlen),
                                           'n': len(zahlen)}
        szenarien[sid] = {'laeufe': len(eigene), 'ordner': [l['ordner'] for l in eigene],
                          'werte': eintrag}
    return {'schema': 1, 'art': 'grundlinie_bestand', 'stand': stand,
            'spielraum_anteil': SPIELRAUM_ANTEIL, 'nicht_verglichen': NICHT_VERGLICHEN,
            'szenarien': szenarien}


def wert_vergleichen(pfad: str, neu, basis: dict, anteil: float = SPIELRAUM_ANTEIL):
    """None, wenn ``neu`` zur Grundlinie passt, sonst der Befund als Text."""
    zahlen = basis.get('zahlen')
    if neu is not FEHLT and _zahl(neu) and pfad not in ZUSTAENDE:
        if zahlen is None:
            return f'{pfad}: {neu!r}, Grundlinie ohne Zahl ({", ".join(basis["andere"])})'
        spanne = zahlen['max'] - zahlen['min']
        unten, oben = zahlen['min'] - anteil * spanne, zahlen['max'] + anteil * spanne
        if not unten - 1e-12 <= neu <= oben + 1e-12:
            return (f'{pfad}: {neu!r} außerhalb [{unten:.6g}, {oben:.6g}] (Grundlinie '
                    f'{zahlen["min"]!r} bis {zahlen["max"]!r})')
        return None
    text = FEHLT if neu is FEHLT else _text(neu)
    if text not in basis['andere']:
        bekannt = list(basis['andere']) + ([f'Zahlen {zahlen["min"]!r} bis {zahlen["max"]!r}']
                                           if zahlen else [])
        return f'{pfad}: {text} (Grundlinie: {"; ".join(bekannt)})'
    return None


def grundlinie_vergleichen(grundlinie: dict, laeufe: list) -> dict:
    """Läufe gegen die Grundlinie -> {'laeufe': [...], 'gesamt': {...}}.

    Mit ``grundlinie_wie`` im Lauf wird gegen dieses Szenario der Grundlinie verglichen;
    Pfade, die nur der Lauf hat, stehen dann unter ``zusaetzlich`` (keine Abweichung),
    fehlende Pfade der Grundlinie bleiben Abweichungen, außer denen aus
    ENTFAELLT_MIT_SCHALTER (unter ``entfaellt``).
    """
    anteil = float(grundlinie.get('spielraum_anteil', SPIELRAUM_ANTEIL))
    ausgenommen = set(grundlinie.get('nicht_verglichen') or NICHT_VERGLICHEN)
    ergebnisse = []
    for lauf in laeufe:
        wie = lauf.get('grundlinie_wie')
        bezug = wie or lauf['szenario']
        basis = grundlinie['szenarien'].get(bezug)
        if basis is None:
            ergebnisse.append({'szenario': lauf['szenario'], 'grundlinie_wie': wie,
                               'ordner': lauf['ordner'], 'wie_grundlinie': False,
                               'abweichungen': [f'Szenario {bezug} nicht in der Grundlinie'
                                                if wie else 'Szenario nicht in der Grundlinie']})
            continue
        abweichungen, zusaetzlich, entfaellt = [], [], []
        for pfad in sorted(set(basis['werte']) | set(lauf['werte'])):
            if pfad in ausgenommen:
                continue
            if wie and pfad in ENTFAELLT_MIT_SCHALTER and pfad not in lauf['werte']:
                entfaellt.append(f'{pfad}: {ENTFAELLT_MIT_SCHALTER[pfad]}')
                continue
            if pfad not in basis['werte']:
                if wie:
                    zusaetzlich.append(f'{pfad}: {_text(lauf["werte"][pfad])}')
                    continue
                abweichungen.append(f'{pfad}: neu ({_text(lauf["werte"][pfad])}), nicht in '
                                    'der Grundlinie')
                continue
            befund = wert_vergleichen(pfad, lauf['werte'].get(pfad, FEHLT),
                                      basis['werte'][pfad], anteil)
            if befund:
                abweichungen.append(befund)
        eintrag = {'szenario': lauf['szenario'], 'ordner': lauf['ordner'],
                   'wie_grundlinie': not abweichungen, 'abweichungen': abweichungen,
                   'stand': lauf['stand']}
        if wie:
            eintrag.update(grundlinie_wie=wie, zusaetzlich=zusaetzlich, entfaellt=entfaellt)
        ergebnisse.append(eintrag)
    gelaufen = {l.get('grundlinie_wie') or l['szenario'] for l in laeufe}
    return {'grundlinie_stand': grundlinie.get('stand'), 'laeufe': ergebnisse,
            'gesamt': {'wie_grundlinie': bool(ergebnisse)
                       and all(e['wie_grundlinie'] for e in ergebnisse),
                       'abweichende_laeufe': sum(1 for e in ergebnisse if not e['wie_grundlinie']),
                       'ohne_lauf': sorted(set(grundlinie['szenarien']) - gelaufen)}}


def grundlinie_ablegen(pfade, ziel_ordner: Path = GRUNDLINIE_ORDNER, rs=None,
                       pfade_gleich=git_pfade_gleich) -> Path:
    """Läufe lesen, Grundlinie bauen, als bestand_<HEAD>.json ablegen (überschreibt nie)."""
    laeufe = [lauf_lesen(p, rs) for p in laeufe_finden(pfade)]
    grundlinie = grundlinie_bauen(laeufe, pfade_gleich)
    head = grundlinie['stand'].get('head')
    if not head:
        raise ValueError('Stand ohne git HEAD')
    ziel = Path(ziel_ordner) / f'bestand_{head}.json'
    if ziel.exists():
        raise FileExistsError(f'{ziel} existiert; eine Grundlinie wird nie überschrieben')
    ziel.parent.mkdir(parents=True, exist_ok=True)
    ziel.write_text(json.dumps(grundlinie, ensure_ascii=False, indent=1), encoding='utf-8')
    return ziel


def _messgroessen():
    if str(HIER) not in sys.path:
        sys.path.insert(0, str(HIER))
    import raumfahrt_messgroessen
    return raumfahrt_messgroessen


def abzug_ablegen(lauf_ordner: Path, ziel: Path = None) -> Path:
    """Abzug eines Laufs als Referenz ablegen (überschreibt nie).

    Nur aus einem Lauf von PROFIL_SZENARIO mit allen Schaltern auf Vorgabe, der nicht
    gescheitert ist, dessen installierte Pakete und geladene Module wie src/ waren,
    dessen Stand sich während des Laufs nicht änderte und dessen src/ und
    tools/kartierung ohne Änderungen gegen HEAD waren; die Datei muss zur Prüfsumme
    in ergebnis.json passen.
    """
    mg = _messgroessen()
    ziel = Path(ziel) if ziel is not None else mg.ABZUG_REFERENZ
    ordner = Path(lauf_ordner)
    e = json.loads((ordner / 'ergebnis.json').read_text(encoding='utf-8'))
    szenario = e.get('szenario') if isinstance(e.get('szenario'), dict) else {}
    if szenario.get('id') != PROFIL_SZENARIO:
        raise ValueError(f'Abzug nur aus {PROFIL_SZENARIO}, nicht {szenario.get("id")!r}')
    if not mg.alle_auf_vorgabe(mg.schalter_fuer(szenario)):
        raise ValueError('Abzug nur mit allen Schaltern auf Vorgabe')
    if e.get('fehler'):
        raise ValueError(f'Lauf gescheitert: {e["fehler"]}')
    vor = e.get('vorbedingungen') or {}
    if vor.get('installiert_wie_src') is not True or vor.get('stand_unveraendert') is not True:
        raise ValueError('Installation oder geladene Module nicht wie src/, oder Stand während '
                         'des Laufs geändert')
    git = (e.get('stand') or {}).get('git') or {}
    if not git.get('head') or git.get('status_porcelain') != []:
        raise ValueError('src/ oder tools/kartierung mit Änderungen gegen HEAD (der Abzug '
                         'gehört zu einem festen Stand)')
    bericht = e.get('produkt_abzug') or {}
    datei = ordner / str(bericht.get('datei') or 'produkt_abzug.json')
    if not datei.is_file() or datei_sha256(datei) != bericht.get('sha256'):
        raise ValueError(f'{datei}: fehlt oder passt nicht zur Prüfsumme in ergebnis.json '
                         '(Lauf mit --abzug?)')
    abzug = json.loads(datei.read_text(encoding='utf-8'))
    if ziel.exists():
        raise FileExistsError(f'{ziel} existiert; die Referenz wird nie überschrieben')
    abzug['herkunft'] = {'lauf': str(ordner), 'head': git['head'], 'sha256_lauf': bericht['sha256']}
    ziel.parent.mkdir(parents=True, exist_ok=True)
    ziel.write_text(json.dumps(abzug, ensure_ascii=False, indent=1), encoding='utf-8')
    return ziel


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    teile = p.add_subparsers(dest='befehl', required=True)
    ablegen = teile.add_parser('ablegen', help='Grundlinie aus Läufen ablegen')
    ablegen.add_argument('--laeufe', nargs='+', type=Path, required=True)
    ablegen.add_argument('--ziel', type=Path, default=GRUNDLINIE_ORDNER)
    vergleich = teile.add_parser('vergleichen', help='Läufe gegen eine Grundlinie prüfen')
    vergleich.add_argument('--grundlinie', type=Path, required=True)
    vergleich.add_argument('--laeufe', nargs='+', type=Path, required=True)
    vergleich.add_argument('--ausgabe', type=Path, help='Bericht als JSON')
    teile.add_parser('befehlsprofil', help='Befehlsprofil gegen die Referenz prüfen')
    abzug = teile.add_parser('abzug-ablegen', help='Abzug des Produkts eines Laufs als '
                             'Referenz ablegen')
    abzug.add_argument('--lauf', type=Path, required=True)
    abzug.add_argument('--ziel', type=Path, default=None)
    a = p.parse_args(argv)
    try:
        if a.befehl == 'abzug-ablegen':
            print(abzug_ablegen(a.lauf, a.ziel))
            return 0
        if a.befehl == 'ablegen':
            print(grundlinie_ablegen(a.laeufe, a.ziel))
            return 0
        if a.befehl == 'vergleichen':
            grundlinie = json.loads(a.grundlinie.read_text(encoding='utf-8'))
            laeufe = [lauf_lesen(o) for o in laeufe_finden(a.laeufe)]
            if not laeufe:
                print('keine Läufe gefunden')
                return 3
            bericht = grundlinie_vergleichen(grundlinie, laeufe)
            if a.ausgabe:
                a.ausgabe.write_text(json.dumps(bericht, ensure_ascii=False, indent=1),
                                     encoding='utf-8')
            for e in bericht['laeufe']:
                urteil = 'wie Grundlinie' if e['wie_grundlinie'] else 'ABWEICHUNG'
                wie = f" (wie {e['grundlinie_wie']})" if e.get('grundlinie_wie') else ''
                print(f"{e['szenario']:26s}{wie} {urteil} ({e['ordner']})")
                for zeile in e['abweichungen']:
                    print(f'    {zeile}')
                for zeile in e.get('zusaetzlich') or ():
                    print(f'    zusätzlich: {zeile}')
                for zeile in e.get('entfaellt') or ():
                    print(f'    entfällt mit Schalter: {zeile}')
            if bericht['gesamt']['ohne_lauf']:
                print('ohne Lauf: ' + ', '.join(bericht['gesamt']['ohne_lauf']))
            return 0 if bericht['gesamt']['wie_grundlinie'] else 1
        abweichungen = befehlsprofil_vergleichen(befehlsprofil_rechnen(), befehlsprofil_laden())
        for zeile in abweichungen:
            print(zeile)
        print('Befehlsprofil ' + ('wie die Referenz' if not abweichungen else 'WEICHT AB'))
        return 0 if not abweichungen else 1
    except (OSError, ValueError, KeyError) as fehler:
        print(f'FEHLER: {type(fehler).__name__}: {fehler}')
        return 3


if __name__ == '__main__':
    sys.exit(main())

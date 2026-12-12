#!/usr/bin/env python3
"""Antriebsprobe K-6h: Übernimmt ein laufendes Rad einen Richtungswechsel?

ACHTUNG: Dieses Werkzeug bestromt den Antrieb. Es sendet nur mit
  * dem Freigabewort ``--freigabe K-6h`` des gleichnamigen Auftrags
    (docs/handkartierung/AUFTRAG.md; LAB-1 deckt die Probe nicht) und
  * ``--aufgebockt``: Amadeus steht AUFGEBOCKT, beide Räder hängen frei.
Das prüft es selbst nach: Dreht sich Amadeus laut Kreisel mit, bricht es ab.

Anlass (K-6f/K-6g, 11.12.2026): In der Messfahrt K-6f drehte Amadeus auf der
Stelle nur links herum, auch wenn Nav2 rechts herum wollte. Verdacht: Der
ESS23-RS übernimmt einen Vorzeichenwechsel des Sollwerts (Register 0x001D)
nicht, solange der Motor läuft; base_hardware sendet den Startimpuls
(0x0027) seit dem 16.08.2026 nur aus dem Stillstand. Gemessen hat das nie
jemand: Die Antriebsproben AT-1/AT-2 hielten zwischen ihren Phasen an.

Aufbau: Nur die Basis der Raumfahrt läuft (raumfahrt_basis.launch.py mit
antrieb:=true und hwt601_accel_ms:=100): Laser, Kreisel, EKF und base_hardware
mit genau den Einstellungen der Raumfahrt. Kein Nav2, kein Kollisionsmonitor,
kein Fahrtor. Das Werkzeug sendet direkt auf ``/cmd_vel`` (20 Hz), jede
Änderung begrenzt wie der Glätter der Raumfahrt (+0,12/−0,30 m/s²,
+0,30/−0,60 rad/s², je Achse wie nav2 velocity_smoother), und liest je Rad
aus ``/base_hardware/state_json``:
  Soll   ``motor_rpm_*`` (im Bezug des Registers, also mit invert_right);
  Ist    aus der ENCODERSTELLUNG (``encoder_position_*_u32``, umgerechnet mit
         ``encoder_counts_per_motor_revolution``) – sie maß auch in K-6g die
         wirkliche Bewegung;
  Register 0x000C (``meas_motor_rpm_*``) nur zur Kontrolle: Es zeigte in
         AP-06 R17 lange den Sollwert, während die Räder kaum liefen
         (JETSON_VORLAUF_AP06_20261010.md), und trägt kein Urteil.

Programm (zwischen den Phasen 3 s Nullbefehl = Stopp des Antriebs; jeder
erste Abschnitt fährt aus dem Stand mit der Rampe des Glätters an):
  H  Kontrolle MIT Halt: links drehen 0,2 rad/s (3 s), Halt (2 s), rechts
     drehen (3,5 s). Beide Räder wechseln die Richtung über den Halt.
  W  Drehrichtung OHNE Halt, Sprung: links drehen (3 s), dann in einem
     Schritt rechts drehen (3,5 s). Beide Räder wechseln im Lauf.
  U  Vom Drehen ins Fahren OHNE Halt, Sprung: links drehen (3 s), dann in
     einem Schritt vorwärts 0,05 m/s (3,5 s). Das linke Rad wechselt im Lauf.
  F  Vom Fahren ins Drehen OHNE Halt, Sprung: vorwärts (3 s), dann in einem
     Schritt links drehen (3,5 s). Das linke Rad wechselt im Lauf.
  R  Wie Nav2: links drehen (3 s), dann rechts drehen mit der Rampe des
     Glätters (8 s) – RPP, wenn der Zielpunkt die Seite wechselt.
  A  Wie Nav2: links drehen (3 s), dann vorwärts mit der Rampe des Glätters
     (8 s) – RPP nach dem Ausrichten auf der Stelle (K-6f).
0,2 rad/s ist die Drehrate von RPP auf der Stelle (rotate_to_heading_angular_vel).
Die Sprünge klären den Mechanismus. Mit der Rampe holt der Antrieb nach dem
Rechenmodell (AT-1b) auch bei richtigem Wechsel erst nach einigen Sekunden
auf; darum sind R und A länger und melden zusätzlich, wann das Rad wieder in
die befohlene Richtung läuft.

Vorab festgelegte Auswertung je Rad über die letzten 1,5 s eines Abschnitts,
Ist (Encoder) zu Soll, das Vorzeichen je Rad in Phase H geeicht:
  folgt          0,8 bis 1,2
  alte_richtung  höchstens −0,5 (das Rad läuft in der alten Richtung weiter)
  steht          Betrag unter 0,2
  unklar         sonst
Ein Fenster zählt nur, wenn Proben es abdecken. Ein wechselndes Rad zählt nur,
wenn es vor dem Wechsel ``folgt`` war. Eine Phase zählt nicht, wenn zwischen
Wechsel und Fensterende die Basis anhielt (beide Sollwerte null, Watchdog
``timed_out`` oder Radsensoren nicht gesund – danach käme ein neuer
Startimpuls), wenn das Werkzeug länger als 0,2 s nicht sendete oder wenn sie
abgebrochen wurde.
Urteil ``richtungswechsel_im_lauf`` (aus W, U, F):
  nicht_auswertbar          Kontrolle oder Daten fehlen
  kontrolle_fehlgeschlagen  in H folgen nicht beide Räder in beiden
                            Drehabschnitten (Encoder), oder kein Halt dazwischen
  gestoert                  an der Basis kam nicht der gesendete Befehl an
  bestaetigt                jedes gezählte wechselnde Rad: alte_richtung oder
                            steht (``form``: alte_richtung, steht, gemischt)
  widerlegt                 jedes gezählte wechselnde Rad: folgt
  teilweise                 sonst (Liste)
``wie_nav2`` (aus R, A, ebenso gezählt): folgt, alte_richtung, steht,
gemischt, gestoert oder nicht_auswertbar; dazu ``zeit_bis_richtung_s``: ab dem
Wechsel, bis das Rad (Encoder, gemittelt über 0,3 s) mit mindestens der
Hälfte des Sollwerts in die befohlene Richtung läuft (None: nie).

Schutz: Vor dem ersten Befehl prüft das Werkzeug: base_hardware mit Antrieb
(dry_run aus, RS485 bereit, Radsensoren gesund, keine Sperre bis Neustart,
Anfahrzeit 100 ms), beide Räder stehen (Encoder über 2 s), Kreisel frisch und
ruhig, auf ``/cmd_vel`` hört nur base_hardware und sendet niemand (2 s
gelauscht), kein NOT-AUS gemeldet. Ist die Vorprüfung nicht frei, sendet es
gar nichts. Es bricht mit Nullbefehlen ab bei: Kreisel misst Drehung (nicht
aufgebockt), Kreisel oder Zustand veraltet, Radsensoren nicht gesund, fremder
Sender, NOT-AUS, SIGINT/SIGTERM (eigene Behandlung: erst Nullbefehle, dann
Ende, die Proben werden gespeichert). Fällt das Werkzeug ganz aus, stoppt die
Basis nach 0,25 s von selbst (Watchdog). Physisch halten der Funk-Not-Halt
und der Not-Halt am Roboter (Strom des Antriebs).

Ohne Roboter: ``--modell frei|betrag|null`` fährt dasselbe Programm gegen das
Antriebsmodell der Simulation (tools/simulation/raumfahrt_sim.py, Schalter
``richtungswechsel``) – ohne ROS, ohne Antrieb. ``--neu-auswerten DATEI``
wertet die gespeicherten Proben eines Laufs mit dieser Fassung neu aus.
"""

import argparse
import json
import math
import os
import signal
import sys
import time
from collections import deque
from pathlib import Path

FREIGABE = 'K-6h'
KNOTEN = 'antriebsprobe_richtung'
BASIS = 'base_hardware'
ZUSTAND_TOPIC = '/base_hardware/state_json'
KREISEL_TOPIC = '/shadow/hwt601/imu/yaw_rate'
BEFEHL_TOPIC = '/cmd_vel'
NOTAUS_TOPIC = '/safety/estop'
SCHEMA = 2
WERKZEUG = 'antriebsprobe_richtung 2'

RATE_HZ = 20.0
W_DREH = 0.20                 # RPP rotate_to_heading_angular_vel (nav2_params_real.yaml)
V_FAHR = 0.05
ACCEL = (0.12, 0.30)          # velocity_smoother max_accel (v, w)
DECEL = (0.30, 0.60)          # velocity_smoother max_decel, Betrag (v, w)
PAUSE_S = 3.0
FENSTER_S = 1.5               # gemittelt wird über die letzten 1,5 s eines Abschnitts
ANFAHR_MS = 100               # wie jede Raumfahrt (start_raumfahrt.sh)

FOLGT = (0.8, 1.2)
ALTE_RICHTUNG_BIS = -0.5
STEHT_UNTER = 0.2
MIN_SOLL_RPM = 3.0            # darunter gilt ein Rad als ohne Sollwert
NULL_RPM = 0.5                # base_hardware rundet: |rpm| < 0,5 ist 0 (Stopp)
STEHEN_RPM = 2.0              # vor dem Start: Räder gelten als stehend (Encoder)
MIN_PROBEN = 5
DECKUNG = 0.6                 # Anteil der bei 20 Hz erwarteten Proben im Fenster
RAND_S = 0.2                  # erste/letzte Probe höchstens so weit vom Fensterrand
BASIS_TOLERANZ = 0.15
RICHTUNG_AB = 0.5             # „in der befohlenen Richtung“: mindestens die Hälfte des Sollwerts
GLEITEND_S = 0.3              # Encoder-Drehzahl für zeit_bis_richtung über 0,3 s
MAX_LUECKE_S = 0.2            # längste Sendelücke, nach der eine Phase noch zählt

KREISEL_GRENZE = 0.05         # rad/s im Mittel: darüber dreht sich Amadeus wirklich
KREISEL_FENSTER_S = 0.5
KREISEL_MAX_ALTER_S = 0.5
ZUSTAND_MAX_ALTER_S = 0.3
WARTEN_S = 15.0               # auf Zustand und Kreisel vor dem Start
LAUSCHEN_S = 2.0
FREMD_MAX = 5

RAD = ('links', 'rechts')

LINKS, RECHTS, VOR, HALT = (0.0, W_DREH), (0.0, -W_DREH), (V_FAHR, 0.0), (0.0, 0.0)
# Phase: Kennung -> (Beschreibung, Abschnitte [(Dauer s, (v, w), Name, Sprung)]).
# Sprung: der Abschnitt beginnt mit seinem Zielwert in einem Schritt, sonst
# mit der Rampe des Glätters.
PHASEN = {
    'H': ('Kontrolle mit Halt: links drehen, Halt, rechts drehen',
          ((3.0, LINKS, 'links drehen', False), (2.0, HALT, 'Halt', False),
           (3.5, RECHTS, 'rechts drehen', False))),
    'W': ('Drehrichtung ohne Halt, Sprung: links drehen, dann rechts drehen',
          ((3.0, LINKS, 'links drehen', False), (3.5, RECHTS, 'rechts drehen', True))),
    'U': ('Vom Drehen ins Fahren ohne Halt, Sprung: links drehen, dann vorwärts',
          ((3.0, LINKS, 'links drehen', False), (3.5, VOR, 'vorwärts', True))),
    'F': ('Vom Fahren ins Drehen ohne Halt, Sprung: vorwärts, dann links drehen',
          ((3.0, VOR, 'vorwärts', False), (3.5, LINKS, 'links drehen', True))),
    'R': ('Wie Nav2: links drehen, dann rechts drehen mit der Rampe des Glätters',
          ((3.0, LINKS, 'links drehen', False), (8.0, RECHTS, 'rechts drehen', False))),
    'A': ('Wie Nav2: links drehen, dann vorwärts mit der Rampe des Glätters',
          ((3.0, LINKS, 'links drehen', False), (8.0, VOR, 'vorwärts', False))),
}
PROGRAMM = ('H', 'W', 'U', 'F', 'R', 'A')
OHNE_HALT = ('W', 'U', 'F')
WIE_NAV2 = ('R', 'A')


# --------------------------------------------------------------------------
# Sollwerte
# --------------------------------------------------------------------------

def glaetten(ziel, aktuell, dt=1.0 / RATE_HZ):
    """Ein Schritt wie nav2 velocity_smoother (OPEN_LOOP), je Achse: Beschleunigen,
    solange der Betrag wächst und das Vorzeichen bleibt, sonst Bremsen (auch durch
    null hindurch)."""
    neu = []
    for achse in range(2):
        soll, ist = float(ziel[achse]), float(aktuell[achse])
        if abs(soll) >= abs(ist) and soll * ist >= 0.0:
            grenze = ACCEL[achse] * dt
        else:
            grenze = DECEL[achse] * dt
        neu.append(ist + max(-grenze, min(grenze, soll - ist)))
    return tuple(neu)


def abschnitte(kennung):
    """[(von s, bis s, (v, w), Name, Sprung)] einer Phase."""
    zeiten, t = [], 0.0
    for dauer, ziel, name, sprung in PHASEN[kennung][1]:
        zeiten.append((t, t + dauer, ziel, name, sprung))
        t += dauer
    return zeiten


def sollfolge(kennung):
    """Befehle je 20-Hz-Takt [(t, v, w)] über die ganze Phase, geglättet."""
    teile = abschnitte(kennung)
    n = int(round(teile[-1][1] * RATE_HZ))
    befehle, aktuell = [], (0.0, 0.0)
    for k in range(n):
        t = k / RATE_HZ
        von, _, ziel, _, sprung = next(a for a in teile if a[0] - 1e-9 <= t < a[1] - 1e-9)
        if sprung and abs(t - von) < 1e-9:
            aktuell = (float(ziel[0]), float(ziel[1]))
        else:
            aktuell = glaetten(ziel, aktuell)
        befehle.append((round(t, 3), aktuell[0], aktuell[1]))
    return befehle


# --------------------------------------------------------------------------
# Auswertung (ohne ROS)
# --------------------------------------------------------------------------

def _zahl(wert):
    if isinstance(wert, bool) or not isinstance(wert, (int, float)):
        return None
    wert = float(wert)
    return wert if math.isfinite(wert) else None


def _ganz(wert):
    if isinstance(wert, bool) or not isinstance(wert, int):
        return None
    return wert & 0xFFFFFFFF


def _wahr(wert):
    return wert if isinstance(wert, bool) else None


def probe_aus_zustand(daten, t):
    """Eine Probe aus /base_hardware/state_json (Zeit t seit Phasenbeginn)."""
    return {'t': round(float(t), 4),
            'soll': (_zahl(daten.get('motor_rpm_left')), _zahl(daten.get('motor_rpm_right'))),
            'reg': (_zahl(daten.get('meas_motor_rpm_left')),
                    _zahl(daten.get('meas_motor_rpm_right'))),
            'enc': (_ganz(daten.get('encoder_position_left_u32')),
                    _ganz(daten.get('encoder_position_right_u32'))),
            'cmd': (_zahl(daten.get('cmd_v_mps')), _zahl(daten.get('cmd_w_radps'))),
            'aus': _wahr(daten.get('timed_out')),
            'ok': _wahr(daten.get('encoder_feedback_ok'))}


def zaehler_aus_zustand(daten):
    """Encoder-Zählwerte je Motorumdrehung aus state_json oder None."""
    wert = _zahl((daten or {}).get('encoder_counts_per_motor_revolution'))
    return wert if wert and wert > 0 else None


def _mittel(werte):
    return sum(werte) / len(werte) if werte else None


def _im_fenster(proben, von, bis):
    return [p for p in proben if von - 1e-9 <= p['t'] <= bis + 1e-9]


def fenster_mittel(proben, von, bis, feld, index):
    werte = [p[feld][index] for p in _im_fenster(proben, von, bis)
             if p[feld][index] is not None]
    return _mittel(werte) if len(werte) >= MIN_PROBEN else None


def entfalten(werte):
    """uint32-Zählerstände -> fortlaufende Zählwerte ab 0 (Überlauf beachtet)."""
    aus, summe, vorher = [], 0, None
    for wert in werte:
        if vorher is not None:
            schritt = (wert - vorher) & 0xFFFFFFFF
            if schritt >= 2 ** 31:
                schritt -= 2 ** 32
            summe += schritt
        vorher = wert
        aus.append(summe)
    return aus


def encoder_steigung(proben, von, bis, index, mindestens_s=0.5):
    """Zählwerte je Sekunde (kleinste Quadrate) im Fenster oder None."""
    paare = [(p['t'], p['enc'][index]) for p in _im_fenster(proben, von, bis)
             if p['enc'][index] is not None]
    if len(paare) < 3 or paare[-1][0] - paare[0][0] < mindestens_s:
        return None
    zeiten = [t for t, _ in paare]
    zaehler = entfalten([z for _, z in paare])
    tm, zm = _mittel(zeiten), _mittel(zaehler)
    nenner = sum((t - tm) ** 2 for t in zeiten)
    if nenner <= 0.0:
        return None
    return sum((t - tm) * (z - zm) for t, z in zip(zeiten, zaehler)) / nenner


def encoder_rpm(proben, von, bis, index, zaehler, mindestens_s=0.5):
    """Motordrehzahl (U/min, Vorzeichen der Zählrichtung) aus der Encoderstellung."""
    if not zaehler:
        return None
    steigung = encoder_steigung(proben, von, bis, index, mindestens_s)
    return None if steigung is None else steigung * 60.0 / zaehler


def abgedeckt(proben, von, bis):
    """True, wenn Proben das Fenster abdecken (Anzahl und beide Ränder)."""
    teil = _im_fenster(proben, von, bis)
    return (len(teil) >= max(MIN_PROBEN, DECKUNG * (bis - von) * RATE_HZ)
            and teil[0]['t'] <= von + RAND_S and teil[-1]['t'] >= bis - RAND_S)


def einordnen(soll, ist, eichung=1.0):
    """(Klasse, Ist/Soll) eines Rads in einem Fenster."""
    if soll is None or ist is None:
        return 'keine_daten', None
    if abs(soll) < MIN_SOLL_RPM:
        return 'kein_sollwert', None
    quote = eichung * ist / soll
    if FOLGT[0] <= quote <= FOLGT[1]:
        klasse = 'folgt'
    elif quote <= ALTE_RICHTUNG_BIS:
        klasse = 'alte_richtung'
    elif abs(quote) < STEHT_UNTER:
        klasse = 'steht'
    else:
        klasse = 'unklar'
    return klasse, round(quote, 3)


def _vorzeichen(wert):
    return 0 if not wert else (1 if wert > 0 else -1)


def fenster_werte(proben, von, bis, ziel, zaehler):
    """Kennwerte je Rad und Befehl an der Basis im Fenster [von, bis]."""
    werte = {'von_s': round(von, 2), 'bis_s': round(bis, 2),
             'proben': len(_im_fenster(proben, von, bis)),
             'abgedeckt': abgedeckt(proben, von, bis), 'raeder': {}}
    for i, rad in enumerate(RAD):
        werte['raeder'][rad] = {
            'soll_rpm': fenster_mittel(proben, von, bis, 'soll', i),
            'ist_rpm': encoder_rpm(proben, von, bis, i, zaehler),
            'register_rpm': fenster_mittel(proben, von, bis, 'reg', i)}
    cmd_v = fenster_mittel(proben, von, bis, 'cmd', 0)
    cmd_w = fenster_mittel(proben, von, bis, 'cmd', 1)
    werte['befehl_an_der_basis'] = (cmd_v, cmd_w)
    groesse = max(abs(ziel[0]), abs(ziel[1]))
    werte['gestoert'] = bool(werte['abgedeckt'] and (
        cmd_v is None or cmd_w is None or groesse == 0.0
        or abs(cmd_v - ziel[0]) > BASIS_TOLERANZ * groesse
        or abs(cmd_w - ziel[1]) > BASIS_TOLERANZ * groesse))
    return werte


def eichen(kontrolle):
    """Vorzeichen (Ist zu Soll) je Rad aus Phase H, für Encoder und Register.

    Bestanden, wenn in beiden Drehabschnitten (vor und nach dem Halt) jedes Rad
    laut Encoder mit demselben Vorzeichen und 0,8 bis 1,2 seines Sollwerts
    läuft, beide Fenster abgedeckt sind und dazwischen wirklich ein Halt lag."""
    gruende, eichung, register = [], {}, {}
    if kontrolle.get('nicht_auswertbar'):
        return {'eichung': {r: None for r in RAD}, 'register_eichung': {r: None for r in RAD},
                'bestanden': False, 'gruende': [f"H {kontrolle['nicht_auswertbar']}"]}
    vor, nach = kontrolle['abschnitte'][0], kontrolle['abschnitte'][2]
    if not (vor['abgedeckt'] and nach['abgedeckt']):
        gruende.append('ein Drehabschnitt ist nicht von Proben abgedeckt')
    for rad in RAD:
        a, b = vor['raeder'][rad], nach['raeder'][rad]
        zeichen = None
        if None in (a['soll_rpm'], a['ist_rpm'], b['soll_rpm'], b['ist_rpm']) \
                or abs(a['soll_rpm']) < MIN_SOLL_RPM or abs(b['soll_rpm']) < MIN_SOLL_RPM:
            gruende.append(f'{rad}: keine Encoderdaten in einem Drehabschnitt')
        else:
            quote_a = a['ist_rpm'] / a['soll_rpm']
            quote_b = _vorzeichen(quote_a) * b['ist_rpm'] / b['soll_rpm']
            if not FOLGT[0] <= abs(quote_a) <= FOLGT[1]:
                gruende.append(f'{rad}: vor dem Halt Ist/Soll {quote_a:+.2f} (Encoder)')
            elif not FOLGT[0] <= quote_b <= FOLGT[1]:
                gruende.append(f'{rad}: nach dem Halt Ist/Soll {quote_b:+.2f} (Encoder, geeicht)')
            else:
                zeichen = _vorzeichen(quote_a)
        eichung[rad] = zeichen
        register[rad] = (_vorzeichen(a['register_rpm'] / a['soll_rpm'])
                         if a['register_rpm'] and a['soll_rpm'] else None)
    if not kontrolle.get('halt_gesehen'):
        gruende.append('zwischen den Drehabschnitten lag kein Halt (beide Sollwerte null)')
    return {'eichung': eichung, 'register_eichung': register, 'bestanden': not gruende,
            'gruende': gruende}


def klassen_im_fenster(fenster, eichen_aus):
    """Klasse je Rad aus dem Encoder; Register 0x000C nur zum Vergleich."""
    for rad in RAD:
        werte = fenster['raeder'][rad]
        if not fenster['abgedeckt']:
            werte['klasse'], werte['ist_zu_soll'] = 'unvollstaendig', None
            continue
        zeichen = eichen_aus['eichung'].get(rad) or 1
        werte['klasse'], werte['ist_zu_soll'] = einordnen(
            werte['soll_rpm'], werte['ist_rpm'], zeichen)
        klasse_reg, quote_reg = einordnen(werte['soll_rpm'], werte['register_rpm'],
                                          eichen_aus['register_eichung'].get(rad) or 1)
        werte['klasse_register'], werte['register_zu_soll'] = klasse_reg, quote_reg
        werte['register_weicht_ab'] = klasse_reg != werte['klasse']


def halt_zeiten(proben):
    """Zeiten der Proben, in denen die Basis anhielt oder anhalten musste: beide
    Sollwerte null (Stopp), Watchdog (timed_out) oder Radsensoren nicht gesund."""
    return [p['t'] for p in proben
            if (None not in p['soll'] and all(abs(s) < NULL_RPM for s in p['soll']))
            or p.get('aus') is True or p.get('ok') is False]


def encoder_reihe(proben, index, zaehler, spanne=GLEITEND_S, schritt=0.05, von=None, bis=None):
    """[(t, U/min)]: Encoder-Drehzahl über die letzten ``spanne`` Sekunden je ``schritt``."""
    if not proben or not zaehler:
        return []
    von = proben[0]['t'] + spanne if von is None else von
    bis = proben[-1]['t'] if bis is None else bis
    reihe, t = [], von
    while t <= bis + 1e-9:
        reihe.append((round(t, 3), encoder_rpm(proben, t - spanne, t, index, zaehler,
                                               mindestens_s=spanne * 0.6)))
        t += schritt
    return reihe


def zeit_bis_richtung(proben, beginn, index, soll_ende, zeichen, zaehler):
    """Sekunden ab ``beginn``, bis das Rad (Encoder über 0,3 s) mit mindestens
    RICHTUNG_AB des Sollwerts am Ende in dessen Richtung läuft; None: nie."""
    if soll_ende is None or abs(soll_ende) < MIN_SOLL_RPM:
        return None
    for t, rpm in encoder_reihe(proben, index, zaehler, von=beginn):
        if rpm is not None and zeichen * rpm * _vorzeichen(soll_ende) >= RICHTUNG_AB * abs(soll_ende):
            return round(t - beginn, 2)
    return None


VERLAUF_SCHRITT_S = 0.25
VERLAUF_VOR_S, VERLAUF_NACH_S = 0.5, 3.0


def verlauf(proben, beginn, index, zaehler, zeichen, nach_s=VERLAUF_NACH_S):
    """Encoder-Drehzahl eines Rads (im Bezug des Sollwerts) je 0,25 s, von 0,5 s
    vor bis ``nach_s`` nach dem Wechsel (None: zu wenige Proben im Schritt)."""
    reihe = []
    t = beginn - VERLAUF_VOR_S
    while t < beginn + nach_s - 1e-9:
        rpm = encoder_rpm(proben, t, t + VERLAUF_SCHRITT_S, index, zaehler,
                          mindestens_s=VERLAUF_SCHRITT_S * 0.6)
        reihe.append(None if rpm is None else round(zeichen * rpm))
        t += VERLAUF_SCHRITT_S
    return reihe


def auswerten_phase(kennung, proben, zaehler, eichen_aus=None, abgebrochen=False,
                    luecke_s=None):
    """Kennwerte einer Phase aus ihren Proben. ``eichen_aus``: Ergebnis von
    :func:`eichen` (für alle Phasen außer H); für H selbst None."""
    teile = abschnitte(kennung)
    phase = {'phase': kennung, 'beschreibung': PHASEN[kennung][0], 'proben': len(proben),
             'abschnitte': [], 'gestoert': False, 'groesste_sendeluecke_s': luecke_s}
    if abgebrochen:
        phase['nicht_auswertbar'] = 'abgebrochen'
        return phase
    if len(proben) < MIN_PROBEN:
        phase['nicht_auswertbar'] = 'zu wenige Proben'
        return phase
    if not zaehler:
        phase['nicht_auswertbar'] = 'Encoder-Zählwerte je Umdrehung unbekannt'
        return phase
    halte = halt_zeiten(proben)
    for von, bis, ziel, name, _ in teile:
        if ziel == HALT:
            phase['abschnitte'].append({'name': name, 'halt': True})
            continue
        fenster = fenster_werte(proben, max(von, bis - FENSTER_S), bis, ziel, zaehler)
        fenster['name'] = name
        phase['gestoert'] = phase['gestoert'] or fenster['gestoert']
        phase['abschnitte'].append(fenster)
    if kennung == 'H':
        mitte = teile[1]
        phase['halt_gesehen'] = sum(1 for t in halte if mitte[0] <= t <= mitte[1]) >= MIN_PROBEN
        return phase
    eichen_aus = eichen_aus or {'eichung': {}, 'register_eichung': {}}
    for fenster in phase['abschnitte']:
        if not fenster.get('halt'):
            klassen_im_fenster(fenster, eichen_aus)
    vorher, nachher = phase['abschnitte'][0], phase['abschnitte'][1]
    beginn, ende = teile[1][0], teile[1][1]
    phase['halt_nach_dem_wechsel'] = any(beginn <= t <= ende for t in halte)
    gruende = []
    if phase['halt_nach_dem_wechsel']:
        gruende.append('Halt nach dem Wechsel')
    if luecke_s is not None and luecke_s > MAX_LUECKE_S:
        gruende.append(f'Sendelücke {luecke_s:.2f} s')
    if not nachher['abgedeckt']:
        gruende.append('Fenster nach dem Wechsel nicht abgedeckt')
    phase['zaehlt_nicht'] = gruende
    wechsel, fest = [], []
    for rad in RAD:
        a, b = vorher['raeder'][rad]['soll_rpm'], nachher['raeder'][rad]['soll_rpm']
        if a is None or b is None or abs(a) < MIN_SOLL_RPM or abs(b) < MIN_SOLL_RPM:
            continue
        (wechsel if _vorzeichen(a) != _vorzeichen(b) else fest).append(rad)
    phase['wechselnde_raeder'] = {rad: nachher['raeder'][rad]['klasse'] for rad in wechsel}
    phase['feste_raeder'] = {rad: nachher['raeder'][rad]['klasse'] for rad in fest}
    phase['vor_dem_wechsel'] = {rad: vorher['raeder'][rad]['klasse'] for rad in RAD}
    phase['zeit_bis_richtung_s'] = {
        rad: zeit_bis_richtung(proben, beginn, RAD.index(rad),
                               nachher['raeder'][rad]['soll_rpm'],
                               eichen_aus['eichung'].get(rad) or 1, zaehler)
        for rad in wechsel}
    nach_s = min(ende - beginn, 2 * VERLAUF_NACH_S if kennung in WIE_NAV2 else VERLAUF_NACH_S)
    phase['verlauf_ist_rpm'] = {
        rad: verlauf(proben, beginn, RAD.index(rad), zaehler,
                     eichen_aus['eichung'].get(rad) or 1, nach_s)
        for rad in wechsel}
    return phase


def _teilurteil(phasen, kennungen):
    """Zählt die wechselnden Räder der Phasen ``kennungen`` aus."""
    gezaehlt, nicht_gezaehlt, gestoert = [], [], []
    for kennung in [k for k in kennungen if k in phasen]:
        phase = phasen[kennung]
        if phase.get('nicht_auswertbar') or 'wechselnde_raeder' not in phase:
            nicht_gezaehlt.append(f"{kennung}: nicht auswertbar "
                                  f"({phase.get('nicht_auswertbar', 'keine Daten')})")
            continue
        if phase.get('gestoert'):
            gestoert.append(kennung)
            continue
        if phase['zaehlt_nicht']:
            nicht_gezaehlt.append(f"{kennung}: {', '.join(phase['zaehlt_nicht'])}")
            continue
        for rad, klasse in phase['wechselnde_raeder'].items():
            vorher = phase['vor_dem_wechsel'].get(rad)
            if vorher != 'folgt':
                nicht_gezaehlt.append(f'{kennung}/{rad}: vor dem Wechsel nicht gefolgt ({vorher})')
                continue
            gezaehlt.append((kennung, rad, klasse, phase['zeit_bis_richtung_s'].get(rad)))
    return gezaehlt, nicht_gezaehlt, gestoert


def _klassen_zu_urteil(klassen):
    if klassen == {'folgt'}:
        return 'widerlegt', None
    if klassen <= {'alte_richtung', 'steht'}:
        return 'bestaetigt', (next(iter(klassen)) if len(klassen) == 1 else 'gemischt')
    return 'teilweise', None


def urteil(phasen, eichen_aus):
    """Vorab festgelegtes Urteil (siehe Kopf)."""
    ergebnis = {'richtungswechsel_im_lauf': 'nicht_auswertbar', 'wie_nav2': 'nicht_auswertbar'}
    h = phasen.get('H')
    if h is None or eichen_aus is None or h.get('nicht_auswertbar'):
        ergebnis['grund'] = ('Kontrolle H fehlt' if h is None else
                             f"Kontrolle H nicht auswertbar ({h.get('nicht_auswertbar')})")
        return ergebnis
    if h.get('gestoert'):
        ergebnis.update(richtungswechsel_im_lauf='gestoert', wie_nav2='gestoert',
                        grund='Kontrolle H: Befehl an der Basis weicht ab')
        return ergebnis
    if not eichen_aus['bestanden']:
        ergebnis.update(richtungswechsel_im_lauf='kontrolle_fehlgeschlagen',
                        wie_nav2='kontrolle_fehlgeschlagen', gruende=eichen_aus['gruende'])
        return ergebnis
    wechsel, nicht_w, gestoert_w = _teilurteil(phasen, OHNE_HALT)
    nav2, nicht_n, gestoert_n = _teilurteil(phasen, WIE_NAV2)
    ergebnis['nicht_gezaehlt'] = nicht_w + nicht_n
    ergebnis['gestoerte_phasen'] = gestoert_w + gestoert_n
    ergebnis['wechselnde_raeder'] = [f'{k}/{r}: {c}' for k, r, c, _ in wechsel]
    ergebnis['wie_nav2_raeder'] = [
        f'{k}/{r}: {c}, in Richtung nach ' + ('nie' if z is None else f'{z:.2f} s')
        for k, r, c, z in nav2]
    feste = [f'{k}/{r}: {c}' for k in OHNE_HALT + WIE_NAV2
             if k in phasen and k not in ergebnis['gestoerte_phasen']
             and not phasen[k].get('nicht_auswertbar') and not phasen[k].get('zaehlt_nicht')
             for r, c in phasen[k].get('feste_raeder', {}).items()]
    ergebnis['feste_raeder'] = feste
    ergebnis['feste_raeder_folgen'] = all(f.endswith(': folgt') for f in feste)
    ergebnis['register_weicht_ab'] = [
        f"{k}/{fenster['name']}/{rad}: Register {werte.get('klasse_register')}, "
        f"Encoder {werte['klasse']}"
        for k, p in phasen.items() if k != 'H' and not p.get('nicht_auswertbar')
        for fenster in p['abschnitte'] if not fenster.get('halt')
        for rad, werte in fenster['raeder'].items() if werte.get('register_weicht_ab')]
    if gestoert_w:
        ergebnis['richtungswechsel_im_lauf'] = 'gestoert'
    elif wechsel:
        status, form = _klassen_zu_urteil({c for _, _, c, _ in wechsel})
        ergebnis['richtungswechsel_im_lauf'] = status
        if form:
            ergebnis['form'] = form
    if gestoert_n:
        ergebnis['wie_nav2'] = 'gestoert'
    elif nav2:
        klassen = {c for _, _, c, _ in nav2}
        ergebnis['wie_nav2'] = next(iter(klassen)) if len(klassen) == 1 else 'gemischt'
    return ergebnis


def auswerten(proben_je_phase, zaehler, abgebrochen_in=None, luecken=None):
    """Alle Phasen auswerten: H zuerst (Eichung), dann die übrigen."""
    luecken = luecken or {}
    phasen, eichen_aus = {}, None
    if 'H' in proben_je_phase:
        phasen['H'] = auswerten_phase('H', proben_je_phase['H'], zaehler,
                                      abgebrochen=abgebrochen_in == 'H',
                                      luecke_s=luecken.get('H'))
        eichen_aus = eichen(phasen['H'])
        phasen['H']['eichung'] = eichen_aus
    for kennung, proben in proben_je_phase.items():
        if kennung != 'H':
            phasen[kennung] = auswerten_phase(kennung, proben, zaehler, eichen_aus,
                                              abgebrochen=abgebrochen_in == kennung,
                                              luecke_s=luecken.get(kennung))
    return phasen, urteil(phasen, eichen_aus)


def _rpm(wert):
    return '–' if wert is None else f'{wert:+.0f}'


def zeilen(phasen, gesamt):
    """Ausgabe für den Bericht: nur Zahlen und Klassen."""
    aus = []
    for kennung, phase in phasen.items():
        kopf = f"Phase {kennung} ({phase['beschreibung']}): {phase['proben']} Proben"
        if phase.get('groesste_sendeluecke_s') is not None:
            kopf += f", größte Sendelücke {phase['groesste_sendeluecke_s']:.2f} s"
        if phase.get('gestoert'):
            kopf += ', GESTÖRT (Befehl an der Basis weicht ab)'
        if phase.get('nicht_auswertbar'):
            kopf += f", nicht auswertbar: {phase['nicht_auswertbar']}"
        aus.append(kopf)
        for fenster in phase['abschnitte']:
            if fenster.get('halt'):
                if kennung == 'H':
                    aus.append(f"  {fenster['name']}: Halt gesehen "
                               f"{'ja' if phase.get('halt_gesehen') else 'NEIN'}")
                continue
            teile = []
            for rad in RAD:
                w = fenster['raeder'][rad]
                text = (f"{rad} Soll {_rpm(w['soll_rpm'])} Ist {_rpm(w['ist_rpm'])} "
                        f"(Register {_rpm(w['register_rpm'])}) U/min")
                if 'klasse' in w:
                    text += f" -> {w['klasse']}"
                    if w.get('ist_zu_soll') is not None:
                        text += f" ({w['ist_zu_soll']:+.2f})"
                    if w.get('register_weicht_ab'):
                        text += f", Register: {w['klasse_register']}"
                teile.append(text)
            abdeckung = '' if fenster['abgedeckt'] else ' NICHT ABGEDECKT'
            aus.append(f"  {fenster['name']} ({fenster['von_s']:.1f}-{fenster['bis_s']:.1f} s"
                       f"{abdeckung}): " + '; '.join(teile))
        if 'halt_nach_dem_wechsel' in phase:
            zeiten_text = ', '.join(
                f"{rad} {'nie' if z is None else f'{z:.2f} s'}"
                for rad, z in phase['zeit_bis_richtung_s'].items()) or '–'
            aus.append(f"  zählt nicht: {', '.join(phase['zaehlt_nicht']) or 'nein, zählt'};"
                       f" wechselnde Räder: {phase['wechselnde_raeder'] or 'keine'};"
                       f" feste Räder: {phase['feste_raeder'] or 'keine'};"
                       f" in befohlener Richtung nach: {zeiten_text}")
            for rad, reihe in phase.get('verlauf_ist_rpm', {}).items():
                aus.append(f"  Verlauf {rad} (Ist Encoder U/min je {VERLAUF_SCHRITT_S:.2f} s, "
                           f"ab {VERLAUF_VOR_S:.1f} s vor dem Wechsel): "
                           + ' '.join('–' if x is None else f'{x:+d}' for x in reihe))
        if kennung == 'H' and 'eichung' in phase:
            e = phase['eichung']
            aus.append(f"  Kontrolle {'bestanden' if e['bestanden'] else 'NICHT bestanden'}"
                       + (f": {'; '.join(e['gruende'])}" if e['gruende'] else '')
                       + f"; Vorzeichen Ist zu Soll (Encoder): {e['eichung']}"
                       + f"; Register: {e['register_eichung']}")
    text = f"URTEIL Richtungswechsel im Lauf: {gesamt['richtungswechsel_im_lauf']}"
    if gesamt.get('form'):
        text += f" (Form: {gesamt['form']})"
    aus.append(text)
    aus.append(f"WIE NAV2 (Rampe des Glätters): {gesamt['wie_nav2']}")
    for schluessel in ('wechselnde_raeder', 'feste_raeder', 'wie_nav2_raeder', 'nicht_gezaehlt',
                       'gestoerte_phasen', 'register_weicht_ab', 'gruende', 'grund'):
        if gesamt.get(schluessel):
            aus.append(f"  {schluessel}: {gesamt[schluessel]}")
    return aus


# --------------------------------------------------------------------------
# Ohne Roboter: dasselbe Programm gegen das Antriebsmodell der Simulation
# --------------------------------------------------------------------------

ZAEHLER_MODELL = 4000.0       # nur Modell: Encoder-Zählwerte je Motorumdrehung


def _sim_modul():
    pfad = Path(__file__).resolve().parents[1] / 'simulation'
    if str(pfad) not in sys.path:
        sys.path.insert(0, str(pfad))
    import raumfahrt_sim  # noqa: E402  (nur Rechnung, kein ROS)
    return raumfahrt_sim


def modell_proben(form, programm=PROGRAMM, register_rechts=-1, encoder=(1, 1),
                  register='tempo'):
    """Proben wie aus state_json, gerechnet mit ``Ess23Antrieb``.

    ``register_rechts=-1`` bildet ``invert_right`` nach (Soll, Register und
    Encoder des rechten Rads im Bezug des Registers); ``encoder`` dreht die
    Zählrichtung je Rad (nur Tests: die Eichung in H muss das auffangen).
    ``register``: was 0x000C zeigt – ``tempo`` (das wirkliche Tempo) oder
    ``sollwert`` (der geschriebene Sollwert, wie in AP-06 R17 gesehen)."""
    sim = _sim_modul()
    antrieb = sim.Ess23Antrieb(anfahr_ms=ANFAHR_MS, richtungswechsel=form)
    dt, je_phase = 0.01, {}
    zaehler = [0.0, 0.0]
    bezug = (1, register_rechts)

    def laufen(befehl, dauer, proben=None, t0=0.0):
        reg = [antrieb.tempo[0], antrieb.tempo[1]]
        schritte = int(round(dauer / dt))
        for s in range(schritte):
            t = t0 + s * dt
            antrieb.schritt(befehl, dt)
            for i in range(2):
                zaehler[i] += antrieb.tempo[i] * dt / 60.0 * ZAEHLER_MODELL
            if s % 5 == 0:                       # Radsensoren mit 20 Hz
                reg = ([antrieb.tempo[0], antrieb.tempo[1]] if register == 'tempo'
                       else list(antrieb.sollwert_rpm(befehl)))
                enc = tuple(int(round(encoder[i] * bezug[i] * zaehler[i])) & 0xFFFFFFFF
                            for i in range(2))
            if proben is not None and s % 2 == 0:   # state_json mit 50 Hz
                soll = antrieb.sollwert_rpm(befehl)
                proben.append({
                    't': round(t, 4),
                    'soll': tuple(float(bezug[i] * soll[i]) for i in range(2)),
                    'reg': tuple(float(bezug[i] * reg[i]) for i in range(2)),
                    'enc': enc, 'cmd': (float(befehl[0]), float(befehl[1])),
                    'aus': False, 'ok': True})

    laufen((0.0, 0.0), PAUSE_S)
    for kennung in programm:
        proben = []
        for t, v, w in sollfolge(kennung):
            laufen((v, w), 1.0 / RATE_HZ, proben, t)
        je_phase[kennung] = proben
        laufen((0.0, 0.0), PAUSE_S)
    return je_phase


# --------------------------------------------------------------------------
# Mit Roboter
# --------------------------------------------------------------------------

def zustand_gruende(daten):
    """Gründe aus state_json, warum die Probe nicht starten oder weiterlaufen darf."""
    if not isinstance(daten, dict):
        return ['kein Zustand von base_hardware']
    gruende = []
    if daten.get('dry_run') is not False:
        gruende.append('base_hardware ohne Antrieb (dry_run)')
    if daten.get('allow_rs485') is not True:
        gruende.append('base_hardware ohne RS485-Ausgabe (allow_rs485 aus)')
    erholung = daten.get('encoder_timing_recovery')
    if isinstance(erholung, dict) and erholung.get('fault_latched'):
        gruende.append(f"Basis gesperrt bis Neustart ({erholung.get('fault_reason')})")
    if daten.get('rs485_ready') is not True:
        gruende.append('RS485 nicht bereit')
    if daten.get('encoder_feedback_ok') is not True:
        gruende.append('Radsensoren nicht gesund (encoder_feedback_ok)')
    if daten.get('encoder_config_fault_latched'):
        gruende.append('Radsensoren: Konfigurationsfehler gesperrt')
    if daten.get('feedback_output_fault_latched'):
        gruende.append('Ausgabe der Radsensoren gesperrt')
    for schluessel in ('encoder_position_left_u32', 'encoder_position_right_u32'):
        if _ganz(daten.get(schluessel)) is None:
            gruende.append(f'{schluessel} fehlt')
    if zaehler_aus_zustand(daten) is None:
        gruende.append('encoder_counts_per_motor_revolution fehlt')
    return gruende


def kreisel_mittel(werte, jetzt, fenster=KREISEL_FENSTER_S):
    """Mittlere Drehrate des Kreisels der letzten ``fenster`` Sekunden oder None."""
    teil = [w for t, w in werte if jetzt - fenster <= t <= jetzt]
    return _mittel(teil) if len(teil) >= 3 else None


def fremde_teilnehmer(namen, erlaubt):
    return sorted(n for n in namen if n not in erlaubt)


def _parameterwert(wert):
    """rcl_interfaces/ParameterValue -> Python (bool, int, double, string)."""
    return {1: getattr(wert, 'bool_value', None), 2: getattr(wert, 'integer_value', None),
            3: getattr(wert, 'double_value', None),
            4: getattr(wert, 'string_value', None)}.get(getattr(wert, 'type', 0))


def ros_lauf(args, programm, nur_vorpruefung=False):
    """Vorprüfung und (ohne ``nur_vorpruefung``) das Programm am Roboter.

    Liefert immer ein Ergebnis (auch nach Signal oder Fehler); Nullbefehle nur,
    wenn das Programm begonnen hat."""
    stopp = {'grund': None}

    def anfrage(signum, _frame):
        stopp['grund'] = stopp['grund'] or f'Signal {signum}'

    import rclpy
    from geometry_msgs.msg import Twist
    from rcl_interfaces.srv import GetParameters
    from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy, qos_profile_sensor_data
    from sensor_msgs.msg import Imu
    from std_msgs.msg import Bool, String

    # Eigene Signalbehandlung: rclpy darf den Kontext bei SIGINT nicht beenden,
    # sonst schlägt das Senden der Nullbefehle fehl (Gegenprüfung K-6h).
    try:
        from rclpy.signals import SignalHandlerOptions
        rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
    except (ImportError, TypeError):
        rclpy.init()
    signal.signal(signal.SIGINT, anfrage)
    signal.signal(signal.SIGTERM, anfrage)
    node = rclpy.create_node(KNOTEN, start_parameter_services=False)
    z = {'daten': None, 'zeit': None, 'proben': None, 'beginn': None, 'kreisel': deque(),
         'kreisel_zeit': None, 'notaus': None, 'empfangen': 0, 'gesendet': 0,
         'json_fehler': 0, 'gestartet': False, 'stand': None}

    def on_zustand(msg):
        jetzt = time.monotonic()
        try:
            daten = json.loads(msg.data)
        except ValueError:
            z['json_fehler'] += 1
            return
        z['daten'], z['zeit'] = daten, jetzt
        if z['proben'] is not None:
            z['proben'].append(probe_aus_zustand(daten, jetzt - z['beginn']))
        if z['stand'] is not None:
            z['stand'].append(probe_aus_zustand(daten, jetzt))

    def on_kreisel(msg):
        jetzt = time.monotonic()
        z['kreisel'].append((jetzt, float(msg.angular_velocity.z)))
        while z['kreisel'] and z['kreisel'][0][0] < jetzt - 2.0:
            z['kreisel'].popleft()
        z['kreisel_zeit'] = jetzt

    def on_befehl(_):
        z['empfangen'] += 1

    latched = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE,
                         durability=DurabilityPolicy.TRANSIENT_LOCAL)
    node.create_subscription(String, ZUSTAND_TOPIC, on_zustand, 50)
    node.create_subscription(Imu, KREISEL_TOPIC, on_kreisel, qos_profile_sensor_data)
    node.create_subscription(Bool, NOTAUS_TOPIC, lambda m: z.update(notaus=bool(m.data)), latched)
    node.create_subscription(Twist, BEFEHL_TOPIC, on_befehl, 50)
    pub = node.create_publisher(Twist, BEFEHL_TOPIC, 10)

    def sende(v, w):
        msg = Twist()
        msg.linear.x, msg.angular.z = float(v), float(w)
        pub.publish(msg)
        z['gesendet'] += 1

    def takt():
        ende = time.monotonic() + 1.0 / RATE_HZ
        while True:
            rest = ende - time.monotonic()
            if rest <= 0:
                return
            rclpy.spin_once(node, timeout_sec=rest)

    def halt(sekunden):
        ende = time.monotonic() + sekunden
        while time.monotonic() < ende:
            sende(0.0, 0.0)
            takt()

    def stoerung():
        jetzt = time.monotonic()
        if stopp['grund']:
            return stopp['grund']
        if z['notaus'] is True:
            return 'NOT-AUS gemeldet'
        if z['zeit'] is None or jetzt - z['zeit'] > ZUSTAND_MAX_ALTER_S:
            return 'Zustand von base_hardware fehlt oder ist veraltet'
        gruende = zustand_gruende(z['daten'])
        if gruende:
            return 'base_hardware: ' + '; '.join(gruende)
        if z['kreisel_zeit'] is None or jetzt - z['kreisel_zeit'] > KREISEL_MAX_ALTER_S:
            return 'Kreisel fehlt oder ist veraltet'
        mittel = kreisel_mittel(z['kreisel'], jetzt)
        if mittel is not None and abs(mittel) > KREISEL_GRENZE:
            return (f'Kreisel misst Drehung ({mittel:+.3f} rad/s): Amadeus ist nicht '
                    'aufgebockt oder steht nicht fest')
        fremd = max(0, z['empfangen'] - z['gesendet'])
        if fremd > FREMD_MAX:
            return f'fremder Sender auf {BEFEHL_TOPIC} ({fremd} Nachrichten über den eigenen)'
        return None

    def parameter():
        client = node.create_client(GetParameters, f'/{BASIS}/get_parameters')
        if not client.wait_for_service(timeout_sec=3.0):
            return None
        werte = {}
        # Je Name eine Anfrage: Ein unbekannter Name leert sonst die ganze Antwort.
        for name in ('accel_ms', 'decel_ms', 'invert_left', 'invert_right', 'gear_ratio',
                     'wheel_separation_m', 'wheel_radius_m', 'modbus_write_period_s'):
            anfrage_p = GetParameters.Request()
            anfrage_p.names = [name]
            zukunft = client.call_async(anfrage_p)
            rclpy.spin_until_future_complete(node, zukunft, timeout_sec=3.0)
            antwort = zukunft.result() if zukunft.done() else None
            werte[name] = (_parameterwert(antwort.values[0])
                           if antwort is not None and len(antwort.values) == 1 else None)
        return werte

    ergebnis = {'schema': SCHEMA, 'werkzeug': WERKZEUG, 'freigabe': FREIGABE,
                'aufgebockt_bestaetigt': bool(args.aufgebockt),
                'zeit': time.strftime('%Y-%m-%dT%H:%M:%S'), 'programm': list(programm),
                'vorpruefung': [], 'abbruch': None, 'abgebrochen_in': None,
                'proben': {}, 'sendeluecken_s': {}, 'zaehler_je_umdrehung': None}
    try:
        frist = time.monotonic() + WARTEN_S
        while (time.monotonic() < frist and not stopp['grund']
               and (z['daten'] is None or z['kreisel_zeit'] is None)):
            rclpy.spin_once(node, timeout_sec=0.1)
        gruende = []
        werte = parameter() if not stopp['grund'] else None
        ergebnis['parameter_basis'] = werte
        if werte is None:
            gruende.append(f'Parameter von {BASIS} nicht lesbar (läuft base_hardware?)')
        elif werte.get('accel_ms') != ANFAHR_MS:
            gruende.append(f"Anfahrzeit {werte.get('accel_ms')} ms statt {ANFAHR_MS} ms "
                           '(hwt601_accel_ms:=100 fehlt)')
        # Lauschen: auf /cmd_vel darf niemand außer dem Werkzeug senden; dabei
        # stehen die Räder laut Encoder still.
        z['empfangen'], z['stand'] = 0, []
        frist = time.monotonic() + LAUSCHEN_S
        while time.monotonic() < frist and not stopp['grund']:
            rclpy.spin_once(node, timeout_sec=0.05)
        stand, z['stand'] = z['stand'], None
        ergebnis['vor_dem_start_fremde_nachrichten'] = z['empfangen']
        if z['empfangen']:
            gruende.append(f"auf {BEFEHL_TOPIC} sendet schon jemand ({z['empfangen']} "
                           f'Nachrichten in {LAUSCHEN_S:.0f} s)')
        hoerer = [i.node_name for i in node.get_subscriptions_info_by_topic(BEFEHL_TOPIC)]
        sender = [i.node_name for i in node.get_publishers_info_by_topic(BEFEHL_TOPIC)]
        ergebnis['befehl_hoerer'], ergebnis['befehl_sender'] = sorted(hoerer), sorted(sender)
        if BASIS not in hoerer:
            gruende.append(f'base_hardware hört nicht auf {BEFEHL_TOPIC}')
        if fremde_teilnehmer(hoerer, {BASIS, KNOTEN}):
            gruende.append(f'fremde Empfänger auf {BEFEHL_TOPIC}: '
                           f'{fremde_teilnehmer(hoerer, {BASIS, KNOTEN})}')
        if fremde_teilnehmer(sender, {KNOTEN}):
            gruende.append(f'fremde Sender auf {BEFEHL_TOPIC}: '
                           f'{fremde_teilnehmer(sender, {KNOTEN})}')
        jetzt = time.monotonic()
        zaehler = zaehler_aus_zustand(z['daten'])
        ergebnis['zaehler_je_umdrehung'] = zaehler
        if z['zeit'] is None or jetzt - z['zeit'] > ZUSTAND_MAX_ALTER_S:
            gruende.append('Zustand von base_hardware fehlt oder ist veraltet')
        else:
            gruende += zustand_gruende(z['daten'])
            raeder = {}
            for i, rad in enumerate(RAD):
                rpm = encoder_rpm(stand, stand[0]['t'], stand[-1]['t'], i, zaehler) \
                    if stand else None
                register = _zahl(z['daten'].get(('meas_motor_rpm_left',
                                                 'meas_motor_rpm_right')[i]))
                raeder[rad] = {'encoder_rpm': None if rpm is None else round(rpm, 2),
                               'register_rpm': register}
                if rpm is None:
                    gruende.append(f'Rad {rad}: Stillstand nicht messbar (Encoder)')
                elif abs(rpm) > STEHEN_RPM:
                    gruende.append(f'Rad {rad} dreht schon ({rpm:+.1f} U/min, Encoder)')
            ergebnis['raeder_im_stand'] = raeder
        if z['kreisel_zeit'] is None or jetzt - z['kreisel_zeit'] > KREISEL_MAX_ALTER_S:
            gruende.append(f'Kreisel fehlt oder ist veraltet ({KREISEL_TOPIC})')
        else:
            mittel = kreisel_mittel(z['kreisel'], jetzt, 1.0)
            if mittel is not None and abs(mittel) > KREISEL_GRENZE:
                gruende.append(f'Kreisel meldet Drehung im Stand ({mittel:+.3f} rad/s)')
        if z['notaus'] is True:
            gruende.append('NOT-AUS gemeldet')
        if stopp['grund']:
            gruende.append(f"{stopp['grund']} vor dem Start")
        ergebnis['vorpruefung'] = gruende
        if gruende:
            ergebnis['abbruch'] = 'vor dem Start: ' + '; '.join(gruende)
        elif nur_vorpruefung:
            print('Vorprüfung frei (nur Vorprüfung: kein Befehl gesendet).', flush=True)
        else:
            print('Vorprüfung frei; Probe beginnt.', flush=True)
            z['gestartet'] = True
            halt(1.0)
            for kennung in programm:
                print(f'Phase {kennung}: {PHASEN[kennung][0]}', flush=True)
                befehle = sollfolge(kennung)
                dauer = len(befehle) / RATE_HZ
                z['proben'], z['beginn'] = [], time.monotonic()
                ergebnis['proben'][kennung] = z['proben']
                grund, letzte, luecke = None, None, 0.0
                while True:
                    t = time.monotonic() - z['beginn']
                    if t >= dauer:
                        break
                    grund = stoerung()
                    if grund:
                        break
                    k = min(int(t * RATE_HZ), len(befehle) - 1)
                    sende(befehle[k][1], befehle[k][2])
                    jetzt = time.monotonic()
                    if letzte is not None:
                        luecke = max(luecke, jetzt - letzte)
                    letzte = jetzt
                    takt()
                z['proben'] = None
                ergebnis['sendeluecken_s'][kennung] = round(luecke, 3)
                if grund:
                    ergebnis['abbruch'] = f'Phase {kennung}: {grund}'
                    ergebnis['abgebrochen_in'] = kennung
                    halt(1.0)
                    break
                halt(PAUSE_S)
                if stopp['grund']:
                    ergebnis['abbruch'] = f"nach Phase {kennung}: {stopp['grund']}"
                    break
    except Exception as fehler:  # noqa: BLE001 - erst Nullbefehle, dann melden
        ergebnis['abbruch'] = f'Fehler: {type(fehler).__name__}: {fehler}'
        if z['proben'] is not None:
            ergebnis['abgebrochen_in'] = next(
                (k for k, v in ergebnis['proben'].items() if v is z['proben']), None)
    finally:
        try:
            if z['gestartet']:
                halt(1.0)
        finally:
            ergebnis['fremde_nachrichten'] = max(0, z['empfangen'] - z['gesendet'])
            ergebnis['json_fehler'] = z['json_fehler']
            node.destroy_node()
            rclpy.try_shutdown()
    return ergebnis


# --------------------------------------------------------------------------

def _programm(text):
    gewaehlt = [k.strip().upper() for k in text.split(',') if k.strip()]
    if (not gewaehlt or gewaehlt[0] != 'H' or len(set(gewaehlt)) != len(gewaehlt)
            or any(k not in PHASEN for k in gewaehlt)):
        return None
    return tuple(gewaehlt)


def _schreiben(pfad, ergebnis):
    os.makedirs(os.path.dirname(os.path.abspath(pfad)), exist_ok=True)
    with open(pfad, 'w', encoding='utf-8') as handle:
        json.dump(ergebnis, handle, ensure_ascii=False, indent=1)


def _auswerten_und_zeigen(ergebnis):
    proben = {k: [dict(p, soll=tuple(p['soll']), reg=tuple(p['reg']), enc=tuple(p['enc']),
                       cmd=tuple(p['cmd'])) for p in v]
              for k, v in (ergebnis.get('proben') or {}).items()}
    phasen, gesamt = auswerten(proben, ergebnis.get('zaehler_je_umdrehung'),
                               ergebnis.get('abgebrochen_in'), ergebnis.get('sendeluecken_s'))
    ergebnis['phasen'], ergebnis['urteil'] = phasen, gesamt
    if ergebnis.get('abbruch'):
        print(f"ABBRUCH: {ergebnis['abbruch']}")
    for zeile in zeilen(phasen, gesamt):
        print(zeile)
    return gesamt


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('--freigabe', default='', help=f'muss genau {FREIGABE} sein')
    parser.add_argument('--aufgebockt', action='store_true',
                        help='Amadeus steht aufgebockt, beide Räder hängen frei')
    parser.add_argument('--json', help='Ergebnis mit Proben (lokal, nicht ins Repo)')
    parser.add_argument('--phasen', default=','.join(PROGRAMM),
                        help='Auswahl und Reihenfolge, beginnt immer mit H (Vorgabe: H,W,U,F,R,A)')
    parser.add_argument('--modell', choices=('frei', 'betrag', 'null'),
                        help='ohne Roboter: gegen das Antriebsmodell der Simulation')
    parser.add_argument('--neu-auswerten', metavar='DATEI',
                        help='gespeicherte Proben eines Laufs neu auswerten (ohne Roboter)')
    parser.add_argument('--nur-vorpruefung', action='store_true',
                        help='nur die Prüfungen vor dem Start, sendet keinen Befehl')
    args = parser.parse_args(argv)
    programm = _programm(args.phasen)
    if programm is None:
        print(f'Unbekanntes Programm {args.phasen!r}: Phasen aus {", ".join(PHASEN)}, '
              'jede höchstens einmal, H zuerst.', file=sys.stderr)
        return 2
    if args.neu_auswerten:
        with open(args.neu_auswerten, encoding='utf-8') as handle:
            ergebnis = json.load(handle)
        _auswerten_und_zeigen(ergebnis)
        return 0
    if args.modell:
        ergebnis = {'schema': SCHEMA, 'werkzeug': WERKZEUG, 'modell': args.modell,
                    'programm': list(programm), 'abbruch': None, 'abgebrochen_in': None,
                    'zaehler_je_umdrehung': ZAEHLER_MODELL,
                    'proben': modell_proben(args.modell, programm)}
        print(f'Modell (ohne Roboter): richtungswechsel={args.modell}')
        _auswerten_und_zeigen(ergebnis)
        if args.json:
            _schreiben(args.json, ergebnis)
        return 0
    if args.nur_vorpruefung:
        ergebnis = ros_lauf(args, programm, nur_vorpruefung=True)
        print(f"Vorprüfung: {'; '.join(ergebnis['vorpruefung']) or 'frei'}")
        print(f"Parameter der Basis: {ergebnis.get('parameter_basis')}")
        print(f"Auf {BEFEHL_TOPIC}: Empfänger {ergebnis.get('befehl_hoerer')}, "
              f"Sender {ergebnis.get('befehl_sender')}")
        print(f"Räder im Stand: {ergebnis.get('raeder_im_stand')}")
        return 0 if not ergebnis['vorpruefung'] else 1
    if args.freigabe != FREIGABE or not args.aufgebockt:
        print(f'Keine Bewegung: --freigabe {FREIGABE} und --aufgebockt sind beide nötig.',
              file=sys.stderr)
        return 2
    if not args.json:
        print('Keine Bewegung: --json fehlt (die Proben müssen gespeichert werden).',
              file=sys.stderr)
        return 2
    ergebnis = ros_lauf(args, programm)
    try:
        _auswerten_und_zeigen(ergebnis)
    except Exception as fehler:  # noqa: BLE001 - die Proben werden trotzdem gespeichert
        print(f'Auswertung fehlgeschlagen: {type(fehler).__name__}: {fehler}')
    finally:
        _schreiben(args.json, ergebnis)
    return 0 if ergebnis['abbruch'] is None else 1


if __name__ == '__main__':
    sys.exit(main())

"""Antriebsprobe K-6h (Richtungswechsel im Lauf): Programm, Auswertung, Schutz.

Ohne ROS laufen Programm, Auswertung und Urteil (synthetische Proben und, wenn
die Simulation importierbar ist, das Antriebsmodell). Mit
ANTRIEBSPROBE_ROS_TEST=1 läuft das Werkzeug zusätzlich über ROS gegen eine
nachgebildete Basis in einer eigenen Domäne (nur lokal).
"""
import json
import math
import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

import antriebsprobe_richtung as ar

HIER = Path(__file__).resolve().parent
QUELLE = (HIER / 'antriebsprobe_richtung.py').read_text(encoding='utf-8')
PARAMS = (HIER.parents[1] / 'src' / 'base_hardware' / 'config'
          / 'base_hardware_params.yaml').read_text(encoding='utf-8')


def _param(name):
    return float(re.search(rf'^\s*{name}:\s*([-0-9.]+)', PARAMS, re.M).group(1))


RADIUS, ABSTAND, GETRIEBE = _param('wheel_radius_m'), _param('wheel_separation_m'), _param('gear_ratio')


def register_rpm(v, w):
    """Ganzzahlige Motordrehzahl je Rad wie base_hardware (invert_right: true)."""
    umfang = 2 * math.pi * RADIUS
    links = (v - w * ABSTAND / 2) / umfang * 60 * GETRIEBE
    rechts = -(v + w * ABSTAND / 2) / umfang * 60 * GETRIEBE
    return int(round(links)), int(round(rechts))


def _sim_da():
    try:
        ar._sim_modul()
        return True
    except Exception:  # noqa: BLE001 - ohne scipy/numpy (z. B. Jetson) nur ohne Modell
        return False


SIM = _sim_da()


# --------------------------------------------------------------------------
# Freigabe und Programm
# --------------------------------------------------------------------------

def test_nichts_bewegt_sich_ohne_freigabewort_und_aufgebockt(capsys, tmp_path):
    ziel = str(tmp_path / 'x.json')
    assert ar.main(['--json', ziel]) == 2
    assert ar.main(['--freigabe', 'k-6h', '--aufgebockt', '--json', ziel]) == 2
    assert ar.main(['--freigabe', 'K-6h', '--json', ziel]) == 2
    assert ar.main(['--freigabe', 'K-6h', '--aufgebockt']) == 2
    fehler = capsys.readouterr().err
    assert 'Keine Bewegung' in fehler and '--aufgebockt' in fehler
    assert not (tmp_path / 'x.json').exists()


def test_programm_beginnt_immer_mit_der_kontrolle(capsys):
    assert ar._programm('H,W,U,F,R,A') == ('H', 'W', 'U', 'F', 'R', 'A')
    assert ar._programm('h, w') == ('H', 'W')
    for falsch in ('W,H', 'H,H', 'H,Z', '', 'W'):
        assert ar._programm(falsch) is None
    assert ar.main(['--freigabe', 'K-6h', '--aufgebockt', '--phasen', 'W',
                    '--json', '/nonexistent/x.json']) == 2
    assert 'H zuerst' in capsys.readouterr().err


def test_glaetten_wie_nav2_auch_durch_null():
    # Anfahren mit max_accel, Bremsen mit max_decel, durch null hindurch Bremsen.
    assert ar.glaetten((0.0, 0.2), (0.0, 0.0)) == pytest.approx((0.0, 0.015))
    assert ar.glaetten((0.0, -0.2), (0.0, 0.2)) == pytest.approx((0.0, 0.17))
    assert ar.glaetten((0.0, -0.2), (0.0, 0.01)) == pytest.approx((0.0, -0.02))
    assert ar.glaetten((0.05, 0.0), (0.0, 0.2)) == pytest.approx((0.006, 0.17))
    assert ar.glaetten((0.0, 0.0), (0.0, 0.004)) == (0.0, 0.0)


@pytest.mark.parametrize('kennung,wechselnde', [
    ('W', (0, 1)), ('U', (0,)), ('F', (0,)), ('R', (0, 1)), ('A', (0,))])
def test_jede_phase_ohne_halt_wechselt_im_lauf(kennung, wechselnde):
    """Im Übergang ist nie ein Schritt mit beiden Sollwerten null (sonst sendete
    base_hardware Stopp und einen neuen Startimpuls); genau die erwarteten Räder
    wechseln das Vorzeichen."""
    befehle = ar.sollfolge(kennung)
    teile = ar.abschnitte(kennung)
    beginn = teile[1][0]
    vorher = register_rpm(*[b for b in befehle if b[0] < beginn][-1][1:])
    nachher = register_rpm(*befehle[-1][1:])
    for t, v, w in befehle:
        if t >= 0.5:
            assert register_rpm(v, w) != (0, 0), (kennung, t)
    gewechselt = tuple(i for i in range(2) if vorher[i] * nachher[i] < 0)
    assert gewechselt == wechselnde
    if teile[1][4]:          # Sprung: der erste Befehl ist schon der Zielwert
        erster = [b for b in befehle if b[0] >= beginn - 1e-9][0]
        assert (erster[1], erster[2]) == teile[1][2]
    else:                    # Rampe: der Wechsel dauert wie im Glätter
        assert len({(round(v, 4), round(w, 4)) for t, v, w in befehle
                    if beginn <= t < beginn + 0.6}) > 5


def test_kontrolle_haelt_wirklich_an():
    befehle = ar.sollfolge('H')
    halt = [t for t, v, w in befehle if register_rpm(v, w) == (0, 0)]
    assert len(halt) >= 20 * 1.0          # mindestens 1 s beide Sollwerte null
    assert all(3.0 <= t < 5.0 for t in halt)


def test_programm_ist_kurz_und_langsam():
    gesamt = sum(len(ar.sollfolge(k)) / ar.RATE_HZ + ar.PAUSE_S for k in ar.PROGRAMM)
    assert gesamt < 90
    for kennung in ar.PROGRAMM:
        for _, v, w in ar.sollfolge(kennung):
            assert abs(v) <= ar.V_FAHR + 1e-9 and abs(w) <= ar.W_DREH + 1e-9
            assert v >= 0.0                # nie rückwärts


# --------------------------------------------------------------------------
# Auswertung mit synthetischen Proben
# --------------------------------------------------------------------------

def _proben(kennung, rad_verhalten, messung=(1, 1), encoder=(1, 1), cmd_versatz=0.0,
            halt_bei=None):
    """Proben mit 50 Hz: Ist folgt dem Sollwert nach 0,3 s (``folgt``), läuft
    in der alten Richtung weiter (``alt``) oder steht (``null``)."""
    befehle = ar.sollfolge(kennung)
    teile = ar.abschnitte(kennung)
    beginn = teile[1][0] if kennung != 'H' else None
    proben, zaehler, ist_vorher = [], [0.0, 0.0], [0.0, 0.0]
    for k in range(len(befehle) * 5 // 2):
        t = k * 0.02
        b = befehle[min(int(t * ar.RATE_HZ), len(befehle) - 1)]
        soll = list(register_rpm(b[1], b[2]))
        if halt_bei is not None and halt_bei <= t <= halt_bei + 0.1:
            soll = [0, 0]
        alt = befehle[max(0, min(int((t - 0.3) * ar.RATE_HZ), len(befehle) - 1))]
        verzoegert = register_rpm(alt[1], alt[2])
        ist = []
        for i in range(2):
            wert = verzoegert[i]
            if beginn is not None and t >= beginn and rad_verhalten[i] != 'folgt':
                if wert * ist_vorher[i] < 0 or (wert and not ist_vorher[i]):
                    wert = (abs(wert) * (1 if ist_vorher[i] > 0 else -1)
                            if rad_verhalten[i] == 'alt' else 0.0)
            ist.append(float(wert))
        ist_vorher = [x if x else ist_vorher[i] for i, x in enumerate(ist)] \
            if beginn is not None and t >= beginn else ist
        for i in range(2):
            zaehler[i] += encoder[i] * ist[i] * 0.02 / 60 * 4000
        proben.append({'t': round(t, 4), 'soll': (float(soll[0]), float(soll[1])),
                       'ist': (messung[0] * ist[0], messung[1] * ist[1]),
                       'enc': tuple(int(round(z)) & 0xFFFFFFFF for z in zaehler),
                       'cmd': (b[1] + cmd_versatz, b[2])})
    return proben


def _alles(verhalten, **art):
    je_phase = {'H': _proben('H', ('folgt', 'folgt'), **{k: v for k, v in art.items()
                                                         if k in ('messung', 'encoder')})}
    for kennung in ('W', 'U', 'F', 'R', 'A'):
        je_phase[kennung] = _proben(kennung, verhalten, **art)
    return ar.auswerten(je_phase)


def test_synthetisch_folgt_heisst_widerlegt():
    phasen, gesamt = _alles(('folgt', 'folgt'))
    assert phasen['H']['eichung']['bestanden'], phasen['H']['eichung']
    assert gesamt['richtungswechsel_im_lauf'] == 'widerlegt', gesamt
    assert gesamt['wie_nav2'] == 'folgt'
    assert gesamt['feste_raeder_folgen'] is True
    assert phasen['W']['zeit_bis_richtung_s']['links'] < 1.0


def test_synthetisch_alte_richtung_und_steht():
    _, gesamt = _alles(('alt', 'alt'))
    assert gesamt['richtungswechsel_im_lauf'] == 'bestaetigt'
    assert gesamt['form'] == 'alte_richtung'
    assert gesamt['wie_nav2'] == 'alte_richtung'
    _, gesamt = _alles(('null', 'null'))
    assert (gesamt['richtungswechsel_im_lauf'], gesamt['form']) == ('bestaetigt', 'steht')


def test_vorzeichen_des_registers_wird_in_h_geeicht():
    """Meldet 0x000C ein Rad mit umgekehrtem Vorzeichen, ändert das kein Urteil."""
    phasen, gesamt = _alles(('alt', 'alt'), messung=(-1, 1), encoder=(-1, 1))
    assert phasen['H']['eichung']['eichung'] == {'links': -1, 'rechts': 1}
    assert gesamt['richtungswechsel_im_lauf'] == 'bestaetigt'
    _, gesamt = _alles(('folgt', 'folgt'), messung=(1, -1), encoder=(1, -1))
    assert gesamt['richtungswechsel_im_lauf'] == 'widerlegt'


def test_encoder_gegen_register_heisst_widerspruechlich():
    # Encoder zählt wie in H, aber das Register meldet nach dem Wechsel das Gegenteil.
    je_phase = {'H': _proben('H', ('folgt', 'folgt'))}
    w = _proben('W', ('folgt', 'folgt'))
    beginn = ar.abschnitte('W')[1][0]
    for p in w:
        if p['t'] >= beginn + 0.5:
            p['ist'] = (-p['ist'][0], -p['ist'][1])
    je_phase['W'] = w
    phasen, gesamt = ar.auswerten(je_phase)
    assert phasen['W']['wechselnde_raeder'] == {'links': 'widerspruch', 'rechts': 'widerspruch'}
    assert gesamt['richtungswechsel_im_lauf'] == 'widerspruechlich'


def test_fremder_befehl_an_der_basis_heisst_gestoert():
    _, gesamt = _alles(('folgt', 'folgt'), cmd_versatz=0.03)
    assert gesamt['richtungswechsel_im_lauf'] == 'gestoert'


def test_halt_im_uebergang_zaehlt_nicht():
    je_phase = {'H': _proben('H', ('folgt', 'folgt')),
                'W': _proben('W', ('alt', 'alt'), halt_bei=ar.abschnitte('W')[1][0] + 0.2),
                'U': _proben('U', ('alt', 'alt'))}
    phasen, gesamt = ar.auswerten(je_phase)
    assert phasen['W']['halt_im_uebergang'] is True
    assert 'W: Halt im Übergang' in gesamt['nicht_gezaehlt']
    assert gesamt['richtungswechsel_im_lauf'] == 'bestaetigt'
    assert gesamt['wechselnde_raeder'] == ['U/links: alte_richtung']


def test_kontrolle_ohne_folgen_verhindert_ein_urteil():
    h = _proben('H', ('folgt', 'folgt'))
    for p in h:
        p['ist'] = (0.0, p['ist'][1])
    phasen, gesamt = ar.auswerten({'H': h, 'W': _proben('W', ('alt', 'alt'))})
    assert gesamt['richtungswechsel_im_lauf'] == 'kontrolle_fehlgeschlagen'
    assert any(g.startswith('links') for g in gesamt['gruende'])
    _, gesamt = ar.auswerten({'W': _proben('W', ('alt', 'alt'))})
    assert gesamt['richtungswechsel_im_lauf'] == 'nicht_auswertbar'


def test_einordnen_und_entfalten():
    assert ar.einordnen(60.0, 58.0) == ('folgt', 0.967)
    assert ar.einordnen(60.0, -60.0) == ('alte_richtung', -1.0)
    assert ar.einordnen(60.0, 3.0) == ('steht', 0.05)
    assert ar.einordnen(60.0, 30.0)[0] == 'unklar'
    assert ar.einordnen(60.0, 60.0, -1) == ('alte_richtung', -1.0)
    assert ar.einordnen(1.0, 1.0) == ('kein_sollwert', None)
    assert ar.einordnen(None, 1.0) == ('keine_daten', None)
    assert ar.entfalten([0xFFFFFFF0, 0xFFFFFFFE, 0x00000004, 0x0000000A]) == [0, 14, 20, 26]
    assert ar.entfalten([10, 4, 0xFFFFFFFE]) == [0, -6, -12]


def test_zustand_und_kreisel():
    gut = {'dry_run': False, 'allow_rs485': True, 'rs485_ready': True,
           'encoder_feedback_ok': True, 'meas_motor_rpm_left': 0.0,
           'meas_motor_rpm_right': 0.0, 'encoder_position_left_u32': 5,
           'encoder_position_right_u32': 7}
    assert ar.zustand_gruende(gut) == []
    assert ar.zustand_gruende(None) == ['kein Zustand von base_hardware']
    assert any('dry_run' in g for g in ar.zustand_gruende(dict(gut, dry_run=True)))
    assert any('encoder_feedback_ok' in g
               for g in ar.zustand_gruende(dict(gut, encoder_feedback_ok=False)))
    assert any('meas_motor_rpm_left' in g
               for g in ar.zustand_gruende(dict(gut, meas_motor_rpm_left=None)))
    assert any('encoder_position_right_u32' in g
               for g in ar.zustand_gruende(dict(gut, encoder_position_right_u32=True)))
    werte = [(10.0 + i * 0.02, 0.2) for i in range(50)]
    assert ar.kreisel_mittel(werte, 11.0) == pytest.approx(0.2)
    assert ar.kreisel_mittel(werte, 20.0) is None
    assert ar.fremde_teilnehmer(['base_hardware', 'x', 'antriebsprobe_richtung'],
                                {ar.BASIS, ar.KNOTEN}) == ['x']


def test_werkzeug_sendet_nur_auf_cmd_vel():
    assert QUELLE.count('create_publisher(') == 1
    assert 'create_publisher(Twist, BEFEHL_TOPIC' in QUELLE
    assert ar.BEFEHL_TOPIC == '/cmd_vel'
    assert 'create_service' not in QUELLE and 'set_parameters' not in QUELLE.lower()


# --------------------------------------------------------------------------
# Gegen das Antriebsmodell der Simulation (ohne ROS)
# --------------------------------------------------------------------------

@pytest.mark.skipif(not SIM, reason='Simulation nicht importierbar (numpy/scipy/yaml)')
@pytest.mark.parametrize('form,urteil,wie_nav2', [
    ('frei', 'widerlegt', 'folgt'), ('betrag', 'bestaetigt', 'alte_richtung'),
    ('null', 'bestaetigt', 'steht')])
def test_modell_unterscheidet_die_drei_formen(form, urteil, wie_nav2):
    phasen, gesamt = ar.auswerten(ar.modell_proben(form))
    assert phasen['H']['eichung']['bestanden']
    assert gesamt['richtungswechsel_im_lauf'] == urteil, gesamt
    assert gesamt['wie_nav2'] == wie_nav2
    assert gesamt['feste_raeder_folgen'] is True
    assert not gesamt['nicht_gezaehlt'] and not gesamt['vor_dem_wechsel_nicht_gefolgt']
    if form == 'frei':
        assert all(z is not None and z < 4.0 for p in ('R', 'A')
                   for z in phasen[p]['zeit_bis_richtung_s'].values())
    else:
        assert all(z is None for p in ('W', 'U', 'F', 'R', 'A')
                   for z in phasen[p]['zeit_bis_richtung_s'].values())


@pytest.mark.skipif(not SIM, reason='Simulation nicht importierbar (numpy/scipy/yaml)')
def test_modell_mit_umgekehrtem_register_und_neu_auswerten(tmp_path, capsys):
    _, gesamt = ar.auswerten(ar.modell_proben('betrag', messung=(-1, -1)))
    assert gesamt['richtungswechsel_im_lauf'] == 'bestaetigt'
    datei = tmp_path / 'lauf.json'
    assert ar.main(['--modell', 'null', '--json', str(datei)]) == 0
    capsys.readouterr()
    assert ar.main(['--neu-auswerten', str(datei)]) == 0
    ausgabe = capsys.readouterr().out
    assert 'URTEIL Richtungswechsel im Lauf: bestaetigt (Form: steht)' in ausgabe
    assert 'WIE NAV2 (Rampe des Glätters): steht' in ausgabe


# --------------------------------------------------------------------------
# Über ROS gegen eine nachgebildete Basis (ANTRIEBSPROBE_ROS_TEST=1)
# --------------------------------------------------------------------------

BASIS_NACHBILDUNG = r'''
import json, math, sys, time
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from geometry_msgs.msg import Twist
from sensor_msgs.msg import Imu
from std_msgs.msg import String
# Eigenes, einfaches Antriebsmodell (ohne Simulation, damit der Test auch am
# Jetson ohne scipy läuft): Ist folgt dem Sollwert nach 0,1 s mit 600 U/min je s;
# Richtung je Rad beim Start aus dem Stillstand gemerkt (frei/betrag/null).
form, accel, boden = sys.argv[1], int(sys.argv[2]), sys.argv[3] == 'boden'
RADIUS, ABSTAND, GETRIEBE = 0.0624, 0.3845, 10.0

def register_rpm(v, w):
    umfang = 2 * math.pi * RADIUS
    return (int(round((v - w * ABSTAND / 2) / umfang * 60 * GETRIEBE)),
            int(round(-(v + w * ABSTAND / 2) / umfang * 60 * GETRIEBE)))

class Basis(Node):
    def __init__(self):
        super().__init__('base_hardware')
        self.declare_parameter('accel_ms', accel)
        self.declare_parameter('decel_ms', 400)
        self.cmd, self.zeit = (0.0, 0.0), 0.0
        self.ziel, self.tempo, self.richtung = [0, 0], [0.0, 0.0], [0, 0]
        self.befohlen, self.warte = [0, 0], []
        self.enc, self.ist, self.n = [0.0, 0.0], [0.0, 0.0], 0
        self.alle, self.nicht_null, self.letzter = 0, 0, None
        self.create_subscription(Twist, '/cmd_vel', self.on_cmd, 10)
        self.zustand = self.create_publisher(String, '/base_hardware/state_json', 10)
        self.kreisel = self.create_publisher(Imu, '/shadow/hwt601/imu/yaw_rate', 10)
        self.create_timer(0.02, self.takt)

    def on_cmd(self, m):
        self.cmd, self.zeit = (m.linear.x, m.angular.z), time.monotonic()
        self.letzter, self.alle = self.cmd, self.alle + 1
        if m.linear.x or m.angular.z:
            self.nicht_null += 1

    def wirksam(self, neu):
        if not any(neu):
            self.richtung = [0, 0]
            return [0, 0]
        if not any(self.befohlen):
            self.richtung = [(x > 0) - (x < 0) for x in neu]
            return list(neu)
        aus = []
        for i, x in enumerate(neu):
            if self.richtung[i] == 0 and x:
                self.richtung[i] = (x > 0) - (x < 0)
            if form == 'frei' or x == 0 or self.richtung[i] == (x > 0) - (x < 0):
                aus.append(x)
            else:
                aus.append(abs(x) * self.richtung[i] if form == 'betrag' else 0)
        return aus

    def takt(self):
        jetzt = time.monotonic()
        befehl = self.cmd if jetzt - self.zeit < 0.25 else (0.0, 0.0)
        soll = register_rpm(*befehl)
        self.warte.append((jetzt + 0.1, soll))
        while self.warte and self.warte[0][0] <= jetzt:
            neu = list(self.warte.pop(0)[1])
            if neu != self.befohlen:
                self.ziel = self.wirksam(neu)
                if form == 'frei':
                    self.richtung = [0, 0]
                self.befohlen = neu
        for i in range(2):
            schritt = 600.0 * 0.02
            d = self.ziel[i] - self.tempo[i]
            self.tempo[i] += max(-schritt, min(schritt, d))
            self.enc[i] += self.tempo[i] * 0.02 / 60 * 4000
        self.n += 1
        if self.n % 2 == 0:
            self.ist = list(self.tempo)
        d = {'dry_run': False, 'allow_rs485': True, 'rs485_ready': True,
             'encoder_feedback_ok': True, 'cmd_v_mps': befehl[0], 'cmd_w_radps': befehl[1],
             'motor_rpm_left': float(soll[0]), 'motor_rpm_right': float(soll[1]),
             'meas_motor_rpm_left': self.ist[0], 'meas_motor_rpm_right': self.ist[1],
             'encoder_position_left_u32': int(round(self.enc[0])) & 0xFFFFFFFF,
             'encoder_position_right_u32': int(round(self.enc[1])) & 0xFFFFFFFF}
        self.zustand.publish(String(data=json.dumps(d)))
        imu = Imu()
        umfang = 2 * math.pi * RADIUS
        links, rechts = (self.tempo[0] / GETRIEBE / 60 * umfang,
                         -self.tempo[1] / GETRIEBE / 60 * umfang)
        imu.angular_velocity.z = (rechts - links) / ABSTAND if boden else 0.0
        self.kreisel.publish(imu)

rclpy.init()
basis = Basis()
try:
    rclpy.spin(basis)
except (KeyboardInterrupt, ExternalShutdownException):
    pass
print(json.dumps({'alle': basis.alle, 'nicht_null': basis.nicht_null,
                  'letzter': basis.letzter}), flush=True)
'''

ROS_TEST = os.environ.get('ANTRIEBSPROBE_ROS_TEST') == '1'


def _mit_basis(tmp_path, form, accel=100, boden=False, phasen='H,W', zusatz=()):
    domaene = os.environ.get('ANTRIEBSPROBE_TEST_DOMAENE', '83')
    umgebung = dict(os.environ, ROS_DOMAIN_ID=domaene, ROS_LOCALHOST_ONLY='1',
                    ROS_AUTOMATIC_DISCOVERY_RANGE='LOCALHOST', PYTHONUNBUFFERED='1')
    skript = tmp_path / 'basis.py'
    skript.write_text(BASIS_NACHBILDUNG, encoding='utf-8')
    basis = subprocess.Popen([sys.executable, str(skript), form, str(accel),
                              'boden' if boden else 'aufgebockt'],
                             env=umgebung, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             text=True)
    try:
        time.sleep(3.0)
        datei = tmp_path / 'probe.json'
        lauf = subprocess.run(
            [sys.executable, str(HIER / 'antriebsprobe_richtung.py'), '--freigabe', 'K-6h',
             '--aufgebockt', '--phasen', phasen, '--json', str(datei), *zusatz],
            env=umgebung, capture_output=True, text=True, timeout=150)
    finally:
        basis.send_signal(signal.SIGINT)
        aus, fehler = basis.communicate(timeout=20)
    zeilen = [z for z in aus.splitlines() if z.startswith('{')]
    assert zeilen, fehler[-2000:]
    ergebnis = json.loads(datei.read_text(encoding='utf-8')) if datei.exists() else None
    return lauf, ergebnis, json.loads(zeilen[-1])


@pytest.mark.skipif(not ROS_TEST, reason='nur mit ANTRIEBSPROBE_ROS_TEST=1')
def test_ros_lauf_gegen_basis_mit_alter_richtung(tmp_path):
    lauf, ergebnis, basis = _mit_basis(tmp_path, 'betrag')
    assert lauf.returncode == 0, lauf.stdout + lauf.stderr
    assert ergebnis['abbruch'] is None
    assert ergebnis['vorpruefung'] == []
    assert ergebnis['parameter_basis']['accel_ms'] == 100
    assert ergebnis['befehl_hoerer'] == ['antriebsprobe_richtung', 'base_hardware']
    assert ergebnis['befehl_sender'] == ['antriebsprobe_richtung']
    assert ergebnis['urteil']['richtungswechsel_im_lauf'] == 'bestaetigt'
    assert ergebnis['urteil']['form'] == 'alte_richtung'
    assert basis['nicht_null'] > 100 and basis['letzter'] == [0.0, 0.0]
    assert 'URTEIL Richtungswechsel im Lauf: bestaetigt' in lauf.stdout
    assert 'Verlauf links (Ist U/min' in lauf.stdout


@pytest.mark.skipif(not ROS_TEST, reason='nur mit ANTRIEBSPROBE_ROS_TEST=1')
def test_ros_lauf_bricht_ab_wenn_amadeus_am_boden_steht(tmp_path):
    lauf, ergebnis, basis = _mit_basis(tmp_path, 'frei', boden=True, phasen='H,W,U')
    assert lauf.returncode == 1
    assert ergebnis['abbruch'].startswith('Phase H: Kreisel misst Drehung'), ergebnis['abbruch']
    assert list(ergebnis['proben']) == ['H']
    assert basis['letzter'] == [0.0, 0.0]
    # Abbruch nach höchstens etwa 1,5 s Drehung (0,2 rad/s): wenige Grad
    assert max(p['t'] for p in ergebnis['proben']['H']) < 2.0


@pytest.mark.skipif(not ROS_TEST, reason='nur mit ANTRIEBSPROBE_ROS_TEST=1')
def test_ros_ohne_100_ms_sendet_nichts(tmp_path):
    lauf, ergebnis, basis = _mit_basis(tmp_path, 'frei', accel=2000)
    assert lauf.returncode == 1
    assert 'Anfahrzeit 2000 ms' in ergebnis['abbruch']
    assert basis['nicht_null'] == 0


@pytest.mark.skipif(not ROS_TEST, reason='nur mit ANTRIEBSPROBE_ROS_TEST=1')
def test_ros_nur_vorpruefung_sendet_keinen_befehl(tmp_path):
    lauf, ergebnis, basis = _mit_basis(tmp_path, 'frei', zusatz=('--nur-vorpruefung',))
    assert lauf.returncode == 0, lauf.stdout + lauf.stderr
    assert 'Vorprüfung: frei' in lauf.stdout and ergebnis is None
    assert basis['alle'] == 0


@pytest.mark.skipif(not ROS_TEST, reason='nur mit ANTRIEBSPROBE_ROS_TEST=1')
def test_ros_ganzes_programm_mit_folgendem_antrieb(tmp_path):
    lauf, ergebnis, basis = _mit_basis(tmp_path, 'frei', phasen='H,W,U,F,R,A')
    assert lauf.returncode == 0, lauf.stdout + lauf.stderr
    assert ergebnis['urteil']['richtungswechsel_im_lauf'] == 'widerlegt'
    assert ergebnis['urteil']['wie_nav2'] == 'folgt'
    assert basis['letzter'] == [0.0, 0.0]

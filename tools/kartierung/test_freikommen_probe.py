"""Antriebsprobe rückwärts (Paket Freikommen, Entwurf 3.9): Vertrag, Schutz, Auswertung.

Ohne ROS und ohne Antrieb: Freigabewort, festes Programm (nur gerade, höchstens
0,036 m/s rückwärts, Ziel /cmd_vel_nav), Auswertung an gespielten Proben und
am Modell. Die Probe wird hier nie gegen einen Antrieb gestartet; ``ros_lauf``
ist in den Tests ersetzt.
"""
import ast
import json
import math
import re
from pathlib import Path

import pytest

import freikommen_probe as fp

HIER = Path(__file__).resolve().parent
REPO = HIER.parents[1]
QUELLE = (HIER / 'freikommen_probe.py').read_text(encoding='utf-8')
OVERLAY = REPO / 'src' / 'robot_bringup' / 'config' / 'nav2_freikommen.yaml'
NAVIGATION = REPO / 'src' / 'robot_navigation' / 'robot_navigation'


def _konstante(datei, name):
    """Wert einer Konstanten aus dem Quelltext (ohne Import, ohne rclpy)."""
    baum = ast.parse(Path(datei).read_text(encoding='utf-8'))
    for knoten in baum.body:
        if isinstance(knoten, ast.Assign) and any(
                isinstance(z, ast.Name) and z.id == name for z in knoten.targets):
            return ast.literal_eval(knoten.value)
    raise AssertionError(f'{name} fehlt in {datei}')


@pytest.fixture
def kein_ros(monkeypatch):
    """ros_lauf ersetzt: Jeder Aufruf wird gezählt; ohne Freigabe darf keiner kommen."""
    aufrufe = []

    def ersatz(args, programm, nur_vorpruefung=False):
        aufrufe.append((args, programm, nur_vorpruefung))
        ergebnis = fp.modell_ergebnis(args.stufe, 1)
        ergebnis.update(freigabe=args.freigabe, vorpruefung=[])
        return ergebnis

    monkeypatch.setattr(fp, 'ros_lauf', ersatz)
    return aufrufe


# --------------------------------------------------------------------------
# Freigabewort: ohne es sendet das Werkzeug nichts
# --------------------------------------------------------------------------

@pytest.mark.parametrize('argumente', [
    [],
    ['--freigabe', 'FK-P'],
    ['--aufgebockt'],
    ['--freigabe', 'fk-p', '--aufgebockt'],
    ['--freigabe', 'K-6h', '--aufgebockt'],
    ['--freigabe', 'FK-L', '--aufgebockt'],
    ['--freigabe', 'FK-P', '--aufgebockt', '--freies-labor'],
    ['--stufe', 'FK-L', '--freigabe', 'FK-L'],
    ['--stufe', 'FK-L', '--freigabe', 'FK-P', '--freies-labor'],
    ['--stufe', 'FK-L', '--freigabe', 'FK-L', '--freies-labor', '--aufgebockt'],
])
def test_ohne_freigabewort_und_bedingung_sendet_nichts(kein_ros, tmp_path, capsys, argumente):
    ziel = tmp_path / 'probe.json'
    assert fp.main(argumente + ['--json', str(ziel)]) == 2
    assert kein_ros == []
    assert not ziel.exists()
    assert 'Keine Bewegung' in capsys.readouterr().err


def test_ohne_json_sendet_nichts(kein_ros, capsys):
    assert fp.main(['--freigabe', 'FK-P', '--aufgebockt']) == 2
    assert kein_ros == []
    assert '--json fehlt' in capsys.readouterr().err


@pytest.mark.parametrize('stufe,bedingung', [('FK-P', '--aufgebockt'),
                                             ('FK-L', '--freies-labor')])
def test_mit_freigabewort_laeuft_die_probe_und_speichert(kein_ros, tmp_path, stufe,
                                                         bedingung):
    ziel = tmp_path / 'archiv' / 'probe.json'
    assert fp.main(['--stufe', stufe, '--freigabe', stufe, bedingung,
                    '--json', str(ziel)]) == 0
    assert len(kein_ros) == 1
    args, programm, nur = kein_ros[0]
    assert programm == fp.PROGRAMME[stufe] and nur is False
    gespeichert = json.loads(ziel.read_text(encoding='utf-8'))
    assert gespeichert['stufe'] == stufe
    assert gespeichert['vorschlaege']['anhalteweg_m'] is not None


def test_wiederholungen_begrenzt(kein_ros, tmp_path):
    for falsch in ('0', '11'):
        assert fp.main(['--freigabe', 'FK-P', '--aufgebockt', '--wiederholungen', falsch,
                        '--json', str(tmp_path / 'x.json')]) == 2
    assert kein_ros == []


def test_vorgaben_fuenfmal_aufgebockt_einmal_im_labor(kein_ros, tmp_path):
    fp.main(['--freigabe', 'FK-P', '--aufgebockt', '--json', str(tmp_path / 'p.json')])
    fp.main(['--stufe', 'FK-L', '--freigabe', 'FK-L', '--freies-labor',
             '--json', str(tmp_path / 'l.json')])
    assert [a.wiederholungen for a, _p, _n in kein_ros] == [5, 1]


def test_modell_und_neu_auswerten_ohne_ros(kein_ros, tmp_path, capsys):
    ziel = tmp_path / 'modell.json'
    assert fp.main(['--modell', '--wiederholungen', '1', '--json', str(ziel)]) == 0
    assert fp.main(['--neu-auswerten', str(ziel)]) == 0
    assert kein_ros == []
    text = capsys.readouterr().out
    assert 'Modell (ohne Roboter, ohne Antrieb)' in text
    assert text.count('Vorschlag Anhalteweg') == 2


# --------------------------------------------------------------------------
# Vertrag: festes Programm, nur gerade, hinter dem Tor
# --------------------------------------------------------------------------

def test_sendet_nur_auf_den_eingang_des_glaetters():
    assert fp.BEFEHL_TOPIC == '/cmd_vel_nav'
    # genau ein Sender im Werkzeug, auf diesem festen Thema
    assert QUELLE.count('create_publisher(') == 1
    assert 'create_publisher(Twist, BEFEHL_TOPIC, 10)' in QUELLE
    # Ziel ist fest, kein Argument
    assert '--topic' not in QUELLE and "add_argument('--ziel" not in QUELLE


def test_nur_gerade_ohne_drehung():
    rumpf = QUELLE[QUELLE.index('    def sende(v):'):QUELLE.index('    def takt():')]
    assert 'msg.linear.x = float(v)' in rumpf
    assert 'angular' not in rumpf and 'linear.y' not in rumpf


def test_programm_fest_und_begrenzt():
    tempo_node = _konstante(NAVIGATION / 'freikommen.py', 'BEFEHL_MPS')
    tor_grenze = _konstante(NAVIGATION / 'cmd_vel_mission_gate.py', 'FREIKOMMEN_MAX_RUECK_MPS')
    assert fp.V_RUECK == -tempo_node
    assert -fp.V_RUECK <= tor_grenze
    assert fp.V_RUECK == -0.036
    assert 0.0 < fp.MONITOR_DURCH_AB < -fp.V_RUECK
    overlay = OVERLAY.read_text(encoding='utf-8')
    grenze = float(re.search(r'min_velocity:\s*\[(-?[0-9.]+)', overlay).group(1))
    assert fp.V_RUECK >= grenze
    assert fp.V_VOR <= 0.05
    erlaubt = {fp.V_RUECK, 0.0, fp.V_VOR, None}
    for kennung, (_text, teile) in fp.PHASEN.items():
        for _dauer, v, _name in teile:
            assert v in erlaubt, (kennung, v)
        # vorwärts nur in V, ohne Befehl nur in A
        assert (fp.V_VOR in [v for _d, v, _n in teile]) == (kennung == 'V')
        assert (None in [v for _d, v, _n in teile]) == (kennung == 'A')
    assert fp.OHNE_BEFEHL == ('A',)
    assert fp.PROGRAMME == {'FK-P': ('S', 'V', 'K', 'A'), 'FK-L': ('L',)}


def test_phasen_wie_im_entwurf():
    def abschnitte(kennung):
        return [(d, v) for d, v, _n in fp.PHASEN[kennung][1]]
    assert abschnitte('S') == [(4.0, fp.V_RUECK), (3.0, 0.0)]
    assert abschnitte('V') == [(2.0, fp.V_VOR), (0.5, 0.0), (4.0, fp.V_RUECK), (3.0, 0.0)]
    assert abschnitte('K') == [(1.5, fp.V_RUECK), (3.0, 0.0)]
    assert abschnitte('A') == [(1.5, fp.V_RUECK), (3.0, None)]
    assert fp.L_STRECKE_M == 0.40 and fp.L_ABBRUCH_M > fp.L_STRECKE_M
    assert fp.befehl('V', 1.0) == (fp.V_VOR, 'vorwärts')
    assert fp.befehl('V', 2.2) == (0.0, 'Null')
    assert fp.befehl('V', 2.6) == (fp.V_RUECK, 'rückwärts')
    assert fp.befehl('A', 2.0) == (None, 'ohne Befehl')
    assert fp.befehl('S', fp.dauer('S')) == (None, 'Ende')
    assert fp.rueck_abschnitt('V') == (2.5, 6.5)


def test_kein_tor_kein_regler_im_werkzeug():
    for name in ('cmd_vel_nav_raw', 'cmd_vel_freikommen_raw', 'cmd_vel_mission_gate',
                 'controller_server', 'NavigateToPose', 'BackUp'):
        assert name not in QUELLE.split('"""', 2)[2], name


def test_vorpruefung_verlangt_glaetter_mit_overlay_und_keinen_sender():
    start = QUELLE.index('        gruende = []')
    vorpruefung = QUELLE[start:QUELLE.index("        ergebnis['vorpruefung'] = gruende", start)]
    assert "mv[0] < 0.0" in vorpruefung
    assert 'auf {BEFEHL_TOPIC} sendet schon jemand' in vorpruefung
    assert 'basis.ANFAHR_MS' in vorpruefung
    assert 'basis.zustand_gruende' in vorpruefung
    assert 'NOT-AUS gemeldet' in vorpruefung
    # Programm erst, wenn keine Gründe vorliegen
    lauf = QUELLE[QUELLE.index("        ergebnis['vorpruefung'] = gruende"):]
    assert lauf.index('if gruende:') < lauf.index("z['gestartet'] = True")


def test_abbruch_bei_kreisel_notaus_fremdem_sender_und_strecke():
    start = QUELLE.index('    def stoerung(')
    stoerung = QUELLE[start:QUELLE.index("    ergebnis = {'schema'", start)]
    for teil in ('NOT-AUS gemeldet', 'Kreisel misst Drehung', 'fremder Sender',
                 'basis.zustand_gruende', 'L_ABBRUCH_M', 'L_SEITE_M',
                 'Zustand von base_hardware fehlt', 'odom_frisch(jetzt)',
                 'Startlage der Phase fehlt'):
        assert teil in stoerung, teil
    # nach dem Abbruch und am Ende Nullbefehle
    assert "halt(1.0)\n                        break" in QUELLE
    assert "if z['gestartet']:\n                halt(1.0)" in QUELLE


def test_texte_nach_hinten(capsys):
    assert 'nach hinten sieht er nichts' in ' '.join(fp.__doc__.split())
    with pytest.raises(SystemExit):
        fp.main(['--help'])
    hilfe = ' '.join(capsys.readouterr().out.split())
    assert 'niemand dahinter (nach hinten sieht er nichts)' in hilfe


# --------------------------------------------------------------------------
# Auswertung an gespielten Proben (Modell)
# --------------------------------------------------------------------------

def _phasen(**modell):
    return fp.auswerten(fp.modell_ergebnis('FK-P', 1, **modell))


def test_modell_ist_auswertbar_und_gleichlaeufig():
    phasen, gesamt = _phasen()
    assert [p['phase'] for p in phasen] == ['S', 'V', 'K', 'A']
    for p in phasen:
        assert p['auswertbar'], p
        assert p['gleichlauf'] == pytest.approx(1.0, abs=0.02)
        assert p['monitor_reicht_durch'] is True
        for rad in p['raeder'].values():
            assert 0.0 < rad['verzug_s'] < 1.5
            assert rad['bis_90_s'] >= rad['verzug_s']
            assert rad['nachlauf_m'] > 0.0
    assert gesamt['nicht_fahren'] is False


def test_verzug_folgt_dem_antrieb():
    _p1, kurz = _phasen(verzug_s=0.1)
    _p2, lang = _phasen(verzug_s=0.9)
    assert lang['groesster_verzug_s'] - kurz['groesster_verzug_s'] == pytest.approx(0.8, abs=0.1)
    assert lang['ohne_fortschritt_s'] == pytest.approx(lang['groesster_verzug_s'] + 0.5)


def test_frist_ueber_drei_sekunden_heisst_nicht_fahren():
    _phasen_, gesamt = _phasen(verzug_s=2.8)
    assert gesamt['ohne_fortschritt_s'] > fp.OHNE_FORTSCHRITT_HOECHSTENS_S
    assert gesamt['nicht_fahren'] is True


def test_anhalteweg_gerastert_und_mindestens_gerechnet():
    spur = _konstante(NAVIGATION / 'freikommen_spur.py', 'ANHALTEWEG_M')
    for nachlauf_s in (0.1, 0.6, 1.2):
        _phasen_, gesamt = _phasen(nachlauf_s=nachlauf_s)
        weg = gesamt['anhalteweg_m']
        assert weg >= spur
        assert weg >= gesamt['groesster_nachlauf_m']
        assert weg - gesamt['groesster_nachlauf_m'] < fp.ANHALTEWEG_RASTER_M + 1e-9 \
            or weg == spur
        assert abs(weg / fp.ANHALTEWEG_RASTER_M - round(weg / fp.ANHALTEWEG_RASTER_M)) < 1e-6
    _p, lang = _phasen(nachlauf_s=1.2)
    assert lang['anhalteweg_m'] > spur


def test_phase_a_nicht_im_anhalteweg():
    phasen, gesamt = _phasen()
    a = next(p for p in phasen if p['phase'] == 'A')
    k = next(p for p in phasen if p['phase'] == 'K')
    nach_a = max(r['nachlauf_m'] for r in a['raeder'].values())
    nach_k = max(r['nachlauf_m'] for r in k['raeder'].values())
    # ohne Befehl hält der Glätter erst nach seiner Frist: längerer Nachlauf
    assert nach_a > nach_k
    assert gesamt['nachlauf_ohne_befehl_m'] == nach_a
    assert gesamt['groesster_nachlauf_m'] < nach_a


def test_rad_ohne_bewegung_heisst_nicht_fahren():
    phasen, gesamt = _phasen(links_faktor=0.0)
    for p in phasen:
        assert p['raeder']['links']['verzug_s'] is None
        assert p['raeder']['rechts']['verzug_s'] is not None
    assert gesamt['nicht_fahren'] is True


def test_gleichlauf_misst_ein_langsames_rad():
    phasen, _gesamt = _phasen(links_faktor=0.8)
    for p in phasen:
        assert p['gleichlauf'] == pytest.approx(0.8, abs=0.03)


def test_monitor_haelt_rueckwaerts_an():
    ergebnis = fp.modell_ergebnis('FK-P', 1)
    for lauf in ergebnis['laeufe']:
        lauf['monitor'] = [(t, 0.0) for t, _v in lauf['monitor']]
    phasen, gesamt = fp.auswerten(ergebnis)
    assert all(p['monitor_reicht_durch'] is False for p in phasen)
    assert gesamt['monitor_reicht_durch'] is False
    assert 'Monitor reicht NICHT rückwärts durch' in '\n'.join(fp.zeilen(phasen, gesamt))


def test_rampe_des_glaetters_gemessen():
    phasen, _gesamt = _phasen(rampe=0.12)
    for p in phasen:
        assert p['rampe_auf_mps2'] == pytest.approx(0.12, rel=0.15)
    # 0,30 m/s² erreicht 0,036 m/s in 0,12 s, also in drei Proben: nur grob
    steil, _gesamt = _phasen(rampe=0.30)
    for p, q in zip(steil, phasen):
        assert p['rampe_auf_mps2'] > 1.5 * q['rampe_auf_mps2']


def test_freies_labor_strecke_und_spur():
    ergebnis = fp.modell_ergebnis('FK-L', 1)
    phasen, gesamt = fp.auswerten(ergebnis)
    (l_phase,) = phasen
    assert l_phase['phase'] == 'L' and l_phase['auswertbar']
    assert fp.L_STRECKE_M - 0.03 < l_phase['odom']['strecke_m'] <= fp.L_ABBRUCH_M
    assert l_phase['odom']['seitlich_m'] == pytest.approx(0.0, abs=1e-6)
    assert gesamt['anhalteweg_m'] is not None


def test_freies_labor_seitlicher_versatz_und_gier():
    ergebnis = fp.modell_ergebnis('FK-L', 1)
    lauf = ergebnis['laeufe'][0]
    # gespielt: Amadeus zieht beim Rückwärtsfahren nach links weg
    lauf['odom'] = [(t, x, -0.1 * x, math.radians(-5.0) * (x / -0.4))
                    for t, x, _y, _g in lauf['odom']]
    (l_phase,), _gesamt = fp.auswerten(ergebnis)
    assert l_phase['odom']['seitlich_m'] == pytest.approx(0.1 * l_phase['odom']['strecke_m'],
                                                          rel=0.05)
    assert l_phase['odom']['gier_grad'] == pytest.approx(
        -5.0 * l_phase['odom']['strecke_m'] / 0.4, abs=0.2)


def test_leere_und_fremde_proben_brechen_nicht():
    phasen, gesamt = fp.auswerten({'laeufe': [{'phase': 'S', 'proben': []}]})
    assert phasen[0]['auswertbar'] is False
    assert gesamt['anhalteweg_m'] is None and gesamt['nicht_fahren'] is True
    assert fp.zeilen(phasen, gesamt)


def test_bericht_ohne_lagen():
    phasen, gesamt = _phasen()
    text = '\n'.join(fp.zeilen(phasen, gesamt))
    assert 'Vorschlag Anhalteweg (ANHALTEWEG_M): 0,0' in text
    assert 'Vorschlag Frist ohne Fortschritt' in text
    assert 'dieses Werkzeug ändert nichts' in text
    assert 'x=' not in text and 'Lage' not in text


def test_werkzeug_aendert_keine_konstanten():
    # Es schreibt nur die --json-Datei und liest freikommen_spur nur
    assert 'freikommen_spur.ANHALTEWEG_M =' not in QUELLE
    assert QUELLE.count("open(pfad, 'w'") == 1
    assert 'RUECKWAERTS_PROBE =' not in QUELLE


def test_import_ohne_rclpy():
    # Das Werkzeug lädt rclpy erst in ros_lauf (Auswertung am Laptop)
    kopf = QUELLE[:QUELLE.index('def ros_lauf(')]
    assert 'import rclpy' not in kopf


# --------------------------------------------------------------------------
# Gleicher Anlauf (Anlauf-Sicherung, KONZEPT 10.19 Befund und 10.20 b): den
# Vorschlag für den Beleg der Probe gibt es nur, wenn beide Räder gleich anlaufen
# --------------------------------------------------------------------------

def test_grenze_des_gleichen_anlaufs_aus_dem_fahrtor():
    gleichlauf = NAVIGATION / 'freikommen_gleichlauf.py'
    assert fp.ANLAUF_UNTERSCHIED_MAX_S == _konstante(gleichlauf, 'BESTAETIGUNG_S') == 0.2


def test_gleicher_anlauf_mit_vorschlag():
    phasen, gesamt = _phasen()
    for p in phasen:
        assert p['anlauf_unterschied_s'] == pytest.approx(0.0, abs=0.06)
    assert gesamt['gleicher_anlauf'] is True
    assert gesamt['beleg_vorschlag'] is True
    text = '\n'.join(fp.zeilen(phasen, gesamt))
    assert 'Vorschlag Beleg (RUECKWAERTS_PROBE): dieses Archiv' in text
    assert 'Anlaufunterschied' in text


@pytest.mark.parametrize('anlauf_s', [0.8, 1.4, 2.4])
def test_ungleicher_anlauf_kein_vorschlag(anlauf_s):
    """Das linke Rad steht zu Beginn des Rückwärtsabschnitts 0,8 / 1,4 /
    2,4 s; das rechte läuft im Modell nach etwa 0,3 s an (Verzug und Rampe):
    Frist und Anhalteweg werden noch vorgeschlagen, der Beleg nicht."""
    phasen, gesamt = _phasen(links_anlauf_s=anlauf_s)
    for p in phasen:
        links = p['raeder']['links']['verzug_s']
        rechts = p['raeder']['rechts']['verzug_s']
        if links is None:
            # in kurzen Abschnitten (K, A: 1,5 s) läuft es gar nicht an
            assert p['anlauf_unterschied_s'] is None
        else:
            assert links >= anlauf_s - 0.05
            assert p['anlauf_unterschied_s'] == pytest.approx(links - rechts, abs=1e-3)
            assert p['anlauf_unterschied_s'] > fp.ANLAUF_UNTERSCHIED_MAX_S
    assert gesamt['groesster_anlauf_unterschied_s'] > fp.ANLAUF_UNTERSCHIED_MAX_S
    assert gesamt['gleicher_anlauf'] is False
    assert gesamt['beleg_vorschlag'] is False
    text = '\n'.join(fp.zeilen(phasen, gesamt))
    assert 'KEIN Vorschlag Beleg (RUECKWAERTS_PROBE): die Räder liefen nicht gleich an' in text
    assert 'Vorschlag Beleg (RUECKWAERTS_PROBE): dieses Archiv' not in text


def test_kleiner_unterschied_unter_der_grenze_mit_vorschlag():
    _phasen_, gesamt = _phasen(links_anlauf_s=0.1)
    assert gesamt['groesster_anlauf_unterschied_s'] <= fp.ANLAUF_UNTERSCHIED_MAX_S
    assert gesamt['beleg_vorschlag'] is True


def test_ungleicher_anlauf_in_einer_phase_reicht():
    ergebnis = fp.modell_ergebnis('FK-P', 1)
    ergebnis['laeufe'][1] = fp.modell_lauf('V', links_anlauf_s=1.4)
    phasen, gesamt = fp.auswerten(ergebnis)
    assert [p['anlauf_unterschied_s'] > 0.2 for p in phasen] == [False, True, False, False]
    assert gesamt['beleg_vorschlag'] is False


def test_rad_ohne_anlauf_und_nicht_fahren_kein_vorschlag():
    _p, ohne = _phasen(links_faktor=0.0)
    assert ohne['gleicher_anlauf'] is False and ohne['beleg_vorschlag'] is False
    _p, lang = _phasen(verzug_s=2.8)
    assert lang['gleicher_anlauf'] is True and lang['nicht_fahren'] is True
    assert lang['beleg_vorschlag'] is False
    text = '\n'.join(fp.zeilen(_p, lang))
    assert 'KEIN Vorschlag Beleg (RUECKWAERTS_PROBE): nicht fahren' in text


def test_freies_labor_gleicher_anlauf():
    phasen, gesamt = fp.auswerten(fp.modell_ergebnis('FK-L', 1))
    assert gesamt['beleg_vorschlag'] is True
    phasen, gesamt = fp.auswerten(fp.modell_ergebnis('FK-L', 1, links_anlauf_s=1.4))
    assert gesamt['beleg_vorschlag'] is False


def test_leerer_lauf_kein_vorschlag():
    phasen, gesamt = fp.auswerten({'laeufe': []})
    assert gesamt['gleicher_anlauf'] is False and gesamt['beleg_vorschlag'] is False

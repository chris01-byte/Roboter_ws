"""Vertrag des Startarguments wiederfinden der Raumfahrt (Paket Wiederfinden).

Schalter des Pakets Wiederfinden (docs/handkartierung/KONZEPT.md 2.22, 2.23,
10.15): raumfahrt.launch.py und raumfahrt_kern.launch.py nehmen
``wiederfinden`` mit den Stufen aus, beobachten, pruefen, suchen, umsehen an.
In diesem Stand startbar sind nur aus und beobachten.

- ``aus`` (Vorgabe) ist ausdrücklich dasselbe wie ohne Argument: derselbe
  Lauf (Knoten, Parameter, Umbenennungen, Zeitstaffel, Meldungen), auch auf
  einem Stand vor dem Paket (dann wird kein Stand des Pakets geprüft).
- ``beobachten``: Nur der Lokalisierer bekommt ``continuous_pose_check``
  (echter Wahrheitswert); jeder andere Knoten bleibt gleich, kein Knoten
  kommt hinzu. Der Start prüft den Stand von Lokalisierer und Lageprüfung
  (STAND_WIEDERFINDEN) in den Modulen, die ein gestarteter Knoten lädt.
- Jede andere Stufe bricht ab, bevor etwas startet (auch der Laser):
  pruefen, suchen, umsehen als „noch nicht gebaut“, alles andere als
  unbekannte Stufe.

Ausgewertet wie test_raumfahrt_launch_contract.py (dessen Auswertung wird
benutzt), ohne einen Prozess zu starten.
"""
import dataclasses
from pathlib import Path
import re

import pytest

pytest.importorskip('launch')
pytest.importorskip('launch_ros')

from launch import LaunchContext  # noqa: E402
from launch.actions import DeclareLaunchArgument  # noqa: E402

from test_raumfahrt_launch_contract import (  # noqa: E402
    ALT_TOR, KERN, KERN_NAMEN, Lauf, RAUMFAHRT, SRC, ZEITEN, _auswerten, _modul, _raumfahrt,
    _stand_vorgeben, _text, braucht_pakete)

STUFEN = ('aus', 'beobachten', 'pruefen', 'suchen', 'umsehen')
GEBAUT = ('aus', 'beobachten')
NICHT_GEBAUT = ('pruefen', 'suchen', 'umsehen')
LOKALISIERER = 'global_scan_localizer'
# Quelltexte dieses Stands (Lokalisierer, Lageprüfung, Fahrtor für STAND_K6B)
NAVIGATION = SRC / 'robot_navigation' / 'robot_navigation'
ECHT = object()


@pytest.fixture(scope='module')
def karte(tmp_path_factory):
    """Gespielte Kartendatei; die Startdateien prüfen nur, dass sie da ist."""
    ordner = tmp_path_factory.mktemp('fassung_wiederfinden')
    (ordner / 'map.pgm').write_bytes(b'P5\n1 1\n255\n\xfe')
    datei = ordner / 'map.yaml'
    datei.write_text('image: map.pgm\nresolution: 0.03\norigin: [0.0, 0.0, 0.0]\n'
                     'negate: 0\noccupied_thresh: 0.65\nfree_thresh: 0.196\n')
    return str(datei)


@pytest.fixture
def zusatz(tmp_path):
    datei = tmp_path / 'simulation.yaml'
    datei.write_text('{}\n')
    return str(datei)


def _quelle(name):
    return (NAVIGATION / name).read_text(encoding='utf-8')


def _stand(tmp_path, monkeypatch, lokalisierer=ECHT, lagepruefung=ECHT):
    """Gespieltes robot_navigation vor allen anderen auf sys.path.

    Darin das Fahrtor dieses Stands (STAND_K6B) und Lokalisierer bzw.
    Lageprüfung: ECHT = Quelltext dieses Stands, None = Modul fehlt, sonst
    der Text. Unabhängig davon, welcher Stand in der geladenen Umgebung
    installiert ist. -> Pfade (Lokalisierer, Lageprüfung).
    """
    tor = _stand_vorgeben(tmp_path, monkeypatch, *ALT_TOR, _quelle('cmd_vel_mission_gate.py'))
    pfade = []
    for name, text in (('global_scan_localizer.py', lokalisierer),
                       ('pose_check.py', lagepruefung)):
        pfad = tor.parent / name
        if text is not None:
            pfad.write_text(_quelle(name) if text is ECHT else text, encoding='utf-8')
        pfade.append(pfad)
    return tuple(pfade)


def _ohne_parameter(knoten):
    return dataclasses.replace(knoten, parameter=[])


# --- Stufen und Vorgaben ----------------------------------------------------------
def test_stufen_vorgabe_und_argumente():
    kern = _modul(KERN)
    assert kern.WIEDERFINDEN_STUFEN == STUFEN
    assert kern.WIEDERFINDEN_GEBAUT == GEBAUT
    assert kern.WIEDERFINDEN_VORGABE == 'aus'
    raumfahrt = _modul(RAUMFAHRT)
    assert 'wiederfinden' in raumfahrt.ARGUMENTE
    for modul in (kern, raumfahrt):
        vorgaben = {e.name: _text(LaunchContext(), e.default_value)
                    for e in modul.generate_launch_description().entities
                    if isinstance(e, DeclareLaunchArgument)}
        assert vorgaben['wiederfinden'] == 'aus', modul
    # Die Startdatei reicht ihr Argument an den Kern weiter
    assert "'wiederfinden': LaunchConfiguration('wiederfinden')," in RAUMFAHRT.read_text(
        encoding='utf-8')


def test_kern_behaelt_den_alten_zweig_des_lokalisierers():
    """Mit aus wörtlich der Zweig von vor dem Paket; beobachten in einem eigenen Zweig."""
    text = KERN.read_text(encoding='utf-8')
    alt = ("            Node(package='robot_navigation', executable='global_scan_localizer',\n"
           "                 name='global_scan_localizer', output='screen',\n"
           "                 parameters=parameter()),\n")
    neu = alt.replace('parameter()', "parameter({'continuous_pose_check': True})")
    assert text.count(alt) == 1 and text.count(neu) == 1
    assert text.index("    if stufe == 'aus':\n") < text.index(alt) < text.index(neu)


# --- aus: wie ohne Argument -----------------------------------------------------------
@braucht_pakete
@pytest.mark.parametrize('antrieb', ['false', 'true'])
def test_aus_ausdruecklich_wie_ohne_argument(karte, antrieb):
    ohne = _raumfahrt(karte, antrieb=antrieb)
    mit = _raumfahrt(karte, antrieb=antrieb, wiederfinden='aus')
    assert mit.knoten == ohne.knoten and mit.meldungen == ohne.meldungen
    assert ohne.eins(LOKALISIERER).parameter == []
    assert not [m for m in ohne.meldungen if 'Wiederfinden' in m]
    kern_ohne = _auswerten(KERN, karte=karte, antrieb=antrieb)
    kern_mit = _auswerten(KERN, karte=karte, antrieb=antrieb, wiederfinden='aus')
    assert kern_mit.knoten == kern_ohne.knoten and kern_mit.meldungen == kern_ohne.meldungen


@braucht_pakete
def test_aus_startet_auch_auf_einem_stand_vor_dem_paket(karte, monkeypatch, tmp_path):
    """Mit aus prüft der Start keinen Stand des Pakets (der Lokalisierer kennt nichts davon)."""
    _stand(tmp_path, monkeypatch, lokalisierer='# Lokalisierer vor dem Paket\n',
           lagepruefung=None)
    for argumente in ({}, {'wiederfinden': 'aus'}):
        assert KERN_NAMEN <= _raumfahrt(karte, **argumente).namen()
        assert KERN_NAMEN <= _auswerten(KERN, karte=karte, **argumente).namen()


# --- beobachten: nur der Lokalisierer rechnet -------------------------------------------
@braucht_pakete
@pytest.mark.parametrize('antrieb', ['false', 'true'])
def test_beobachten_nur_der_lokalisierer_rechnet(karte, monkeypatch, tmp_path, antrieb):
    _stand(tmp_path, monkeypatch)
    for ohne, mit in ((_raumfahrt(karte, antrieb=antrieb),
                       _raumfahrt(karte, antrieb=antrieb, wiederfinden='beobachten')),
                      (_auswerten(KERN, karte=karte, antrieb=antrieb),
                       _auswerten(KERN, karte=karte, antrieb=antrieb,
                                  wiederfinden='beobachten'))):
        # Kein Knoten mehr oder weniger, jeder genau einmal, gleiche Zeitstaffel
        assert mit.satz() == ohne.satz() and len(mit.knoten) == len(ohne.knoten)
        for k in mit.knoten:
            vorher = ohne.eins(k.name)
            assert k.zeit == ZEITEN.get(k.name, 0.0), k.name
            if k.name != LOKALISIERER:
                assert k == vorher, k.name                  # Wächter, Tor, mission_manager …
                continue
            assert k.parameter == [{'continuous_pose_check': True}]
            assert type(k.parameter[0]['continuous_pose_check']) is bool
            assert _ohne_parameter(k) == _ohne_parameter(vorher)
            assert k.umbenennungen == [] and k.zeit == 7.0
        # Genau eine Meldung mehr, sonst dieselben
        neu = [m for m in mit.meldungen if m not in ohne.meldungen]
        assert neu == ['Wiederfinden: Stufe beobachten – laufende Lageprüfung nur als Status '
                       '(/localization/pose_check_json), niemand handelt danach.']
        assert [m for m in mit.meldungen if m != neu[0]] == ohne.meldungen


@braucht_pakete
def test_beobachten_zusatzparameter_zuletzt(karte, monkeypatch, tmp_path, zusatz):
    """Simulation des Kerns: die Parameterdatei auch am Lokalisierer zuletzt."""
    _stand(tmp_path, monkeypatch)
    lauf = _auswerten(KERN, karte=karte, wiederfinden='beobachten', zusatz_parameter=zusatz)
    assert lauf.eins(LOKALISIERER).parameter == [{'continuous_pose_check': True}, zusatz]
    for name in KERN_NAMEN:
        assert lauf.eins(name).parameter[-1] == zusatz, name


# --- falsche Stufe: nichts startet ----------------------------------------------------
FALSCH = [(stufe, 'noch nicht gebaut') for stufe in NICHT_GEBAUT] + [
    (stufe, 'wiederfinden:= muss eine der Stufen aus, beobachten, pruefen, suchen, umsehen sein')
    for stufe in ('', 'Beobachten', 'AUS', 'an', 'true', '1', ' aus', 'beobachten ',
                  'beobachten,pruefen')]


@braucht_pakete
@pytest.mark.parametrize('stufe, meldung', FALSCH)
def test_falsche_stufe_bricht_vor_dem_start_ab(karte, monkeypatch, tmp_path, stufe, meldung):
    _stand(tmp_path, monkeypatch)                     # am Stand liegt es nicht
    for datei, argumente in ((RAUMFAHRT, {'karte': karte, 'stillstand_bestaetigt': 'true'}),
                             (KERN, {'karte': karte})):
        for antrieb in ('false', 'true'):
            lauf = Lauf()
            with pytest.raises(RuntimeError, match=re.escape(meldung)) as fehler:
                _auswerten(datei, lauf, antrieb=antrieb, wiederfinden=stufe, **argumente)
            assert 'nichts gestartet' in str(fehler.value)
            assert lauf.knoten == [], (datei.name, antrieb)          # auch der Laser nicht
            if datei == RAUMFAHRT:
                assert lauf.meldungen == []
    if stufe in NICHT_GEBAUT:
        assert f'wiederfinden:={stufe} ist noch nicht gebaut (startbar: aus, beobachten)' in str(
            fehler.value)


@braucht_pakete
@pytest.mark.parametrize('stufe', NICHT_GEBAUT + ('an',))
def test_vorpruefung_allein_lehnt_die_stufe_ab(karte, stufe):
    """Die Prüfung ganz oben (vor Basis und Kern) findet es selbst."""
    kontext = LaunchContext()
    kontext.launch_configurations.update(
        {'karte': karte, 'stillstand_bestaetigt': 'true', 'wiederfinden': stufe})
    modul = _modul(RAUMFAHRT)
    for eintrag in modul.generate_launch_description().entities:
        if isinstance(eintrag, DeclareLaunchArgument):
            eintrag.execute(kontext)
    with pytest.raises(RuntimeError, match='wiederfinden:='):
        modul._pruefen(kontext)


# --- Stand des Lokalisierers (rclpy übergeht unbekannte Parameter still) ------------------
ALT_LOKALISIERER = "self.declare_parameter('continuous_pose_check', False)\n"


@braucht_pakete
@pytest.mark.parametrize('lokalisierer, lagepruefung, modul, fehlt', [
    ('# Lokalisierer vor dem Paket\n', ECHT, 'global_scan_localizer.py',
     'continuous_pose_check, pose_basis_agrees'),
    (ALT_LOKALISIERER, ECHT, 'global_scan_localizer.py', 'pose_basis_agrees'),
    ('pose_basis_agrees\n', ECHT, 'global_scan_localizer.py', 'continuous_pose_check'),
    (ECHT, '# Lagepruefung ohne Fenster\n', 'pose_check.py', 'window_offsets'),
], ids=['lokalisierer-alt', 'ohne-lagegrundlage', 'ohne-schalter', 'lagepruefung-alt'])
def test_alter_stand_bricht_nur_mit_beobachten_ab(karte, monkeypatch, tmp_path, lokalisierer,
                                                  lagepruefung, modul, fehlt):
    pfade = dict(zip(('global_scan_localizer.py', 'pose_check.py'),
                     _stand(tmp_path, monkeypatch, lokalisierer, lagepruefung)))
    meldung = ('robot_navigation ist zu alt für wiederfinden:=beobachten: zuerst neu bauen; '
               'nichts gestartet')
    for start, argumente in ((KERN, {'karte': karte}),
                             (RAUMFAHRT, {'karte': karte, 'stillstand_bestaetigt': 'true'})):
        lauf = Lauf()
        with pytest.raises(RuntimeError, match=re.escape(meldung)) as fehler:
            _auswerten(start, lauf, wiederfinden='beobachten', **argumente)
        assert lauf.knoten == [], start.name                    # auch der Laser nicht
        assert str(pfade[modul]) in str(fehler.value)
        assert f'kennt {fehlt} nicht' in str(fehler.value)
        # mit aus startet derselbe Stand (wie vor dem Paket)
        assert KERN_NAMEN <= _auswerten(start, wiederfinden='aus', **argumente).namen()


@braucht_pakete
def test_fehlende_lagepruefung_bricht_mit_beobachten_ab(karte, monkeypatch, tmp_path):
    _stand(tmp_path, monkeypatch, lagepruefung=None)
    lauf = Lauf()
    with pytest.raises(RuntimeError, match='robot_navigation ist nicht importierbar '
                                           r'\(robot_navigation.pose_check'):
        _raumfahrt(karte, lauf, wiederfinden='beobachten')
    assert lauf.knoten == []
    assert KERN_NAMEN <= _raumfahrt(karte).namen()


@braucht_pakete
def test_stand_aus_der_gefundenen_datei(karte, monkeypatch, tmp_path):
    """Geprüft wird die Datei, die find_spec findet (wie ein gestarteter Knoten)."""
    _stand(tmp_path, monkeypatch)
    assert KERN_NAMEN <= _raumfahrt(karte, wiederfinden='beobachten').namen()
    kern = _modul(KERN)
    for _, paket, modul, _ in kern.STAND_WIEDERFINDEN:
        assert kern._quelltext(paket, modul)[0].startswith(str(tmp_path)), modul


def test_stand_wiederfinden_nennt_die_namen_der_knoten():
    kern = _modul(KERN)
    assert kern.STAND_WIEDERFINDEN == (
        ('beobachten', 'robot_navigation', 'robot_navigation.global_scan_localizer',
         ('continuous_pose_check', 'pose_basis_agrees')),
        ('beobachten', 'robot_navigation', 'robot_navigation.pose_check', ('window_offsets',)),
    )
    for ab, _, modul, namen in kern.STAND_WIEDERFINDEN:
        assert ab in GEBAUT and ab != 'aus'
        quelle = (SRC / 'robot_navigation' / Path(*modul.split('.'))).with_suffix('.py')
        text = quelle.read_text(encoding='utf-8')
        for name in namen:
            assert re.search(rf'\b{name}\b', text), (modul, name)
    # Schalter als Parameter mit Vorgabe aus; Lagegrundlage und Fenster aus pose_check,
    # die der Lokalisierer lädt (find_spec findet sie im selben Paket)
    lokalisierer = _quelle('global_scan_localizer.py')
    assert "self.declare_parameter('continuous_pose_check', False)" in lokalisierer
    assert 'from robot_navigation.pose_check import (' in lokalisierer
    assert 'pose_basis_agrees,' in lokalisierer
    lagepruefung = _quelle('pose_check.py')
    for name in ('pose_basis_agrees', 'window_offsets'):
        assert f'def {name}(' in lagepruefung, name
    # Der Kern setzt den Schalter
    assert "{'continuous_pose_check': True}" in KERN.read_text(encoding='utf-8')


# --- Köpfe ------------------------------------------------------------------------------
def test_koepfe_erklaeren_den_schalter():
    kern = KERN.read_text(encoding='utf-8').split('import importlib.util')[0]
    for satz in ('wiederfinden', 'aus, beobachten, pruefen, suchen, umsehen', 'Vorgabe aus',
                 'noch nicht gebaut', '/localization/pose_check_json', 'Niemand handelt danach',
                 'STAND_WIEDERFINDEN', 'erst messen'):
        assert satz in kern, satz
    raumfahrt = RAUMFAHRT.read_text(encoding='utf-8').split('import importlib.util')[0]
    for satz in ('wiederfinden (Vorgabe aus)', '[--wiederfinden STUFE]', 'noch nicht gebaut',
                 'rosbridge,\n#      wiederfinden).'):
        assert satz in raumfahrt, satz

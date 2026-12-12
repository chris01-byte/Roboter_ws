"""Vertrag des Startarguments wiederfinden der Raumfahrt (Paket Wiederfinden).

Schalter des Pakets Wiederfinden (docs/handkartierung/KONZEPT.md 2.22, 2.23,
10.15): raumfahrt.launch.py und raumfahrt_kern.launch.py nehmen
``wiederfinden`` mit den Stufen aus, beobachten, pruefen, suchen, umsehen an.
In diesem Stand startbar sind aus, beobachten und pruefen (am Roboter nur
ohne Antrieb).

- ``aus`` (Vorgabe) ist ausdrücklich dasselbe wie ohne Argument: derselbe
  Lauf (Knoten, Parameter, Umbenennungen, Zeitstaffel, Meldungen), auch auf
  einem Stand vor dem Paket (dann wird kein Stand des Pakets geprüft).
- ``beobachten``: Nur der Lokalisierer bekommt ``continuous_pose_check``
  (echter Wahrheitswert); jeder andere Knoten bleibt gleich, kein Knoten
  kommt hinzu. Der Start prüft den Stand von Lokalisierer und Lageprüfung
  (STAND_WIEDERFINDEN) in den Modulen, die ein gestarteter Knoten lädt.
- ``pruefen``: dazu Wächter (``continuous_pose_check``,
  ``unbidden_motion_watch``) und mission_manager
  (``report_localization_state``), je echte Wahrheitswerte zu den heutigen
  Parametern; Fahrtor und alle übrigen Knoten bleiben gleich, kein Knoten
  kommt hinzu. Der Start prüft dazu den Stand von Wächter und
  mission_manager. raumfahrt.launch.py lehnt pruefen mit Antrieb ab
  (Entscheidung des Integrators 3.8: pruefen nur zusammen mit suchen mit
  Antrieb an den Roboter, suchen ist noch nicht gebaut); der Kern allein
  (Simulation) startet es auch mit antrieb:=true.
- Jede andere Stufe bricht ab, bevor etwas startet (auch der Laser):
  suchen, umsehen als „noch nicht gebaut“, alles andere als unbekannte
  Stufe.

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
    ALT_MISSION, ALT_TOR, KERN, KERN_NAMEN, Lauf, NEU_MISSION, RAUMFAHRT, SRC, ZEITEN,
    _auswerten, _modul, _raumfahrt, _stand_vorgeben, _text, braucht_pakete)

STUFEN = ('aus', 'beobachten', 'pruefen', 'suchen', 'umsehen')
GEBAUT = ('aus', 'beobachten', 'pruefen')
NICHT_GEBAUT = ('suchen', 'umsehen')
LOKALISIERER = 'global_scan_localizer'
WAECHTER = 'localization_guard'
MISSION = 'mission_manager'
# Quelltexte dieses Stands (Lokalisierer, Lageprüfung, Wächter, Fahrtor und
# mission_manager für STAND_K6B)
NAVIGATION = SRC / 'robot_navigation' / 'robot_navigation'
MISSIONSDIENST = SRC / 'mission_manager' / 'mission_manager'
ECHT = object()
# Stufe pruefen: Wächter wie heute plus die beiden Schalter (Entwurf Abschnitt 4)
WAECHTER_HEUTE = {'auto_global_localization': True, 'require_global_scan_match': True}
WAECHTER_PRUEFEN = dict(WAECHTER_HEUTE, continuous_pose_check=True, unbidden_motion_watch=True)
MELDUNG_PRUEFEN = ('Wiederfinden: Stufe pruefen – laufende Lageprüfung ist Freigabebedingung '
                   'des Wächters (bei Verlust hält das Fahrtor bis zum Neustart), Bewegung ohne '
                   'Befehl nur als Schatten, mission_manager meldet den Standort.')
OHNE_ANTRIEB_GRUND = ('wiederfinden:=pruefen nur ohne Antrieb (antrieb:=false): pruefen geht nur '
                      'zusammen mit suchen mit Antrieb an den Roboter (Entscheidung des '
                      'Integrators 3.8), und suchen ist noch nicht gebaut')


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


def _quelle(name, ordner=NAVIGATION):
    return (ordner / name).read_text(encoding='utf-8')


def _stand(tmp_path, monkeypatch, lokalisierer=ECHT, lagepruefung=ECHT, waechter=ECHT,
           missionsdienst=ECHT):
    """Gespielte robot_navigation und mission_manager vor allen anderen auf sys.path.

    In robot_navigation das Fahrtor dieses Stands (STAND_K6B) und
    Lokalisierer, Lageprüfung bzw. Wächter, in mission_manager der Knoten:
    ECHT = Quelltext dieses Stands, None = Modul fehlt, sonst der Text.
    Unabhängig davon, welcher Stand in der geladenen Umgebung installiert
    ist. -> Pfade (Lokalisierer, Lageprüfung, Wächter, mission_manager).
    """
    tor = _stand_vorgeben(tmp_path, monkeypatch, *ALT_TOR, _quelle('cmd_vel_mission_gate.py'))
    pfade = []
    for name, text in (('global_scan_localizer.py', lokalisierer),
                       ('pose_check.py', lagepruefung),
                       ('localization_guard.py', waechter)):
        pfad = tor.parent / name
        if text is not None:
            pfad.write_text(_quelle(name) if text is ECHT else text, encoding='utf-8')
        pfade.append(pfad)
    pfade.append(_stand_vorgeben(
        tmp_path, monkeypatch, *ALT_MISSION,
        _quelle('mission_manager_node.py', MISSIONSDIENST) if missionsdienst is ECHT
        else missionsdienst))
    return tuple(pfade)


def _ohne_parameter(knoten):
    return dataclasses.replace(knoten, parameter=[])


# --- Stufen und Vorgaben ----------------------------------------------------------
def test_stufen_vorgabe_und_argumente():
    kern = _modul(KERN)
    assert kern.WIEDERFINDEN_STUFEN == STUFEN
    assert kern.WIEDERFINDEN_GEBAUT == GEBAUT
    assert kern.WIEDERFINDEN_VORGABE == 'aus'
    # Entscheidung des Integrators 3.8: pruefen am Roboter nur ohne Antrieb
    assert kern.WIEDERFINDEN_NUR_OHNE_ANTRIEB == ('pruefen',)
    assert set(kern.WIEDERFINDEN_NUR_OHNE_ANTRIEB) <= set(GEBAUT) - {'aus'}
    raumfahrt = _modul(RAUMFAHRT)
    assert 'wiederfinden' in raumfahrt.ARGUMENTE
    # je Stufe ohne Antrieb ein eigener, wörtlicher Grund (grep im Auftrag)
    assert set(raumfahrt.NUR_OHNE_ANTRIEB_GRUND) == set(kern.WIEDERFINDEN_NUR_OHNE_ANTRIEB)
    assert raumfahrt.NUR_OHNE_ANTRIEB_GRUND['pruefen'].startswith(OHNE_ANTRIEB_GRUND)
    assert raumfahrt.NUR_OHNE_ANTRIEB_GRUND['pruefen'].endswith('; nichts gestartet.')
    assert "'wiederfinden:=pruefen nur ohne Antrieb (antrieb:=false)" in RAUMFAHRT.read_text(
        encoding='utf-8')
    # je gebauter Stufe außer aus eine Meldung; die von pruefen wörtlich im Quelltext
    assert set(kern.WIEDERFINDEN_MELDUNGEN) == set(GEBAUT) - {'aus'}
    assert kern.WIEDERFINDEN_MELDUNGEN['pruefen'] == MELDUNG_PRUEFEN
    assert "'Wiederfinden: Stufe pruefen – laufende Lageprüfung ist Freigabebedingung " in \
        KERN.read_text(encoding='utf-8')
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
    """Mit aus prüft der Start keinen Stand des Pakets (die Knoten kennen nichts davon)."""
    _stand(tmp_path, monkeypatch, lokalisierer='# Lokalisierer vor dem Paket\n',
           lagepruefung=None, waechter='# Wächter vor dem Paket\n', missionsdienst=NEU_MISSION)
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


# --- pruefen: Wächter und mission_manager bekommen die Schalter -------------------------
def _paare_pruefen(karte):
    """(ohne, mit pruefen) für den Roboterstart ohne Antrieb und den Kern mit und ohne."""
    paare = [(_raumfahrt(karte), _raumfahrt(karte, wiederfinden='pruefen'))]
    for antrieb in ('false', 'true'):
        paare.append((_auswerten(KERN, karte=karte, antrieb=antrieb),
                      _auswerten(KERN, karte=karte, antrieb=antrieb, wiederfinden='pruefen')))
    return paare


@braucht_pakete
def test_pruefen_waechter_und_missionsdienst_bekommen_die_schalter(karte, monkeypatch, tmp_path):
    _stand(tmp_path, monkeypatch)
    for ohne, mit in _paare_pruefen(karte):
        # Kein Knoten mehr oder weniger, jeder genau einmal, gleiche Zeitstaffel
        assert mit.satz() == ohne.satz() and len(mit.knoten) == len(ohne.knoten)
        for k in mit.knoten:
            vorher = ohne.eins(k.name)
            assert k.zeit == vorher.zeit == ZEITEN.get(k.name, 0.0), k.name
            # Programm, Umbenennungen, Prozessangaben gleich; nur Parameter wachsen
            assert _ohne_parameter(k) == _ohne_parameter(vorher), k.name
            if k.name == LOKALISIERER:
                assert k.parameter == [{'continuous_pose_check': True}]
            elif k.name == WAECHTER:
                assert vorher.parameter == [WAECHTER_HEUTE]
                assert k.parameter == [WAECHTER_PRUEFEN]
            elif k.name == MISSION:
                assert len(vorher.parameter) == len(k.parameter) == 2
                assert k.parameter[0] == vorher.parameter[0]          # Missionskatalog
                assert k.parameter[1] == dict(vorher.parameter[1],
                                              report_localization_state=True)
            else:
                assert k == vorher, k.name     # Fahrtor, Kollisionsmonitor, Nav2, AMCL …
        for name, schalter in ((LOKALISIERER, ('continuous_pose_check',)),
                               (WAECHTER, ('continuous_pose_check', 'unbidden_motion_watch')),
                               (MISSION, ('report_localization_state',))):
            for schluessel in schalter:
                wert = mit.eins(name).werte[schluessel]
                assert wert is True and type(wert) is bool, (name, schluessel)
        # Das Fahrtor bleibt in jeder Verbindung gleich (Schutzbereich, nicht geändert)
        assert mit.eins('cmd_vel_mission_gate') == ohne.eins('cmd_vel_mission_gate')
        # Genau eine Meldung mehr, sonst dieselben
        neu = [m for m in mit.meldungen if m not in ohne.meldungen]
        assert neu == [MELDUNG_PRUEFEN]
        assert [m for m in mit.meldungen if m != neu[0]] == ohne.meldungen


@braucht_pakete
def test_pruefen_schliesst_beobachten_ein(karte, monkeypatch, tmp_path):
    """Gegenüber beobachten ändern sich nur Wächter, mission_manager und die Meldung."""
    _stand(tmp_path, monkeypatch)
    beobachten = _raumfahrt(karte, wiederfinden='beobachten')
    pruefen = _raumfahrt(karte, wiederfinden='pruefen')
    for k in pruefen.knoten:
        if k.name not in (WAECHTER, MISSION):
            assert k == beobachten.eins(k.name), k.name


def test_schalter_der_tabelle_sind_die_parameter_der_knoten():
    """WIEDERFINDEN_SCHALTER nennt Parameter, die die Knoten mit Vorgabe false deklarieren;
    die Vorbedingungen der Knoten sind erfüllt (sonst starteten sie nicht)."""
    kern = _modul(KERN)
    assert kern.WIEDERFINDEN_SCHALTER == (
        ('beobachten', LOKALISIERER, 'continuous_pose_check'),
        ('pruefen', WAECHTER, 'continuous_pose_check'),
        ('pruefen', WAECHTER, 'unbidden_motion_watch'),
        ('pruefen', MISSION, 'report_localization_state'),
    )
    quellen = {LOKALISIERER: _quelle('global_scan_localizer.py'),
               WAECHTER: _quelle('localization_guard.py'),
               MISSION: _quelle('mission_manager_node.py', MISSIONSDIENST)}
    for ab, knoten, name in kern.WIEDERFINDEN_SCHALTER:
        assert ab in GEBAUT and ab != 'aus'
        assert f"self.declare_parameter('{name}', False)" in quellen[knoten], (knoten, name)
    # Wächter: der Schatten verlangt die Lageprüfung; mission_manager: die Meldung verlangt
    # die Pflicht zur Lokalisierungsfreigabe (beides prüfen die Knoten beim Start)
    assert "'unbidden_motion_watch verlangt continuous_pose_check true'" in quellen[WAECHTER]
    assert WAECHTER_PRUEFEN['continuous_pose_check'] is True
    assert "'require_localization_for_real_go_to_room true'" in quellen[MISSION]


@braucht_pakete
def test_pruefen_mit_antrieb_startet_die_raumfahrt_nicht(karte, monkeypatch, tmp_path):
    """Entscheidung des Integrators 3.8: pruefen geht nur zusammen mit suchen mit Antrieb an den
    Roboter; solange suchen nicht gebaut ist, startet raumfahrt.launch.py pruefen nur ohne
    Antrieb. Nichts startet, auch der Laser nicht."""
    _stand(tmp_path, monkeypatch)
    lauf = Lauf()
    with pytest.raises(RuntimeError, match=re.escape(OHNE_ANTRIEB_GRUND)) as fehler:
        _raumfahrt(karte, lauf, antrieb='true', wiederfinden='pruefen')
    assert str(fehler.value).endswith('; nichts gestartet.')
    assert lauf.knoten == [] and lauf.meldungen == []
    # Die Prüfung ganz oben (vor Basis und Kern) findet es selbst
    kontext = LaunchContext()
    kontext.launch_configurations.update({'karte': karte, 'stillstand_bestaetigt': 'true',
                                          'antrieb': 'true', 'wiederfinden': 'pruefen'})
    modul = _modul(RAUMFAHRT)
    for eintrag in modul.generate_launch_description().entities:
        if isinstance(eintrag, DeclareLaunchArgument):
            eintrag.execute(kontext)
    with pytest.raises(RuntimeError, match=re.escape(OHNE_ANTRIEB_GRUND)):
        modul._pruefen(kontext)
    # Derselbe Stand: pruefen ohne Antrieb, beobachten und aus mit Antrieb starten
    assert KERN_NAMEN <= _raumfahrt(karte, antrieb='false', wiederfinden='pruefen').namen()
    for stufe in ('aus', 'beobachten'):
        assert KERN_NAMEN <= _raumfahrt(karte, antrieb='true', wiederfinden=stufe).namen()


@braucht_pakete
def test_kern_allein_startet_pruefen_auch_mit_antrieb(karte, monkeypatch, tmp_path, zusatz):
    """Den Kern allein startet nur die Simulation (antrieb:=true mit gespielten Geräten,
    zusatz_parameter); dort muss pruefen laufen können. antrieb setzt im Kern nur
    hwt601_active_drive des Fahrtors, den Antrieb startet die Basis."""
    _stand(tmp_path, monkeypatch)
    for mehr in ({}, {'zusatz_parameter': zusatz}):
        lauf = _auswerten(KERN, karte=karte, antrieb='true', wiederfinden='pruefen', **mehr)
        assert lauf.satz() == _auswerten(KERN, karte=karte, antrieb='true', **mehr).satz()
        assert KERN_NAMEN <= lauf.namen()
        assert lauf.eins('cmd_vel_mission_gate').werte['hwt601_active_drive'] is True
        assert lauf.eins(WAECHTER).werte == WAECHTER_PRUEFEN


@braucht_pakete
def test_pruefen_zusatzparameter_zuletzt(karte, monkeypatch, tmp_path, zusatz):
    """Simulation des Kerns: die Parameterdatei auch an Wächter und mission_manager zuletzt."""
    _stand(tmp_path, monkeypatch)
    lauf = _auswerten(KERN, karte=karte, wiederfinden='pruefen', zusatz_parameter=zusatz)
    assert lauf.eins(WAECHTER).parameter == [WAECHTER_PRUEFEN, zusatz]
    assert lauf.eins(MISSION).parameter[1]['report_localization_state'] is True
    assert lauf.eins(LOKALISIERER).parameter == [{'continuous_pose_check': True}, zusatz]
    for name in KERN_NAMEN:
        assert lauf.eins(name).parameter[-1] == zusatz, name


@braucht_pakete
@pytest.mark.parametrize('waechter, missionsdienst, datei, fehlt', [
    ('# Wächter vor dem Paket\n', ECHT, 'localization_guard.py',
     'continuous_pose_check, unbidden_motion_watch'),
    ("self.declare_parameter('continuous_pose_check', False)\n", ECHT, 'localization_guard.py',
     'unbidden_motion_watch'),
    (ECHT, NEU_MISSION, 'mission_manager_node.py', 'report_localization_state'),
], ids=['waechter-alt', 'waechter-ohne-schatten', 'missionsdienst-alt'])
def test_alter_stand_bricht_erst_mit_pruefen_ab(karte, monkeypatch, tmp_path, waechter,
                                                missionsdienst, datei, fehlt):
    """rclpy übergeht unbekannte Parameter still: Ein alter Wächter liefe mit pruefen ohne
    Lageprüfung, ein alter mission_manager ohne Meldung. Mit aus und beobachten startet
    derselbe Stand."""
    pfade = dict(zip(('global_scan_localizer.py', 'pose_check.py', 'localization_guard.py',
                      'mission_manager_node.py'),
                     _stand(tmp_path, monkeypatch, waechter=waechter,
                            missionsdienst=missionsdienst)))
    paket = 'mission_manager' if datei == 'mission_manager_node.py' else 'robot_navigation'
    meldung = f'{paket} ist zu alt für wiederfinden:=pruefen: zuerst neu bauen; nichts gestartet'
    for start, argumente in ((KERN, {'karte': karte}),
                             (RAUMFAHRT, {'karte': karte, 'stillstand_bestaetigt': 'true'})):
        lauf = Lauf()
        with pytest.raises(RuntimeError, match=re.escape(meldung)) as fehler:
            _auswerten(start, lauf, wiederfinden='pruefen', **argumente)
        assert lauf.knoten == [], start.name                    # auch der Laser nicht
        assert str(pfade[datei]) in str(fehler.value)
        assert f'kennt {fehlt} nicht' in str(fehler.value)
        for stufe in ('aus', 'beobachten'):
            assert KERN_NAMEN <= _auswerten(start, wiederfinden=stufe, **argumente).namen()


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
        assert (f'wiederfinden:={stufe} ist noch nicht gebaut (startbar: aus, beobachten, '
                'pruefen)') in str(fehler.value)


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
        ('pruefen', 'robot_navigation', 'robot_navigation.localization_guard',
         ('continuous_pose_check', 'unbidden_motion_watch')),
        ('pruefen', 'mission_manager', 'mission_manager.mission_manager_node',
         ('report_localization_state',)),
    )
    for ab, paket, modul, namen in kern.STAND_WIEDERFINDEN:
        assert ab in GEBAUT and ab != 'aus'
        quelle = (SRC / paket / Path(*modul.split('.'))).with_suffix('.py')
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
                 'STAND_WIEDERFINDEN', 'erst messen', 'startbar sind aus, beobachten und pruefen',
                 'report_localization_state', 'unbidden_motion_watch',
                 'Entscheidung des Integrators 3.8', 'WIEDERFINDEN_NUR_OHNE_ANTRIEB',
                 'Simulation'):
        assert satz in kern, satz
    raumfahrt = RAUMFAHRT.read_text(encoding='utf-8').split('import importlib.util')[0]
    for satz in ('wiederfinden (Vorgabe aus)', '[--wiederfinden STUFE]', 'noch nicht gebaut',
                 'rosbridge,\n#      wiederfinden).', 'NUR OHNE Antrieb',
                 'Entscheidung des Integrators\n#  3.8', 'WIEDERFINDEN_NUR_OHNE_ANTRIEB'):
        assert satz in raumfahrt, satz

"""Vertrag des Startarguments wiederfinden der Raumfahrt (Paket Wiederfinden).

Schalter des Pakets Wiederfinden (docs/handkartierung/KONZEPT.md 2.22, 2.23,
10.15): raumfahrt.launch.py und raumfahrt_kern.launch.py nehmen
``wiederfinden`` mit den Stufen aus, beobachten, pruefen, suchen, umsehen,
selbst an. In diesem Stand startbar sind alle sechs: aus, beobachten, pruefen
(am Roboter nur ohne Antrieb), suchen, umsehen und selbst (am Roboter auch mit
Antrieb; selbst nur mit dem Zusatz heck_bestaetigt).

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
  Antrieb an den Roboter); der Kern allein (Simulation) startet es auch mit
  antrieb:=true.
- ``suchen``: dazu nur der Wächter mit ``auto_relocalization`` (echter
  Wahrheitswert); Lokalisierer, mission_manager, Fahrtor und alle übrigen
  Knoten bleiben wie mit pruefen, kein Knoten kommt hinzu. Der Start prüft
  dazu den Stand von Wächter und Wiederfinden-Ablauf. Mit Antrieb ist von
  pruefen und suchen nur suchen startbar (suchen schließt pruefen ein).
- ``umsehen``: dazu nur der Wächter mit ``allow_look_around`` (echter
  Wahrheitswert) und genau ein Knoten mehr, ``localization_look_around``
  (robot_navigation, bei 12 s mit der Schutzkette, ohne Umbenennung, ohne
  eigene Parameter: rear_unseen_confirmed bleibt false, der Knoten legt
  keinen Sender für Fahrbefehle an). Fahrtor, Lokalisierer, mission_manager
  und alle übrigen Knoten bleiben wie mit suchen. Der Start prüft dazu den
  Stand von Wächter, Umsehen-Knoten und Drehbereich. Auch mit Antrieb.
- ``selbst`` (KONZEPT 10.42) steht in test_raumfahrt_selbst_contract.py.
- Jede andere Stufe bricht ab, bevor etwas startet (auch der Laser), als
  unbekannte Stufe.
- Zusatz ``wiederfinden_heck_bestaetigt`` (true/false, Vorgabe false), nur
  mit umsehen und selbst: Ohne Argument und mit false derselbe Lauf wie heute (das
  Fahrtor mit genau denselben Schaltern, der Umsehen-Knoten ohne Parameter);
  mit true bekommt das Fahrtor genau einen Schlüssel mehr
  (``allow_look_around_unseen_rear``) und der Umsehen-Knoten
  ``rear_unseen_confirmed`` (je echter Wahrheitswert), der Start eine Meldung
  mehr. In keiner anderen Verbindung ist der Schalter des Fahrtors gesetzt.
  Der Start prüft dann auch den Stand von Fahrtor und Umsehen-Knoten.
- Zusatz ``wiederfinden_bewegung_scharf`` (true/false, Vorgabe false), nur
  mit pruefen, suchen, umsehen oder selbst: Ohne Argument und mit false derselbe Lauf wie
  heute; mit true bekommt nur der Wächter genau einen Schlüssel mehr
  (``unbidden_motion_loss``, echter Wahrheitswert) und der Start eine
  Meldung mehr. Der Start prüft dann auch den Stand von Wächter,
  Lokalisierungsvertrag und Missionsregeln (STAND_ZUSAETZE). Mit anderen
  Stufen oder einem anderen Wert bricht er ab, bevor etwas startet.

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

STUFEN = ('aus', 'beobachten', 'pruefen', 'suchen', 'umsehen', 'selbst')
GEBAUT = ('aus', 'beobachten', 'pruefen', 'suchen', 'umsehen', 'selbst')
# ohne den Zusatz heck_bestaetigt startbar (selbst verlangt ihn)
OHNE_HECK = ('aus', 'beobachten', 'pruefen', 'suchen', 'umsehen')
NICHT_GEBAUT = ()
ZUSAETZE = ('wiederfinden_bewegung_scharf', 'wiederfinden_heck_bestaetigt')
SCHARF = 'wiederfinden_bewegung_scharf'
HECK = 'wiederfinden_heck_bestaetigt'
ZUSAETZE_NICHT_GEBAUT = ()
LOKALISIERER = 'global_scan_localizer'
WAECHTER = 'localization_guard'
MISSION = 'mission_manager'
UMSEHEN = 'localization_look_around'
# Quelltexte dieses Stands (Lokalisierer, Lageprüfung, Wächter, Fahrtor und
# mission_manager für STAND_K6B)
NAVIGATION = SRC / 'robot_navigation' / 'robot_navigation'
MISSIONSDIENST = SRC / 'mission_manager' / 'mission_manager'
ECHT = object()
# Stufe pruefen: Wächter wie heute plus die beiden Schalter (Entwurf Abschnitt 4)
WAECHTER_HEUTE = {'auto_global_localization': True, 'require_global_scan_match': True}
WAECHTER_PRUEFEN = dict(WAECHTER_HEUTE, continuous_pose_check=True, unbidden_motion_watch=True)
# Stufe suchen: dazu nur auto_relocalization am Wächter
WAECHTER_SUCHEN = dict(WAECHTER_PRUEFEN, auto_relocalization=True)
# Stufe umsehen: dazu nur allow_look_around am Wächter (und der Umsehen-Knoten)
WAECHTER_UMSEHEN = dict(WAECHTER_SUCHEN, allow_look_around=True)
MELDUNG_PRUEFEN = ('Wiederfinden: Stufe pruefen – laufende Lageprüfung ist Freigabebedingung '
                   'des Wächters (bei Verlust hält das Fahrtor bis zum Neustart), Bewegung ohne '
                   'Befehl nur als Schatten, mission_manager meldet den Standort.')
MELDUNG_SUCHEN = ('Wiederfinden: Stufe suchen – wie pruefen, dazu sucht der Wächter nach einem '
                  'Verlust im Stand von selbst neu (Vollscan-Auftrag wie beim Start, keine '
                  'Fahrbefehle) und leert die lokale Kostenkarte; eine beendete Raumfahrt bleibt '
                  'beendet (neu beauftragen), nach gescheiterten Aufträgen braucht Amadeus Hilfe.')
MELDUNG_UMSEHEN = ('Wiederfinden: Stufe umsehen – wie suchen, dazu darf der Wächter zwischen '
                   'zwei Suchaufträgen ein Umsehen-Fenster öffnen; ohne Zusatz heck_bestaetigt '
                   'legt der Umsehen-Knoten keinen Sender für Fahrbefehle an und lehnt jedes '
                   'Fenster ab (Bereich hinter Amadeus nicht einsehbar): Amadeus dreht nicht.')
OHNE_ANTRIEB_GRUND = ('wiederfinden:=pruefen nur ohne Antrieb (antrieb:=false): pruefen geht nur '
                      'zusammen mit suchen mit Antrieb an den Roboter (Entscheidung des '
                      'Integrators 3.8); mit Antrieb wiederfinden:=suchen (schließt pruefen ein)')
# Zeilen, die raumfahrt_pruefen.py (Stufe suchen) in der Ausgabe des Starts zählt: Eine
# Meldung des Starts darf keine davon enthalten
ZAEHLZEILEN = ('Wiederfinden: Suchauftrag', 'Wiederfinden: braucht Hilfe',
               'Wiederfinden: Standort wiedergefunden', 'Wiederfinden: Freigabe entzogen',
               'Lokale Kostenkarte geleert', 'Lokale Kostenkarte nicht geleert')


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
           missionsdienst=ECHT, ablauf=ECHT, vertrag=ECHT, missionsregeln=ECHT,
           umsehen=ECHT, drehbereich=ECHT, tor=ECHT, suchbeleg=ECHT, ansichten=ECHT,
           nachruecken=ECHT):
    """Gespielte robot_navigation und mission_manager vor allen anderen auf sys.path.

    In robot_navigation das Fahrtor dieses Stands (STAND_K6B) und
    Lokalisierer, Lageprüfung, Wächter bzw. Wiederfinden-Ablauf
    (relocalization_policy), in mission_manager der Knoten: ECHT =
    Quelltext dieses Stands, None = Modul fehlt, sonst der Text.
    Unabhängig davon, welcher Stand in der geladenen Umgebung installiert
    ist. Dazu Lokalisierungsvertrag und Missionsregeln (execution_policy)
    für den Zusatz bewegung_scharf, Umsehen-Knoten (localization_look_around)
    und Drehbereich (turn_area) für die Stufe umsehen, Regeln der gemeinsamen
    Suche (search_proof, multi_view_match) und Nachrücken (pose_settle) für
    die Stufe selbst. -> Pfade (Lokalisierer,
    Lageprüfung, Wächter, mission_manager, Wiederfinden-Ablauf,
    Lokalisierungsvertrag, Missionsregeln, Umsehen-Knoten, Drehbereich).
    """
    tor = _stand_vorgeben(tmp_path, monkeypatch, *ALT_TOR,
                          _quelle('cmd_vel_mission_gate.py') if tor is ECHT else tor)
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
    pfad = tor.parent / 'relocalization_policy.py'
    if ablauf is not None:
        pfad.write_text(_quelle('relocalization_policy.py') if ablauf is ECHT else ablauf,
                        encoding='utf-8')
    pfade.append(pfad)
    # Zusatz bewegung_scharf (STAND_ZUSAETZE): Lokalisierungsvertrag und Missionsregeln
    for ordner, name, text, quelle in (
            (tor.parent, 'localization_contract.py', vertrag, NAVIGATION),
            (pfade[3].parent, 'execution_policy.py', missionsregeln, MISSIONSDIENST)):
        pfad = ordner / name
        if text is not None:
            pfad.write_text(_quelle(name, quelle) if text is ECHT else text, encoding='utf-8')
        pfade.append(pfad)
    # Stufe umsehen (STAND_WIEDERFINDEN): Umsehen-Knoten und Drehbereich
    for name, text in (('localization_look_around.py', umsehen),
                       ('turn_area.py', drehbereich)):
        pfad = tor.parent / name
        if text is not None:
            pfad.write_text(_quelle(name) if text is ECHT else text, encoding='utf-8')
        pfade.append(pfad)
    # Stufe selbst (STAND_WIEDERFINDEN): nicht in den Pfaden, sie liegen daneben
    for name, text in (('search_proof.py', suchbeleg), ('multi_view_match.py', ansichten),
                       ('pose_settle.py', nachruecken)):
        if text is not None:
            (tor.parent / name).write_text(_quelle(name) if text is ECHT else text,
                                           encoding='utf-8')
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
    # suchen ist mit Antrieb startbar: es schließt pruefen ein (Entscheidung 3.8)
    assert 'suchen' not in kern.WIEDERFINDEN_NUR_OHNE_ANTRIEB
    assert GEBAUT.index('suchen') > GEBAUT.index('pruefen')
    # Zusätze: bewegung_scharf gebaut (deklariert, in den Argumenten der Raumfahrt),
    # heck_bestaetigt noch nicht gebaut (nicht deklariert, nicht in den Argumenten)
    assert kern.WIEDERFINDEN_ZUSAETZE == ZUSAETZE
    assert kern.WIEDERFINDEN_ZUSAETZE_GEBAUT == {
        SCHARF: (('pruefen', 'suchen', 'umsehen', 'selbst'), WAECHTER, 'unbidden_motion_loss'),
        HECK: (('umsehen', 'selbst'), 'cmd_vel_mission_gate', 'allow_look_around_unseen_rear')}
    # selbst ohne den Zusatz: Amadeus bewegte sich entgegen dem Namen der Stufe nicht
    assert kern.WIEDERFINDEN_VERLANGT == {'selbst': HECK}
    assert kern.WIEDERFINDEN_ZUSATZ_WEITERE == {HECK: ((UMSEHEN, 'rear_unseen_confirmed'),)}
    # umsehen schließt suchen ein und geht wie suchen auch mit Antrieb
    assert 'umsehen' not in kern.WIEDERFINDEN_NUR_OHNE_ANTRIEB
    assert GEBAUT.index('umsehen') > GEBAUT.index('suchen')
    assert (kern.UMSEHEN_KNOTEN, kern.UMSEHEN_AB) == (UMSEHEN, 'umsehen')
    assert kern.WIEDERFINDEN_ZUSATZ_VORGABE == 'false'
    raumfahrt = _modul(RAUMFAHRT)
    assert 'wiederfinden' in raumfahrt.ARGUMENTE
    assert set(ZUSAETZE) & set(raumfahrt.ARGUMENTE) == {SCHARF, HECK}
    # je Stufe ohne Antrieb ein eigener, wörtlicher Grund (grep im Auftrag)
    assert set(raumfahrt.NUR_OHNE_ANTRIEB_GRUND) == set(kern.WIEDERFINDEN_NUR_OHNE_ANTRIEB)
    assert raumfahrt.NUR_OHNE_ANTRIEB_GRUND['pruefen'].startswith(OHNE_ANTRIEB_GRUND)
    assert raumfahrt.NUR_OHNE_ANTRIEB_GRUND['pruefen'].endswith('; nichts gestartet.')
    assert 'noch nicht gebaut' not in raumfahrt.NUR_OHNE_ANTRIEB_GRUND['pruefen']
    assert "'wiederfinden:=pruefen nur ohne Antrieb (antrieb:=false)" in RAUMFAHRT.read_text(
        encoding='utf-8')
    # je gebauter Stufe außer aus eine Meldung; die von pruefen und suchen wörtlich im
    # Quelltext; keine Meldung enthält eine Zeile, die das Prüfwerkzeug zählt
    assert set(kern.WIEDERFINDEN_MELDUNGEN) == set(GEBAUT) - {'aus'}
    assert kern.WIEDERFINDEN_MELDUNGEN['pruefen'] == MELDUNG_PRUEFEN
    assert kern.WIEDERFINDEN_MELDUNGEN['suchen'] == MELDUNG_SUCHEN
    assert kern.WIEDERFINDEN_MELDUNGEN['umsehen'] == MELDUNG_UMSEHEN
    text = KERN.read_text(encoding='utf-8')
    assert "'Wiederfinden: Stufe pruefen – laufende Lageprüfung ist Freigabebedingung " in text
    assert "'Wiederfinden: Stufe suchen – wie pruefen, dazu sucht der Wächter nach einem '" in text
    assert "'umsehen': ('Wiederfinden: Stufe umsehen – wie suchen, dazu darf der Wächter " in text
    assert "'selbst': ('Wiederfinden: Stufe selbst – kennt Amadeus seinen Standort nicht, " in text
    for meldung in kern.WIEDERFINDEN_MELDUNGEN.values():
        assert not [z for z in ZAEHLZEILEN if z in meldung], meldung
    for modul in (kern, raumfahrt):
        vorgaben = {e.name: _text(LaunchContext(), e.default_value)
                    for e in modul.generate_launch_description().entities
                    if isinstance(e, DeclareLaunchArgument)}
        assert vorgaben['wiederfinden'] == 'aus', modul
        assert vorgaben[SCHARF] == 'false', modul
        assert vorgaben[HECK] == 'false', modul
    # Die Startdatei reicht ihre Argumente an den Kern weiter
    text = RAUMFAHRT.read_text(encoding='utf-8')
    assert "'wiederfinden': LaunchConfiguration('wiederfinden')," in text
    assert ("'wiederfinden_bewegung_scharf': LaunchConfiguration(\n"
            "                    'wiederfinden_bewegung_scharf'),") in text
    assert ("'wiederfinden_heck_bestaetigt': LaunchConfiguration(\n"
            "                    'wiederfinden_heck_bestaetigt'),") in text


def test_kern_behaelt_den_alten_zweig_des_lokalisierers():
    """Mit aus wörtlich der Zweig von vor dem Paket; beobachten in einem eigenen Zweig."""
    text = KERN.read_text(encoding='utf-8')
    alt = ("            Node(package='robot_navigation', executable='global_scan_localizer',\n"
           "                 name='global_scan_localizer', output='screen',\n"
           "                 parameters=parameter()),\n")
    neu = alt.replace('parameter()', "parameter(schalter('global_scan_localizer'))")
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
        ('suchen', WAECHTER, 'auto_relocalization'),
        ('umsehen', WAECHTER, 'allow_look_around'),
        ('selbst', LOKALISIERER, 'several_views'),
        ('selbst', LOKALISIERER, 'settle_pose'),
        ('selbst', WAECHTER, 'several_views'),
        ('selbst', WAECHTER, 'persistent_search'),
        ('selbst', UMSEHEN, 'forward_step'),
        ('selbst', 'cmd_vel_mission_gate', 'allow_look_around_step'),
    )
    quellen = {LOKALISIERER: _quelle('global_scan_localizer.py'),
               WAECHTER: _quelle('localization_guard.py'),
               MISSION: _quelle('mission_manager_node.py', MISSIONSDIENST)}
    for ab, knoten, name in kern.WIEDERFINDEN_SCHALTER:
        assert ab in GEBAUT and ab != 'aus'
        if ab == 'selbst':
            continue                       # test_raumfahrt_selbst_contract.py, am echten Knoten
        assert f"self.declare_parameter('{name}', False)" in quellen[knoten], (knoten, name)
    # Wächter: der Schatten verlangt die Lageprüfung; mission_manager: die Meldung verlangt
    # die Pflicht zur Lokalisierungsfreigabe (beides prüfen die Knoten beim Start)
    assert "'unbidden_motion_watch verlangt continuous_pose_check true'" in quellen[WAECHTER]
    assert WAECHTER_PRUEFEN['continuous_pose_check'] is True
    assert "'require_localization_for_real_go_to_room true'" in quellen[MISSION]
    # Wächter: die neue Suche verlangt Lageprüfung und Schatten (suchen schließt pruefen ein)
    assert "'auto_relocalization verlangt continuous_pose_check und '" in quellen[WAECHTER]
    assert WAECHTER_SUCHEN['unbidden_motion_watch'] is True
    # Wächter: das Umsehen verlangt die neue Suche (umsehen schließt suchen ein)
    assert "'allow_look_around verlangt auto_relocalization true'" in quellen[WAECHTER]
    assert WAECHTER_UMSEHEN['auto_relocalization'] is True


@braucht_pakete
def test_pruefen_mit_antrieb_startet_die_raumfahrt_nicht(karte, monkeypatch, tmp_path):
    """Entscheidung des Integrators 3.8: pruefen geht nur zusammen mit suchen mit Antrieb an den
    Roboter; raumfahrt.launch.py startet pruefen nur ohne Antrieb, mit Antrieb gilt suchen.
    Nichts startet, auch der Laser nicht."""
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
    # Derselbe Stand: pruefen ohne Antrieb, aus, beobachten und suchen mit Antrieb starten
    assert KERN_NAMEN <= _raumfahrt(karte, antrieb='false', wiederfinden='pruefen').namen()
    for stufe in ('aus', 'beobachten', 'suchen'):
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


# --- suchen: der Wächter sucht im Stand neu ---------------------------------------------
def _paare_suchen(karte):
    """(pruefen, suchen) für den Roboterstart ohne Antrieb (pruefen mit Antrieb startet er
    nicht) und den Kern mit und ohne Antrieb."""
    paare = [(_raumfahrt(karte, wiederfinden='pruefen'), _raumfahrt(karte, wiederfinden='suchen'))]
    for antrieb in ('false', 'true'):
        paare.append((_auswerten(KERN, karte=karte, antrieb=antrieb, wiederfinden='pruefen'),
                      _auswerten(KERN, karte=karte, antrieb=antrieb, wiederfinden='suchen')))
    return paare


@braucht_pakete
def test_suchen_schliesst_pruefen_ein(karte, monkeypatch, tmp_path):
    """Gegenüber pruefen ändern sich nur der Wächter (auto_relocalization true, echter
    Wahrheitswert) und die Meldung; kein Knoten mehr oder weniger, gleiche Zeitstaffel."""
    _stand(tmp_path, monkeypatch)
    for pruefen, suchen in _paare_suchen(karte):
        assert suchen.satz() == pruefen.satz() and len(suchen.knoten) == len(pruefen.knoten)
        for k in suchen.knoten:
            vorher = pruefen.eins(k.name)
            assert k.zeit == vorher.zeit == ZEITEN.get(k.name, 0.0), k.name
            assert _ohne_parameter(k) == _ohne_parameter(vorher), k.name
            if k.name == WAECHTER:
                assert vorher.parameter == [WAECHTER_PRUEFEN]
                assert k.parameter == [WAECHTER_SUCHEN]
                wert = k.werte['auto_relocalization']
                assert wert is True and type(wert) is bool
            else:
                # Lokalisierer, mission_manager, Fahrtor, Kollisionsmonitor, Nav2, AMCL …
                assert k == vorher, k.name
        # statt der Meldung von pruefen genau die von suchen, sonst dieselben
        assert [MELDUNG_PRUEFEN if m == MELDUNG_SUCHEN else m
                for m in suchen.meldungen] == pruefen.meldungen
        assert MELDUNG_SUCHEN in suchen.meldungen


@braucht_pakete
def test_suchen_gegen_aus(karte, monkeypatch, tmp_path):
    """Gegenüber aus: Lokalisierer wie beobachten, Wächter wie pruefen plus
    auto_relocalization, mission_manager wie pruefen; Fahrtor und alle übrigen gleich."""
    _stand(tmp_path, monkeypatch)
    for antrieb in ('false', 'true'):
        for aus, suchen in ((_raumfahrt(karte, antrieb=antrieb),
                             _raumfahrt(karte, antrieb=antrieb, wiederfinden='suchen')),
                            (_auswerten(KERN, karte=karte, antrieb=antrieb),
                             _auswerten(KERN, karte=karte, antrieb=antrieb,
                                        wiederfinden='suchen'))):
            assert suchen.satz() == aus.satz() and len(suchen.knoten) == len(aus.knoten)
            for k in suchen.knoten:
                vorher = aus.eins(k.name)
                assert _ohne_parameter(k) == _ohne_parameter(vorher), k.name
                if k.name == LOKALISIERER:
                    assert k.parameter == [{'continuous_pose_check': True}]
                elif k.name == WAECHTER:
                    assert vorher.parameter == [WAECHTER_HEUTE]
                    assert k.parameter == [WAECHTER_SUCHEN]
                elif k.name == MISSION:
                    assert k.parameter[1] == dict(vorher.parameter[1],
                                                  report_localization_state=True)
                else:
                    assert k == vorher, k.name
            # Das Fahrtor bleibt (Schutzbereich, nicht geändert), auch mit Antrieb
            assert suchen.eins('cmd_vel_mission_gate') == aus.eins('cmd_vel_mission_gate')
            neu = [m for m in suchen.meldungen if m not in aus.meldungen]
            assert neu == [MELDUNG_SUCHEN]
            assert [m for m in suchen.meldungen if m != neu[0]] == aus.meldungen


@braucht_pakete
def test_suchen_mit_antrieb_startet_die_raumfahrt(karte, monkeypatch, tmp_path):
    """Entscheidung des Integrators 3.8: Mit Antrieb ist von pruefen und suchen nur suchen
    startbar (suchen schließt pruefen ein); hwt601_active_drive folgt dem Antrieb wie immer."""
    _stand(tmp_path, monkeypatch)
    lauf = _raumfahrt(karte, antrieb='true', wiederfinden='suchen')
    assert KERN_NAMEN <= lauf.namen()
    assert lauf.eins('cmd_vel_mission_gate').werte['hwt601_active_drive'] is True
    assert lauf.eins(WAECHTER).werte == WAECHTER_SUCHEN
    assert 'Raumfahrt MIT Antrieb: Amadeus faehrt auf Raumauftraege, ohne Nahbereichssensoren. ' \
           'Halt: NOT-AUS der App.' in lauf.meldungen
    # pruefen allein mit Antrieb: weiterhin nicht, der Grund nennt suchen als Weg
    with pytest.raises(RuntimeError, match=re.escape(OHNE_ANTRIEB_GRUND)):
        _raumfahrt(karte, Lauf(), antrieb='true', wiederfinden='pruefen')
    # die Prüfung ganz oben allein lässt suchen mit Antrieb durch
    kontext = LaunchContext()
    kontext.launch_configurations.update({'karte': karte, 'stillstand_bestaetigt': 'true',
                                          'antrieb': 'true', 'wiederfinden': 'suchen'})
    modul = _modul(RAUMFAHRT)
    for eintrag in modul.generate_launch_description().entities:
        if isinstance(eintrag, DeclareLaunchArgument):
            eintrag.execute(kontext)
    assert modul._pruefen(kontext) == []


@braucht_pakete
def test_suchen_zusatzparameter_zuletzt(karte, monkeypatch, tmp_path, zusatz):
    """Simulation des Kerns: die Parameterdatei auch am Wächter der Stufe suchen zuletzt."""
    _stand(tmp_path, monkeypatch)
    for antrieb in ('false', 'true'):
        lauf = _auswerten(KERN, karte=karte, antrieb=antrieb, wiederfinden='suchen',
                          zusatz_parameter=zusatz)
        assert lauf.eins(WAECHTER).parameter == [WAECHTER_SUCHEN, zusatz]
        for name in KERN_NAMEN:
            assert lauf.eins(name).parameter[-1] == zusatz, name


# Wächter der Stufe pruefen (vor W4b): beide Schalter der Stufe pruefen, keine neue Suche
WAECHTER_PRUEFEN_STAND = ("self.declare_parameter('continuous_pose_check', False)\n"
                          "self.declare_parameter('unbidden_motion_watch', False)\n")


@braucht_pakete
@pytest.mark.parametrize('waechter, ablauf, datei, fehlt', [
    (WAECHTER_PRUEFEN_STAND, ECHT, 'localization_guard.py',
     'auto_relocalization, clear_entirely_local_costmap'),
    (WAECHTER_PRUEFEN_STAND + "self.declare_parameter('auto_relocalization', False)\n", ECHT,
     'localization_guard.py', 'clear_entirely_local_costmap'),
    (ECHT, 'class RelocalizationPolicy:\n    pass\n', 'relocalization_policy.py',
     'cannot_search_here'),
    (ECHT, "HELP_TEXTS = {'cannot_search_here': ''}\n", 'relocalization_policy.py',
     'RelocalizationPolicy'),
], ids=['waechter-pruefen', 'waechter-ohne-kostenkarte', 'ablauf-ohne-enge-stelle',
        'ablauf-ohne-ablauf'])
def test_alter_stand_bricht_erst_mit_suchen_ab(karte, monkeypatch, tmp_path, waechter, ablauf,
                                               datei, fehlt):
    """rclpy übergeht unbekannte Parameter still: Ein Wächter vor der Stufe suchen hielte nach
    einem Verlust bis zum Neustart, ohne Meldung. Mit aus, beobachten und pruefen startet
    derselbe Stand (bis pruefen wird weder Wächter-Stand der Stufe suchen noch Ablauf
    geprüft)."""
    pfade = dict(zip(('global_scan_localizer.py', 'pose_check.py', 'localization_guard.py',
                      'mission_manager_node.py', 'relocalization_policy.py'),
                     _stand(tmp_path, monkeypatch, waechter=waechter, ablauf=ablauf)))
    meldung = 'robot_navigation ist zu alt für wiederfinden:=suchen: zuerst neu bauen; nichts ' \
              'gestartet'
    for start, argumente in ((KERN, {'karte': karte}),
                             (RAUMFAHRT, {'karte': karte, 'stillstand_bestaetigt': 'true'})):
        for antrieb in ('false', 'true'):
            lauf = Lauf()
            with pytest.raises(RuntimeError, match=re.escape(meldung)) as fehler:
                _auswerten(start, lauf, antrieb=antrieb, wiederfinden='suchen', **argumente)
            assert lauf.knoten == [], (start.name, antrieb)          # auch der Laser nicht
            assert str(pfade[datei]) in str(fehler.value)
            assert f'kennt {fehlt} nicht' in str(fehler.value)
        for stufe in ('aus', 'beobachten', 'pruefen'):
            assert KERN_NAMEN <= _auswerten(start, wiederfinden=stufe, **argumente).namen()


@braucht_pakete
def test_fehlender_ablauf_bricht_erst_mit_suchen_ab(karte, monkeypatch, tmp_path):
    """Ohne relocalization_policy im gefundenen Paket bricht suchen ab (nicht importierbar);
    der Stand bis pruefen prüft das Modul nicht (der Wächter selbst importiert es)."""
    _stand(tmp_path, monkeypatch, ablauf=None)
    lauf = Lauf()
    with pytest.raises(RuntimeError, match='robot_navigation ist nicht importierbar '
                                           r'\(robot_navigation.relocalization_policy'):
        _raumfahrt(karte, lauf, wiederfinden='suchen')
    assert lauf.knoten == []
    assert KERN_NAMEN <= _raumfahrt(karte, wiederfinden='pruefen').namen()


# --- Zusätze: noch nicht gebaut -----------------------------------------------------------
def test_alle_zusaetze_gebaut():
    """Beide Zusätze sind gebaut (heck_bestaetigt seit Wiederfinden Commit 31); die Prüfung
    auf nicht gebaute Zusätze bleibt im Kern und in raumfahrt.launch.py für spätere."""
    kern = _modul(KERN)
    assert set(kern.WIEDERFINDEN_ZUSAETZE_GEBAUT) == set(kern.WIEDERFINDEN_ZUSAETZE)
    assert ZUSAETZE_NICHT_GEBAUT == ()
    assert 'kern._zusaetze_pruefen(context)' in RAUMFAHRT.read_text(encoding='utf-8')


# --- falsche Stufe: nichts startet ----------------------------------------------------
FALSCH = [(stufe, 'noch nicht gebaut') for stufe in NICHT_GEBAUT] + [
    (stufe, 'wiederfinden:= muss eine der Stufen aus, beobachten, pruefen, suchen, umsehen, '
            'selbst sein')
    for stufe in ('', 'Beobachten', 'AUS', 'an', 'true', '1', ' aus', 'beobachten ',
                  'beobachten,pruefen', 'Selbst', 'selbst ')]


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
                'pruefen, suchen)') in str(fehler.value)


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
        ('suchen', 'robot_navigation', 'robot_navigation.localization_guard',
         ('auto_relocalization', 'clear_entirely_local_costmap')),
        ('suchen', 'robot_navigation', 'robot_navigation.relocalization_policy',
         ('RelocalizationPolicy', 'cannot_search_here')),
        ('umsehen', 'robot_navigation', 'robot_navigation.localization_guard',
         ('allow_look_around', 'decode_look_around_status')),
        ('umsehen', 'robot_navigation', 'robot_navigation.localization_look_around',
         ('LookAroundStep', 'rear_unseen_confirmed')),
        ('umsehen', 'robot_navigation', 'robot_navigation.turn_area', ('ring_points',)),
        ('selbst', 'robot_navigation', 'robot_navigation.global_scan_localizer',
         ('several_views', 'settle_pose')),
        ('selbst', 'robot_navigation', 'robot_navigation.search_proof', ('proof_holds',)),
        ('selbst', 'robot_navigation', 'robot_navigation.multi_view_match', ('ViewMemory',)),
        ('selbst', 'robot_navigation', 'robot_navigation.pose_settle', ('PoseSettle',)),
        ('selbst', 'robot_navigation', 'robot_navigation.localization_guard',
         ('persistent_search', 'several_views')),
        ('selbst', 'robot_navigation', 'robot_navigation.relocalization_policy',
         ('PERSISTENT_STEPS', 'step_follows')),
        ('selbst', 'robot_navigation', 'robot_navigation.localization_look_around',
         ('forward_step', 'drive_status_topic')),
        ('selbst', 'robot_navigation', 'robot_navigation.turn_area', ('free_ahead',)),
        ('selbst', 'robot_navigation', 'robot_navigation.cmd_vel_mission_gate',
         ('allow_look_around_step',)),
        ('selbst', 'mission_manager', 'mission_manager.execution_policy',
         ('LOCALIZATION_TEXT_STEP_FOLLOWS',)),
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
    assert "('beobachten', 'global_scan_localizer', 'continuous_pose_check')," in KERN.read_text(
        encoding='utf-8')
    # Stufe suchen: Schalter mit Vorgabe aus, der Dienst der Kostenkarte als Wert, der
    # Ablauf als Klasse; der Wächter lädt ihn aus demselben Paket
    waechter = _quelle('localization_guard.py')
    assert "self.declare_parameter('auto_relocalization', False)" in waechter
    assert "'/local_costmap/clear_entirely_local_costmap'" in waechter
    assert 'from robot_navigation.relocalization_policy import (' in waechter
    assert 'class RelocalizationPolicy:' in _quelle('relocalization_policy.py')
    # Stufe umsehen: Schalter des Wächters mit Vorgabe aus; der Umsehen-Knoten mit
    # Ablauf, Bestätigung (Vorgabe false) und Drehbereich aus turn_area
    assert "self.declare_parameter('allow_look_around', False)" in waechter
    assert 'def decode_look_around_status(' in waechter
    umsehen = _quelle('localization_look_around.py')
    assert 'class LookAroundStep:' in umsehen
    assert "confirmed = parameter('rear_unseen_confirmed', False)" in umsehen
    assert 'from robot_navigation import turn_area' in umsehen
    assert 'def ring_points(' in _quelle('turn_area.py')


# --- Köpfe ------------------------------------------------------------------------------
def test_koepfe_erklaeren_den_schalter():
    kern = KERN.read_text(encoding='utf-8').split('import importlib.util')[0]
    # Beide Zusätze sind gebaut: der Kopf des Kerns nennt keinen als noch nicht gebaut
    assert 'noch nicht gebaut' not in kern
    for satz in ('wiederfinden', 'aus, beobachten, pruefen, suchen, umsehen', 'Vorgabe aus',
                 'Beide Zusaetze', '/localization/pose_check_json', 'Niemand handelt danach',
                 'STAND_WIEDERFINDEN', 'erst messen',
                 'startbar sind alle sechs Stufen', 'allow_look_around',
                 'localization_look_around',
                 'report_localization_state', 'unbidden_motion_watch', 'auto_relocalization',
                 'Entscheidung des Integrators 3.8', 'WIEDERFINDEN_NUR_OHNE_ANTRIEB',
                 'WIEDERFINDEN_ZUSAETZE', 'wiederfinden_bewegung_scharf',
                 'wiederfinden_heck_bestaetigt', 'nur suchen startbar', 'Simulation',
                 'WIEDERFINDEN_ZUSATZ_WEITERE', 'KONZEPT', 'Ja das darf er'):
        assert satz in kern, satz
    for satz in ('wiederfinden_bewegung_scharf (true/false, Vorgabe false)',
                 'unbidden_motion_loss', 'WIEDERFINDEN_ZUSAETZE_GEBAUT', 'STAND_ZUSAETZE',
                 'Gerades Schieben ohne Drehung', 'pruefen, suchen, umsehen oder selbst',
                 # Stufe umsehen: ohne den Zusatz dreht Amadeus nicht
                 'Amadeus dreht nicht', 'umsehen und selbst schliessen suchen ein'):
        assert ' '.join(satz.split()) in ' '.join(kern.split()), satz
    # Gegenprüfung bau/scharf (Befund 5): beim Erststart wertet nichts eine Bewegung von
    # Hand. Sätze über mehrere Kommentarzeilen: ohne die Zeichen # verglichen
    fliesstext = ' '.join(w for w in kern.split() if w != '#')
    for satz in ('Vor der ersten Freigabe nach dem Start (Erststart) wertet weder er noch der '
                 'Ablauf der Stufe suchen eine Bewegung von Hand',
                 'bei laufendem Start nicht versetzen',
                 'legt der Knoten keinen Sender fuer Fahrbefehle an und lehnt jedes Fenster ab',
                 # Zusatz heck_bestaetigt (KONZEPT 10.18)
                 'wiederfinden_heck_bestaetigt (true/false, Vorgabe false): nur mit '
                 'wiederfinden umsehen oder selbst',
                 'Mit true bekommt das Fahrtor allow_look_around_unseen_rear true und der '
                 'Umsehen-Knoten rear_unseen_confirmed true',
                 'obwohl der Laser den Bereich direkt hinter ihm nie sieht',
                 'Nach dem Absetzen nicht direkt hinter ihm stehen bleiben'):
        assert satz in fliesstext, satz
    raumfahrt = RAUMFAHRT.read_text(encoding='utf-8').split('import importlib.util')[0]
    for satz in ('wiederfinden (Vorgabe aus)', '[--wiederfinden STUFE]', 'noch nicht gebaut',
                 'rosbridge,\n#      wiederfinden, wiederfinden_bewegung_scharf,\n'
                 '#      wiederfinden_heck_bestaetigt).', '[--heck-bestaetigt]',
                 'NUR OHNE Antrieb',
                 'Entscheidung des Integrators 3.8', 'WIEDERFINDEN_NUR_OHNE_ANTRIEB',
                 'WIEDERFINDEN_ZUSAETZE', 'wiederfinden:=suchen', '[--bewegung-scharf]',
                 'wiederfinden_bewegung_scharf'):
        assert satz in raumfahrt, satz
    for satz in ('umsehen (dazu Umsehen-Fenster des Waechters',
                 'dreht Amadeus mit umsehen nicht', 'Bereich hinter Amadeus nicht einsehbar',
                 'nur mit wiederfinden pruefen, suchen, umsehen oder selbst',
                 'wiederfinden_heck_bestaetigt (true/false, Vorgabe false, an den Kern '
                 'durchgereicht) gilt nur mit umsehen und selbst',
                 'nach dem Absetzen nicht direkt hinter ihm stehen bleiben'):
        assert ' '.join(satz.split()) in ' '.join(
            w for w in raumfahrt.split() if w != '#'), satz
    # Kein Kopf behauptet noch, suchen sei nicht gebaut
    for kopf in (kern, raumfahrt):
        assert 'suchen ist noch nicht gebaut' not in kopf
        assert 'suchen nicht gebaut ist' not in kopf
        # umsehen ist gebaut: kein Kopf behauptet etwas anderes
        flach = ' '.join(w for w in kopf.split() if w != '#')
        assert 'umsehen ist noch nicht gebaut' not in flach
        assert 'umsehen bricht ab' not in flach


# --- Zusatz wiederfinden_bewegung_scharf -----------------------------------------------------
MELDUNG_SCHARF = ('Wiederfinden: Zusatz bewegung_scharf – Bewegung ohne Fahrbefehl (Drehung laut '
                  'Kreisel oder Weg laut Radsensoren, während das Fahrtor null ausgibt) entzieht '
                  'die Standortfreigabe des Wächters sofort; gerades Schieben ohne Drehung '
                  'bemerkt er nicht.')
MELDUNG_HECK = ('Wiederfinden: Zusatz heck_bestaetigt – beim Umsehen dreht Amadeus von selbst auf '
                'der Stelle (Fahrtor allow_look_around_unseen_rear, Umsehen-Knoten '
                'rear_unseen_confirmed); den Bereich direkt hinter ihm sieht der Laser nicht: '
                'nach dem Absetzen nicht direkt hinter ihm stehen bleiben (KONZEPT 10.18).')
WAECHTER_STUFE = {'pruefen': WAECHTER_PRUEFEN, 'suchen': WAECHTER_SUCHEN,
                  'umsehen': WAECHTER_UMSEHEN}


def _starts_scharf(karte, stufe):
    """(Name, Start, Argumente) je Startweg dieser Stufe: Roboterstart (pruefen nur ohne
    Antrieb) und der Kern mit und ohne Antrieb."""
    starts = [('raumfahrt-ohne', RAUMFAHRT, {'karte': karte, 'stillstand_bestaetigt': 'true',
                                             'antrieb': 'false', 'wiederfinden': stufe})]
    if stufe in ('suchen', 'umsehen'):
        starts.append(('raumfahrt-mit', RAUMFAHRT, {'karte': karte,
                                                    'stillstand_bestaetigt': 'true',
                                                    'antrieb': 'true', 'wiederfinden': stufe}))
    for antrieb in ('false', 'true'):
        starts.append((f'kern-{antrieb}', KERN, {'karte': karte, 'antrieb': antrieb,
                                                 'wiederfinden': stufe}))
    return starts


@braucht_pakete
@pytest.mark.parametrize('stufe', ['aus', 'beobachten', 'pruefen', 'suchen', 'umsehen'])
def test_scharf_ohne_argument_und_false_wie_heute(karte, monkeypatch, tmp_path, stufe):
    """Ohne Argument und mit false: derselbe Lauf (Knoten, Parameter, Umbenennungen,
    Zeitstaffel, Meldungen); der Wächter behält das Wörterbuch der Stufe."""
    _stand(tmp_path, monkeypatch)
    starts = _starts_scharf(karte, stufe if stufe in ('suchen', 'umsehen') else 'pruefen')
    for name, start, argumente in starts:
        argumente = dict(argumente, wiederfinden=stufe)
        ohne = _auswerten(start, **argumente)
        mit = _auswerten(start, **argumente, **{SCHARF: 'false'})
        assert mit.knoten == ohne.knoten, name
        assert mit.meldungen == ohne.meldungen, name
        assert MELDUNG_SCHARF not in ohne.meldungen
        if stufe in WAECHTER_STUFE:
            assert ohne.eins(WAECHTER).parameter == [WAECHTER_STUFE[stufe]], name
        else:
            assert ohne.eins(WAECHTER).parameter == [WAECHTER_HEUTE], name


@braucht_pakete
@pytest.mark.parametrize('stufe', ['pruefen', 'suchen', 'umsehen'])
def test_scharf_true_genau_ein_schluessel_mehr_am_waechter(karte, monkeypatch, tmp_path, stufe):
    """Mit true: nur der Wächter ändert sich, um genau den Schlüssel unbidden_motion_loss
    (echter Wahrheitswert true); kein Knoten mehr oder weniger, gleiche Zeitstaffel, eine
    Meldung mehr. Das Fahrtor bleibt gleich (Schutzbereich, nicht geändert)."""
    _stand(tmp_path, monkeypatch)
    for name, start, argumente in _starts_scharf(karte, stufe):
        ohne = _auswerten(start, **argumente)
        mit = _auswerten(start, **argumente, **{SCHARF: 'true'})
        assert mit.satz() == ohne.satz() and len(mit.knoten) == len(ohne.knoten), name
        for k in mit.knoten:
            vorher = ohne.eins(k.name)
            assert k.zeit == vorher.zeit, (name, k.name)
            assert _ohne_parameter(k) == _ohne_parameter(vorher), (name, k.name)
            if k.name != WAECHTER:
                assert k == vorher, (name, k.name)
                continue
            assert vorher.parameter == [WAECHTER_STUFE[stufe]]
            assert k.parameter == [dict(WAECHTER_STUFE[stufe], unbidden_motion_loss=True)]
            assert set(k.werte) - set(vorher.werte) == {'unbidden_motion_loss'}
            wert = k.werte['unbidden_motion_loss']
            assert wert is True and type(wert) is bool
        assert mit.eins('cmd_vel_mission_gate') == ohne.eins('cmd_vel_mission_gate')
        neu = [m for m in mit.meldungen if m not in ohne.meldungen]
        assert neu == [MELDUNG_SCHARF], name
        assert [m for m in mit.meldungen if m != MELDUNG_SCHARF] == ohne.meldungen
    kern = _modul(KERN)
    assert kern.WIEDERFINDEN_ZUSATZ_MELDUNGEN == {SCHARF: MELDUNG_SCHARF, HECK: MELDUNG_HECK}
    assert not [z for z in ZAEHLZEILEN if z in MELDUNG_SCHARF]


@braucht_pakete
def test_scharf_zusatzparameter_zuletzt(karte, monkeypatch, tmp_path, zusatz):
    """Simulation des Kerns: die Parameterdatei auch am Wächter mit dem Zusatz zuletzt."""
    _stand(tmp_path, monkeypatch)
    for stufe in ('pruefen', 'suchen', 'umsehen'):
        lauf = _auswerten(KERN, karte=karte, wiederfinden=stufe, zusatz_parameter=zusatz,
                          **{SCHARF: 'true'})
        assert lauf.eins(WAECHTER).parameter == [
            dict(WAECHTER_STUFE[stufe], unbidden_motion_loss=True), zusatz]
        for name in KERN_NAMEN:
            assert lauf.eins(name).parameter[-1] == zusatz, name


@braucht_pakete
@pytest.mark.parametrize('stufe, meldung', [
    ('aus', f'{SCHARF}:=true gilt nur mit wiederfinden:=pruefen, suchen, umsehen oder selbst '
            '(es läuft wiederfinden:=aus); nichts gestartet.'),
    ('beobachten', f'{SCHARF}:=true gilt nur mit wiederfinden:=pruefen, suchen, umsehen oder '
                   'selbst (es läuft wiederfinden:=beobachten); nichts gestartet.'),
])
def test_scharf_nur_mit_pruefen_oder_suchen(karte, monkeypatch, tmp_path, stufe, meldung):
    """true mit einer anderen Stufe als pruefen, suchen oder umsehen bricht ab, bevor
    etwas startet (auch der Laser); mit false startet dieselbe Stufe."""
    _stand(tmp_path, monkeypatch)
    for datei, argumente in ((RAUMFAHRT, {'karte': karte, 'stillstand_bestaetigt': 'true'}),
                             (KERN, {'karte': karte})):
        for antrieb in ('false', 'true'):
            lauf = Lauf()
            with pytest.raises(RuntimeError, match=re.escape(meldung)):
                _auswerten(datei, lauf, antrieb=antrieb, wiederfinden=stufe,
                           **{SCHARF: 'true'}, **argumente)
            assert lauf.knoten == [], (datei.name, antrieb)
            if datei == RAUMFAHRT:
                assert lauf.meldungen == []
            assert KERN_NAMEN <= _auswerten(datei, antrieb=antrieb, wiederfinden=stufe,
                                            **{SCHARF: 'false'}, **argumente).namen()
    if stufe == 'aus':
        # Die Prüfung ganz oben allein (vor Basis und Kern) findet es selbst
        kontext = LaunchContext()
        kontext.launch_configurations.update({'karte': karte, 'stillstand_bestaetigt': 'true',
                                              SCHARF: 'true'})
        modul = _modul(RAUMFAHRT)
        for eintrag in modul.generate_launch_description().entities:
            if isinstance(eintrag, DeclareLaunchArgument):
                eintrag.execute(kontext)
        with pytest.raises(RuntimeError, match=re.escape(meldung)):
            modul._pruefen(kontext)


@braucht_pakete
def test_scharf_pruefen_mit_antrieb_bleibt_verboten(karte, monkeypatch, tmp_path):
    """Die Regel „pruefen nur ohne Antrieb“ (Entscheidung 3.8) gilt auch mit dem Zusatz;
    suchen mit Antrieb und dem Zusatz startet."""
    _stand(tmp_path, monkeypatch)
    lauf = Lauf()
    with pytest.raises(RuntimeError, match=re.escape(OHNE_ANTRIEB_GRUND)):
        _raumfahrt(karte, lauf, antrieb='true', wiederfinden='pruefen', **{SCHARF: 'true'})
    assert lauf.knoten == [] and lauf.meldungen == []
    for stufe in ('suchen', 'umsehen'):
        mit = _raumfahrt(karte, antrieb='true', wiederfinden=stufe, **{SCHARF: 'true'})
        assert mit.eins(WAECHTER).werte['unbidden_motion_loss'] is True
        assert mit.eins('cmd_vel_mission_gate').werte['hwt601_active_drive'] is True


@braucht_pakete
@pytest.mark.parametrize('wert', ['True', 'TRUE', '1', 'ja', '', ' true', 'false '])
def test_scharf_nur_true_oder_false(karte, monkeypatch, tmp_path, wert):
    _stand(tmp_path, monkeypatch)
    meldung = f'{SCHARF}:= muss true oder false sein, nicht „{wert}“; nichts gestartet.'
    for datei, argumente in ((RAUMFAHRT, {'karte': karte, 'stillstand_bestaetigt': 'true'}),
                             (KERN, {'karte': karte})):
        lauf = Lauf()
        with pytest.raises(RuntimeError, match=re.escape(meldung)):
            _auswerten(datei, lauf, wiederfinden='suchen', **{SCHARF: wert}, **argumente)
        assert lauf.knoten == [], datei.name


@braucht_pakete
@pytest.mark.parametrize('teil, text, paket, datei, fehlt', [
    ('waechter', WAECHTER_PRUEFEN_STAND + "self.declare_parameter('auto_relocalization', False)\n"
     "'/local_costmap/clear_entirely_local_costmap'\n", 'robot_navigation',
     'localization_guard.py', 'unbidden_motion_loss'),
    ('vertrag', '# Lokalisierungsvertrag vor Commit 21\n', 'robot_navigation',
     'localization_contract.py', 'POSE_CHECK_EXTERNAL_LOSS_KINDS'),
    ('missionsregeln', '# Missionsregeln vor Commit 21\n', 'mission_manager',
     'execution_policy.py', 'LOSS_END_UNBIDDEN'),
], ids=['waechter-vor-21', 'vertrag-vor-21', 'missionsregeln-vor-21'])
def test_scharf_alter_stand_bricht_nur_mit_true_ab(karte, monkeypatch, tmp_path, teil, text,
                                                  paket, datei, fehlt):
    """rclpy übergeht unbekannte Parameter still: Ein Wächter vor Commit 21 liefe mit dem
    Zusatz, ohne dass Bewegung ohne Befehl die Freigabe entzieht. Mit true bricht der Start
    ab; ohne den Zusatz startet derselbe Stand."""
    pfade = dict(zip(('global_scan_localizer.py', 'pose_check.py', 'localization_guard.py',
                      'mission_manager_node.py', 'relocalization_policy.py',
                      'localization_contract.py', 'execution_policy.py'),
                     _stand(tmp_path, monkeypatch, **{teil: text})))
    meldung = f'{paket} ist zu alt für {SCHARF}:=true: zuerst neu bauen; nichts gestartet'
    for start, argumente in ((KERN, {'karte': karte}),
                             (RAUMFAHRT, {'karte': karte, 'stillstand_bestaetigt': 'true'})):
        lauf = Lauf()
        with pytest.raises(RuntimeError, match=re.escape(meldung)) as fehler:
            _auswerten(start, lauf, wiederfinden='suchen', **{SCHARF: 'true'}, **argumente)
        assert lauf.knoten == [], start.name
        assert str(pfade[datei]) in str(fehler.value)
        assert f'kennt {fehlt} nicht' in str(fehler.value)
        for mehr in ({}, {SCHARF: 'false'}):
            assert KERN_NAMEN <= _auswerten(start, wiederfinden='suchen', **mehr,
                                            **argumente).namen()


def test_stand_zusaetze_nennt_die_namen_der_knoten():
    kern = _modul(KERN)
    assert kern.STAND_ZUSAETZE == {SCHARF: (
        ('robot_navigation', 'robot_navigation.localization_guard', ('unbidden_motion_loss',)),
        ('robot_navigation', 'robot_navigation.localization_contract',
         ('POSE_CHECK_EXTERNAL_LOSS_KINDS',)),
        ('mission_manager', 'mission_manager.execution_policy', ('LOSS_END_UNBIDDEN',)),
    ), HECK: (
        ('robot_navigation', 'robot_navigation.cmd_vel_mission_gate',
         ('allow_look_around_unseen_rear', 'look_around_authorized')),
        ('robot_navigation', 'robot_navigation.localization_look_around',
         ('rear_unseen_confirmed', 'COMMAND_TOPIC')),
    )}
    assert set(kern.STAND_ZUSAETZE) == set(kern.WIEDERFINDEN_ZUSAETZE_GEBAUT)
    for _name, eintraege in kern.STAND_ZUSAETZE.items():
        for paket, modul, namen in eintraege:
            quelle = (SRC / paket / Path(*modul.split('.'))).with_suffix('.py')
            text = quelle.read_text(encoding='utf-8')
            for name in namen:
                assert re.search(rf'\b{name}\b', text), (modul, name)
    # Der Parameter ist ein Schalter des Wächters mit Vorgabe false und verlangt den Schatten
    waechter = _quelle('localization_guard.py')
    stufen, knoten, parameter = kern.WIEDERFINDEN_ZUSAETZE_GEBAUT[SCHARF]
    assert knoten == WAECHTER and set(stufen) <= set(GEBAUT) - {'aus', 'beobachten'}
    assert f"self.declare_parameter('{parameter}', False)" in waechter
    # heck_bestaetigt: Schalter des Fahrtors (nur beim Start setzbar, Vorgabe false) und des
    # Umsehen-Knotens (Vorgabe false); nur mit umsehen und selbst
    stufen, knoten, parameter = kern.WIEDERFINDEN_ZUSAETZE_GEBAUT[HECK]
    assert stufen == ('umsehen', 'selbst')
    tor = _quelle('cmd_vel_mission_gate.py')
    assert (f"            '{parameter}', False,\n"
            "            descriptor=ParameterDescriptor(read_only=True))") in tor
    assert "confirmed = parameter('rear_unseen_confirmed', False)" in _quelle(
        'localization_look_around.py')
    assert "'unbidden_motion_loss verlangt continuous_pose_check und '" in waechter
    assert WAECHTER_PRUEFEN['unbidden_motion_watch'] is True


# --- umsehen: Umsehen-Fenster des Wächters, ein Knoten mehr ------------------------------
def _paare_umsehen(karte):
    """(suchen, umsehen) für den Roboterstart mit und ohne Antrieb und den Kern mit und
    ohne Antrieb."""
    paare = []
    for antrieb in ('false', 'true'):
        paare.append((_raumfahrt(karte, antrieb=antrieb, wiederfinden='suchen'),
                      _raumfahrt(karte, antrieb=antrieb, wiederfinden='umsehen')))
        paare.append((_auswerten(KERN, karte=karte, antrieb=antrieb, wiederfinden='suchen'),
                      _auswerten(KERN, karte=karte, antrieb=antrieb, wiederfinden='umsehen')))
    return paare


def _umsehen_knoten_pruefen(knoten, parameter):
    """Der Umsehen-Knoten: robot_navigation, eigener Name, 12 s, ohne Umbenennung, ohne
    Namensraum, Präfix, Neustart oder Umgebung; Parameter genau ``parameter``."""
    assert (knoten.paket, knoten.programm, knoten.name) == ('robot_navigation', UMSEHEN, UMSEHEN)
    assert knoten.zeit == 12.0
    assert knoten.umbenennungen == [] and knoten.argumente == []
    assert knoten.namensraum == (None, None) and knoten.ros_argumente is None
    assert knoten.praefix == '' and knoten.neustart is False
    assert knoten.umgebung is None and knoten.umgebung_ersetzt is None
    assert knoten.parameter == parameter


@braucht_pakete
def test_knotensatz_je_stufe_nur_umsehen_fuegt_einen_knoten_hinzu(karte, monkeypatch, tmp_path):
    """Ohne Argument wie heute; aus bis suchen derselbe Knotensatz; umsehen und selbst genau
    einen Knoten mehr (localization_look_around bei 12 s)."""
    _stand(tmp_path, monkeypatch)
    for antrieb in ('false', 'true'):
        for start in ('raumfahrt', 'kern'):
            def lauf(**mehr):
                if start == 'raumfahrt':
                    return _raumfahrt(karte, antrieb=antrieb, **mehr)
                return _auswerten(KERN, karte=karte, antrieb=antrieb, **mehr)
            ohne = lauf()
            assert UMSEHEN not in ohne.namen()
            for stufe in GEBAUT:
                if start == 'raumfahrt' and antrieb == 'true' and stufe == 'pruefen':
                    continue                              # Entscheidung 3.8
                mit = lauf(wiederfinden=stufe,
                           **({HECK: 'true'} if stufe == 'selbst' else {}))
                if stufe in ('umsehen', 'selbst'):
                    assert mit.satz() - ohne.satz() == {(UMSEHEN, 'robot_navigation', UMSEHEN)}
                    assert ohne.satz() <= mit.satz()
                    assert len(mit.knoten) == len(ohne.knoten) + 1
                else:
                    assert mit.satz() == ohne.satz(), (start, antrieb, stufe)


@braucht_pakete
def test_umsehen_schliesst_suchen_ein(karte, monkeypatch, tmp_path):
    """Gegenüber suchen: der Wächter bekommt allow_look_around (echter Wahrheitswert), ein
    Knoten kommt hinzu (ohne eigene Parameter, also ohne Sender für Fahrbefehle), statt der
    Meldung von suchen die von umsehen. Fahrtor, Lokalisierer, mission_manager und alle
    übrigen Knoten bleiben gleich, auch Zeitstaffel und Umbenennungen."""
    _stand(tmp_path, monkeypatch)
    for suchen, umsehen in _paare_umsehen(karte):
        assert umsehen.satz() - suchen.satz() == {(UMSEHEN, 'robot_navigation', UMSEHEN)}
        assert len(umsehen.knoten) == len(suchen.knoten) + 1
        for k in umsehen.knoten:
            if k.name == UMSEHEN:
                _umsehen_knoten_pruefen(k, [])
                continue
            vorher = suchen.eins(k.name)
            assert k.zeit == vorher.zeit, k.name
            assert _ohne_parameter(k) == _ohne_parameter(vorher), k.name
            if k.name == WAECHTER:
                assert vorher.parameter == [WAECHTER_SUCHEN]
                assert k.parameter == [WAECHTER_UMSEHEN]
                wert = k.werte['allow_look_around']
                assert wert is True and type(wert) is bool
            else:
                # Fahrtor (kein allow_look_around_unseen_rear), Lokalisierer, mission_manager …
                assert k == vorher, k.name
        assert 'allow_look_around_unseen_rear' not in umsehen.eins(
            'cmd_vel_mission_gate').werte
        assert [MELDUNG_SUCHEN if m == MELDUNG_UMSEHEN else m
                for m in umsehen.meldungen] == suchen.meldungen
        assert MELDUNG_UMSEHEN in umsehen.meldungen


@braucht_pakete
def test_umsehen_gegen_aus(karte, monkeypatch, tmp_path):
    """Gegenüber aus: Lokalisierer wie beobachten, Wächter wie suchen plus allow_look_around,
    mission_manager wie pruefen, ein Knoten mehr; das Fahrtor bleibt gleich."""
    _stand(tmp_path, monkeypatch)
    for antrieb in ('false', 'true'):
        for aus, umsehen in ((_raumfahrt(karte, antrieb=antrieb),
                              _raumfahrt(karte, antrieb=antrieb, wiederfinden='umsehen')),
                             (_auswerten(KERN, karte=karte, antrieb=antrieb),
                              _auswerten(KERN, karte=karte, antrieb=antrieb,
                                         wiederfinden='umsehen'))):
            for k in umsehen.knoten:
                if k.name == UMSEHEN:
                    continue
                vorher = aus.eins(k.name)
                if k.name == LOKALISIERER:
                    assert k.parameter == [{'continuous_pose_check': True}]
                elif k.name == WAECHTER:
                    assert k.parameter == [WAECHTER_UMSEHEN]
                elif k.name == MISSION:
                    assert k.parameter[1] == dict(vorher.parameter[1],
                                                  report_localization_state=True)
                else:
                    assert k == vorher, k.name
            assert umsehen.eins('cmd_vel_mission_gate') == aus.eins('cmd_vel_mission_gate')
            neu = [m for m in umsehen.meldungen if m not in aus.meldungen]
            assert neu == [MELDUNG_UMSEHEN]


@braucht_pakete
def test_umsehen_mit_antrieb_startet_die_raumfahrt(karte, monkeypatch, tmp_path):
    """umsehen schließt suchen ein und geht wie suchen auch mit Antrieb; ohne den Zusatz
    heck_bestaetigt dreht Amadeus dabei nicht (Knoten ohne Sender für Fahrbefehle)."""
    _stand(tmp_path, monkeypatch)
    lauf = _raumfahrt(karte, antrieb='true', wiederfinden='umsehen')
    assert KERN_NAMEN | {UMSEHEN} <= lauf.namen()
    assert lauf.eins('cmd_vel_mission_gate').werte['hwt601_active_drive'] is True
    assert lauf.eins(WAECHTER).werte == WAECHTER_UMSEHEN
    _umsehen_knoten_pruefen(lauf.eins(UMSEHEN), [])
    kontext = LaunchContext()
    kontext.launch_configurations.update({'karte': karte, 'stillstand_bestaetigt': 'true',
                                          'antrieb': 'true', 'wiederfinden': 'umsehen'})
    modul = _modul(RAUMFAHRT)
    for eintrag in modul.generate_launch_description().entities:
        if isinstance(eintrag, DeclareLaunchArgument):
            eintrag.execute(kontext)
    assert modul._pruefen(kontext) == []


@braucht_pakete
def test_umsehen_zusatzparameter_zuletzt(karte, monkeypatch, tmp_path, zusatz):
    """Simulation des Kerns: die Parameterdatei auch am Umsehen-Knoten zuletzt (dort als
    einzige)."""
    _stand(tmp_path, monkeypatch)
    for antrieb in ('false', 'true'):
        lauf = _auswerten(KERN, karte=karte, antrieb=antrieb, wiederfinden='umsehen',
                          zusatz_parameter=zusatz)
        assert lauf.eins(WAECHTER).parameter == [WAECHTER_UMSEHEN, zusatz]
        _umsehen_knoten_pruefen(lauf.eins(UMSEHEN), [zusatz])
        for name in KERN_NAMEN | {UMSEHEN}:
            assert lauf.eins(name).parameter[-1] == zusatz, name


@braucht_pakete
def test_umsehen_niemand_auf_cmd_vel(karte, monkeypatch, tmp_path):
    """Der Umsehen-Knoten hat keine Umbenennung (er sendet fest auf den Sucheingang des
    Fahrtors); kein Knoten außer dem Kollisionsmonitor schreibt auf /cmd_vel."""
    _stand(tmp_path, monkeypatch)
    lauf = _raumfahrt(karte, antrieb='true', wiederfinden='umsehen')
    for k in lauf.knoten:
        for _, ziel in k.umbenennungen:
            assert ziel.lstrip('/') != 'cmd_vel', k
    quelle = _quelle('localization_look_around.py')
    assert "COMMAND_TOPIC = '/cmd_vel_localization_raw'" in quelle
    assert "'/cmd_vel'" not in quelle
    # Das Fahrtor liest dort (Sucheingang, seit jeher abonniert)
    assert ("'localization_search_input_topic', '/cmd_vel_localization_raw'"
            in _quelle('cmd_vel_mission_gate.py'))


def test_waechter_und_umsehen_knoten_nutzen_dieselben_themen():
    """Fenster-Nummer und Status: Vorgaben von Wächter und Umsehen-Knoten gleich, je nur
    über die Vorgaben (die Startdatei setzt keine Themen)."""
    waechter = _quelle('localization_guard.py')
    umsehen = _quelle('localization_look_around.py')
    for waechter_name, knoten_name, thema in (
            ('look_around_window_topic', 'window_topic', '/localization/look_around_window'),
            ('look_around_status_topic', 'status_topic', '/localization/look_around_json')):
        assert f"'{waechter_name}', '{thema}')" in waechter
        assert f"parameter('{knoten_name}', '{thema}')" in umsehen
    tor = _quelle('cmd_vel_mission_gate.py')
    assert "'look_around_window_topic', '/localization/look_around_window')" in tor


@braucht_pakete
@pytest.mark.parametrize('teil, text, datei, fehlt', [
    ('waechter', None, 'localization_guard.py', 'allow_look_around'),
    ('umsehen', '# Umsehen-Knoten vor Commit 28\n', 'localization_look_around.py',
     'LookAroundStep, rear_unseen_confirmed'),
    ('drehbereich', '# turn_area ohne Zählung\n', 'turn_area.py', 'ring_points'),
], ids=['waechter-vor-27', 'umsehen-alt', 'drehbereich-alt'])
def test_alter_stand_bricht_erst_mit_umsehen_ab(karte, monkeypatch, tmp_path, teil, text,
                                               datei, fehlt):
    """rclpy übergeht unbekannte Parameter still: Ein Wächter vor W4c liefe mit umsehen ohne
    Umsehen-Fenster; ein alter Stand ohne Umsehen-Knoten startete ihn nicht. Mit aus bis
    suchen startet derselbe Stand."""
    if teil == 'waechter':
        # Wächter der Stufe suchen (vor W4c): alles bis suchen, kein Umsehen
        text = _quelle('localization_guard.py').replace('allow_look_around', 'umsehen_aus')
    pfade = dict(zip(('global_scan_localizer.py', 'pose_check.py', 'localization_guard.py',
                      'mission_manager_node.py', 'relocalization_policy.py',
                      'localization_contract.py', 'execution_policy.py',
                      'localization_look_around.py', 'turn_area.py'),
                     _stand(tmp_path, monkeypatch, **{teil: text})))
    meldung = ('robot_navigation ist zu alt für wiederfinden:=umsehen: zuerst neu bauen; '
               'nichts gestartet')
    for start, argumente in ((KERN, {'karte': karte}),
                             (RAUMFAHRT, {'karte': karte, 'stillstand_bestaetigt': 'true'})):
        for antrieb in ('false', 'true'):
            lauf = Lauf()
            with pytest.raises(RuntimeError, match=re.escape(meldung)) as fehler:
                _auswerten(start, lauf, antrieb=antrieb, wiederfinden='umsehen', **argumente)
            assert lauf.knoten == [], (start.name, antrieb)          # auch der Laser nicht
            assert str(pfade[datei]) in str(fehler.value)
            assert f'kennt {fehlt} nicht' in str(fehler.value)
        for stufe in ('aus', 'beobachten', 'pruefen', 'suchen'):
            assert KERN_NAMEN <= _auswerten(start, wiederfinden=stufe, **argumente).namen()


@braucht_pakete
@pytest.mark.parametrize('teil, modul', [('umsehen', 'localization_look_around'),
                                         ('drehbereich', 'turn_area')])
def test_fehlender_umsehen_knoten_bricht_erst_mit_umsehen_ab(karte, monkeypatch, tmp_path,
                                                             teil, modul):
    _stand(tmp_path, monkeypatch, **{teil: None})
    lauf = Lauf()
    with pytest.raises(RuntimeError, match='robot_navigation ist nicht importierbar '
                                           rf'\(robot_navigation.{modul}'):
        _raumfahrt(karte, lauf, wiederfinden='umsehen')
    assert lauf.knoten == []
    assert KERN_NAMEN <= _raumfahrt(karte, wiederfinden='suchen').namen()


# --- Zusatz wiederfinden_heck_bestaetigt --------------------------------------------------
TOR_HEUTE = {'require_localization': True, 'allow_localization_search': False,
             'require_near_field': False, 'room_motion_without_near_field': True,
             'require_hwt601_fusion': True, 'hwt_development_contract': False,
             'allow_explore_mission': False, 'allow_stage3_motion_diagnostic': False,
             'hwt_release_without_explorer': True}


def _starts_umsehen(karte):
    """(Name, Start, Argumente) für umsehen: Roboterstart mit und ohne Antrieb und der Kern
    mit und ohne Antrieb."""
    starts = []
    for antrieb in ('false', 'true'):
        starts.append((f'raumfahrt-{antrieb}', RAUMFAHRT,
                       {'karte': karte, 'stillstand_bestaetigt': 'true', 'antrieb': antrieb,
                        'wiederfinden': 'umsehen'}))
        starts.append((f'kern-{antrieb}', KERN, {'karte': karte, 'antrieb': antrieb,
                                                 'wiederfinden': 'umsehen'}))
    return starts


@braucht_pakete
@pytest.mark.parametrize('stufe', OHNE_HECK)
def test_heck_ohne_argument_und_false_wie_heute(karte, monkeypatch, tmp_path, stufe):
    """Ohne Argument und mit false: derselbe Lauf (Knoten, Parameter, Umbenennungen,
    Zeitstaffel, Meldungen); das Fahrtor mit genau den heutigen Schaltern, der
    Umsehen-Knoten (nur mit umsehen) ohne Parameter."""
    _stand(tmp_path, monkeypatch)
    for antrieb in ('false', 'true'):
        for start, argumente in ((RAUMFAHRT, {'karte': karte, 'stillstand_bestaetigt': 'true'}),
                                 (KERN, {'karte': karte})):
            if start == RAUMFAHRT and antrieb == 'true' and stufe == 'pruefen':
                continue                                      # Entscheidung 3.8
            argumente = dict(argumente, antrieb=antrieb, wiederfinden=stufe)
            ohne = _auswerten(start, **argumente)
            mit = _auswerten(start, **argumente, **{HECK: 'false'})
            assert mit.knoten == ohne.knoten, (start.name, antrieb)
            assert mit.meldungen == ohne.meldungen, (start.name, antrieb)
            assert MELDUNG_HECK not in ohne.meldungen
            tor = ohne.eins('cmd_vel_mission_gate')
            assert tor.parameter == [dict(TOR_HEUTE, hwt601_active_drive=antrieb == 'true')]
            if stufe == 'umsehen':
                assert ohne.eins(UMSEHEN).parameter == []


@braucht_pakete
def test_heck_true_genau_tor_und_umsehen_knoten(karte, monkeypatch, tmp_path):
    """Mit true (nur umsehen): Das Fahrtor bekommt genau den Schlüssel
    allow_look_around_unseen_rear, der Umsehen-Knoten genau rear_unseen_confirmed (je echter
    Wahrheitswert true); kein Knoten mehr oder weniger, gleiche Zeitstaffel, eine Meldung
    mehr; alle übrigen Knoten gleich."""
    _stand(tmp_path, monkeypatch)
    for name, start, argumente in _starts_umsehen(karte):
        ohne = _auswerten(start, **argumente)
        mit = _auswerten(start, **argumente, **{HECK: 'true'})
        assert mit.satz() == ohne.satz() and len(mit.knoten) == len(ohne.knoten), name
        for k in mit.knoten:
            vorher = ohne.eins(k.name)
            assert k.zeit == vorher.zeit, (name, k.name)
            assert _ohne_parameter(k) == _ohne_parameter(vorher), (name, k.name)
            if k.name == 'cmd_vel_mission_gate':
                assert set(k.werte) - set(vorher.werte) == {'allow_look_around_unseen_rear'}
                assert k.werte == dict(vorher.werte, allow_look_around_unseen_rear=True)
                wert = k.werte['allow_look_around_unseen_rear']
                assert wert is True and type(wert) is bool
                assert k.umbenennungen == [] and k.zeit == 12.0
            elif k.name == UMSEHEN:
                assert vorher.parameter == []
                assert k.parameter == [{'rear_unseen_confirmed': True}]
                assert type(k.werte['rear_unseen_confirmed']) is bool
                _umsehen_knoten_pruefen(k, [{'rear_unseen_confirmed': True}])
            else:
                assert k == vorher, (name, k.name)
        neu = [m for m in mit.meldungen if m not in ohne.meldungen]
        assert neu == [MELDUNG_HECK], name
        assert [m for m in mit.meldungen if m != MELDUNG_HECK] == ohne.meldungen
    assert not [z for z in ZAEHLZEILEN if z in MELDUNG_HECK]


@braucht_pakete
def test_heck_schalter_des_tors_nur_mit_dem_zusatz(karte, monkeypatch, tmp_path):
    """In keiner anderen Verbindung (Stufe, bewegung_scharf, Antrieb) ist
    allow_look_around_unseen_rear oder rear_unseen_confirmed gesetzt."""
    _stand(tmp_path, monkeypatch)
    for stufe in GEBAUT:
        scharf_werte = ('false', 'true') if stufe in ('pruefen', 'suchen', 'umsehen', 'selbst') \
            else ('false',)
        heck_werte = {'umsehen': ('false', 'true'), 'selbst': ('true',)}.get(stufe, ('false',))
        for scharf in scharf_werte:
            for heck in heck_werte:
                for antrieb in ('false', 'true'):
                    lauf = _auswerten(KERN, karte=karte, antrieb=antrieb, wiederfinden=stufe,
                                      **{SCHARF: scharf, HECK: heck})
                    gesetzt = 'allow_look_around_unseen_rear' in lauf.eins(
                        'cmd_vel_mission_gate').werte
                    assert gesetzt == (heck == 'true'), (stufe, scharf, heck, antrieb)
                    if stufe in ('umsehen', 'selbst'):
                        bestaetigt = lauf.eins(UMSEHEN).werte.get('rear_unseen_confirmed')
                        assert bestaetigt is (True if heck == 'true' else None)
                    if scharf == 'true':
                        assert lauf.eins(WAECHTER).werte['unbidden_motion_loss'] is True


@braucht_pakete
def test_heck_zusatzparameter_zuletzt(karte, monkeypatch, tmp_path, zusatz):
    _stand(tmp_path, monkeypatch)
    lauf = _auswerten(KERN, karte=karte, wiederfinden='umsehen', zusatz_parameter=zusatz,
                      **{HECK: 'true'})
    assert lauf.eins('cmd_vel_mission_gate').parameter[-1] == zusatz
    assert lauf.eins('cmd_vel_mission_gate').werte['allow_look_around_unseen_rear'] is True
    assert lauf.eins(UMSEHEN).parameter == [{'rear_unseen_confirmed': True}, zusatz]


@braucht_pakete
@pytest.mark.parametrize('stufe', ['aus', 'beobachten', 'pruefen', 'suchen'])
def test_heck_nur_mit_umsehen(karte, monkeypatch, tmp_path, stufe):
    """true mit einer anderen Stufe bricht ab, bevor etwas startet (auch der Laser), im Kern
    und in raumfahrt.launch.py; mit false startet dieselbe Stufe."""
    _stand(tmp_path, monkeypatch)
    meldung = (f'{HECK}:=true gilt nur mit wiederfinden:=umsehen oder selbst (es läuft '
               f'wiederfinden:={stufe}); nichts gestartet.')
    for datei, argumente in ((RAUMFAHRT, {'karte': karte, 'stillstand_bestaetigt': 'true'}),
                             (KERN, {'karte': karte})):
        lauf = Lauf()
        with pytest.raises(RuntimeError, match=re.escape(meldung)):
            _auswerten(datei, lauf, wiederfinden=stufe, **{HECK: 'true'}, **argumente)
        assert lauf.knoten == [], datei.name
        if datei == RAUMFAHRT:
            assert lauf.meldungen == []
        assert KERN_NAMEN <= _auswerten(datei, wiederfinden=stufe, **{HECK: 'false'},
                                        **argumente).namen()
    # ohne wiederfinden (aus) ebenso, auch die Prüfung ganz oben allein
    kontext = LaunchContext()
    kontext.launch_configurations.update({'karte': karte, 'stillstand_bestaetigt': 'true',
                                          HECK: 'true'})
    modul = _modul(RAUMFAHRT)
    for eintrag in modul.generate_launch_description().entities:
        if isinstance(eintrag, DeclareLaunchArgument):
            eintrag.execute(kontext)
    with pytest.raises(RuntimeError, match=re.escape(f'{HECK}:=true gilt nur mit '
                                                     'wiederfinden:=umsehen')):
        modul._pruefen(kontext)


@braucht_pakete
@pytest.mark.parametrize('wert', ['True', 'TRUE', '1', 'ja', '', ' true', 'false '])
def test_heck_nur_true_oder_false(karte, monkeypatch, tmp_path, wert):
    _stand(tmp_path, monkeypatch)
    meldung = f'{HECK}:= muss true oder false sein, nicht „{wert}“; nichts gestartet.'
    for datei, argumente in ((RAUMFAHRT, {'karte': karte, 'stillstand_bestaetigt': 'true'}),
                             (KERN, {'karte': karte})):
        lauf = Lauf()
        with pytest.raises(RuntimeError, match=re.escape(meldung)):
            _auswerten(datei, lauf, wiederfinden='umsehen', **{HECK: wert}, **argumente)
        assert lauf.knoten == [], datei.name


@braucht_pakete
def test_heck_mit_antrieb_und_bewegung_scharf(karte, monkeypatch, tmp_path):
    """Beide Zusätze mit umsehen und Antrieb: je ihre Schalter, zwei Meldungen mehr."""
    _stand(tmp_path, monkeypatch)
    lauf = _raumfahrt(karte, antrieb='true', wiederfinden='umsehen',
                      **{SCHARF: 'true', HECK: 'true'})
    assert lauf.eins(WAECHTER).werte == dict(WAECHTER_UMSEHEN, unbidden_motion_loss=True)
    assert lauf.eins('cmd_vel_mission_gate').werte == dict(
        TOR_HEUTE, hwt601_active_drive=True, allow_look_around_unseen_rear=True)
    assert lauf.eins(UMSEHEN).parameter == [{'rear_unseen_confirmed': True}]
    assert MELDUNG_SCHARF in lauf.meldungen and MELDUNG_HECK in lauf.meldungen


def test_heck_tor_startet_mit_den_schaltern_der_raumfahrt():
    """Die Startprüfung des Fahrtors (look_around_parameters_checked; am echten Tor geprüft in
    robot_navigation/test/test_umsehen_tor.py) verlangt mit dem Schalter
    require_localization true, allow_localization_search false, require_near_field true
    oder room_motion_without_near_field true und allow_stage3_motion_diagnostic false. Der
    Kern gibt dem Tor genau solche Schalter; die Bedingungen stehen so im Tor."""
    assert TOR_HEUTE['require_localization'] is True
    assert TOR_HEUTE['allow_localization_search'] is False
    assert (TOR_HEUTE['require_near_field'] is True
            or TOR_HEUTE['room_motion_without_near_field'] is True)
    assert TOR_HEUTE['allow_stage3_motion_diagnostic'] is False
    tor = _quelle('cmd_vel_mission_gate.py')
    start = tor.index('def look_around_parameters_checked(')
    pruefung = tor[start:tor.index('\ndef ', start + 10)]
    for bedingung in ("if allow_search is not False:", "if require_localization is not True:",
                      "if require_near_field is not True and room_without_near_field is not True:",
                      "if allow_stage3_diagnostic is not False:"):
        assert bedingung in pruefung, bedingung
    # Das Tor ruft die Prüfung mit genau diesen vier Schaltern auf
    for name in ('allow_localization_search', 'require_localization', 'require_near_field',
                 'room_motion_without_near_field', 'allow_stage3_motion_diagnostic'):
        assert name in TOR_HEUTE


@braucht_pakete
@pytest.mark.parametrize('teil, text, datei, fehlt', [
    ('tor', None, 'cmd_vel_mission_gate.py', 'allow_look_around_unseen_rear, look_around_authorized'),
    ('umsehen', None, 'localization_look_around.py', 'COMMAND_TOPIC'),
], ids=['tor-vor-26', 'umsehen-ohne-festes-thema'])
def test_heck_alter_stand_bricht_nur_mit_true_ab(karte, monkeypatch, tmp_path, teil, text,
                                                datei, fehlt):
    """rclpy übergeht unbekannte Parameter still: Ein Fahrtor vor Commit 26 liefe mit dem
    Zusatz ohne Umsehen. Mit true bricht der Start ab; ohne den Zusatz startet derselbe
    Stand."""
    if teil == 'tor':
        text = (_quelle('cmd_vel_mission_gate.py')
                .replace('allow_look_around_unseen_rear', 'umsehen_aus')
                .replace('look_around_authorized', 'umsehen_frei'))
    else:
        # Bestätigung und Ablauf da (Stand der Stufe umsehen), aber nicht das feste Thema
        text = _quelle('localization_look_around.py').replace('COMMAND_TOPIC', 'BEFEHL_THEMA')
    pfade = dict(zip(('global_scan_localizer.py', 'pose_check.py', 'localization_guard.py',
                      'mission_manager_node.py', 'relocalization_policy.py',
                      'localization_contract.py', 'execution_policy.py',
                      'localization_look_around.py', 'turn_area.py'),
                     _stand(tmp_path, monkeypatch, **{teil: text})))
    pfade['cmd_vel_mission_gate.py'] = pfade['localization_guard.py'].parent / datei
    meldung = f'robot_navigation ist zu alt für {HECK}:=true: zuerst neu bauen; nichts gestartet'
    for start, argumente in ((KERN, {'karte': karte}),
                             (RAUMFAHRT, {'karte': karte, 'stillstand_bestaetigt': 'true'})):
        lauf = Lauf()
        with pytest.raises(RuntimeError, match=re.escape(meldung)) as fehler:
            _auswerten(start, lauf, wiederfinden='umsehen', **{HECK: 'true'}, **argumente)
        assert lauf.knoten == [], start.name
        assert str(pfade[datei]) in str(fehler.value)
        assert f'kennt {fehlt} nicht' in str(fehler.value)

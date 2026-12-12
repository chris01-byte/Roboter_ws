"""Vertrag des Pakets Freikommen in der Raumfahrt (Startdateien und Overlay).

Paket Freikommen (docs/handkartierung/KONZEPT.md 10.15, Entwurf Freikommen 3.5,
5, 7.2; Entscheidungen des Integrators 4.1 bis 4.10).

Commit F7: ``nav2_freikommen.yaml`` (dritte Parameterdatei nur des
velocity_smoother, nur mit freikommen:=true) hat genau einen Schluessel:
``min_velocity`` x von 0,0 auf -0,05 m/s (bestaetigte Grenze), y und
Drehung wie im Realprofil.
"""
import copy
from pathlib import Path
import sys

import yaml

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
SRC = PACKAGE_ROOT.parent
CONFIG = PACKAGE_ROOT / 'config'
REAL = SRC / 'robot_navigation' / 'config' / 'nav2_params_real.yaml'
UEBERLAGE = CONFIG / 'nav2_raumfahrt.yaml'
FREIKOMMEN_OVERLAY = CONFIG / 'nav2_freikommen.yaml'


def _yaml(datei):
    return yaml.safe_load(Path(datei).read_text(encoding='utf-8'))


def _mischen(basis, oben):
    for schluessel, wert in oben.items():
        if isinstance(wert, dict) and isinstance(basis.get(schluessel), dict):
            _mischen(basis[schluessel], wert)
        else:
            basis[schluessel] = wert
    return basis


def _tor():
    pfad = SRC / 'robot_navigation'
    if str(pfad) not in sys.path:
        sys.path.insert(0, str(pfad))
    from robot_navigation import cmd_vel_mission_gate
    return cmd_vel_mission_gate


# --- F7: Overlay des Glaetters -----------------------------------------------
def test_overlay_genau_ein_schluessel():
    overlay = _yaml(FREIKOMMEN_OVERLAY)
    assert list(overlay) == ['velocity_smoother']
    assert list(overlay['velocity_smoother']) == ['ros__parameters']
    assert list(overlay['velocity_smoother']['ros__parameters']) == ['min_velocity']


def test_overlay_nur_rueckwaerts_bis_zur_bestaetigten_grenze():
    wert = _yaml(FREIKOMMEN_OVERLAY)['velocity_smoother']['ros__parameters']['min_velocity']
    assert wert == [-0.05, 0.0, -0.25]
    assert all(type(v) is float for v in wert)
    real = _yaml(REAL)['velocity_smoother']['ros__parameters']
    # y und Drehung wie im Realprofil, nur x rueckwaerts
    assert wert[1:] == real['min_velocity'][1:]
    assert real['min_velocity'][0] == 0.0
    # bestaetigte Grenze 0,05 m/s; das Fahrtor laesst hoechstens 0,049 durch
    assert -wert[0] == 0.05
    assert _tor().FREIKOMMEN_MAX_RUECK_MPS <= -wert[0]


def test_overlay_aendert_auf_der_ueberlage_nur_diesen_wert():
    ohne = _mischen(_yaml(REAL), _yaml(UEBERLAGE))
    mit = _mischen(copy.deepcopy(ohne), _yaml(FREIKOMMEN_OVERLAY))
    glaetter_ohne = ohne['velocity_smoother']['ros__parameters']
    glaetter_mit = mit['velocity_smoother']['ros__parameters']
    assert glaetter_ohne['min_velocity'] == [0.0, 0.0, -0.25]
    assert glaetter_mit['min_velocity'] == [-0.05, 0.0, -0.25]
    glaetter_mit = dict(glaetter_mit, min_velocity=glaetter_ohne['min_velocity'])
    assert glaetter_mit == glaetter_ohne
    for schluessel in mit:
        if schluessel != 'velocity_smoother':
            assert mit[schluessel] == ohne[schluessel], schluessel
    # Tempo vorwaerts, Rampen und Fristen unveraendert
    for name in ('max_velocity', 'max_accel', 'max_decel', 'velocity_timeout'):
        assert glaetter_mit[name] == glaetter_ohne[name], name

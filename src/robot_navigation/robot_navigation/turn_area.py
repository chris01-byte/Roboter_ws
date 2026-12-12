"""ROS-frei: ist der Drehbereich um base_link im Laserscan frei?

Paket Wiederfinden, Stufe umsehen (Entwurf Wiederfinden 2.6). Eine Quelle
fuer Fahrtor, Umsehen-Knoten und Pruefwerkzeug
(``tools/kartierung/raumfahrt_pruefen.py``, ``laser_naehe``): Werkzeuge
importieren aus robot_navigation, nicht umgekehrt.

Beim Drehen auf der Stelle ueberstreicht der Haltebereich ``StopVorne`` des
Kollisionsmonitors (x 0,31..0,43 m, y -0,25..+0,25 m,
``kollisionsmonitor_raumfahrt.yaml``) einen Ring bis 0,4975 m um base_link;
ein Halt sperrt auch das Drehen. Gezaehlt werden gueltige Laserpunkte
(endlich, range_min <= r <= range_max, Regel der Scan-Quelle des Monitors)
hoechstens ``RING_M`` um base_link, ausserhalb der eigenen gepolsterten
Kontur (``BODY``: footprint plus footprint_padding aus
``nav2_params_real.yaml``; die Punkte darin drehen mit) und ausserhalb des
vom Mast verdeckten Sektors (dort ist ein einzelner endlicher Wert ein
Ausreisser, kein Hindernis). Wie StopVorne gilt der Ring bis
``RING_MAX_POINTS`` Punkte als frei, ab einem mehr nicht.

Was der Laser nie zeigt: den Abschnitt direkt hinter der Hinterkante (Mast-
schatten, Entwurf 2.6). Diese Rechnung wertet ihn nicht als frei; sie zaehlt
dort schlicht nichts. Ob trotz dieses Abschnitts gedreht werden darf, ist
eine eigene, bestaetigte Bedingung am Fahrtor
(``allow_look_around_unseen_rear``), nicht Teil dieser Rechnung.

Reine Python-Schleife ohne numpy (im Fahrtor tragbar); nur Strahlen, die
den Ring oder die Kontur erreichen koennen, werden umgerechnet.
"""

import math
from typing import Optional, Sequence, Tuple

# Gepolsterte eigene Kontur in base_link [m]: hinten, vorn, halbe Breite.
# footprint x -0,11..+0,31, y +/-0,23 plus footprint_padding 0,02
# (nav2_params_real.yaml, local_costmap). Ein Vertragstest haelt das gleich.
BODY = (-0.13, 0.33, 0.25)
# Weiteste Ecke des Haltebereichs StopVorne (0,43 / 0,25: 0,4975 m) auf
# ganze Zentimeter aufgerundet; wie DREHRING_M im Pruefwerkzeug.
RING_M = 0.50
# Wie StopVorne (max_points 3): Halt ab 4 Punkten.
RING_MAX_POINTS = 3
# Vom Mast verdeckter Sektor: Strahlrichtung vom Laser aus in der
# Ausrichtung von base_link [Grad] (stl27l.yaml angle_crop 236..304 nativ,
# gespiegelt und um +90 Grad gedreht; wie MAST_SEKTOR_GRAD im
# Pruefwerkzeug).
MAST_SECTOR_DEG = (146.0, 214.0)


def body_polygon(body: Tuple[float, float, float] = BODY):
    """Ecken der Kontur (vorn links, vorn rechts, hinten rechts, hinten links).

    Dieselbe Reihenfolge wie das gepolsterte footprint im Pruefwerkzeug.
    """
    rear, front, half_width = (float(value) for value in body)
    if not (all(math.isfinite(value) for value in (rear, front, half_width))
            and rear < front and half_width > 0.0):
        raise ValueError('body braucht endliche Werte, hinten < vorn, Breite > 0')
    return ((front, half_width), (front, -half_width),
            (rear, -half_width), (rear, half_width))


def inside_polygon(x: float, y: float,
                   polygon: Sequence[Tuple[float, float]]) -> bool:
    """Punkt im Polygon genau wie nav2_collision_monitor (Polygon::isPointInside)."""
    inside = False
    i = len(polygon) - 1
    for j in range(len(polygon)):
        xi, yi = polygon[i]
        xj, yj = polygon[j]
        if (y <= yi) == (y > yj):
            crossing = xi + (y - yi) * (xj - xi) / (yj - yi)
            if crossing > x:
                inside = not inside
        i = j
    return inside


def in_mast_sector(direction_deg: float,
                   sector: Sequence[float] = MAST_SECTOR_DEG) -> bool:
    """Richtung [Grad] im verdeckten Sektor (Grenzen eingeschlossen)."""
    return float(sector[0]) <= direction_deg % 360.0 <= float(sector[1])


def laser_transform(laser_pose):
    """Lage des Lasers in base_link -> ((x, y, z), (qx, qy, qz, qw)).

    Angenommen werden (x, y, Gier) in der Ebene oder die Form von tf2 und
    des Pruefwerkzeugs: ((x, y, z), (qx, qy, qz, qw)). Gerechnet wird mit
    der vollen Drehung wie der Kollisionsmonitor (Punkt im Laserrahmen per
    TF nach base_link, dann x und y). Unlesbar, nicht endlich oder kein
    Einheitsquaternion: ValueError (fail-closed).
    """
    def zahlen(werte, anzahl):
        if isinstance(werte, (str, bytes)) or len(werte) != anzahl:
            raise ValueError('Lage des Lasers unlesbar')
        result = []
        for wert in werte:
            if isinstance(wert, bool):
                raise ValueError('Lage des Lasers unlesbar')
            wert = float(wert)
            if not math.isfinite(wert):
                raise ValueError('Lage des Lasers nicht endlich')
            result.append(wert)
        return tuple(result)

    try:
        if len(laser_pose) == 3:
            x, y, yaw = zahlen(laser_pose, 3)
            return ((x, y, 0.0),
                    (0.0, 0.0, math.sin(yaw / 2.0), math.cos(yaw / 2.0)))
        translation, rotation = laser_pose
        translation = zahlen(translation, 3)
        rotation = zahlen(rotation, 4)
    except (TypeError, ValueError) as fehler:
        raise ValueError(f'Lage des Lasers: {fehler}') from None
    if abs(math.sqrt(sum(v * v for v in rotation)) - 1.0) > 1e-6:
        raise ValueError('Lage des Lasers: Drehung ist kein Einheitsquaternion')
    return translation, rotation


def rotate(q: Sequence[float], v: Sequence[float]) -> Tuple[float, float, float]:
    """Dreht v mit dem Quaternion q (x, y, z, w) wie tf2 und das Werkzeug."""
    qx, qy, qz, qw = q
    vx, vy, vz = v
    tx = 2.0 * (qy * vz - qz * vy)
    ty = 2.0 * (qz * vx - qx * vz)
    tz = 2.0 * (qx * vy - qy * vx)
    return (vx + qw * tx + (qy * tz - qz * ty),
            vy + qw * ty + (qz * tx - qx * tz),
            vz + qw * tz + (qx * ty - qy * tx))


def _smallest_horizontal_scale(q) -> float:
    """Kleinste Laenge der Projektion eines Strahls (Laserebene) auf den Boden.

    Kleinster Singulaerwert des oberen 2x2-Blocks der Drehung; 1 fuer einen
    waagerechten Laser.
    """
    a, c, _ = rotate(q, (1.0, 0.0, 0.0))
    b, d, _ = rotate(q, (0.0, 1.0, 0.0))
    spur = a * a + b * b + c * c + d * d
    det = abs(a * d - b * c)
    rest = max(0.0, spur * spur / 4.0 - det * det)
    return math.sqrt(max(0.0, spur / 2.0 - math.sqrt(rest)))


def near_points(ranges: Sequence[float], angle_min: float,
                angle_increment: float, range_min: float, range_max: float,
                laser_pose, *,
                polygon: Optional[Sequence[Tuple[float, float]]] = None,
                ring_m: float = RING_M,
                mast_sector_deg: Sequence[float] = MAST_SECTOR_DEG
                ) -> Tuple[int, int]:
    """(Punkte in der eigenen Kontur, Punkte im Drehbereich).

    ``laser_pose``: Lage des Lasers in base_link (``laser_transform``).
    ``polygon``: eigene Kontur; ohne (None) die gepolsterte Kontur ``BODY``,
    leer: keine (dann zaehlt jeder Punkt im Ring, fail-closed). Ein Punkt in
    der Kontur zaehlt nur dort, nie im Ring. Richtung fuer den Mastsektor:
    Strahlrichtung vom Laser aus in der Ausrichtung von base_link.
    """
    if polygon is None:
        polygon = body_polygon()
    (lx, ly, _lz), q = laser_transform(laser_pose)
    reach = max([float(ring_m)] + [math.hypot(px, py) for px, py in polygon])
    # Ein Strahl, laenger als (Reichweite + Abstand des Lasers zu base_link)
    # geteilt durch die kleinste Bodenprojektion, endet sicher ausserhalb von
    # Ring und Kontur; nur kuerzere werden umgerechnet.
    scale = _smallest_horizontal_scale(q)
    limit = ((reach + math.hypot(lx, ly)) / scale + 1e-6
             if scale > 1e-6 else math.inf)
    r_min, r_max = float(range_min), float(range_max)
    start, step = float(angle_min), float(angle_increment)
    own = ring = 0
    for index, value in enumerate(ranges):
        r = float(value)
        if not (math.isfinite(r) and r_min <= r <= r_max) or r > limit:
            continue
        angle = start + index * step
        ux, uy, _ = rotate(q, (math.cos(angle), math.sin(angle), 0.0))
        x, y = lx + r * ux, ly + r * uy
        if polygon and inside_polygon(x, y, polygon):
            own += 1
        elif (math.hypot(x, y) <= ring_m
              and not in_mast_sector(
                  math.degrees(math.atan2(uy, ux)) % 360.0,
                  mast_sector_deg)):
            ring += 1
    return own, ring


def ring_points(ranges: Sequence[float], angle_min: float,
                angle_increment: float, range_min: float, range_max: float,
                laser_pose, *,
                body: Tuple[float, float, float] = BODY,
                ring_m: float = RING_M) -> int:
    """Gueltige Laserpunkte im Drehbereich (bis ``ring_m`` um base_link).

    Ohne eigene Kontur und ohne Mastsektor (Entwurf 2.6).
    """
    return near_points(
        ranges, angle_min, angle_increment, range_min, range_max, laser_pose,
        polygon=body_polygon(body), ring_m=ring_m)[1]


def turn_area_clear(points: int, max_points: int = RING_MAX_POINTS) -> bool:
    """Frei wie StopVorne: hoechstens ``max_points`` Punkte im Ring.

    Nur echte ganze Zahlen; alles andere ist nicht frei (fail-closed).
    """
    return (not isinstance(points, bool) and isinstance(points, int)
            and not isinstance(max_points, bool)
            and isinstance(max_points, int)
            and 0 <= points <= max_points)

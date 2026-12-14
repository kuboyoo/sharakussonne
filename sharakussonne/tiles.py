"""The 24 kinds of tiles as the engine defines them, and their shapes for drawing: which edges are city, road or
field, where the walls run, where a meeple stands. Nothing here is a picture of the published game's tiles."""

from __future__ import annotations

import math
from functools import lru_cache
from typing import Dict, List, Tuple

import ccarcassonne

CITY, ROAD, FIELD, MONASTERY = "city", "road", "field", "monastery"
PENNANTS = "CFMOQS"   # the kinds whose city has a pennant (the engine's table has the pieces, not this mark)
CORNER = [(0, 0), (100, 0), (100, 100), (0, 100)]   # a tile is 100 x 100; side s runs CORNER[s] -> CORNER[s+1]: N, E, S, W
MID = [(50, 0), (100, 50), (50, 100), (0, 50)]
HALF = [((0, 0), (50, 0)), ((50, 0), (100, 0)), ((100, 0), (100, 50)), ((100, 50), (100, 100)),
        ((100, 100), (50, 100)), ((50, 100), (0, 100)), ((0, 100), (0, 50)), ((0, 50), (0, 0))]   # the half edges, clockwise from NNW
Point = Tuple[float, float]


@lru_cache(maxsize=None)
def tile(letter: str) -> dict:
    """The tile of a kind, not turned: ``cities`` (each its ``sides`` and ``pennant``), ``roads`` (each its sides),
    ``fields`` (each its ``halves``) and ``monastery``."""
    table, kind = ccarcassonne.tile_table(), ccarcassonne.TYPE_LETTERS.index(letter)
    out = {"letter": letter, "cities": [], "roads": [], "fields": [], "monastery": False}
    for piece in range(int(table["num_pieces"][kind][0])):
        what = int(table["kind"][kind][0][piece])
        sides = [s for s in range(4) if int(table["side_mask"][kind][0][piece]) >> s & 1]
        if what == 1:
            out["cities"].append({"sides": sides, "pennant": letter in PENNANTS})
        elif what == 2:
            out["roads"].append(sides)
        elif what == 3:
            out["fields"].append({"halves": [h for h in range(8) if int(table["half_mask"][kind][0][piece]) >> h & 1]})
        else:
            out["monastery"] = True
    return out


def pieces(letter: str, rot: int) -> List[Tuple[str, int, List[int]]]:
    """The pieces of a tile turned ``rot`` times: (kind, number among the tile's pieces of that kind, the places it
    covers). Places are the engine's, in the directions of the board: 0-3 the edges N, E, S, W; 4-11 the half
    edges clockwise from NNW; 12 the monastery."""
    t = tile(letter)
    out = [(CITY, i, [(s + rot) % 4 for s in c["sides"]]) for i, c in enumerate(t["cities"])]
    out += [(ROAD, i, [(s + rot) % 4 for s in r]) for i, r in enumerate(t["roads"])]
    out += [(FIELD, i, [4 + (h + 2 * rot) % 8 for h in f["halves"]]) for i, f in enumerate(t["fields"])]
    return out + ([(MONASTERY, 0, [12])] if t["monastery"] else [])


def piece_of_slot(letter: str, rot: int, slot: int) -> Tuple[str, int]:
    """The piece a meeple of the engine's slot stands on: 1-4 the city or road at N, E, S, W; 5-12 the field at a
    half edge; 13 the monastery."""
    place = 12 if slot == 13 else slot - 1
    return next((kind, index) for kind, index, places in pieces(letter, rot) if place in places)


def _unit(v: Point) -> Point:
    length = math.hypot(*v)
    return v[0] / length, v[1] / length


def _curve(P: Point, Q: Point, n: Point, h: float, steps: int = 16) -> List[Point]:
    d = (Q[0] - P[0], Q[1] - P[1])
    c1 = (P[0] + d[0] / 3 + n[0] * h, P[1] + d[1] / 3 + n[1] * h)
    c2 = (P[0] + 2 * d[0] / 3 + n[0] * h, P[1] + 2 * d[1] / 3 + n[1] * h)
    return [(u ** 3 * P[0] + 3 * u * u * s * c1[0] + 3 * u * s * s * c2[0] + s ** 3 * Q[0],
             u ** 3 * P[1] + 3 * u * u * s * c1[1] + 3 * u * s * s * c2[1] + s ** 3 * Q[1])
            for s, u in ((i / steps, 1 - i / steps) for i in range(steps + 1))]


@lru_cache(maxsize=None)
def city_shape(letter: str, index: int) -> Tuple[List[Point], List[List[Point]]]:
    """A city's outline and its walls (where it meets the field). A city on one edge is an arc, on two
    neighbouring edges a corner (large when the tile has no road), on three a tile with a bay."""
    t = tile(letter)
    sides, with_road, alone = t["cities"][index]["sides"], bool(t["roads"]), len(t["cities"]) == 1
    on, n = set(sides), len(sides)
    if n == 4:
        return list(CORNER), []
    start = next(s for s in sides if (s + 3) % 4 not in on)
    outline, walls, s, done = [CORNER[start]], [], start, 0
    while done < 4:
        if s in on:
            s = (s + 1) % 4
            outline.append(CORNER[s])
            done += 1
            continue
        e, gap = s, 0
        while e not in on:
            e, gap = (e + 1) % 4, gap + 1
        P, Q = CORNER[s], CORNER[e]
        if gap == 2:   # two neighbouring city edges
            k = CORNER[(s + 1) % 4]
            direction, h = _unit((k[0] - 50, k[1] - 50)), (-16 if with_road else 18)
        else:
            direction = _unit((50 - (P[0] + Q[0]) / 2, 50 - (P[1] + Q[1]) / 2))
            h = 36 if gap == 3 and alone else 27 if gap == 3 else 32 if n == 3 else 26
        wall = _curve(P, Q, direction, h)
        outline += wall[1:]
        walls.append(wall)
        s, done = e, done + gap
    return outline[:-1], walls


def road_line(sides: List[int]) -> List[Point]:
    """A road's middle line: straight across, a quarter turn, or from an edge to the middle of the tile."""
    a = MID[sides[0]]
    b = MID[sides[1]] if len(sides) == 2 else (50, 50)
    if len(sides) == 2 and (sides[1] - sides[0]) % 2:
        return [((1 - s) ** 2 * a[0] + 2 * (1 - s) * s * 50 + s * s * b[0], (1 - s) ** 2 * a[1] + 2 * (1 - s) * s * 50 + s * s * b[1])
                for s in (i / 16 for i in range(17))]
    return [(a[0] + (b[0] - a[0]) * i / 16, a[1] + (b[1] - a[1]) * i / 16) for i in range(17)]


def pennant_place(letter: str, index: int) -> Point:
    t = tile(letter)
    sides = t["cities"][index]["sides"]
    if len(sides) == 3:   # away from the open side
        m = MID[next(s for s in range(4) if s not in sides)]
        return 50 + (50 - m[0]) * 0.2, 50 + (50 - m[1]) * 0.2
    if len(sides) == 2 and (sides[1] - sides[0]) % 2:   # towards the corner of the two edges
        k = CORNER[sides[1]] if (sides[0] + 1) % 4 == sides[1] else CORNER[sides[0]]
        d = 30 if t["roads"] else 16
        return 50 + (k[0] - 50) / 50 * d, 50 + (k[1] - 50) / 50 * d
    return 50, 50


def inside(polygon: List[Point], x: float, y: float) -> bool:
    hit = False
    for (ax, ay), (bx, by) in zip(polygon, polygon[1:] + polygon[:1]):
        if (ay > y) != (by > y) and x < ax + (y - ay) / (by - ay) * (bx - ax):
            hit = not hit
    return hit


@lru_cache(maxsize=None)
def anchor(letter: str, kind: str, index: int) -> Point:
    """Where a meeple (or a label) goes on a piece of the tile, not turned: the spot inside the piece farthest
    from everything else, so that it is plain which piece is meant."""
    t = tile(letter)
    if kind == MONASTERY:
        return 50, 50
    if kind == ROAD:
        line = road_line(t["roads"][index])
        return line[8] if len(t["roads"][index]) == 2 else line[5]
    shapes = [city_shape(letter, i) for i in range(len(t["cities"]))]
    roads = [q for r in t["roads"] for q in road_line(r)]
    best, place = -1e9, (50.0, 50.0)
    for gx in (v + 0.37 for v in range(4, 96, 2)):   # off the lines between the half edges
        for gy in (v + 0.21 for v in range(4, 96, 2)):
            if kind == CITY:
                outline, walls = shapes[index]
                if not inside(outline, gx, gy):
                    continue
                clear = min([math.hypot(gx - x, gy - y) for wall in walls for x, y in wall] + [60])
                clear = min(clear, min(gx, gy, 100 - gx, 100 - gy) + 9)
                if t["cities"][index]["pennant"]:
                    sx, sy = pennant_place(letter, index)
                    clear = min(clear, math.hypot(gx - sx, gy - sy) - 13)
            else:
                half = next((h for h, (a, b) in enumerate(HALF) if inside([a, b, (50, 50)], gx, gy)), None)
                if half not in t["fields"][index]["halves"] or any(inside(outline, gx, gy) for outline, _ in shapes):
                    continue
                clear = min([math.hypot(gx - x, gy - y) for _, walls in shapes for wall in walls for x, y in wall] + [60])
                clear = min([clear] + [math.hypot(gx - x, gy - y) - 8.5 for x, y in roads])
                clear = min(clear, min(gx, gy, 100 - gx, 100 - gy) + 4)
                if t["monastery"]:
                    clear = min(clear, math.hypot(gx - 50, gy - 52) - 30)
                for h, (a, b) in enumerate(HALF):   # out of the tile's other fields
                    if h not in t["fields"][index]["halves"] and any(h in f["halves"] for f in t["fields"]):
                        clear = min(clear, math.hypot(gx - (a[0] + b[0] + 50) / 3, gy - (a[1] + b[1] + 50) / 3) - 14)
            if clear > best:
                best, place = clear, (gx, gy)
    return place


def turned(point: Point, rot: int) -> Point:
    """A point of a tile after the tile is turned ``rot`` times (clockwise)."""
    x, y = point
    for _ in range(rot):
        x, y = 100 - y, x
    return x, y

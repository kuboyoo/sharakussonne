"""A position as a picture (SVG): the board, and on it one of the network's predictions.

    python -m sharakussonne.draw --kifu games/00000001.kifu --move 38 --view ownership --out ownership.svg
    python -m sharakussonne.draw --kifu games/00000001.kifu --move 38 --view completion --out completion.svg

``--view``: ``board`` (the position alone), ``ownership`` (who will take the points of each feature) or
``completion`` (the chance that each unfinished feature is completed, and that each empty cell is filled).
The tiles are drawn from the engine's definitions of their edges."""

from __future__ import annotations

import argparse
import math
import random
from pathlib import Path
from typing import Callable, Dict, Optional, Sequence, Tuple

import ccarcassonne

from . import predict as predictions
from . import tiles
from .network import MODEL, Network

INK, PAPER = "#211c17", "#efe2c2"
GRASS, GRASS_DARK, BLADE = "#a3b56f", "#8aa35c", "#4f6b3a"
ROAD, EARTH, EARTH_DARK, ROOF = "#f1e4c0", "#dcae6c", "#c98a4a", "#c8442e"
PLAYERS = (("#c8442e", "#9c2f20", "#d62a1c"), ("#3a6795", "#27496d", "#1d5fd0"))   # a player's meeple (light, dark) and wash
BOTH, NOBODY, GROUND = "#7a3fb0", "#5d5a55", "#17130f"
MEEPLE = ("M50 6c-9 0-15.5 6.5-15.5 15 0 4.2 1.6 8 4.3 10.9C24 36 8 46 6 55.5c-1.2 5.6 3.6 9.6 9.4 8.6 6-1 12.4-4.4 17.6-6.6"
          "-2.6 11.4-9.6 22.6-16.6 31.4-2.6 3.6-.6 6.6 3.6 6.6h20.4c2.2 0 3.8-1 4.8-3 1.6-3.4 3.2-7.2 4.8-10.6"
          "1.6 3.4 3.2 7.2 4.8 10.6 1 2 2.6 3 4.8 3h20.4c4.2 0 6.2-3 3.6-6.6-7-8.8-14-20-16.6-31.4 5.2 2.2 11.6 5.6 17.6 6.6"
          "5.8 1 10.6-3 9.4-8.6-2-9.5-18-19.500-32.800-23.600C63.900 29 65.500 25.200 65.500 21 65.500 12.500 59 6 50 6z")
TEXT = {
    "en": {"first": "1st", "second": "2nd", "left": "{} left", "drawn": "drew {}", "waits": "draws next", "move": "move {}",
           "expected": "expected final score {:.0f} – {:.0f}", "points": "{} pts",
           "ownership": "Who will take the points — solid: completed (a fact of the record); pale or dotted: predicted",
           "completion": "Chance of completion (grey 0% – yellow 50% – green 100%) and of an empty cell being filled (black 0%)",
           "board": ""},
    "ja": {"first": "先手", "second": "後手", "left": "残り {} 個", "drawn": "引いたタイル {}", "waits": "次の手番で引く", "move": "{} 手目",
           "expected": "予想の最終得点 {:.0f} – {:.0f}", "points": "{} 点",
           "ownership": "陣地の予測 — 濃い塗り: 完成済み（棋譜から確定）　薄い塗り・点の模様: 予測",
           "completion": "完成の見込み（灰 0% – 黄 50% – 緑 100%）と、空きマスが埋まる確率（黒 0%）",
           "board": ""},
}
Wash = Callable[[str, int], Optional[Tuple[str, float]]]


def _defs() -> str:
    dots = "".join(f'<pattern id="dots{i}" width="12" height="12" patternUnits="userSpaceOnUse"><circle cx="3" cy="3" r="2.6" fill="{c}"/>'
                   f'<circle cx="9" cy="9" r="2.6" fill="{c}"/></pattern>' for i, c in enumerate((PLAYERS[0][2], PLAYERS[1][2], BOTH)))
    dyes = "".join(f'<linearGradient id="dye{i}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{a}"/><stop offset="1" stop-color="{b}"/></linearGradient>'
                   for i, (a, b, _) in enumerate(PLAYERS))
    return (f'<defs><filter id="grain" x="0" y="0" width="100%" height="100%"><feTurbulence type="fractalNoise" baseFrequency="0.85" numOctaves="2" seed="7"/>'
            f'<feColorMatrix values="0 0 0 0 0.22  0 0 0 0 0.17  0 0 0 0 0.10  0 0 0 0.16 0"/></filter>'
            f'<linearGradient id="earth" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{EARTH}"/><stop offset="1" stop-color="{EARTH_DARK}"/></linearGradient>'
            f'<pattern id="brush" width="30" height="30" patternUnits="userSpaceOnUse"><path d="M3 8q5 -2 10 0M17 21q5 -2 10 0M20 6q3 -1 6 0M4 24q4 -1.5 8 0" '
            f'stroke="{EARTH_DARK}" stroke-width="1.1" fill="none" stroke-linecap="round" opacity="0.55"/></pattern>{dots}{dyes}</defs>')


def _path(points: Sequence[Tuple[float, float]], close: bool = False) -> str:
    return "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in points) + ("Z" if close else "")


def tile_svg(letter: str, wash: Optional[Wash] = None) -> str:
    """The face of a tile, 100 x 100, not turned. ``wash(kind, index)`` -> (colour, opacity) or None tints the
    tile's field, road or city of that number, or its monastery."""
    wash = wash or (lambda kind, index: None)
    t, rng, parts = tiles.tile(letter), random.Random(letter), [f'<rect width="100" height="100" fill="{GRASS}"/>']
    for _ in range(26):   # grass: short strokes of a brush
        x, y = rng.uniform(5, 95), rng.uniform(6, 96)
        parts.append(f'<path d="M{x:.1f} {y:.1f}q-1.2 -3.2 -2.4 -4.4M{x:.1f} {y:.1f}q0.3 -3.6 0.2 -5.4M{x:.1f} {y:.1f}q1.4 -2.8 2.8 -3.8" '
                     f'stroke="{BLADE}" stroke-width="0.9" fill="none" stroke-linecap="round" opacity="0.75"/>')
    for i, f in enumerate(t["fields"]):
        if tint := wash(tiles.FIELD, i):
            d = "".join(_path([a, b, (50, 50)], True) for a, b in (tiles.HALF[h] for h in f["halves"]))
            parts.append(f'<path d="{d}" fill="{tint[0]}" opacity="{tint[1]:.2f}"/>')
    for i, r in enumerate(t["roads"]):
        d = _path(tiles.road_line(r))
        parts.append(f'<path d="{d}" stroke="{INK}" stroke-width="17" fill="none"/><path d="{d}" stroke="{ROAD}" stroke-width="13.5" fill="none"/>')
        if tint := wash(tiles.ROAD, i):
            parts.append(f'<path d="{d}" stroke="{tint[0]}" stroke-width="13.5" fill="none" opacity="{tint[1]:.2f}"/>')
    if sum(len(r) == 1 for r in t["roads"]) >= 3:   # where roads end
        parts.append(f'<circle cx="50" cy="50" r="11.5" fill="{PAPER}" stroke="{INK}" stroke-width="2.2"/><circle cx="50" cy="50" r="5" fill="{INK}"/>')
    for i, c in enumerate(t["cities"]):
        outline, walls = tiles.city_shape(letter, i)
        d = _path(outline, True)
        parts.append(f'<path d="{d}" fill="url(#earth)"/><path d="{d}" fill="url(#brush)"/>')
        if tint := wash(tiles.CITY, i):
            parts.append(f'<path d="{d}" fill="{tint[0]}" opacity="{tint[1]:.2f}"/>')
        for wall in walls:   # a wall only where the city meets the field
            w = _path(wall)
            parts.append(f'<path d="{w}" stroke="{INK}" stroke-width="7.5" fill="none" stroke-linecap="round"/>'
                         f'<path d="{w}" stroke="{PAPER}" stroke-width="4.2" fill="none" stroke-linecap="round"/>'
                         f'<path d="{w}" stroke="{INK}" stroke-width="4.2" fill="none" stroke-dasharray="0.9 6.2"/>')
        if c["pennant"]:
            x, y = tiles.pennant_place(letter, i)
            shield = "M-9 -10H9V1Q9 9 0 13Q-9 9 -9 1Z"
            parts.append(f'<g transform="translate({x:.1f} {y:.1f})"><path d="{shield}" fill="#f4efe2"/><path d="M-9 -10H0V1H-9ZM0 1H9Q9 9 0 13Z" fill="#2c5aa8"/>'
                         f'<path d="{shield}" fill="none" stroke="{INK}" stroke-width="2" stroke-linejoin="round"/></g>')
    if t["monastery"]:
        if tint := wash(tiles.MONASTERY, 0):
            parts.append(f'<circle cx="50" cy="48" r="34" fill="{tint[0]}" opacity="{tint[1]:.2f}"/>')
        parts.append(f'<ellipse cx="50" cy="66" rx="29" ry="11" fill="{GRASS_DARK}" opacity="0.6"/>'
                     f'<rect x="58" y="30" width="13" height="36" fill="{PAPER}" stroke="{INK}" stroke-width="2"/>'
                     f'<path d="M56 31L64.5 16L73 31Z" fill="{ROOF}" stroke="{INK}" stroke-width="2" stroke-linejoin="round"/>'
                     f'<rect x="29" y="46" width="33" height="20" fill="{PAPER}" stroke="{INK}" stroke-width="2"/>'
                     f'<path d="M26 47L34 33H57L65 47Z" fill="{ROOF}" stroke="{INK}" stroke-width="2" stroke-linejoin="round"/>'
                     f'<path d="M41 66V57q4.5 -5 9 0V66" fill="{EARTH_DARK}" stroke="{INK}" stroke-width="1.5"/>')
    parts.append('<rect width="100" height="100" filter="url(#grain)"/>')   # the grain of paper
    parts.append(f'<rect x="0.6" y="0.6" width="98.8" height="98.8" fill="none" stroke="{INK}" stroke-width="1.2" opacity="0.55"/>')
    return "".join(parts)


def back_svg() -> str:
    """The back of a tile (its face is not known): a plain plum blossom on grey."""
    petals = "".join(f'<circle cx="{50 + 19 * math.sin(a):.1f}" cy="{50 - 19 * math.cos(a):.1f}" r="14.5"/>' for a in (i * 2 * math.pi / 5 for i in range(5)))
    return (f'<rect width="100" height="100" fill="#8b8d8f"/><g fill="#c9cacb">{petals}<circle cx="50" cy="50" r="10"/></g><circle cx="50" cy="50" r="5" fill="#8b8d8f"/>'
            f'<rect x="4" y="4" width="92" height="92" rx="3" fill="none" stroke="#c9cacb" stroke-width="2"/>')


def meeple_svg(player: Optional[int], lying: bool = False) -> str:
    """A meeple, 100 x 100: of a player, or grey (one that is on the board). A farmer lies on its side."""
    fill = "#4a4640" if player is None else f"url(#dye{player})"
    body = (f'<path d="{MEEPLE}" fill="{fill}" stroke="{INK if player is not None else "#2c2924"}" stroke-width="4.5" stroke-linejoin="round"/>'
            + ('' if player is None else f'<path d="M39 19q5 -8 14 -8" stroke="{PAPER}" stroke-width="2.4" fill="none" stroke-linecap="round" opacity="0.7"/>'))
    if lying:
        return f'<ellipse cx="50" cy="80" rx="42" ry="7" fill="{INK}" opacity="0.28"/><g transform="rotate(-90 50 50) translate(0 4)">{body}</g>'
    return body


def _scale(chance: float) -> str:
    stops = ((112, 108, 100), (242, 194, 0), (46, 158, 79))   # grey, yellow, green: not the players' colours
    a, b, f = (stops[0], stops[1], chance * 2) if chance < 0.5 else (stops[1], stops[2], chance * 2 - 1)
    return "#" + "".join(f"{round(x + (y - x) * f):02x}" for x, y in zip(a, b))


def _owner_wash(feature: predictions.Feature) -> Tuple[int, float]:
    """(0, 1 or 2 for player 0, player 1, both; how sure)."""
    _, first, second, both = feature.owner
    if both > max(first, second, feature.owner[0]):
        return 2, 0.25 + 0.45 * both
    return (0 if first > second else 1), min(0.75, abs(first - second) * 0.8)


def _number(x: float, y: float, text: str, size: int = 17) -> str:
    return (f'<text x="{x:.0f}" y="{y:.0f}" text-anchor="middle" font-size="{size}" font-weight="700" fill="#ffffff" stroke="#15120e" stroke-width="3.5" '
            f'paint-order="stroke" font-family="sans-serif">{text}</text>')


def board_svg(game: ccarcassonne.Game, prediction: Optional[predictions.Prediction] = None, view: str = "board") -> Tuple[str, int, int]:
    """The tiles and meeples of the position, with one prediction on them: (SVG without the outer element, width, height)."""
    if view not in ("board", "ownership", "completion") or (view != "board" and prediction is None):
        raise ValueError("view is board, ownership or completion; the last two need a prediction")
    placed = [tuple(int(v) for v in row) for row in game.tiles()]
    letter = {(x, y): (ccarcassonne.TYPE_LETTERS[kind], rot) for x, y, kind, rot in placed}
    around = {(x + dx, y + dy) for x, y in letter for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))} - set(letter)
    xs, ys = [c[0] for c in list(letter) + list(around)], [c[1] for c in list(letter) + list(around)]
    x0, y1, width, height = min(xs), max(ys), (max(xs) - min(xs) + 1) * 100, (max(ys) - min(ys) + 1) * 100
    spot = lambda x, y, point: ((x - x0) * 100 + point[0], (y1 - y) * 100 + point[1])
    meeples = []
    for player, x, y, slot in (tuple(int(v) for v in row) for row in game.meeples()):
        kind, index = tiles.piece_of_slot(*letter[x, y], slot)
        meeples.append((player, kind == tiles.FIELD, spot(x, y, tiles.turned(tiles.anchor(letter[x, y][0], kind, index), letter[x, y][1]))))
    wash: Dict[Tuple[int, int, str, int], Tuple[str, float]] = {}
    labels = ""
    for feature in (prediction.features if prediction else ()):
        if view == "ownership":
            who, sure = _owner_wash(feature)
            if feature.scored:   # a fact: solid
                tint = (NOBODY, 0.55) if feature.scored == "none" else (BOTH if feature.scored == "both" else PLAYERS[int(feature.scored)][2], 0.92)
            elif feature.completed:   # completed, but the position does not tell by whom
                tint = None
            elif feature.kind == tiles.FIELD:
                tint = (f"url(#dots{who})", min(1.0, 0.25 + sure))
            else:
                tint = ((PLAYERS[who][2] if who < 2 else BOTH), min(sure, 0.6))
        elif view == "completion" and feature.complete is not None and not feature.completed:
            tint = (_scale(feature.complete), 0.78)
            spots = [spot(x, y, tiles.turned(tiles.anchor(letter[x, y][0], feature.kind, index), letter[x, y][1])) for x, y, index in feature.pieces]
            cx, cy = sum(s[0] for s in spots) / len(spots), sum(s[1] for s in spots) / len(spots)
            px, py = min(spots, key=lambda s: (s[0] - cx) ** 2 + (s[1] - cy) ** 2)
            if any(abs(px - m[2][0]) < 30 and abs(py - m[2][1]) < 30 for m in meeples):
                py += 30
            labels += _number(px, py + 6, f"{round(100 * feature.complete)}%")
        else:
            tint = None
        if tint:
            for x, y, index in feature.pieces:
                wash[x, y, feature.kind, index] = tint
    body = ""
    for x, y, kind, rot in placed:
        name = ccarcassonne.TYPE_LETTERS[kind]
        body += (f'<g transform="translate({(x - x0) * 100} {(y1 - y) * 100}) rotate({90 * rot} 50 50)">'
                 f'{tile_svg(name, lambda what, index, x=x, y=y: wash.get((x, y, what, index)))}</g>')
    if view == "completion":   # the empty cells: black when nothing will ever fit
        for (x, y), filled in prediction.cells.items():
            px, py = spot(x, y, (0, 0))
            body += (f'<rect x="{px + 4}" y="{py + 4}" width="92" height="92" rx="8" fill="#8f8a80"/>'
                     f'<rect x="{px + 4}" y="{py + 4}" width="92" height="92" rx="8" fill="#000000" opacity="{1 - filled:.2f}"/>'
                     + _number(px + 50, py + 58, f"{round(100 * filled)}%", 19))
    for player, lying, (px, py) in meeples:
        body += f'<g transform="translate({px - 16:.1f} {py - 16:.1f}) scale(0.32)">{meeple_svg(player, lying)}</g>'
    return body + labels, width, height


def figure_svg(game: ccarcassonne.Game, prediction: Optional[predictions.Prediction] = None, view: str = "board",
               names: Sequence[str] = ("Player 0", "Player 1"), move: Optional[int] = None, language: str = "en") -> str:
    """A whole picture: the two players above (first on the left: name, score, meeples left, the tile drawn,
    the mover in a white frame; with a prediction also the winning chances and the expected final score), the
    board below with the prediction of ``view``."""
    words = TEXT[language]
    board, bw, bh = board_svg(game, prediction, view)
    W, top = 1200, 250
    zoom = min((W - 40) / bw, 1.0)
    H = top + (40 if words[view] else 0) + bh * zoom + 30
    mover, supply = int(game.player), [int(v) for v in game.supply]
    hand = ccarcassonne.TYPE_LETTERS[game.cur_type] if game.phase == ccarcassonne.AWAIT_MOVE else None
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H:.0f}" font-family="sans-serif">{_defs()}<rect width="{W}" height="{H:.0f}" fill="{GROUND}"/>']
    for seat in (0, 1):
        x, right = (20, False) if seat == 0 else (W - 20 - 400, True)
        at = (lambda dx: x + 400 - dx) if right else (lambda dx: x + dx)
        anchor = "end" if right else "start"
        if seat == mover:
            out.append(f'<rect x="{x - 8}" y="12" width="416" height="226" rx="14" fill="#221d17" stroke="#ffffff" stroke-width="4"/>')
        out.append(f'<g transform="translate({at(8) - (40 if right else 0)} 26) scale(0.4)">{meeple_svg(seat)}</g>')
        out.append(f'<text x="{at(58)}" y="44" font-size="17" font-weight="700" fill="{PLAYERS[seat][2]}" text-anchor="{anchor}">{words["first" if seat == 0 else "second"]}</text>')
        out.append(f'<text x="{at(58)}" y="70" font-size="20" font-weight="700" fill="{PAPER}" text-anchor="{anchor}">{names[seat]}</text>')
        out.append(f'<text x="{at(392)}" y="46" font-size="26" font-weight="700" fill="{PAPER}" text-anchor="{"start" if right else "end"}">{words["points"].format(game.scores[seat])}</text>')
        out.append(f'<rect x="{x}" y="82" width="400" height="3" fill="{PAPER}"/>')
        for i in range(7):
            out.append(f'<g transform="translate({at(4 + 38 * i) - (34 if right else 0)} 98) scale(0.34)">{meeple_svg(seat if i < supply[seat] else None)}</g>')
        out.append(f'<text x="{at(280)}" y="122" font-size="15" fill="{PAPER}" text-anchor="{anchor}">{words["left"].format(supply[seat])}</text>')
        face = tile_svg(hand) if seat == mover and hand else back_svg()
        out.append(f'<g transform="translate({at(4) - (84 if right else 0)} 144) scale(0.84)">{face}</g>')
        note = words["drawn"].format(hand) if seat == mover and hand else words["waits"]
        out.append(f'<text x="{at(104)}" y="192" font-size="15" fill="{PAPER}" text-anchor="{anchor}">{note}</text>')
    head = words["move"].format(move) if move else ""
    if prediction:
        first = prediction.winrate if prediction.mover == 0 else 1 - prediction.winrate
        head += ("　" if head else "") + words["expected"].format(*prediction.scores)
        out.append(f'<text x="466" y="76" font-size="34" font-weight="800" fill="{PLAYERS[0][2]}" text-anchor="middle">{100 * first:.0f}%</text>'
                   f'<text x="734" y="76" font-size="34" font-weight="800" fill="{PLAYERS[1][2]}" text-anchor="middle">{100 - 100 * first:.0f}%</text>'
                   f'<rect x="510" y="58" width="180" height="16" rx="5" fill="{PLAYERS[1][2]}"/><rect x="510" y="58" width="{180 * first:.1f}" height="16" rx="5" fill="{PLAYERS[0][2]}"/>')
    out.append(f'<text x="600" y="44" font-size="14" fill="{PAPER}" text-anchor="middle">{head}</text>')
    if words[view]:
        out.append(f'<text x="20" y="{top + 22}" font-size="16" fill="{PAPER}">{words[view]}</text>')
    left = (W - bw * zoom) / 2
    out.append(f'<g transform="translate({left:.1f} {top + (40 if words[view] else 0)}) scale({zoom:.4f})">{board}</g></svg>')
    return "".join(out) + "\n"


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--kifu", required=True, help="a game record")
    parser.add_argument("--move", type=int, required=True, help="the move of the record whose position is drawn, from 1")
    parser.add_argument("--view", choices=("board", "ownership", "completion"), default="board")
    parser.add_argument("--language", choices=tuple(TEXT), default="en")
    parser.add_argument("--out", required=True, help="the SVG file to write")
    args = parser.parse_args(argv)
    kifu = ccarcassonne.parse_kifu_text(Path(args.kifu).read_text(encoding="utf-8"))
    game = predictions.position(kifu, args.move)
    prediction = None if args.view == "board" else predictions.predict(Network(MODEL), game, predictions.scored(kifu, args.move))
    names = (kifu.headers.get("Player0", "Player 0"), kifu.headers.get("Player1", "Player 1"))
    Path(args.out).write_text(figure_svg(game, prediction, args.view, names, args.move, args.language), encoding="utf-8")


if __name__ == "__main__":
    main()

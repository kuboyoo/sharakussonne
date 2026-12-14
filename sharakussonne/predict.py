"""What the network expects of a position besides the best move: the final scores, who will take the points of
each city, road, field and monastery, which of them will be completed, and which empty cells will be filled.

These are the network's own predictions before any search (the winning chance of ``Player.analyze`` is the
searched one). The players are numbered as in the engine: 0 moves first, 1 second."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import ccarcassonne
import numpy as np

from . import tiles
from .network import Network

MAX_TOKENS = 224                           # more than a position can have (72 tiles and the empty cells around them)
SCORE_SCALE, POINTS_SCALE = 50.0, 8.0      # the network's units of scores and of a feature's points
MARGIN_STEP, MARGIN_LIMIT = 4, 80          # the final margin comes in classes of 4 points, cut at +-80


@dataclass(frozen=True)
class Feature:
    kind: str                              # "city", "road", "field" or "monastery"
    pieces: List[Tuple[int, int, int]]     # its pieces on the board: (x, y, number among that tile's pieces of the kind)
    owner: Tuple[float, float, float, float]   # who takes its points: (nobody, player 0, player 1, both)
    complete: Optional[float]              # the chance that it is completed by the end; None for a field
    points: float                          # the points expected from it
    completed: bool                        # already completed (then ``scored`` says who took the points, if known)
    scored: Optional[str] = None           # a fact of the game record, not a prediction: "0", "1", "both" or "none"


@dataclass(frozen=True)
class Prediction:
    mover: int                             # the player to move
    winrate: float                         # the mover's chance of winning, before any search
    scores: Tuple[float, float]            # the final scores expected (player 0, player 1)
    margin: Dict[int, float]               # the final margin (player 0 minus player 1) -> probability
    features: List[Feature]
    cells: Dict[Tuple[int, int], float]    # each empty cell next to a tile -> the chance that it is filled by the end


def _sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.asarray(x, dtype=np.float64)))


def _softmax(x):
    e = np.exp(x - x.max(-1, keepdims=True))
    return e / e.sum(-1, keepdims=True)


def position(kifu: ccarcassonne.Kifu, number: int) -> ccarcassonne.Game:
    """The position in which move ``number`` (from 1) of the record was played, the tile drawn."""
    if not 1 <= number <= len(kifu.moves):
        raise ValueError(f"the record has moves 1 to {len(kifu.moves)}")
    game = ccarcassonne.Game() if kifu.position == "startpos" else ccarcassonne.from_cpn(kifu.position)
    for i, turn in enumerate(kifu.moves[:number]):
        if game.phase == ccarcassonne.AWAIT_DRAW:
            for tile in turn.discards:
                game.discard(tile)
            game.draw(turn.draw)
        if i < number - 1:
            game.apply(turn.move)
    return game


def _completed(tokens: np.ndarray, place: int) -> bool:
    return tokens[75] == 8 if place == 12 else tokens[18 + 6 * place + 5] == 1


def scored(kifu: ccarcassonne.Kifu, number: int) -> Dict[Tuple[int, int, int], str]:
    """Who took the points of every feature completed before move ``number``: (x, y, place) of each of its
    pieces -> "0", "1", "both" or "none". Read off the record: a meeple that leaves the board was scored."""
    game = ccarcassonne.Game() if kifu.position == "startpos" else ccarcassonne.from_cpn(kifu.position)
    facts: Dict[Tuple[int, int, int], str] = {}
    for turn in kifu.moves[:number - 1]:
        if game.phase == ccarcassonne.AWAIT_DRAW:
            for tile in turn.discards:
                game.discard(tile)
            game.draw(turn.draw)
        mover = int(game.player)
        stood = {tuple(int(v) for v in row) for row in game.meeples()}
        game.apply(turn.move)
        stand = {tuple(int(v) for v in row) for row in game.meeples()}
        x, y, _, slot = ccarcassonne.unpack_move(turn.move)
        left = stood - stand
        if slot and (mover, x, y, slot) not in stand:
            left.add((mover, x, y, slot))   # put on a feature that this very tile completed
        if game.phase == ccarcassonne.OVER:
            break
        batch = ccarcassonne.encode([game], [0], MAX_TOKENS)
        first, count = int(batch["n_frontier"][0]), int(batch["n_tokens"][0])
        feature, tokens = batch["features"][0, first:count], batch["tokens"][0, first:count]
        cells = [(int(row[0]), int(row[1])) for row in game.tiles()]
        counts: Dict[int, List[int]] = {}
        for player, mx, my, mslot in left:
            counts.setdefault(int(feature[cells.index((mx, my))][12 if mslot == 13 else mslot - 1]), [0, 0])[player] += 1
        for n, (tx, ty) in enumerate(cells):
            for place in (0, 1, 2, 3, 12):
                if feature[n][place] >= 0 and _completed(tokens[n], place) and (tx, ty, place) not in facts:
                    a, b = counts.get(int(feature[n][place]), [0, 0])
                    facts[tx, ty, place] = "none" if a == b == 0 else "both" if a == b else "0" if a > b else "1"
    return facts


def predict(network: Network, game: ccarcassonne.Game, facts: Optional[Dict[Tuple[int, int, int], str]] = None) -> Prediction:
    """The network's predictions on a position that is not over. ``facts`` (of ``scored``) fills in who took the
    points of the features already completed, which the position alone does not tell."""
    if "aux" not in network.metadata.get("outputs", ()):
        raise ValueError(f"{network.metadata['name']} gives the moves and the winning chance only")
    batch = ccarcassonne.encode([game], [0], MAX_TOKENS)
    _, value, score, aux, summary = network.run(batch, network.metadata["outputs"])
    first, count, mover = int(batch["n_frontier"][0]), int(batch["n_tokens"][0]), int(game.player)
    aux = aux[0].astype(np.float64)
    owner = _softmax(aux[first:count, :52].reshape(-1, 13, 4))
    if mover == 1:   # the network speaks of "me" and "the opponent": turn that into player 0 and player 1
        owner = owner[..., [0, 2, 1, 3]]
    complete, points = _sigmoid(aux[first:count, 52:57]), aux[first:count, 57:70] * POINTS_SCALE
    tokens, ids = batch["tokens"][0, first:count], batch["features"][0, first:count]
    placed = [tuple(int(v) for v in row) for row in game.tiles()]
    groups: Dict[int, list] = {}
    for n, (x, y, kind, rot) in enumerate(placed):
        for what, index, places in tiles.pieces(ccarcassonne.TYPE_LETTERS[kind], rot):
            groups.setdefault(int(ids[n][places[0]]), []).append((n, what, index, places))
    features = []
    for members in groups.values():
        n0, what, _, places0 = members[0]
        where = [(n, place) for n, _, _, places in members for place in places]
        done = what != tiles.FIELD and bool(_completed(tokens[n0], places0[0]))
        chance = None if what == tiles.FIELD else float(np.mean([complete[n][4 if place == 12 else place] for n, place in where]))
        features.append(Feature(
            what, [(placed[n][0], placed[n][1], index) for n, _, index, _ in members],
            tuple(float(v) for v in np.mean([owner[n][place] for n, place in where], axis=0)), chance,
            float(np.mean([points[n][place] for n, place in where])), done,
            (facts or {}).get((placed[n0][0], placed[n0][1], places0[0])) if done else None))
    xs, ys = [t[0] for t in placed], [t[1] for t in placed]
    centre = ((min(xs) + max(xs)) // 2, (min(ys) + max(ys)) // 2)
    cells = {(int(batch["coords"][0, i, 0]) + centre[0], int(batch["coords"][0, i, 1]) + centre[1]): float(_sigmoid(aux[i, 70]))
             for i in range(first)}
    mine, theirs = (float(v) * SCORE_SCALE for v in score[0])
    classes = _softmax(summary[0, 3:].astype(np.float64))
    sign = 1 if mover == 0 else -1
    margin = {sign * (-MARGIN_LIMIT + MARGIN_STEP * i): float(p) for i, p in enumerate(classes)}
    return Prediction(mover, float(_sigmoid(value[0])), (mine, theirs) if mover == 0 else (theirs, mine), dict(sorted(margin.items())), features, cells)

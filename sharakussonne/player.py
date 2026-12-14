"""The player: the network with the engine's tree search, and the engine's exact solver at the end of a game."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Sequence

import ccarcassonne
import numpy as np

from .network import MODEL, Network


@dataclass(frozen=True)
class Candidate:
    move: int        # the engine's packed move
    text: str        # the move in the notation of game records, e.g. "1,0@2+RW"
    visits: int      # simulations spent on the move
    winrate: float   # the mover's probability of winning after the move, by the search
    prior: float     # the network's probability of the move before any search


@dataclass(frozen=True)
class Analysis:
    winrate: float               # the mover's probability of winning, by the search
    candidates: List[Candidate]  # every legal move, the best first

    @property
    def best(self) -> Candidate:
        return self.candidates[0]


class Player:
    def __init__(self, simulations: int = 800, model: Path | str = MODEL, providers: Optional[Sequence[str]] = None,
                 solve_tiles: int = 4, solve_ms: int = 2000, threads: Optional[int] = None) -> None:
        """``simulations``: the size of one search, the strength and the time of a move. With ``solve_tiles``
        or fewer tiles left in the stack, ``select`` asks the exact solver first, for at most ``solve_ms``
        milliseconds on ``threads`` threads (all cores by default); -1 turns the solver off. ``model``: ``MODEL``
        (sharakussonne) or ``LITE`` (sharakussonne Lite)."""
        self.simulations, self.solve_tiles, self.solve_ms = simulations, solve_tiles, solve_ms
        self.threads = threads or os.cpu_count() or 1
        self.network = Network(model, providers)
        self.name = f"{self.network.metadata['name']} {self.network.metadata['version']}"
        self.session = ccarcassonne.SearchSession(ccarcassonne.SearchConfig(slots=1, threads=1, **self.network.metadata["search"]))

    def analyze(self, game: ccarcassonne.Game, simulations: Optional[int] = None, seed: int = 0) -> Analysis:
        """Searches the position (a player holds a tile). The same position, simulations and seed give the
        same result."""
        if game.phase != ccarcassonne.AWAIT_MOVE:
            raise ValueError("the position has no tile to place: draw one first")
        self.session.set_root(0, game, simulations or self.simulations, False, seed)
        while not self.session.all_done():
            self.session.apply(*self.network.evaluate(self.session.collect()))
        tile = game.cur_type
        rows = zip(self.session.root_moves(0), self.session.root_visits(0), self.session.root_q(0), self.session.root_priors(0))
        candidates = [Candidate(int(move), ccarcassonne.format_move(int(move), tile), int(visits), (float(q) + 1.0) / 2.0, float(prior))
                      for move, visits, q, prior in rows]
        candidates.sort(key=lambda c: (-c.visits, -c.winrate))
        return Analysis((float(self.session.root_value(0)) + 1.0) / 2.0, candidates)

    def predict(self, game: ccarcassonne.Game, facts=None):
        """The network's predictions on the position besides the moves (``predict.Prediction``): the final scores,
        who takes the points of each feature, which will be completed. ``facts``: of ``predict.scored``."""
        from .predict import predict

        return predict(self.network, game, facts)

    def select(self, game: ccarcassonne.Game, seed: int = 0) -> int:
        """The move to play, as the engine's packed move."""
        if int(np.sum(game.remaining)) <= self.solve_tiles:
            move = ccarcassonne.solve(game, self.solve_ms, self.threads)["best_move"]
            if move is not None:
                return int(move)
        return self.analyze(game, seed=seed).best.move

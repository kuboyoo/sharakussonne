"""Games of sharakussonne against itself, as game records (.kifu, one file a game).

    python -m sharakussonne.selfplay --games 10 --simulations 800 --out games
"""

from __future__ import annotations

import argparse
from pathlib import Path

import ccarcassonne
import numpy as np

from .network import LITE, MODEL
from .player import Player


def play_game(player: Player, seed: int) -> ccarcassonne.Kifu:
    """One game; the draws and the searches come from the seed alone."""
    game, draws, moves = ccarcassonne.Game(), ccarcassonne.Rng(seed), []
    while game.phase != ccarcassonne.OVER:
        before = np.asarray(game.remaining, dtype=np.int64)
        tile = game.draw_random(draws)
        gone = before - np.asarray(game.remaining, dtype=np.int64)
        gone[tile] -= 1  # the rest could not be placed and were discarded
        mover = game.player
        move = player.select(game, seed=seed + len(moves))
        game.apply(move)
        moves.append(ccarcassonne.KifuMove(mover, np.repeat(np.arange(len(gone)), gone).tolist(), tile, move))
    name = f"{player.name} ({player.simulations} sims)"
    headers = {"Player0": name, "Player1": name, "Seed": str(seed), "Rules": "base72"}
    return ccarcassonne.Kifu(moves, f"P{game.winner()}_WIN", tuple(game.scores), headers)


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--games", type=int, default=1)
    parser.add_argument("--simulations", type=int, default=800)
    parser.add_argument("--seed", type=int, default=1, help="the first game's seed; the next games count up from it")
    parser.add_argument("--out", default="games", help="directory of the records")
    parser.add_argument("--lite", action="store_true", help="play with sharakussonne Lite")
    args = parser.parse_args(argv)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    player = Player(args.simulations, LITE if args.lite else MODEL)
    for seed in range(args.seed, args.seed + args.games):
        path = out / f"{seed:08d}.kifu"
        if path.exists():  # played by an earlier run: the same command continues where it stopped
            continue
        kifu = play_game(player, seed)
        unfinished = path.with_suffix(".tmp")
        unfinished.write_text(ccarcassonne.build_kifu_text(kifu), encoding="utf-8")
        unfinished.replace(path)
        print(f"seed {seed}: {kifu.final_scores[0]}-{kifu.final_scores[1]} {kifu.result}", flush=True)


if __name__ == "__main__":
    main()

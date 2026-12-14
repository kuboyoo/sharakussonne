"""sharakussonne's view of a position: its winning chance and the best moves.

    python -m sharakussonne.analyze --kifu games/00000001.kifu --move 30
    python -m sharakussonne.analyze --cpn "D0,0@0 / 0,0 / 0 / V / -"
"""

from __future__ import annotations

import argparse
from pathlib import Path

import ccarcassonne

from .network import LITE, MODEL
from .player import Player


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


def report(game: ccarcassonne.Game, player: Player, top: int, played: int | None = None) -> str:
    analysis = player.analyze(game)
    tile = ccarcassonne.TYPE_LETTERS[game.cur_type]
    lines = [f"P{game.player} to place {tile}   score {game.scores[0]}-{game.scores[1]}   winrate {analysis.winrate:.1%}",
             f"{'':2}{'move':<16}{'visits':>8}{'winrate':>9}{'prior':>8}"]
    for rank, c in enumerate(analysis.candidates):
        mark = "*" if c.move == played else " "
        if rank < top or c.move == played:
            lines.append(f"{mark:2}{tile + ':' + c.text:<16}{c.visits:>8}{c.winrate:>9.1%}{c.prior:>8.1%}")
    return "\n".join(lines)


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--kifu", help="a game record; with --move")
    source.add_argument("--cpn", help="a position in the engine's notation, a tile in hand")
    parser.add_argument("--move", type=int, help="the move of the record to analyze, from 1 (marked * in the output)")
    parser.add_argument("--simulations", type=int, default=800)
    parser.add_argument("--top", type=int, default=5, help="how many moves to print")
    parser.add_argument("--lite", action="store_true", help="ask sharakussonne Lite")
    args = parser.parse_args(argv)
    player = Player(args.simulations, LITE if args.lite else MODEL)
    if args.cpn:
        print(report(ccarcassonne.from_cpn(args.cpn), player, args.top))
        return
    if args.move is None:
        parser.error("--kifu needs --move")
    kifu = ccarcassonne.parse_kifu_text(Path(args.kifu).read_text(encoding="utf-8"))
    print(report(position(kifu, args.move), player, args.top, kifu.moves[args.move - 1].move))


if __name__ == "__main__":
    main()

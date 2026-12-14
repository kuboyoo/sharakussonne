import hashlib
import json

import ccarcassonne
import numpy as np
import pytest

from sharakussonne import LITE, MODEL, Network, Player, analyze, selfplay


def first_position() -> ccarcassonne.Game:
    game = ccarcassonne.Game()
    game.draw(ccarcassonne.TYPE_LETTERS.index("V"))
    return game


@pytest.fixture(scope="module")
def player() -> Player:
    return Player(simulations=32)


@pytest.mark.parametrize("model", [MODEL, LITE])
def test_model_file_is_the_released_one(model):
    metadata = json.loads(model.with_suffix(".json").read_text(encoding="utf-8"))
    assert model.stat().st_size == metadata["bytes"]
    assert hashlib.sha256(model.read_bytes()).hexdigest() == metadata["sha256"]
    assert metadata["rules_version"] == ccarcassonne.RULES_VERSION


def test_network_gives_probabilities_of_the_legal_moves_and_a_value():
    game = first_position()
    priors, values = Network().evaluate(ccarcassonne.encode([game], [0], 32))
    assert len(priors) == len(game.legal_moves())
    assert priors.sum() == pytest.approx(1.0, abs=1e-5)
    assert values.shape == (1,) and -1.0 <= values[0] <= 1.0
    # the released network on this position: the same numbers on every platform
    assert float(priors.max()) == pytest.approx(GOLDEN_PRIOR, abs=2e-3)
    assert float(values[0]) == pytest.approx(GOLDEN_VALUE, abs=2e-3)


GOLDEN_PRIOR, GOLDEN_VALUE = 0.12506, 0.04218


def test_analysis_lists_every_legal_move_best_first(player):
    game = first_position()
    analysis = player.analyze(game, seed=7)
    assert sorted(c.move for c in analysis.candidates) == sorted(int(m) for m in game.legal_moves())
    assert sum(c.visits for c in analysis.candidates) == 32
    assert analysis.best.visits == max(c.visits for c in analysis.candidates)
    assert 0.0 <= analysis.winrate <= 1.0
    assert ccarcassonne.parse_move(analysis.best.text, game.cur_type) == analysis.best.move
    assert analysis == player.analyze(game, seed=7)


def test_lite_is_the_small_network_with_its_own_name_and_search():
    lite = Player(simulations=32, model=LITE)
    game = first_position()
    analysis = lite.analyze(game)
    assert lite.name == "sharakussonne Lite 1.0"
    assert sum(c.visits for c in analysis.candidates) == 32 and min(c.visits for c in analysis.candidates) == 0  # not every move is tried
    assert analysis.best.move in [int(m) for m in game.legal_moves()]


def test_analysis_needs_a_tile_in_hand(player):
    with pytest.raises(ValueError):
        player.analyze(ccarcassonne.Game())


def test_selfplay_writes_a_record_that_replays_and_analyze_reads_it(player, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(selfplay, "Player", lambda simulations, model: player)
    monkeypatch.setattr(analyze, "Player", lambda simulations, model: player)
    selfplay.main(["--games", "1", "--seed", "3", "--out", str(tmp_path)])
    path = tmp_path / "00000003.kifu"
    kifu = ccarcassonne.parse_kifu_text(path.read_text(encoding="utf-8"))  # replays the game and checks the result
    assert kifu.headers["Seed"] == "3" and kifu.headers["Player0"] == "sharakussonne 1.0 (32 sims)"
    assert f"{kifu.final_scores[0]}-{kifu.final_scores[1]} {kifu.result}" in capsys.readouterr().out
    selfplay.main(["--games", "1", "--seed", "3", "--out", str(tmp_path)])  # already played: not again
    assert capsys.readouterr().out == "" and [p.name for p in tmp_path.iterdir()] == ["00000003.kifu"]

    analyze.main(["--kifu", str(path), "--move", "10", "--top", "3"])
    out = capsys.readouterr().out
    played = kifu.moves[9]
    assert f"* {ccarcassonne.format_turn([], played.draw, played.move)}" in out
    assert "winrate" in out

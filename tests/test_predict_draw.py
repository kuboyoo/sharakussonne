import xml.etree.ElementTree as ElementTree

import ccarcassonne
import numpy as np
import pytest

from sharakussonne import LITE, Player, draw, predict, selfplay, tiles


@pytest.fixture(scope="module")
def player() -> Player:
    return Player(simulations=16, solve_tiles=-1)


@pytest.fixture(scope="module")
def kifu(player) -> ccarcassonne.Kifu:
    return selfplay.play_game(player, seed=5)


def test_tiles_come_from_the_engine_and_every_piece_has_a_place():
    counts = ccarcassonne.tile_table()["count"]
    assert sum(int(c) for c in counts) == 72
    for letter in ccarcassonne.TYPE_LETTERS:
        t = tiles.tile(letter)
        covered = sorted([s for c in t["cities"] for s in c["sides"]] + [s for r in t["roads"] for s in r] + [4 + h for f in t["fields"] for h in f["halves"]])
        halves_of_field_sides = [s for s in range(4) if s not in [x for x in covered if x < 4]]
        assert [x for x in covered if x < 4] == sorted(set(x for x in covered if x < 4))   # an edge belongs to one city or road
        assert sorted(x - 4 for x in covered if x >= 4) == sorted(set(x - 4 for x in covered if x >= 4))
        assert {(x - 4) // 2 for x in covered if x >= 4} >= set(halves_of_field_sides)   # a field edge has fields on its halves
        for kind, key in ((tiles.CITY, "cities"), (tiles.ROAD, "roads"), (tiles.FIELD, "fields")):
            for index in range(len(t[key])):
                x, y = tiles.anchor(letter, kind, index)
                assert 0 < x < 100 and 0 < y < 100
                if kind == tiles.CITY:
                    assert tiles.inside(tiles.city_shape(letter, index)[0], x, y)
        ElementTree.fromstring(f'<svg xmlns="http://www.w3.org/2000/svg">{draw.tile_svg(letter)}</svg>')


def test_prediction_covers_the_board_and_its_numbers_are_probabilities(player, kifu):
    game = predict.position(kifu, 40)
    facts = predict.scored(kifu, 40)
    prediction = player.predict(game, facts)
    placed = [tuple(int(v) for v in row) for row in game.tiles()]
    pieces = sorted((x, y, kind, index) for x, y, k, rot in placed for kind, index, _ in tiles.pieces(ccarcassonne.TYPE_LETTERS[k], rot))
    assert sorted((x, y, f.kind, index) for f in prediction.features for x, y, index in f.pieces) == pieces   # each piece in one feature
    assert prediction.mover == game.player and 0.0 <= prediction.winrate <= 1.0
    assert sum(prediction.margin.values()) == pytest.approx(1.0) and min(prediction.margin) == -80 and max(prediction.margin) == 80
    for feature in prediction.features:
        assert sum(feature.owner) == pytest.approx(1.0)
        assert (feature.complete is None) == (feature.kind == tiles.FIELD)
        assert feature.complete is None or 0.0 <= feature.complete <= 1.0
        assert feature.scored is None or (feature.completed and feature.scored in ("0", "1", "both", "none"))
    cells = {(x + dx, y + dy) for x, y, _, _ in placed for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))} - {t[:2] for t in placed}
    assert set(prediction.cells) == cells and all(0.0 <= v <= 1.0 for v in prediction.cells.values())
    # the facts of the record account for the score: a completed feature's points went to whoever the record says
    completed = [f for f in prediction.features if f.completed]
    assert completed and all(f.scored is not None for f in completed)
    assert any(f.scored in ("0", "1") for f in completed) == (sum(game.scores) > 0)


def test_lite_has_no_predictions():
    with pytest.raises(ValueError):
        Player(simulations=8, model=LITE).predict(predict.position(selfplay.play_game(Player(8, LITE, solve_tiles=-1), 2), 5))


@pytest.mark.parametrize("view", ["board", "ownership", "completion"])
def test_figure_is_one_picture_of_one_view(player, kifu, view, tmp_path, monkeypatch):
    game = predict.position(kifu, 40)
    prediction = None if view == "board" else player.predict(game, predict.scored(kifu, 40))
    root = ElementTree.fromstring(draw.figure_svg(game, prediction, view, ("first", "second"), 40))
    tiles_drawn = [g for g in root.iter("{http://www.w3.org/2000/svg}g") if "rotate(" in g.get("transform", "")]
    assert len(tiles_drawn) >= len(game.tiles())
    texts = [t.text or "" for t in root.iter("{http://www.w3.org/2000/svg}text")]
    assert "first" in texts and "second" in texts and ("%" in "".join(texts)) == (view != "board")
    with pytest.raises(ValueError):
        draw.board_svg(game, None, "ownership")

    path = tmp_path / "game.kifu"
    path.write_text(ccarcassonne.build_kifu_text(kifu), encoding="utf-8")
    monkeypatch.setattr(draw, "Network", lambda model: player.network)
    draw.main(["--kifu", str(path), "--move", "40", "--view", view, "--out", str(tmp_path / "out.svg")])
    ElementTree.parse(tmp_path / "out.svg")

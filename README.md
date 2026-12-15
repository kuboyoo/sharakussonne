<p align="center">
  <img src="assets/hero.webp" alt="sharakussonne" width="100%">
</p>

<h1 align="center">sharakussonne</h1>

<p align="center">
  <b>A superhuman neural-network AI for the board game Carcassonne.</b><br>
  Analyze your games, generate game records, or use it as an opponent for your own AI.
</p>

<p align="center">
  <a href="https://github.com/kuboyoo/sharakussonne/actions/workflows/ci.yml"><img src="https://github.com/kuboyoo/sharakussonne/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <img src="https://img.shields.io/badge/license-GPL--3.0-blue" alt="License: GPL-3.0">
  <img src="https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/platform-Linux%20%7C%20macOS%20%7C%20Windows%20%7C%20iOS%20%7C%20Android-lightgrey" alt="Linux | macOS | Windows | iOS | Android">
</p>

<p align="center">
  <b>English</b> | <a href="README.ja.md">日本語</a>
</p>

---

## What is this?

sharakussonne (シャラクソンヌ) plays the **base game of Carcassonne (72 tiles, two players, farmers included)**.
It combines a neural network, which reads a position and proposes moves, with a tree search that looks ahead.
The AI does not know which tile will be drawn next: it weighs every tile that may come by its probability,
from the numbers of tiles left in the stack.

This repository is the inference engine you need to run the AI on a PC and in a browser:

| | |
|---|---|
| 🧠 **Models** | The trained networks as ONNX files: sharakussonne (30 MB) and sharakussonne Lite (10 MB, for phones). Run on a CPU; a GPU is optional. |
| 🔍 **Analysis** | For any position: the winning chance and the best moves, with how much the search looked at each; and the network's predictions of the final scores, of who takes each feature and of what gets completed, drawn on the board. |
| 📜 **Game records** | A generator of self-play games, saved in a plain-text format you can replay and study. See [KIFU v1.0](https://github.com/kuboyoo/ccarcassonne/blob/main/docs/PROTOCOL.md#5-棋譜carcassonne-kifu-v10拡張子-kifu). |
| 🐍 **Python API** | A few lines to put the AI into your own tools or to test your own AI against it. |

How the network was trained is not part of this repository; it will be described in a paper.

## Play it in your browser

No install: play against sharakussonne, or let it comment on your moves, on these sites.

- **[AIと対戦 (Play the AI)](https://satou-aaaaa.github.io/carcassonne-research/play.html)** of the site
  "カルカソンヌ入門". sharakussonne runs there on PCs with WebGPU, sharakussonne Lite on phones.
- **[AI と対戦 (Play the AI)](https://top-carcassonner.com/play)** of the site "Top Carcassonner".
- **[Carcassonne AI](https://lzcarcassonne-demo.pages.dev)**

This repository itself has no graphical interface. Moves, positions and game records follow UCP (see
[Things to know](#things-to-know)), so anyone can build a GUI on top of it.

## Quick start

You need Python 3.10 or newer, Git, and a compiler that supports C++17 or later (the game engine is built from source during the
install: GCC or Clang on Linux, Xcode Command Line Tools on macOS, Visual Studio Build Tools with the
"C++ Clang tools for Windows" component on Windows).

```bash
git clone https://github.com/kuboyoo/sharakussonne.git
cd sharakussonne
pip install -e .
```

On Windows, tell the build to use Clang first (the engine does not build with MSVC's own compiler yet):

```powershell
$env:CMAKE_ARGS = "-T ClangCL"
pip install -e .
```

### Analyze a position

```bash
python -m sharakussonne.analyze --cpn "D0,0@0 / 0,0 / 0 / V / -"
```

```text
P0 to place V   score 0-0   winrate 51.6%
  move              visits  winrate   prior
  V:1,0@1+RN           156    52.0%   12.5%
  V:-1,0@2+RN          156    52.0%   12.4%
  V:-1,0@3+RE           98    51.5%   12.5%
  V:1,0@0+RS            98    51.5%   12.5%
  V:0,-1@0              57    51.2%   10.6%
```

`visits` is how many simulations the search spent on a move, `winrate` the mover's chance of winning after it,
`prior` the network's probability of the move before any search.

Or a move of a recorded game (the move that was played is marked with `*`):

```bash
python -m sharakussonne.analyze --kifu games/00000001.kifu --move 30 --simulations 3200
```

### Generate game records

```bash
python -m sharakussonne.selfplay --games 10 --simulations 800 --out games
```

One `.kifu` file a game; the same seed gives the same game. Run the same command again to continue a run
that was stopped.

### Use it from Python

```python
import ccarcassonne
from sharakussonne import Player

ai = Player(simulations=800)

game = ccarcassonne.Game()
game.draw(ccarcassonne.TYPE_LETTERS.index("V"))   # the first player draws a bent road

analysis = ai.analyze(game)
print(f"{analysis.winrate:.1%}", analysis.best.text)  # 51.6% 1,0@1+RN

game.apply(ai.select(game))                       # play the move
```

## Game records

**[kifu-dataset-10k.zip](https://github.com/kuboyoo/sharakussonne/releases/download/v1.0.0/kifu-dataset-10k.zip)** (9 MB):
10,066 games of sharakussonne 1.0 against itself, every move a search of 800 simulations, with no noise and
no sampled opening, so the games differ only by the tiles drawn. For studying openings and the shapes the AI
prefers, and for comparing your own AI's moves.

| Part | Games | |
|---|---:|---|
| `cli/` | 7,053 | played by the command above (`--simulations 800 --seed N`): the header `Seed` gives the game back. With 4 or fewer tiles left the exact solver chose the move when it finished within 2 seconds (it always does from 3 tiles left, and about 6 times in 10 at 4); otherwise the search did. |
| `batched/` | 3,013 | the same network and search settings on a batched runner (TensorRT, half precision); the moves from 4 tiles left on were played again by the exact solver, as the command does. No seed to replay from. |

The first player won 56.5% of the games (5,688); the mean final scores are 93.2 – 90.9. One file a game, in
KIFU v1.0; [`examples/00000001.kifu`](examples/00000001.kifu) is the first of them. The records hold the tiles
and the moves only.

## Analysis: what the network expects

Besides the moves and the winning chance, the network predicts how the game will end. sharakussonne gives
these predictions too, and draws them on the board.

| Prediction | |
|---|---|
| Final scores | the scores expected at the end, and the distribution of the margin |
| Ownership | for every city, road, field and monastery: who will take its points (nobody, the first player, the second, both) |
| Completion | for every unfinished city, road and monastery: the chance that it is completed by the end, whoever completes it |
| Empty cells | for every empty cell next to a tile: the chance that a tile is ever placed there |

```python
from pathlib import Path
import ccarcassonne
from sharakussonne import Player, predict

kifu = ccarcassonne.parse_kifu_text(Path("examples/00000001.kifu").read_text())
game = predict.position(kifu, 38)                 # the position in which move 38 was played
prediction = Player().predict(game, predict.scored(kifu, 38))

print(f"{prediction.winrate:.1%}", [round(s) for s in prediction.scores])   # 35.3% [98, 94]
city = max((f for f in prediction.features if f.kind == "city" and not f.completed), key=lambda f: len(f.pieces))
print(city.owner, city.complete)                  # (nobody, first, second, both) = (0.00, 0.05, 0.09, 0.86), 0.06
print(min(prediction.cells.items(), key=lambda c: c[1]))   # the cell least likely to be filled: ((1, -2), 0.06)
```

`predict.scored` reads off the record who took the points of the features already completed; the position
alone does not tell (the meeples have gone back). Each picture shows one prediction:

```bash
python -m sharakussonne.draw --kifu examples/00000001.kifu --move 38 --view ownership  --out ownership.svg
python -m sharakussonne.draw --kifu examples/00000001.kifu --move 38 --view completion --out completion.svg
```

<table>
<tr><th width="50%"><code>--view ownership</code></th><th width="50%"><code>--view completion</code></th></tr>
<tr><td width="50%"><img src="assets/analysis/ownership.svg" width="100%" alt="who will take the points of each feature"></td><td width="50%"><img src="assets/analysis/completion.svg" width="100%" alt="the chance that each feature is completed"></td></tr>
<tr><td width="50%">Red is the first player, blue the second, purple both. Solid: completed, a fact of the record. Pale (cities, roads, monasteries) or dotted (fields): predicted, stronger when surer.</td><td width="50%">Grey 0%, yellow 50%, green 100%. An empty cell is the darker the less likely it is to be filled.</td></tr>
</table>

Above the board: the first player on the left and the second on the right, each with the score, the meeples
left (grey ones are on the board) and the tile drawn; the player to move is in the white frame, the other
shows a tile's back. `--view board` draws the position alone, and `draw.figure_svg(game, prediction, view)`
does the same from Python.

- The tiles are drawn from the engine's definitions of their edges; they are not pictures of the published tiles.
- These are the network's own predictions, before any search; the winning chance of `analyze` is the searched one.
- How often they come true has not been measured systematically yet. Take them as the network's view, not as odds.
- sharakussonne Lite gives the moves and the winning chance only.

## How strong is it?

| Opponent | Games | Result | Estimated Elo |
|---|---:|---|---:|
| [AlphaMeeple Zero (AMZ) 3](https://alphameeplezero.com/p/sharakussonne), level Emperor | 100 | **55 wins, 45 losses (55%)** | **935+** |

AlphaMeeple Zero is a Carcassonne AI with a public ladder; Emperor is its strongest level. The games were
played in December 2026 with 15 minutes a side. The Elo is the estimate of AMZ's ladder; the games and the
current rating are on [sharakussonne's page there](https://alphameeplezero.com/p/sharakussonne).

## Speed

The number of simulations of a search sets both the strength and the time of a move.

| Simulations | CPU (12 cores) | GPU (RTX 5070 Ti) | Use |
|---:|---:|---:|---|
| 200 | 0.3 – 1.2 s | 0.04 – 0.07 s | quick games, many records |
| 800 | 1 – 4 s | 0.15 – 0.3 s | the default |
| 3,200 | 5 – 15 s | 0.6 – 1.3 s | careful analysis |

Time of one move; moves late in a game take longer than early ones because the board is larger. A whole
game at 800 simulations takes about three minutes on the CPU.

With four or fewer tiles left in the stack the engine's exact solver takes over, so the last moves are
played perfectly whenever it finishes in time.

### GPU (optional)

With an NVIDIA GPU, replace onnxruntime by its GPU build; sharakussonne then uses the GPU by itself.

```bash
pip uninstall -y onnxruntime
pip install "onnxruntime-gpu[cuda,cudnn]"
```

## sharakussonne Lite

A small network (10 MB, a third of the full one), made mainly for **phones and browsers**, where the full
model is too heavy. It is about twice as fast on a CPU (800 simulations in 0.7 to 2 seconds) and somewhat weaker: at the same number of
simulations it loses to sharakussonne by about 2 to 3 points a game.

```bash
python -m sharakussonne.analyze --lite --cpn "D0,0@0 / 0,0 / 0 / V / -"
python -m sharakussonne.selfplay --lite --games 10 --out games-lite
```

```python
from sharakussonne import LITE, Player

ai = Player(simulations=800, model=LITE)
```

### On a phone or in a web page

[`web/`](web) is a working example with no server side: the engine's WebAssembly build for the rules and the
search, ONNX Runtime Web for the network, all on the CPU of the device.

```bash
npm install
npm run serve      # then open http://localhost:8791/web/index.html
```

| File | |
|---|---|
| [`web/sharakussonne.mjs`](web/sharakussonne.mjs) | `loadPlayer(ort, modelUrl)` gives `analyze(game, simulations)`: about 40 lines to copy into your page |
| [`web/index.html`](web/index.html) | the example page: searches the first move of a game and plays a few moves |
| [`web/ccarcassonne/`](web/ccarcassonne) | the engine built to WebAssembly (155 KB), from the same version as the Python package uses ([WASM.md](https://github.com/kuboyoo/ccarcassonne/blob/main/docs/WASM.md)) |

`npm test` runs the page in the browsers of phones (an iPhone's Safari and an Android phone's Chrome, as
device emulations) and of desktops (Chrome, Edge, Firefox and Safari); the CI does the same on every change.
Safari is tested as its engine, WebKit. Brave and Opera have the same engine as Chrome. The network takes the engine's observation
(`tokens`, `coords`, `n_tokens`, `globals`;
[OBSERVATION.md](https://github.com/kuboyoo/ccarcassonne/blob/main/docs/OBSERVATION.md)) and gives `policy` and
`value`; the search settings that go with each model are in the `.json` file next to it.

## Credit and icons

If you build sharakussonne into your own service or application:

- **Name.** Always credit it as **「シャラクソンヌ」** or **"sharakussonne"** (the Lite model as
  「シャラクソンヌLite」 or "sharakussonne Lite").
- **Icon.** When you show a player icon for it, use the icons of this repository, not an image of your own.
  The red one is sharakussonne, the blue one sharakussonne Lite; each comes in a large and a small size.

| | Large (about 875 px, WebP) | Small (192 px, PNG) |
|---|:---:|:---:|
| **sharakussonne (red)** | <img src="assets/icons/sharakussonne.webp" width="160" alt="sharakussonne (red)"><br>[`sharakussonne.webp`](assets/icons/sharakussonne.webp) | <img src="assets/icons/sharakussonne-small.png" width="64" alt="sharakussonne (red)"><br>[`sharakussonne-small.png`](assets/icons/sharakussonne-small.png) |
| **sharakussonne Lite (blue)** | <img src="assets/icons/sharakussonne-lite.webp" width="160" alt="sharakussonne Lite (blue)"><br>[`sharakussonne-lite.webp`](assets/icons/sharakussonne-lite.webp) | <img src="assets/icons/sharakussonne-lite-small.png" width="64" alt="sharakussonne Lite (blue)"><br>[`sharakussonne-lite-small.png`](assets/icons/sharakussonne-lite-small.png) |

The files are in [`assets/icons/`](assets/icons).

## Things to know

- **Game engine.** The rules, the tree search and the exact solver are those of
  [ccarcassonne](https://github.com/kuboyoo/ccarcassonne), a C++ engine with Python bindings. The install pins
  the exact engine version the model was made for, and the model refuses to load with an engine that encodes
  positions differently.
- **Rules.** Base game only: 72 tiles, two players, seven meeples each, farmers scored at the end. No
  expansions. **A tie is a win for the second player**, the rule of recent international tournaments, so there
  are no draws and every winrate is a plain probability of winning. Details:
  [RULES.md](https://github.com/kuboyoo/ccarcassonne/blob/main/docs/RULES.md) of the engine.
- **Notation.** Moves, positions and game records follow **UCP (Universal Carcassonne Protocol)**, the
  engine's counterpart of chess's UCI and shogi's USI, specified in
  [PROTOCOL.md](https://github.com/kuboyoo/ccarcassonne/blob/main/docs/PROTOCOL.md) (a draft, version 0.1):

  | | Example | Meaning |
  |---|---|---|
  | Move | `V:1,0@1+RN` | tile `V` on cell (1, 0), turned once clockwise, a meeple on the road at the north edge |
  | Discard | `xC V:1,0@0` | `C` could not be placed and was discarded, then `V` was drawn and placed |
  | Position (CPN) | `D0,0@0 / 0,0 / 0 / V / -` | tiles on the board / scores / player to move / tile in hand / discards |
  | Game record | `.kifu` | Carcassonne KIFU v1.0: headers, the moves one a line, the result |

  Tiles are the letters `A` to `X` of the rulebook's tile list; the start tile is `D` at `0,0`, x grows to the
  east and y to the north. `ccarcassonne.parse_kifu_text` reads a record and checks every move and the result.
- **Reproducibility.** A search is deterministic given the position, the number of simulations and the seed.
  Different hardware may round differently and choose another move between near-equal ones.

## Citation

If you use sharakussonne in your research, please cite this repository:

```bibtex
@software{sharakussonne,
  author = {kuboyoo},
  title  = {sharakussonne: a neural-network AI for Carcassonne},
  year   = {2026},
  url    = {https://github.com/kuboyoo/sharakussonne}
}
```

## License

**GPL-3.0** for everything in this repository, the code and the model weights alike. See [LICENSE](LICENSE).
For use under terms other than GPL-3.0, please consult the author.

sharakussonne is an unofficial research project. "Carcassonne", its rules and its tile designs belong to
their respective owners; this project is not affiliated with or endorsed by them.

<p align="center">
  <img src="assets/hero.jpg" alt="シャラクソンヌ" width="100%">
</p>

<h1 align="center">シャラクソンヌ <sub>sharakussonne</sub></h1>

<p align="center">
  <b>ボードゲーム「カルカソンヌ」の、人間を超える強さのニューラルネットワーク AI。</b><br>
  自分の対局の検討、棋譜の生成、自作 AI の対戦相手に。
</p>

<p align="center">
  <a href="https://github.com/kuboyoo/sharakussonne/actions/workflows/ci.yml"><img src="https://github.com/kuboyoo/sharakussonne/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <img src="https://img.shields.io/badge/license-GPL--3.0-blue" alt="License: GPL-3.0">
  <img src="https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/platform-Linux%20%7C%20macOS%20%7C%20Windows%20%7C%20iOS%20%7C%20Android-lightgrey" alt="Linux | macOS | Windows | iOS | Android">
</p>

<p align="center">
  <a href="README.md">English</a> | <b>日本語</b>
</p>

---

## これは何か

シャラクソンヌは、**カルカソンヌの基本セット（72 枚・2 人対戦・草原あり）** を打つ AI です。
局面を読んで手を提案するニューラルネットワークと、先を読む木探索を組み合わせています。次に引くタイルは
AI にも分かりません。山札に残っているタイルの枚数から、どのタイルがどのくらいの確率で引かれるかを考えて読みます。

このリポジトリは、AI を PC およびブラウザ上で動作させるために必要な推論エンジンです。

| | |
|---|---|
| 🧠 **モデル** | 学習済みのネットワーク（ONNX）。シャラクソンヌ（29 MB）と、スマホ向けのシャラクソンヌLite（10 MB）。CPU で動き、GPU は任意。 |
| 🔍 **検討** | 任意の局面について、勝つ見込みと良い手、探索が各手をどれだけ読んだか。 |
| 📜 **棋譜** | 自己対局の生成。再生・研究できるテキスト形式で保存。[KIFU v1.0](https://github.com/kuboyoo/ccarcassonne/blob/main/docs/PROTOCOL.md#5-棋譜carcassonne-kifu-v10拡張子-kifu) を参照。 |
| 🐍 **Python API** | 数行で自分の道具に組み込む、自作 AI と対戦させる。 |

ネットワークの学習方法はこのリポジトリに含みません。論文で公開する予定です。

## ブラウザで対局する

インストール不要です。次のサイトで、シャラクソンヌと対局したり、自分の手を検討させたりできます。

- サイト「カルカソンヌ入門」の **[AIと対戦](https://satou-aaaaa.github.io/carcassonne-research/play.html)**。
  WebGPU のある PC ではシャラクソンヌ、スマホではシャラクソンヌLite が動きます。
- サイト「Top Carcassonner」の **[AI と対戦](https://top-carcassonner.com/play)**。

このリポジトリ自体には GUI はありません。手・局面・棋譜は UCP（[注意点](#注意点)を参照）に従っているので、
UCP に従えば誰でも GUI を作れます。

## はじめかた

Python 3.10 以上、Git、C++17 以降に対応したコンパイラが必要です（インストール時にゲームエンジンをソースからビルドします。
Linux は GCC か Clang、macOS は Xcode Command Line Tools、Windows は Visual Studio Build Tools に
「Windows 用 C++ Clang ツール」のコンポーネントを追加したもの）。

```bash
git clone https://github.com/kuboyoo/sharakussonne.git
cd sharakussonne
pip install -e .
```

Windows では、先に Clang でビルドするよう指定します（エンジンはまだ MSVC 自身のコンパイラではビルドできません）。

```powershell
$env:CMAKE_ARGS = "-T ClangCL"
pip install -e .
```

### 局面を検討する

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

`visits` は探索がその手に使った回数、`winrate` はその手を打った後に手番側が勝つ見込み、`prior` は探索の前に
ネットワークが付けた確率です。

棋譜の中の 1 手を検討することもできます（実際に打たれた手に `*` が付きます）。

```bash
python -m sharakussonne.analyze --kifu games/00000001.kifu --move 30 --simulations 3200
```

### 棋譜を生成する

```bash
python -m sharakussonne.selfplay --games 10 --simulations 800 --out games
```

1 局が 1 つの `.kifu` ファイルになります。同じ seed からは同じ対局ができます。途中で止めても、同じコマンドを
もう一度実行すれば続きから再開します。

### Python から使う

```python
import ccarcassonne
from sharakussonne import Player

ai = Player(simulations=800)

game = ccarcassonne.Game()
game.draw(ccarcassonne.TYPE_LETTERS.index("V"))   # 先手が曲がった道を引く

analysis = ai.analyze(game)
print(f"{analysis.winrate:.1%}", analysis.best.text)  # 51.6% 1,0@1+RN

game.apply(ai.select(game))                       # その手を打つ
```

## どのくらい強いか

| 相手 | 局数 | 結果 | 推定 Elo |
|---|---:|---|---:|
| [AlphaMeeple Zero（AMZ）3](https://alphameeplezero.com/p/sharakussonne)、階級 Emperor | 100 | **55 勝 45 敗（勝率 55%）** | **935+** |

AlphaMeeple Zero は公開のランキングを持つカルカソンヌ AI で、Emperor はその最強の階級です。対局は 2026 年 12 月、
持ち時間は各 15 分です。Elo は AMZ のランキングによる推定値で、対局と現在のレーティングは
[AMZ のシャラクソンヌのページ](https://alphameeplezero.com/p/sharakussonne)で見られます。

## 速さ

1 回の探索の回数（simulations）が、強さと 1 手の時間の両方を決めます。

| 探索の回数 | CPU（12 コア） | GPU（RTX 5070 Ti） | 用途 |
|---:|---:|---:|---|
| 200 | 0.3 〜 1.2 秒 | 0.04 〜 0.07 秒 | 速い対局、大量の棋譜 |
| 800 | 1 〜 4 秒 | 0.15 〜 0.3 秒 | 既定 |
| 3,200 | 5 〜 15 秒 | 0.6 〜 1.3 秒 | 丁寧な検討 |

1 手の時間です。終盤ほど盤が大きく、時間がかかります。800 回の対局 1 局は CPU で約 3 分です。

山札の残りが 4 枚以下になると、エンジンの読み切りに切り替わります。時間内に解ければ、最後の数手は
最善手を打ちます。

### GPU（任意）

NVIDIA の GPU があれば、onnxruntime を GPU 版に入れ替えてください。あとは自動で GPU を使います。

```bash
pip uninstall -y onnxruntime
pip install "onnxruntime-gpu[cuda,cudnn]"
```

## シャラクソンヌLite

主に**スマホとブラウザ**向けの小さいネットワークです（10 MB、通常版の 3 分の 1）。通常版が重すぎる端末で使います。
CPU では約 2 倍速く（800 回の探索が 0.7〜2 秒）、そのぶん少し弱くなります（同じ探索の回数で、シャラクソンヌに 1 局あたり 2〜3 点ほど負けます）。

```bash
python -m sharakussonne.analyze --lite --cpn "D0,0@0 / 0,0 / 0 / V / -"
python -m sharakussonne.selfplay --lite --games 10 --out games-lite
```

```python
from sharakussonne import LITE, Player

ai = Player(simulations=800, model=LITE)
```

### スマホ・ウェブページで動かす

[`web/`](web) に、サーバー側の処理なしで動くサンプルがあります。ルールと探索はエンジンの WebAssembly 版、
ネットワークは ONNX Runtime Web で、すべて端末の CPU で動きます。

```bash
npm install
npm run serve      # その後 http://localhost:8791/web/index.html を開く
```

| ファイル | |
|---|---|
| [`web/sharakussonne.mjs`](web/sharakussonne.mjs) | `loadPlayer(ort, modelUrl)` が `analyze(game, simulations)` を返す。自分のページに写せる約 40 行 |
| [`web/index.html`](web/index.html) | サンプルのページ。初手を探索し、数手打つ |
| [`web/ccarcassonne/`](web/ccarcassonne) | WebAssembly にビルドしたエンジン（155 KB）。Python 版と同じ版（[WASM.md](https://github.com/kuboyoo/ccarcassonne/blob/main/docs/WASM.md)） |

`npm test` は、このページをスマホのブラウザ（iPhone の Safari、Android の Chrome を模した環境）と PC のブラウザ
（Chrome・Edge・Firefox・Safari）で動かします。CI も変更のたびに同じテストを実行します。Safari はエンジンの WebKit で
確かめています。Brave と Opera は Chrome と同じエンジンです。ネットワークの入力はエンジンの観測（`tokens`・`coords`・`n_tokens`・`globals`。
[OBSERVATION.md](https://github.com/kuboyoo/ccarcassonne/blob/main/docs/OBSERVATION.md)）、出力は `policy` と `value` です。
モデルごとの探索の設定は、同じ場所の `.json` ファイルにあります。

## クレジットとアイコン

シャラクソンヌを自分のサービスやアプリに組み込むときは、次を守ってください。

- **名前。** 必ず **「シャラクソンヌ」** または **「sharakussonne」** と表記してください（Lite は「シャラクソンヌLite」
  または「sharakussonne Lite」）。
- **アイコン。** プレイヤーアイコンを表示するときは、独自の画像を使わず、このリポジトリのアイコンを使ってください。
  赤いほうがシャラクソンヌ、青いほうがシャラクソンヌLite 用で、それぞれ大アイコンと小アイコンの 2 種類があります。

| | 大アイコン（約 875 px、WebP） | 小アイコン（192 px、PNG） |
|---|:---:|:---:|
| **シャラクソンヌ（赤）** | <img src="assets/icons/sharakussonne.webp" width="160" alt="シャラクソンヌ（赤）"><br>[`sharakussonne.webp`](assets/icons/sharakussonne.webp) | <img src="assets/icons/sharakussonne-small.png" width="64" alt="シャラクソンヌ（赤）"><br>[`sharakussonne-small.png`](assets/icons/sharakussonne-small.png) |
| **シャラクソンヌLite（青）** | <img src="assets/icons/sharakussonne-lite.webp" width="160" alt="シャラクソンヌLite（青）"><br>[`sharakussonne-lite.webp`](assets/icons/sharakussonne-lite.webp) | <img src="assets/icons/sharakussonne-lite-small.png" width="64" alt="シャラクソンヌLite（青）"><br>[`sharakussonne-lite-small.png`](assets/icons/sharakussonne-lite-small.png) |

ファイルは [`assets/icons/`](assets/icons) にあります。

## 注意点

- **ゲームエンジン。** ルール・木探索・終盤の読み切りは、C++ 製のエンジン
  [ccarcassonne](https://github.com/kuboyoo/ccarcassonne)（Python バインディングつき）のものです。インストール時に、
  モデルが対応するエンジンの版を固定して入れます。局面の符号化が違うエンジンでは、モデルは読み込みを拒否します。
- **ルール。** 基本セットだけです（72 枚、2 人、ミープル各 7 個、草原は終局時に得点）。拡張はありません。
  **同点は後手の勝ち**（近年の国際大会の規則）なので引き分けは無く、`winrate` はそのまま勝つ確率です。詳しくは
  エンジンの [RULES.md](https://github.com/kuboyoo/ccarcassonne/blob/main/docs/RULES.md)。
- **表記。** 手・局面・棋譜は **UCP（Universal Carcassonne Protocol）** に従います。チェスの UCI、将棋の USI にあたる
  エンジン側の規約で、仕様は [PROTOCOL.md](https://github.com/kuboyoo/ccarcassonne/blob/main/docs/PROTOCOL.md)（案 0.1）です。

  | | 例 | 意味 |
  |---|---|---|
  | 手 | `V:1,0@1+RN` | タイル `V` をマス (1, 0) に時計回りに 1 回まわして置き、北辺の道にミープル |
  | 捨て | `xC V:1,0@0` | `C` は置けないので捨て、`V` を引いて置いた |
  | 局面（CPN） | `D0,0@0 / 0,0 / 0 / V / -` | 盤のタイル / 得点 / 手番 / 手持ちのタイル / 捨て札 |
  | 棋譜 | `.kifu` | Carcassonne KIFU v1.0（ヘッダ、1 行 1 手、結果） |

  タイルはルールブックの一覧の `A`〜`X`。開始タイルは `D` で `0,0`、x は東、y は北が正です。
  `ccarcassonne.parse_kifu_text` は棋譜を読み、全部の手と結果を検証します。
- **再現性。** 探索の結果は、局面・探索の回数・seed が同じなら同じです。ハードウェアが違うと丸めの差で、
  ほぼ同じ評価の手の間で選ぶ手が変わることがあります。

## 引用

研究でシャラクソンヌを使う場合は、このリポジトリを引用してください。

```bibtex
@software{sharakussonne,
  author = {kuboyoo},
  title  = {sharakussonne: a neural-network AI for Carcassonne},
  year   = {2026},
  url    = {https://github.com/kuboyoo/sharakussonne}
}
```

## ライセンス

このリポジトリのすべて（コードとモデルの重み）は **GPL-3.0** です。[LICENSE](LICENSE) を参照してください。

シャラクソンヌは非公式の研究プロジェクトです。「カルカソンヌ」およびそのルール・タイルの意匠の権利は
それぞれの権利者に帰属し、本プロジェクトは権利者と関係がなく、承認も受けていません。

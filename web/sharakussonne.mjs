// sharakussonne in a web page: the engine's WebAssembly build for the rules and the search, ONNX Runtime Web for the network.
import { loadCcarcassonne } from "./ccarcassonne/ccarcassonne.mjs";

// ort: the onnxruntime-web module. model: the URL of the .onnx file (its .json is read from next to it).
export async function loadPlayer(ort, model) {
  const meta = await (await fetch(model.replace(/\.onnx$/, ".json"))).json();
  const cc = await loadCcarcassonne();
  if (cc.fingerprint !== meta.observation_fingerprint)
    throw new Error("this build of the engine encodes positions differently from the one the model reads");
  const network = await ort.InferenceSession.create(model, { executionProviders: ["wasm"] });
  const search = new cc.SearchSession({ tokenMultiple: meta.search.token_multiple, rootExpandAll: meta.search.root_expand_all });

  // Searches the position (a player holds a tile). Returns the legal moves with their visits, the mover's
  // winning chance after each and the network's probability, the best first, and the winning chance of the position.
  async function analyze(game, simulations, seed = 0) {
    search.setRoot(0, game, simulations, { seed });
    while (!search.allDone()) {
      const b = search.collect();
      if (b.n === 0) { search.applyLogits(new Float32Array(0), new Float32Array(0)); continue; }
      const out = await network.run({  // copies: the engine's memory may move while the network runs
        tokens: new ort.Tensor("float32", b.tokens.slice(), [b.n, b.t, 88]),
        coords: new ort.Tensor("int32", b.coords.slice(), [b.n, b.t, 2]),
        n_tokens: new ort.Tensor("int32", b.nTokens.slice(), [b.n]),
        globals: new ort.Tensor("float32", b.globals.slice(), [b.n, 60]),
      });
      search.applyLogits(out.policy.data, out.value.data);
    }
    const root = search.root(0);
    const candidates = Array.from(root.moves, (move, i) => ({ move, visits: root.visits[i], winrate: (root.q[i] + 1) / 2, prior: root.priors[i] }));
    candidates.sort((a, b) => b.visits - a.visits || b.winrate - a.winrate);
    return { winrate: (root.value + 1) / 2, candidates };
  }

  return { cc, name: `${meta.name} ${meta.version}`, analyze };
}

"""The network: the engine's observations in, the probabilities of the legal moves and the values out."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Optional, Sequence, Tuple

import ccarcassonne
import numpy as np
import onnxruntime

MODEL = Path(__file__).parent / "model" / "sharakussonne.onnx"
LITE = MODEL.with_name("sharakussonne-lite.onnx")  # the small network, for phones and browsers


class Network:
    def __init__(self, path: Path | str = MODEL, providers: Optional[Sequence[str]] = None) -> None:
        """``providers``: onnxruntime's execution providers in order of preference. The default is the GPU
        (CUDA) when onnxruntime has it and the CPU otherwise."""
        path = Path(path)
        self.metadata = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
        if self.metadata["observation_fingerprint"] != ccarcassonne.OBSERVATION_FINGERPRINT:
            raise RuntimeError("the installed ccarcassonne encodes positions differently from the one this model reads")
        self.options = onnxruntime.RunOptions()
        if providers is None:
            providers = ["CPUExecutionProvider"]
            if "CUDAExecutionProvider" in onnxruntime.get_available_providers():
                # batches come in many shapes: the GPU memory grows by what a batch needs and is given back after it
                providers.insert(0, ("CUDAExecutionProvider", {"arena_extend_strategy": "kSameAsRequested"}))
        self.session = onnxruntime.InferenceSession(str(path), providers=list(providers))
        if providers[0] != "CPUExecutionProvider" and isinstance(providers[0], tuple) and "CUDAExecutionProvider" in self.session.get_providers():
            self.options.add_run_config_entry("memory.enable_memory_arena_shrinkage", "gpu:0")   # only when the GPU is really in use

    def run(self, batch: Dict[str, np.ndarray], outputs: Sequence[str]) -> list:
        """The network's raw outputs of those names on the positions of ``batch`` (cut to the tokens in use)."""
        step = self.metadata["search"]["token_multiple"]  # positions are padded to a multiple of this many tokens
        length = min(-(-int(batch["n_tokens"].max()) // step) * step, batch["tokens"].shape[1])
        return self.session.run(list(outputs), {
            "tokens": batch["tokens"][:, :length].astype(np.float32),
            "coords": batch["coords"][:, :length].astype(np.int32),
            "n_tokens": batch["n_tokens"].astype(np.int32),
            "globals": batch["globals"].astype(np.float32),
        }, self.options)

    def evaluate(self, batch: Dict[str, np.ndarray]) -> Tuple[np.ndarray, np.ndarray]:
        """``batch``: positions as ``ccarcassonne.encode`` and ``SearchSession.collect`` give them.
        Returns the probabilities of the legal moves (flat float32, in the layout of ``legal_ids``) and the
        values in [-1, 1] from the view of the player to move (float32, one a position)."""
        rows = len(batch["tokens"])
        ids, offsets = batch["legal_ids"], batch["legal_offsets"]
        if rows == 0:
            return np.zeros(0, dtype=np.float32), np.zeros(0, dtype=np.float32)
        policy, value = self.run(batch, ["policy", "value"])
        row = np.repeat(np.arange(rows), np.diff(offsets))
        logits = policy.reshape(rows, -1).astype(np.float64)[row, ids]
        highest = np.full(rows, -np.inf)
        np.maximum.at(highest, row, logits)
        weights = np.exp(logits - highest[row])
        total = np.zeros(rows)
        np.add.at(total, row, weights)
        return (weights / total[row]).astype(np.float32), (2.0 / (1.0 + np.exp(-value.astype(np.float64))) - 1.0).astype(np.float32)

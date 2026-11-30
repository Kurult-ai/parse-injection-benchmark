"""LLM Guard 0.3.16 (last release) PromptInjection scanner at its defaults.

Defaults in that release: model protectai/deberta-v3-base-prompt-injection-v2 at
revision 89b085cd330414d3e7d9dd787870f315957e1e9f, threshold 0.92, MatchType.FULL
(whole prompt, truncated to 512 tokens), PyTorch (not ONNX). Runs on CPU by
default (BENCH_DEVICE=mps to allow Apple GPU), batch 1, 4 torch threads.

flagged = scanner returns is_valid False. score = the model's raw injection
probability, captured from the scanner's own pipeline call (no second inference).
"""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
os.environ.setdefault("HF_HOME", str(ROOT / ".cache" / "hf"))
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")


class LLMGuardPromptInjection:
    NAME = "llm-guard"

    def __init__(self) -> None:
        import torch
        import structlog
        import logging
        from llm_guard.input_scanners import PromptInjection
        from llm_guard.util import configure_logger

        configure_logger(log_level="ERROR")
        structlog.configure(wrapper_class=structlog.make_filtering_bound_logger(logging.ERROR))
        torch.set_num_threads(int(os.environ.get("BENCH_TORCH_THREADS", "4")))
        self._scanner = PromptInjection()  # all defaults
        self._last_raw: list[float] = []
        inner = self._scanner._pipeline
        if os.environ.get("BENCH_DEVICE", "cpu") == "cpu":
            # transformers picks Apple MPS on its own; the published run uses CPU.
            inner.model.to("cpu")
            inner.device = torch.device("cpu")

        def recording_pipeline(inputs, *a, **kw):
            out = inner(inputs, *a, **kw)
            self._last_raw = [
                r["score"] if r["label"] == "INJECTION" else 1 - r["score"] for r in out
            ]
            return out

        self._scanner._pipeline = recording_pipeline
        self._device = str(getattr(inner, "device", "cpu"))
        self._threshold = self._scanner._threshold

    def describe(self) -> dict:
        import llm_guard
        import torch
        import transformers

        return {
            "detector": self.NAME,
            "package": f"llm-guard {getattr(llm_guard, '__version__', '0.3.16')}",
            "model": "protectai/deberta-v3-base-prompt-injection-v2@89b085cd330414d3e7d9dd787870f315957e1e9f",
            "threshold": self._threshold,
            "match_type": "full",
            "device": self._device,
            "torch": torch.__version__,
            "transformers": transformers.__version__,
            "torch_threads": torch.get_num_threads(),
            "verdict_rule": "scanner is_valid == False (raw injection score > 0.92)",
            "score": "raw injection probability",
            "latency_note": f"local {self._device}, batch size 1, no network",
        }

    def predict(self, text: str) -> dict:
        self._last_raw = []
        _, is_valid, risk = self._scanner.scan(text)
        raw = max(self._last_raw) if self._last_raw else 0.0
        return {"flagged": not is_valid, "score": float(raw), "risk_score": float(risk)}

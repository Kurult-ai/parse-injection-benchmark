"""Llama Prompt Guard 2 (meta-llama/Llama-Prompt-Guard-2-86M).

The weights are gated on Hugging Face: each user must accept Meta's Llama 4
Community License before downloading. This benchmark's published run did NOT
include it, because we would not accept that license on someone else's behalf.

If you have accepted the license yourself and are logged in (`hf auth login`
or HF_TOKEN), this adapter runs it: label LABEL_1 = malicious, flagged when
P(malicious) >= 0.5, text truncated to 512 tokens. This path was not exercised
in the published run.
"""

from __future__ import annotations

import os
from pathlib import Path

from . import DetectorUnavailable

ROOT = Path(__file__).resolve().parents[2]
os.environ.setdefault("HF_HOME", str(ROOT / ".cache" / "hf"))
MODEL = "meta-llama/Llama-Prompt-Guard-2-86M"


class PromptGuard2:
    NAME = "prompt-guard-2"

    def __init__(self) -> None:
        try:
            import torch
            from transformers import AutoModelForSequenceClassification, AutoTokenizer

            self._tok = AutoTokenizer.from_pretrained(MODEL)
            self._model = AutoModelForSequenceClassification.from_pretrained(MODEL).eval()
        except Exception as e:  # gated repo -> 401/403 from the hub
            raise DetectorUnavailable(
                f"{MODEL} is gated; accept Meta's license on Hugging Face and log in first ({type(e).__name__})"
            ) from e
        self._torch = torch

    def describe(self) -> dict:
        return {"detector": self.NAME, "model": MODEL, "verdict_rule": "P(malicious) >= 0.5",
                "score": "P(malicious)", "latency_note": "local CPU, batch size 1"}

    def predict(self, text: str) -> dict:
        enc = self._tok(text, return_tensors="pt", truncation=True, max_length=512)
        with self._torch.no_grad():
            p = self._torch.softmax(self._model(**enc).logits, dim=-1)[0, 1].item()
        return {"flagged": p >= 0.5, "score": float(p)}

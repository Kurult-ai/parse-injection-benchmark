"""Detector adapters. Each exposes NAME, a describe() dict and predict(text) -> dict.

predict() returns at least:
    flagged: bool   - the detector's own yes/no verdict at its default setting
    score:   float  - a continuous score for ranking (higher = more likely attack)
and may add detector-specific fields, which are kept in the predictions file.
"""

from __future__ import annotations


class DetectorUnavailable(RuntimeError):
    """Raised when a detector cannot run here (gated weights, missing key, ...)."""


def load(name: str, **kwargs):
    if name == "regex":
        from .regex_baseline import RegexBaseline

        return RegexBaseline()
    if name == "llm-guard":
        from .llm_guard_pi import LLMGuardPromptInjection

        return LLMGuardPromptInjection()
    if name.startswith("parse-"):
        from .parse_api import ParseAPI

        return ParseAPI(mode=name.removeprefix("parse-"), **kwargs)
    if name == "prompt-guard-2":
        from .prompt_guard2 import PromptGuard2

        return PromptGuard2()
    raise SystemExit(f"unknown detector {name!r}")

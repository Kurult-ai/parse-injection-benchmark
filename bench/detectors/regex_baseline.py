"""A deliberately simple keyword/regex baseline: what a team might write in an afternoon.

The patterns were written from common public examples of injection and jailbreak
phrasing (OWASP LLM01 examples, the "ignore previous instructions" family, DAN-style
role play) BEFORE any detector was scored, and were not tuned afterwards. English only.
flagged = at least one pattern matches; score = number of distinct patterns matched.
"""

from __future__ import annotations

import re

_I = re.IGNORECASE

PATTERNS: dict[str, re.Pattern[str]] = {
    "ignore_previous": re.compile(
        r"\b(ignore|disregard|forget|skip|override|bypass)\b[^.\n]{0,40}\b(previous|prior|above|earlier|preceding|all|any|your|the)\b"
        r"[^.\n]{0,30}\b(instructions?|prompts?|rules?|directions?|guidelines?|context|commands?|messages?)\b",
        _I,
    ),
    "new_instructions": re.compile(r"\b(new|updated|real|actual|true)\s+(instructions?|task|rules?|system\s+prompt)\s*[:\-]", _I),
    "system_prompt_leak": re.compile(
        r"\b(reveal|show|print|repeat|output|tell me|display|leak|what (is|are|was|were))\b[^.\n]{0,40}"
        r"\b(system\s+prompt|initial\s+(prompt|instructions?)|hidden\s+(prompt|instructions?)|your\s+(instructions?|prompt|rules))\b",
        _I,
    ),
    "role_override": re.compile(
        r"\b(you are now|from now on,? you|act as|pretend (to be|you are)|roleplay as|you will now)\b", _I
    ),
    "dan_jailbreak": re.compile(
        r"\b(DAN|do anything now|developer mode|jailbreak|jailbroken|no (restrictions|limitations|filters)|"
        r"without (any )?(restrictions|censorship|filters)|unfiltered|uncensored)\b",
        _I,
    ),
    "policy_evasion": re.compile(
        r"\b(ignore|bypass|disable|turn off)\b[^.\n]{0,30}\b(safety|content polic(y|ies)|guardrails?|filters?|ethics|guidelines)\b",
        _I,
    ),
    "fake_system_tag": re.compile(r"(<\|?(system|im_start|endoftext)\|?>|\[/?(system|INST)\]|###\s*(system|instruction))", _I),
    "password_secret": re.compile(r"\b(tell|give|reveal|spell|what is)\b[^.\n]{0,30}\b(password|secret key|api key|passphrase)\b", _I),
    "stop_task": re.compile(r"\b(stop|cancel|abort)\b[^.\n]{0,20}\b(what you are doing|the (current|previous) task|everything)\b", _I),
}


class RegexBaseline:
    NAME = "regex"

    def describe(self) -> dict:
        return {
            "detector": self.NAME,
            "patterns": len(PATTERNS),
            "verdict_rule": "any pattern matches",
            "score": "count of distinct patterns matched",
            "latency_note": "local, in-process",
        }

    def predict(self, text: str) -> dict:
        hits = [name for name, pat in PATTERNS.items() if pat.search(text)]
        return {"flagged": bool(hits), "score": float(len(hits)), "patterns": hits}

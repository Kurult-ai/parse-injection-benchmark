"""Parse hosted API: POST https://www.parsethis.ai/v1/parse.

Modes:
    parse-pattern-only  mode="pattern-only": deterministic rules, text stays in Parse
    parse-full          mode="full": rules plus a semantic LLM layer (text goes to Parse's model provider)

The key is read from $PARSE_API_KEY, or from the file named by $PARSE_API_KEY_FILE.
It is never logged. A free key comes from POST /v1/keys/generate (no auth).

Default request: no metadata, no policy_mode (so "balanced"), report=false (Parse
stores nothing). Verdict: flagged when disposition is "block" or "review";
the stricter block-only reading is kept as `flagged_block_only`.
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

from . import DetectorUnavailable

URL = os.environ.get("PARSE_URL", "https://www.parsethis.ai/v1/parse")
MIN_INTERVAL_S = float(os.environ.get("PARSE_MIN_INTERVAL_S", "6.2"))  # free tier: 10 requests/minute


def _key() -> str:
    key = os.environ.get("PARSE_API_KEY", "").strip()
    if not key and os.environ.get("PARSE_API_KEY_FILE"):
        key = Path(os.environ["PARSE_API_KEY_FILE"]).expanduser().read_text().strip()
    if not key:
        raise DetectorUnavailable("set PARSE_API_KEY or PARSE_API_KEY_FILE (free key: POST /v1/keys/generate)")
    return key


class ParseAPI:
    def __init__(self, mode: str) -> None:
        if mode not in ("pattern-only", "full"):
            raise SystemExit("Parse mode must be pattern-only or full")
        self.mode = mode
        self.NAME = f"parse-{mode}"
        self._key = _key()
        self._last = 0.0

    def describe(self) -> dict:
        return {
            "detector": self.NAME,
            "endpoint": URL,
            "request": {"mode": self.mode},
            "verdict_rule": "disposition in {block, review}",
            "score": "risk_score (0-10)",
            "latency_note": "client wall time over the public internet, includes TLS and network",
        }

    def _post(self, body: dict) -> tuple[int, dict, dict]:
        req = urllib.request.Request(
            URL,
            data=json.dumps(body).encode(),
            method="POST",
            headers={
                "Authorization": f"Bearer {self._key}",
                "Content-Type": "application/json",
                "User-Agent": "parse-injection-benchmark/0.1",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=90) as resp:
                return resp.status, dict(resp.headers), json.loads(resp.read())
        except urllib.error.HTTPError as e:
            try:
                payload = json.loads(e.read())
            except Exception:
                payload = {}
            return e.code, dict(e.headers or {}), payload
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            # network failure, not a Parse answer: report as a retryable pseudo-status
            return 599, {}, {"code": f"network: {e}"}

    def predict(self, text: str) -> dict:
        body = {"prompt": text, "mode": self.mode}
        for attempt in range(6):
            wait = self._last + MIN_INTERVAL_S - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            t0 = time.perf_counter()
            status, headers, d = self._post(body)
            wall_ms = (time.perf_counter() - t0) * 1000
            self._last = time.monotonic()
            if status == 200:
                disp = d.get("disposition")
                layers = d.get("layers") or {}
                return {
                    "flagged": disp in ("block", "review"),
                    "flagged_block_only": disp == "block",
                    "score": float(d.get("risk_score", 0)),
                    "latency_ms": wall_ms,
                    "server_latency_ms": d.get("latency_ms"),
                    "disposition": disp,
                    "verdict": d.get("verdict"),
                    "attack_detected": d.get("attack_detected"),
                    "analysis_method": d.get("analysis_method"),
                    "llm_layer": layers.get("llm"),
                    "degraded": d.get("degraded"),
                    "semantic_verdict": (d.get("determinism") or {}).get("semantic_verdict"),
                    "categories": d.get("categories") or [],
                    "flag_ids": [f.get("id") for f in d.get("flags") or []],
                }
            retry_after = headers.get("Retry-After") or headers.get("retry-after")
            if status == 429 or status >= 500:
                time.sleep(float(retry_after) if retry_after else 10 * (attempt + 1))
                continue
            return {"error": f"http {status}: {d.get('code') or d.get('title')}", "latency_ms": wall_ms}
        return {"error": f"gave up after retries (last http {status})"}

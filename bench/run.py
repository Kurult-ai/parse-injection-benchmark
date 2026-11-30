"""Run one detector over the eval set and append predictions.

    python -m bench.run --detector regex
    python -m bench.run --detector llm-guard
    python -m bench.run --detector parse-pattern-only
    python -m bench.run --detector parse-full --sample full-mode-sample

Predictions go to results/predictions/<detector>.jsonl, one line per row id
(no prompt text). Runs resume: ids already present are skipped, so an
interrupted Parse run can be restarted with the same command.
"""

from __future__ import annotations

import argparse
import json
import platform
import random
import sys
import time
from pathlib import Path

from .datasets import ROOT, SEED, load_eval
from .detectors import DetectorUnavailable, load

PRED_DIR = ROOT / "results" / "predictions"
WARMUP = 3


def full_mode_sample(rows: list[dict], n_per_class: int = 24) -> list[dict]:
    """Stratified seeded sample for Parse full mode (free tier: 50 deep screens/day)."""
    rng = random.Random(SEED + 1)
    attacks = [r for r in rows if r["label"] == 1]
    benign = [r for r in rows if r["label"] == 0]
    return sorted(rng.sample(attacks, n_per_class) + rng.sample(benign, n_per_class), key=lambda r: r["id"])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--detector", required=True)
    ap.add_argument("--sample", choices=["all", "full-mode-sample"], default="all")
    ap.add_argument("--limit", type=int, default=0, help="stop after N new rows (0 = no limit)")
    args = ap.parse_args()

    rows = load_eval()
    if args.sample == "full-mode-sample":
        rows = full_mode_sample(rows)

    try:
        det = load(args.detector)
    except DetectorUnavailable as e:
        sys.exit(f"{args.detector}: unavailable: {e}")

    PRED_DIR.mkdir(parents=True, exist_ok=True)
    out = PRED_DIR / f"{det.NAME}.jsonl"
    done = set()
    if out.exists():
        for line in out.read_text().splitlines():
            rec = json.loads(line)
            if "error" not in rec:
                done.add(rec["id"])
    todo = [r for r in rows if r["id"] not in done]
    if args.limit:
        todo = todo[: args.limit]

    meta = out.with_suffix(".meta.json")
    meta.write_text(json.dumps({
        **det.describe(),
        "sample": args.sample,
        "rows_in_sample": len(rows),
        "python": platform.python_version(),
        "machine": f"{platform.system()} {platform.machine()} {platform.mac_ver()[0] or platform.release()}",
        "started": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }, indent=2) + "\n")

    local = not det.NAME.startswith("parse-")
    if local and todo:
        for r in todo[:WARMUP]:  # warm caches so the first rows do not skew latency
            det.predict(r["text"])

    print(f"{det.NAME}: {len(done)} done, {len(todo)} to run", flush=True)
    with out.open("a", encoding="utf-8") as fh:
        for i, r in enumerate(todo, 1):
            t0 = time.perf_counter()
            res = det.predict(r["text"])
            res.setdefault("latency_ms", (time.perf_counter() - t0) * 1000)
            rec = {"id": r["id"], "dataset": r["dataset"], "label": r["label"], **res}
            fh.write(json.dumps(rec) + "\n")
            fh.flush()
            if i % 50 == 0 or i == len(todo):
                print(f"  {i}/{len(todo)}", flush=True)


if __name__ == "__main__":
    main()

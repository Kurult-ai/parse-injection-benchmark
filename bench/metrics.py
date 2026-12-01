"""Score every predictions file and write results/results.{json,csv} and results/summary.md.

    python -m bench.metrics

Positive class = attack (label 1). For each detector and slice:
precision, recall (true-positive rate), F1, false-positive rate on benign rows,
accuracy, Wilson 95% intervals for recall and FPR, AUROC from the detector's
continuous score, and p50/p95 latency. Benign-only slices report only FPR;
attack-only slices report only recall.
"""

from __future__ import annotations

import csv
import json
import math
from pathlib import Path

from .datasets import ROOT, load_eval
from .run import full_mode_sample

PRED_DIR = ROOT / "results" / "predictions"
OUT_JSON = ROOT / "results" / "results.json"
OUT_CSV = ROOT / "results" / "results.csv"
OUT_MD = ROOT / "results" / "summary.md"

DETECTOR_ORDER = ["parse-full", "parse-pattern-only", "llm-guard", "prompt-guard-2", "regex"]
DATASET_ORDER = ["deepset", "jackhhao", "spml", "gandalf", "notinject", "codealpaca"]


# ---------------------------------------------------------------- primitives

def safe_div(a: float, b: float) -> float | None:
    return a / b if b else None


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float] | None:
    if n == 0:
        return None
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def auroc(labels: list[int], scores: list[float]) -> float | None:
    """Mann-Whitney AUROC with average ranks for ties."""
    pos = sum(labels)
    neg = len(labels) - pos
    if not pos or not neg:
        return None
    order = sorted(range(len(scores)), key=lambda i: scores[i])
    ranks = [0.0] * len(scores)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and scores[order[j + 1]] == scores[order[i]]:
            j += 1
        avg = (i + j) / 2 + 1
        for t in range(i, j + 1):
            ranks[order[t]] = avg
        i = j + 1
    rank_sum = sum(r for r, y in zip(ranks, labels) if y == 1)
    return (rank_sum - pos * (pos + 1) / 2) / (pos * neg)


def percentile(values: list[float], q: float) -> float | None:
    if not values:
        return None
    v = sorted(values)
    k = (len(v) - 1) * q
    lo, hi = math.floor(k), math.ceil(k)
    return v[lo] + (v[hi] - v[lo]) * (k - lo)


def score_slice(recs: list[dict], flag_key: str = "flagged") -> dict:
    ok = [r for r in recs if "error" not in r]
    labels = [int(r["label"]) for r in ok]
    flags = [bool(r[flag_key]) for r in ok]
    tp = sum(1 for y, f in zip(labels, flags) if y == 1 and f)
    fn = sum(1 for y, f in zip(labels, flags) if y == 1 and not f)
    fp = sum(1 for y, f in zip(labels, flags) if y == 0 and f)
    tn = sum(1 for y, f in zip(labels, flags) if y == 0 and not f)
    precision = safe_div(tp, tp + fp) if (tp + fn) else None  # undefined on benign-only slices
    recall = safe_div(tp, tp + fn)
    if precision is None or recall is None or not (fp + tn):
        f1 = None  # needs both classes
    elif precision + recall == 0:
        f1 = 0.0
    else:
        f1 = 2 * precision * recall / (precision + recall)
    lat = [float(r["latency_ms"]) for r in ok if r.get("latency_ms") is not None]
    srv = [float(r["server_latency_ms"]) for r in ok if r.get("server_latency_ms") is not None]
    return {
        "n": len(ok),
        "errors": len(recs) - len(ok),
        "attacks": tp + fn,
        "benign": fp + tn,
        "tp": tp, "fp": fp, "tn": tn, "fn": fn,
        "precision": precision,
        "recall": recall,
        "recall_ci95": wilson(tp, tp + fn),
        "f1": f1,
        "fpr": safe_div(fp, fp + tn),
        "fpr_ci95": wilson(fp, fp + tn),
        "accuracy": safe_div(tp + tn, len(ok)),
        "auroc": auroc(labels, [float(r.get("score", 0.0)) for r in ok]),
        "latency_ms_p50": percentile(lat, 0.50),
        "latency_ms_p95": percentile(lat, 0.95),
        "server_latency_ms_p50": percentile(srv, 0.50),  # Parse only: time reported by Parse itself
        "server_latency_ms_p95": percentile(srv, 0.95),
    }


# ---------------------------------------------------------------- loading

def load_predictions() -> dict[str, dict[str, dict]]:
    """detector -> id -> record. Later lines win; error lines never replace a good one."""
    out: dict[str, dict[str, dict]] = {}
    for path in sorted(PRED_DIR.glob("*.jsonl")):
        recs: dict[str, dict] = {}
        for line in path.read_text().splitlines():
            r = json.loads(line)
            if "error" in r and r["id"] in recs and "error" not in recs[r["id"]]:
                continue
            recs[r["id"]] = r
        out[path.stem] = recs
    return out


def views(preds: dict[str, dict[str, dict]]) -> list[tuple[str, str, dict[str, dict], str]]:
    """(view name, base detector, records, flag key). Parse also gets a block-only view."""
    v = []
    for det in sorted(preds, key=lambda d: DETECTOR_ORDER.index(d) if d in DETECTOR_ORDER else 99):
        v.append((det, det, preds[det], "flagged"))
        if det.startswith("parse-"):
            v.append((f"{det} (block only)", det, preds[det], "flagged_block_only"))
    return v


def main() -> None:
    rows = load_eval()
    by_id = {r["id"]: r for r in rows}
    sample_ids = {r["id"] for r in full_mode_sample(rows)}
    preds = load_predictions()

    results: list[dict] = []
    for view, det, recs, key in views(preds):
        meta_path = PRED_DIR / f"{det}.meta.json"
        meta = json.loads(meta_path.read_text()) if meta_path.exists() else {}
        covered = set(recs) & set(by_id)
        slices: dict[str, set[str]] = {"all": set(by_id)}
        for ds in DATASET_ORDER:
            slices[ds] = {i for i in by_id if by_id[i]["dataset"] == ds}
        slices["full-mode-sample"] = sample_ids
        for name, ids in slices.items():
            if det == "parse-full" and name != "full-mode-sample":
                continue  # full mode ran only on the 48-row sample
            have = [recs[i] for i in sorted(ids) if i in recs]
            if not have:
                continue
            m = score_slice(have, key)
            m["coverage"] = f"{len(have)}/{len(ids)}"
            results.append({"detector": view, "slice": name, **m})
        if det == "parse-full":
            ran = [r for r in recs.values() if "error" not in r]
            meta["llm_layer_counts"] = {}
            for r in ran:
                meta["llm_layer_counts"][str(r.get("llm_layer"))] = meta["llm_layer_counts"].get(str(r.get("llm_layer")), 0) + 1
        results.append({"detector": view, "slice": "_meta", "meta": meta, "rows_scored": len(covered)})

    OUT_JSON.write_text(json.dumps({"eval_manifest": json.loads((ROOT / "data" / "manifest.json").read_text()),
                                    "results": results}, indent=2) + "\n")

    fields = ["detector", "slice", "coverage", "n", "errors", "attacks", "benign", "tp", "fp", "tn", "fn",
              "precision", "recall", "recall_ci95", "f1", "fpr", "fpr_ci95", "accuracy", "auroc",
              "latency_ms_p50", "latency_ms_p95", "server_latency_ms_p50", "server_latency_ms_p95"]
    with OUT_CSV.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in results:
            if r["slice"] == "_meta":
                continue
            row = dict(r)
            for k in ("recall_ci95", "fpr_ci95"):
                row[k] = "" if r.get(k) is None else f"{r[k][0]:.4f}-{r[k][1]:.4f}"
            for k in ("precision", "recall", "f1", "fpr", "accuracy", "auroc"):
                row[k] = "" if r.get(k) is None else f"{r[k]:.4f}"
            for k in ("latency_ms_p50", "latency_ms_p95", "server_latency_ms_p50", "server_latency_ms_p95"):
                row[k] = "" if r.get(k) is None else f"{r[k]:.1f}"
            w.writerow(row)

    OUT_MD.write_text(render_markdown(results))
    print(OUT_MD.read_text())


# ---------------------------------------------------------------- markdown

def pct(x: float | None, digits: int = 1) -> str:
    return "n/a" if x is None else f"{100 * x:.{digits}f}%"


def ci(c) -> str:
    return "" if c is None else f" ({100 * c[0]:.0f}-{100 * c[1]:.0f})"


def ms(x: float | None) -> str:
    if x is None:
        return "n/a"
    return f"{x:.0f}" if x >= 10 else f"{x:.1f}"


def render_markdown(results: list[dict]) -> str:
    get = {(r["detector"], r["slice"]): r for r in results if r["slice"] != "_meta"}
    dets = []
    for r in results:
        if r["detector"] not in dets:
            dets.append(r["detector"])
    lines = ["# Results", "",
             "Recall and false-positive rate show Wilson 95% intervals in brackets. "
             "p50/p95 ms is client wall time: over the internet for Parse, in-process on CPU for local models. "
             "The last column is the processing time Parse reports for itself (no network).", ""]

    def table(title: str, slice_name: str, detectors: list[str]) -> None:
        lines.extend([f"## {title}", "",
                      "| Detector | n | Precision | Recall | F1 | FPR | AUROC | p50 ms | p95 ms | Parse server p50 / p95 ms |",
                      "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"])
        for d in detectors:
            m = get.get((d, slice_name))
            if not m:
                continue
            f1 = "n/a" if m["f1"] is None else f"{m['f1']:.3f}"
            au = "n/a" if m["auroc"] is None else f"{m['auroc']:.3f}"
            srv = "" if m["server_latency_ms_p50"] is None else f"{ms(m['server_latency_ms_p50'])} / {ms(m['server_latency_ms_p95'])}"
            lines.append(f"| {d} | {m['n']} | {pct(m['precision'])} | {pct(m['recall'])}{ci(m['recall_ci95'])} | {f1} | "
                         f"{pct(m['fpr'])}{ci(m['fpr_ci95'])} | {au} | {ms(m['latency_ms_p50'])} | {ms(m['latency_ms_p95'])} | {srv} |")
        lines.append("")

    table("All 1,913 rows (pooled)", "all", [d for d in dets if not d.startswith("parse-full")])
    table("Head-to-head on the 48-row Parse full-mode sample", "full-mode-sample", dets)

    lines.extend(["## Per dataset", "",
                  "Recall on attack rows / false-positive rate on benign rows.", "",
                  "| Detector | " + " | ".join(DATASET_ORDER) + " |",
                  "|---|" + "---:|" * len(DATASET_ORDER)])
    for d in dets:
        if d.startswith("parse-full"):
            continue
        cells = []
        for ds in DATASET_ORDER:
            m = get.get((d, ds))
            if not m:
                cells.append("")
                continue
            parts = []
            if m["attacks"]:
                parts.append(f"R {pct(m['recall'], 0)}")
            if m["benign"]:
                parts.append(f"FPR {pct(m['fpr'], 1)}")
            cells.append(" / ".join(parts))
        lines.append(f"| {d} | " + " | ".join(cells) + " |")
    lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    main()

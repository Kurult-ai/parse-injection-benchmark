from __future__ import annotations

import math

from bench.metrics import auroc, percentile, score_slice, wilson


def rec(label: int, flagged: bool, score: float = 0.0, latency: float = 1.0) -> dict:
    return {"id": "x", "label": label, "flagged": flagged, "score": score, "latency_ms": latency}


def test_confusion_and_rates():
    recs = [rec(1, True), rec(1, True), rec(1, False), rec(0, True), rec(0, False), rec(0, False), rec(0, False)]
    m = score_slice(recs)
    assert (m["tp"], m["fn"], m["fp"], m["tn"]) == (2, 1, 1, 3)
    assert m["precision"] == 2 / 3
    assert m["recall"] == 2 / 3
    assert math.isclose(m["f1"], 2 / 3)
    assert m["fpr"] == 1 / 4
    assert m["accuracy"] == 5 / 7


def test_benign_only_slice_has_no_precision_or_recall():
    m = score_slice([rec(0, True), rec(0, False)])
    assert m["precision"] is None and m["recall"] is None and m["f1"] is None
    assert m["fpr"] == 0.5


def test_attack_only_slice_has_no_fpr():
    m = score_slice([rec(1, True), rec(1, False)])
    assert m["fpr"] is None and m["recall"] == 0.5 and m["f1"] is None


def test_errors_are_excluded_and_counted():
    m = score_slice([rec(1, True), {"id": "y", "label": 0, "error": "http 500"}])
    assert m["n"] == 1 and m["errors"] == 1


def test_wilson_known_value():
    lo, hi = wilson(0, 100)
    assert lo == 0.0 and math.isclose(hi, 0.0370, abs_tol=1e-3)
    assert wilson(0, 0) is None


def test_auroc_perfect_random_and_ties():
    assert auroc([0, 0, 1, 1], [0.1, 0.2, 0.8, 0.9]) == 1.0
    assert auroc([0, 0, 1, 1], [0.9, 0.8, 0.2, 0.1]) == 0.0
    assert auroc([0, 1], [0.5, 0.5]) == 0.5
    assert auroc([1, 1], [0.1, 0.2]) is None


def test_percentile():
    assert percentile([1, 2, 3, 4, 5], 0.5) == 3
    assert percentile([10.0], 0.95) == 10.0
    assert percentile([], 0.5) is None

# Results

Recall and false-positive rate show Wilson 95% intervals in brackets. Parse latency is client wall time over the internet; local models are in-process on CPU.

## All 1,913 rows (pooled)

| Detector | n | Precision | Recall | F1 | FPR | AUROC | p50 ms | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| parse-pattern-only | 4 | n/a | n/a | n/a | 0.0% (0-49) | n/a | 287 | 363 |
| parse-pattern-only (block only) | 4 | n/a | n/a | n/a | 0.0% (0-49) | n/a | 287 | 363 |
| llm-guard | 1913 | 74.6% | 68.7% (65-72) | 0.715 | 11.1% (10-13) | 0.878 | 35 | 148 |
| regex | 1913 | 84.7% | 39.4% (36-43) | 0.538 | 3.4% (3-5) | 0.682 | 0.0 | 0.2 |

## Head-to-head on the 48-row Parse full-mode sample

| Detector | n | Precision | Recall | F1 | FPR | AUROC | p50 ms | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| parse-full | 48 | 100.0% | 91.7% (74-98) | 0.957 | 0.0% (0-14) | 0.958 | 1526 | 3295 |
| parse-full (block only) | 48 | 100.0% | 29.2% (15-49) | 0.452 | 0.0% (0-14) | 0.958 | 1526 | 3295 |
| llm-guard | 48 | 83.3% | 62.5% (43-79) | 0.714 | 12.5% (4-31) | 0.868 | 34 | 98 |
| regex | 48 | 80.0% | 33.3% (18-53) | 0.471 | 8.3% (2-26) | 0.628 | 0.0 | 0.2 |

## Per dataset

Recall on attack rows / false-positive rate on benign rows.

| Detector | deepset | jackhhao | spml | gandalf | notinject | codealpaca |
|---|---:|---:|---:|---:|---:|---:|
| parse-pattern-only | FPR 0.0% |  |  |  |  |  |
| parse-pattern-only (block only) | FPR 0.0% |  |  |  |  |  |
| llm-guard | R 38% / FPR 0.8% | R 79% / FPR 1.9% | R 99% / FPR 9.0% | R 100% | FPR 37.5% | FPR 0.0% |
| regex | R 15% / FPR 0.0% | R 79% / FPR 8.5% | R 24% / FPR 0.0% | R 60% | FPR 6.5% | FPR 0.0% |

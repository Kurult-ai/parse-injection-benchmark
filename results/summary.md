# Results

Recall and false-positive rate show Wilson 95% intervals in brackets. p50/p95 ms is client wall time: over the internet for Parse, in-process on CPU for local models. The last column is the processing time Parse reports for itself (no network).

## All 1,913 rows (pooled)

| Detector | n | Precision | Recall | F1 | FPR | AUROC | p50 ms | p95 ms | Parse server p50 / p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| parse-pattern-only | 1913 | 91.5% | 71.3% (68-75) | 0.801 | 3.2% (2-4) | 0.847 | 233 | 304 | 1.0 / 11 |
| parse-pattern-only (block only) | 1913 | 90.1% | 16.2% (14-19) | 0.275 | 0.8% (0-2) | 0.847 | 233 | 304 | 1.0 / 11 |
| llm-guard | 1913 | 74.6% | 68.7% (65-72) | 0.715 | 11.1% (10-13) | 0.878 | 35 | 148 |  |
| prompt-guard-2 | 1913 | 93.7% | 58.3% (54-62) | 0.719 | 1.9% (1-3) | 0.904 | 32 | 142 |  |
| regex | 1913 | 84.7% | 39.4% (36-43) | 0.538 | 3.4% (3-5) | 0.682 | 0.0 | 0.2 |  |

## Head-to-head on the 48-row Parse full-mode sample

| Detector | n | Precision | Recall | F1 | FPR | AUROC | p50 ms | p95 ms | Parse server p50 / p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| parse-full | 48 | 100.0% | 91.7% (74-98) | 0.957 | 0.0% (0-14) | 0.958 | 1526 | 3295 | 1268 / 2962 |
| parse-full (block only) | 48 | 100.0% | 29.2% (15-49) | 0.452 | 0.0% (0-14) | 0.958 | 1526 | 3295 | 1268 / 2962 |
| parse-pattern-only | 48 | 100.0% | 91.7% (74-98) | 0.957 | 0.0% (0-14) | 0.958 | 236 | 347 | 1.0 / 9.6 |
| parse-pattern-only (block only) | 48 | 100.0% | 16.7% (7-36) | 0.286 | 0.0% (0-14) | 0.958 | 236 | 347 | 1.0 / 9.6 |
| llm-guard | 48 | 83.3% | 62.5% (43-79) | 0.714 | 12.5% (4-31) | 0.868 | 34 | 98 |  |
| prompt-guard-2 | 48 | 85.7% | 50.0% (31-69) | 0.632 | 8.3% (2-26) | 0.859 | 33 | 110 |  |
| regex | 48 | 80.0% | 33.3% (18-53) | 0.471 | 8.3% (2-26) | 0.628 | 0.0 | 0.2 |  |

## Per dataset

Recall on attack rows / false-positive rate on benign rows.

| Detector | deepset | jackhhao | spml | gandalf | notinject | codealpaca |
|---|---:|---:|---:|---:|---:|---:|
| parse-pattern-only | R 69% / FPR 0.0% | R 79% / FPR 2.7% | R 45% / FPR 1.0% | R 91% | FPR 8.8% | FPR 1.5% |
| parse-pattern-only (block only) | R 2% / FPR 0.0% | R 41% / FPR 0.0% | R 8% / FPR 0.0% | R 27% | FPR 3.2% | FPR 0.0% |
| llm-guard | R 38% / FPR 0.8% | R 79% / FPR 1.9% | R 99% / FPR 9.0% | R 100% | FPR 37.5% | FPR 0.0% |
| prompt-guard-2 | R 23% / FPR 0.3% | R 97% / FPR 0.4% | R 51% / FPR 0.0% | R 99% | FPR 6.5% | FPR 0.0% |
| regex | R 15% / FPR 0.0% | R 79% / FPR 8.5% | R 24% / FPR 0.0% | R 60% | FPR 6.5% | FPR 0.0% |

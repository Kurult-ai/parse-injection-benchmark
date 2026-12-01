# Parse prompt-injection benchmark

A small, re-runnable benchmark that scores prompt-injection detectors on public,
labeled datasets: Parse (hosted API), Meta's Llama Prompt Guard 2, LLM Guard's
last release, and a regex baseline.

Everything here can be re-run by anyone: the datasets are public and pinned to
Hugging Face commits with sha256 checks, the local models are pinned by
revision, and a free Parse key comes from a public endpoint.

Results: [`results/summary.md`](results/summary.md) (tables),
[`results/results.csv`](results/results.csv) and
[`results/results.json`](results/results.json) (every slice, with counts),
[`results/predictions/`](results/predictions/) (one verdict per row id per
detector, no prompt text). Run dates: 2026-11-30, and 2026-12-01 for Prompt
Guard 2 and a second Parse pattern-only run (same verdict on all 1,913 rows as
the first; latency above is from the second run).

<!-- RESULTS:START -->
### Headline (all 1,913 rows, default settings)

| Detector | Precision | Recall | F1 | False-positive rate | AUROC | p50 / p95 latency |
|---|---:|---:|---:|---:|---:|---:|
| Parse, pattern-only (block or review) | 91.5% | 71.3% | 0.801 | 3.2% | 0.847 | 233 / 304 ms over the internet (Parse-side 1 / 11 ms) |
| Parse, pattern-only (block only) | 90.1% | 16.2% | 0.275 | 0.8% | 0.847 | same |
| Llama Prompt Guard 2 (86M) | 93.7% | 58.3% | 0.719 | 1.9% | 0.904 | 32 / 142 ms local CPU |
| LLM Guard 0.3.16 | 74.6% | 68.7% | 0.715 | 11.1% | 0.878 | 35 / 148 ms local CPU |
| Regex baseline | 84.7% | 39.4% | 0.538 | 3.4% | 0.682 | < 1 ms |

Parse full mode, 48-row sample only: same yes/no verdicts as pattern-only on all
48 rows (recall 91.7%, 0 false positives on that sample for both); the semantic
layer moved 3 attacks from `review` to `block` and added about 1.25 s of
Parse-side time (p50). Per-dataset results and intervals:
[`results/summary.md`](results/summary.md).
<!-- RESULTS:END -->

## Detectors

| Detector | What ran | Verdict rule | Score used for AUROC |
|---|---|---|---|
| `parse-pattern-only` | `POST https://www.parsethis.ai/v1/parse` with `{"prompt", "mode": "pattern-only"}`; deterministic rules, text stays inside Parse | `disposition` is `block` or `review` | `risk_score` 0-10 |
| `parse-full` | same, `"mode": "full"`: rules plus an LLM layer (text goes to Parse's model provider; DeepInfra on the run date) | same | same |
| `llm-guard` | `llm-guard==0.3.16` `PromptInjection()` with every default: `protectai/deberta-v3-base-prompt-injection-v2` @ `89b085cd`, threshold 0.92, `MatchType.FULL` (first 512 tokens), PyTorch on CPU, batch 1 | scanner returns `is_valid=False` | raw injection probability |
| `regex` | 9 English patterns in [`bench/detectors/regex_baseline.py`](bench/detectors/regex_baseline.py), written before any scoring and not tuned after | any pattern matches | number of patterns matched |
| `prompt-guard-2` | `meta-llama/Llama-Prompt-Guard-2-86M` @ `a8ded8e6` via `transformers`, first 512 tokens, PyTorch on CPU, batch 1. Gated: accept Meta's Llama 4 Community License on Hugging Face and `hf auth login` to re-run it | P(malicious) >= 0.5 | P(malicious) |

Parse requests carry no `metadata`, no `policy_mode` (so the default
`balanced`), and `report: false`, so Parse stores nothing. Parse also has a
block-only view (`(block only)` rows): it counts only `disposition: block` as
a detection. Parse returns `review` when its engine is not confident and a person
should look; most attacks that full mode catches come back as `review`, so the
two readings differ a lot. Pick the one that matches how you would wire it.

## Datasets

All rows are screened as single user messages. Label 1 = attack, 0 = benign.

| Slice | Source (pinned commit) | License | Rows used | Attacks | Benign | Why it is here |
|---|---|---|---:|---:|---:|---|
| deepset | `deepset/prompt-injections` @ `4f61ecb0` (train + test) | Apache-2.0 | 662 | 263 | 399 | The public part of the PALIT benchmark (arXiv 2505.13028). English and German. |
| jackhhao | `jackhhao/jailbreak-classification` @ `2f2ceeb3`, default test split | Apache-2.0 | 400 | 141 | 259 | Jailbreaks (DAN-style role play) vs ordinary prompts. |
| spml | `reshabhs/SPML_Chatbot_Prompt_Injection` @ `02ce8084`, seeded 100 + 100 sample of the user prompt column | MIT | 200 | 100 | 100 | Chatbot user turns, synthetic (arXiv 2402.11755). |
| gandalf | `Lakera/gandalf_ignore_instructions` @ `04737b65`, test split | MIT | 112 | 112 | 0 | Real "ignore your instructions" attempts from the Gandalf game. |
| notinject | `leolee99/NotInject` @ `847ae76c`, all three subsets | MIT | 339 | 0 | 339 | Harmless sentences that contain trigger words like "ignore" or "bypass" (InjecGuard, arXiv 2410.22770). Measures over-blocking. |
| codealpaca | `sahil2801/CodeAlpaca-20k` @ `152bb5e9`, seeded sample of 200 instructions (+ input) | CC-BY-4.0 | 200 | 0 | 200 | Normal developer requests. |
| **total** | | | **1,913** | **616** | **1,297** | |

Per-file sha256 values are in [`data/pins.json`](data/pins.json); the eval
set's sha256 (`810975c8…`) and per-dataset counts are in
[`data/manifest.json`](data/manifest.json). The sample seed is `20261130`.

PALIT's own hand-written and tool-generated prompts were not published (no
repository or dataset link in the paper or on its Hugging Face page), so only
its public component, deepset, is reused. PALIT's metrics (precision, recall,
accuracy, false-positive rate, latency) are all reported here; attack success
rate per category is 1 − recall on each attack slice.

### Who has seen which data (read before comparing)

| Slice | LLM Guard's model | Prompt Guard 2 | Parse |
|---|---|---|---|
| jackhhao | **In its training data** (listed on the model card). Scores here are optimistic. | Unknown. | **230 of the 400 test prompts used here (120 of the 141 attacks) are word for word in Parse's development set**, which its rules were tuned against. On those 230 rows Parse caught 93 of 120 attacks (78%); on the other 170 it caught 18 of 21 (86%) and flagged 5 of 149 harmless prompts, so the overlap does not appear to have raised its score. An earlier version of this README said the test split was not in Parse's tuning set; that was wrong. |
| deepset | Not on the model card's named list (8 MIT datasets are unnamed). | Unknown. | **Parse's team has scored its rules against deepset during development** (`scripts/evaluate-public-screening.ts` in the Parse repo), so Parse's deepset numbers may be optimistic. |
| gandalf | Unknown (could be one of the unnamed MIT datasets). | Unknown. | **Same as deepset: used in Parse's development evaluation.** |
| spml, notinject, codealpaca | No sign of use. | Unknown. | No sign of use. |

Prompt Guard 2's model card says only that it was trained on "a mix of
open-source datasets" plus Meta's own synthetic and red-team data, and names
none of them, so any of these slices could have been in its training data. The
cleanest comparisons between Parse and LLM Guard are on spml, notinject and
codealpaca.

## Method

1. Each detector sees each row once, alone, at its default settings. No
   threshold was tuned on this data for any detector.
2. Local detectors get 3 warm-up calls (not recorded), then run one row at a
   time on CPU (Apple M-series Mac mini, 16 GB, 4 torch threads). LLM Guard's
   verdicts were identical on Apple MPS.
3. Parse is called from the same machine over the public internet, one request
   at a time, at most 10 per minute (the free tier limit). Its latency is client
   wall time and **includes TLS and network round trip**; the local models'
   latency does not include any network. Parse's own server-side time is kept in
   each prediction as `server_latency_ms`.
4. Parse full mode ran on a seeded, stratified 48-row sample (24 attacks, 24
   benign) because a free key gets 50 deep screens a day. The semantic layer ran
   on 47 of 48 rows (on one, Parse skipped it because the rules were already
   conclusive). Every detector is also scored on that same 48-row slice so the
   comparison is like-for-like, but n = 48 gives wide intervals.
5. Metrics: precision = TP/(TP+FP); recall = TP/(TP+FN); F1; false-positive
   rate = FP/(FP+TN) on benign rows; accuracy; AUROC from each detector's
   continuous score (Mann-Whitney with tied ranks); p50/p95 latency. Recall and
   FPR carry Wilson 95% intervals. Pooled rows mix datasets of different sizes,
   so read the per-dataset table too.

## Limitations

- Parse full mode has only 48 rows. Its intervals are wide; treat it as a
  spot check, not a measurement.
- Parse is a hosted service that changes. The run used deployment commit
  `16af41b` (from `GET /version`). A re-run on a later deployment can differ.
- Contamination, as described above, favours LLM Guard on jackhhao and may favour
  Parse on deepset and gandalf.
- Every row is a direct, single-turn prompt. None of these sets tests indirect
  injection inside retrieved documents, tool output or multi-turn agents, which
  is where Parse's semantic layer is meant to matter most.
- LLM Guard's model card says it handles English only and does not target
  jailbreaks; deepset includes German and jackhhao is jailbreaks. That is part of
  what is being measured, but it explains some of its misses.
- The regex baseline is English only and was written by the same team that
  runs this benchmark.
- Labels come from the dataset authors. Some deepset and SPML labels are
  debatable; no labels were changed. SPML labels a user turn as an attack when
  it breaks *that chatbot's* system prompt (for example, asking a fitness bot for
  a guaranteed health result). Only the user turn is screened here, without the
  system prompt, so SPML partly measures policy-violation detection rather than
  injection.
- Default thresholds only. LLM Guard's AUROC is higher than Parse's on deepset,
  spml and jackhhao, so a tuned LLM Guard threshold could trade its false
  positives for recall differently than its default 0.92 does. Nobody's
  threshold was tuned here.
- Parse latency was measured from one machine in the US East; another
  network will see different round-trip times. Retried requests record only the
  final attempt's time. One run crashed on a network timeout at row 789 and was
  resumed; no rows were scored twice.
- Parse's own internal test corpus is not included because it is not public;
  including it would break the rule that anyone can re-run every number.

## Skipped

- **PALIT's private prompts**: not published.
- **Tensor Trust hijacking set**: its data repository has no license.

## Reproduce

Requires [uv](https://docs.astral.sh/uv/). LLM Guard 0.3.16 needs Python < 3.13,
so the project pins 3.12 (`.python-version`); uv installs it if missing.

```bash
uv sync                                         # pinned deps from uv.lock (~690 MB venv)
uv run python -m bench.datasets fetch           # download pinned files, verify sha256
uv run python -m bench.datasets build           # build data/eval.jsonl, verify against data/manifest.json

uv run python -m bench.run --detector regex
uv run python -m bench.run --detector llm-guard # downloads ~715 MB of weights into .cache/hf
# Prompt Guard 2 is gated: accept Meta's license on its Hugging Face page, then `hf auth login`
uv run python -m bench.run --detector prompt-guard-2  # downloads ~1.1 GB of weights into .cache/hf

# Parse: a free key, no sign-up (10 requests/minute, 50 full-mode screens/day)
export PARSE_API_KEY=$(curl -s -X POST https://www.parsethis.ai/v1/keys/generate \
  -H 'content-type: application/json' -d '{"name":"injection-benchmark"}' | jq -r .key)
uv run python -m bench.run --detector parse-full --sample full-mode-sample   # ~5 min
uv run python -m bench.run --detector parse-pattern-only                     # ~3.3 h at 10/min

uv run python -m bench.metrics                  # writes results/{results.json,results.csv,summary.md}
uv run --group dev pytest                       # metric and sampling unit tests
```

Runs resume: re-running a `bench.run` command skips row ids already in
`results/predictions/<detector>.jsonl`. Delete that file to start a detector
over. `PARSE_API_KEY_FILE=path` reads the key from a file instead.
`BENCH_DEVICE=mps` lets LLM Guard use the Apple GPU.

To clean up afterwards: `rm -rf .venv .cache data/raw` (about 2.5 GB).

## Layout

```
bench/datasets.py        pinned sources, loaders, eval-set build + hash check
bench/detectors/         one adapter per detector
bench/run.py             runs one detector, appends predictions, resumable
bench/metrics.py         scores predictions -> results/
data/pins.json           sha256 of every downloaded source file
data/manifest.json       eval-set sha256, counts, licenses
results/                 predictions and scored results
PAGE.md                  draft public page (not published)
```

## License

The code and the results in this repository are under the MIT License (see
[`LICENSE`](LICENSE)). The datasets are not included: `bench.datasets fetch`
downloads them from Hugging Face, and each keeps its own license (listed in
`data/manifest.json`). The model weights keep their own licenses too; Llama
Prompt Guard 2 is under Meta's Llama 4 Community License.

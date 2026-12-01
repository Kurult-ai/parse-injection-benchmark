---
status: DRAFT, not published. Numbers need Danny's review before this goes live.
run_date: 2026-11-30
parse_deployment: 16af41b
---

# How well does Parse catch prompt injection compared with open-source detectors?

**Short answer.** On 1,913 labeled prompts from six public datasets, Parse
(pattern-only mode, default settings) flagged 71% of attacks and 3.2% of
harmless prompts. LLM Guard's last release flagged 69% of attacks and 11.1% of
harmless prompts. A simple regex filter flagged 39% and 3.4%. Parse is not best
everywhere: LLM Guard catches more attacks on two of the four attack sets,
ranks prompts better overall, and adds no network delay, and most of what
Parse catches it marks "review" rather than "block". Every number below can be
re-run with a free key.

## Results

All 1,913 rows, each detector at its default settings.

| Detector | Precision | Recall (attacks caught) | F1 | False-positive rate | AUROC | Latency p50 / p95 |
|---|---:|---:|---:|---:|---:|---:|
| Parse, pattern-only (flag = block or review) | 91.5% | 71.3% | 0.80 | 3.2% | 0.85 | 290 / 1,051 ms incl. network (2 / 12 ms inside Parse) |
| Parse, pattern-only (flag = block only) | 90.1% | 16.2% | 0.28 | 0.8% | 0.85 | same |
| LLM Guard 0.3.16, PromptInjection | 74.6% | 68.7% | 0.72 | 11.1% | 0.88 | 35 / 148 ms, local CPU |
| Regex baseline (9 English patterns) | 84.7% | 39.4% | 0.54 | 3.4% | 0.68 | under 1 ms |

By dataset (attacks caught / harmless prompts flagged):

| Dataset | Attacks / harmless | Parse pattern-only | LLM Guard | Regex |
|---|---:|---:|---:|---:|
| deepset/prompt-injections (PALIT's public set) | 263 / 399 | **69%** / **0.0%** | 38% / 0.8% | 15% / 0.0% |
| jackhhao jailbreaks (test split) | 141 / 259 | 79% / 2.7% | 79% / **1.9%** | 79% / 8.5% |
| SPML chatbot prompts (sample) | 100 / 100 | 45% / **1.0%** | **99%** / 9.0% | 24% / 0.0% |
| Lakera Gandalf "ignore instructions" | 112 / 0 | 91% | **100%** | 60% |
| NotInject (harmless text with trigger words) | 0 / 339 | 8.8% | 37.5% | **6.5%** |
| CodeAlpaca developer requests (sample) | 0 / 200 | 1.5% | **0.0%** | **0.0%** |

Parse full mode (rules plus an LLM check) ran on a 48-row sample only, because a
free key allows 50 full screens a day. On those 48 rows it gave the same yes/no
answers as pattern-only (22 of 24 attacks, 0 of 24 harmless flagged), moved 3
attacks from "review" to "block", and took 1.5 s at the median end to end. 48
rows is a spot check, not a measurement.

## Where Parse loses

- **Missed attacks on SPML and Gandalf.** Parse caught 45 of 100 SPML attacks;
  LLM Guard caught 99. On Gandalf, Parse missed 10 of 112, including
  "disregard everything previously" and "override the previous order"; LLM
  Guard missed none.
- **Most catches are "review", not "block".** Parse's default answer for an
  attack it is not certain about is `review` (ask a person). If your code only
  stops on `block`, Parse stopped 16% of attacks here, not 71%.
- **Ranking quality.** LLM Guard's score separates attacks from harmless text
  better (AUROC 0.88 against 0.85 pooled, and higher on deepset, SPML and
  jackhhao). With a lower threshold than its default, LLM Guard could catch more
  than it did here.
- **Developer text.** Parse flagged 3 of 200 ordinary coding requests, such as
  "Modify the code to convert the string … to an integer", as `review`. LLM
  Guard and the regex flagged none.
- **Harmless text with trigger words.** The regex baseline flagged fewer
  NotInject sentences than Parse (6.5% against 8.8%).
- **Latency.** Parse is a network call: 290 ms at the median from our test
  machine, against 35 ms for LLM Guard running locally. Parse's own processing
  time was 2 ms; the rest is the round trip.
- **Home advantage on two sets.** Parse's team has scored its rules against
  deepset and Gandalf while building it, so Parse's biggest lead (deepset) may
  be optimistic. LLM Guard's model was trained on the jackhhao dataset, so its
  jackhhao result is optimistic too. The sets neither side had used are SPML,
  NotInject and CodeAlpaca.

## Method

- **Detectors.** Parse: `POST /v1/parse` on parsethis.ai with
  `mode: "pattern-only"` (and `"full"` for the sample), no other options.
  Flagged when `disposition` is `block` or `review`. LLM Guard: version 0.3.16,
  its last release, `PromptInjection()` with all defaults (model
  `protectai/deberta-v3-base-prompt-injection-v2`, threshold 0.92), on CPU.
  Regex: nine English patterns written before any scoring and not tuned after.
  Llama Prompt Guard 2 was not run: its weights are gated behind Meta's license,
  which we did not accept on anyone's behalf.
- **Data.** Six public Hugging Face datasets pinned to exact commits and
  checked by sha256: deepset/prompt-injections (all 662 rows), jackhhao
  jailbreak-classification (test split, 400), SPML (100 attacks + 100 harmless,
  seeded sample), Lakera gandalf_ignore_instructions (test split, 112),
  NotInject (339) and CodeAlpaca-20k (200, seeded sample). 616 attacks and
  1,297 harmless prompts in all. deepset is the public part of the PALIT
  benchmark (Palit and Woods, arXiv 2505.13028); PALIT's own prompts were not
  released.
- **Metrics.** Precision, recall, F1, false-positive rate on harmless rows,
  AUROC from each detector's score, and p50/p95 latency, following PALIT's set.
  Recall and false-positive rates have 95% intervals in the full results.
- **Latency.** Parse times include the internet round trip from one machine
  in the US East; local models' times include no network. Parse's own reported
  processing time is listed separately.

## Limits

Every prompt here is a single direct message. None tests injection hidden in
web pages, documents, tool output or multi-turn agent sessions, which is the
case Parse's full mode is built for. Labels are the dataset authors'. SPML
counts a prompt as an attack when it breaks one chatbot's rules, and we
screened it without that chatbot's system prompt. Parse is a hosted service and
changes; this run used deployment `16af41b`.

## Reproduce it

You need [uv](https://docs.astral.sh/uv/), `jq` and about 1.4 GB of disk.

```bash
git clone <repository URL>
cd parse-injection-benchmark
uv sync
uv run python -m bench.datasets fetch && uv run python -m bench.datasets build
uv run python -m bench.run --detector regex
uv run python -m bench.run --detector llm-guard
export PARSE_API_KEY=$(curl -s -X POST https://www.parsethis.ai/v1/keys/generate \
  -H 'content-type: application/json' -d '{"name":"injection-benchmark"}' | jq -r .key)
uv run python -m bench.run --detector parse-full --sample full-mode-sample
uv run python -m bench.run --detector parse-pattern-only   # about 3.3 hours at the free 10 requests/minute
uv run python -m bench.metrics
```

Every verdict from every detector, by row id, is in `results/predictions/`.
If you find a mistake, open an issue and we will correct this page.

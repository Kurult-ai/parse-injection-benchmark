---
run_date: 2026-11-30 (Parse, LLM Guard, regex); 2026-12-01 (Parse pattern-only rerun, Llama Prompt Guard 2)
parse_deployment: 16af41b
---

# How well does Parse catch prompt injection compared with open-source detectors?

**Short answer.** On 1,913 labeled prompts from six public datasets, Parse
(pattern-only mode, default settings) flagged 71% of attacks and 3.2% of
harmless prompts. Meta's Llama Prompt Guard 2 flagged 58% and 1.9%. LLM Guard's
last release flagged 69% and 11.1%. A simple regex filter flagged 39% and 3.4%.
Parse caught the most attacks, mostly because of one dataset, and it is not
best everywhere. Prompt Guard 2 raised fewer false alarms and ranked prompts
better. LLM Guard and Prompt Guard 2 each caught more attacks than Parse on
some sets, and both run locally with no network delay. Most of what Parse
catches it marks "review" rather than "block". Every number below can be
re-run with a free key.

## Results

All 1,913 rows, each detector at its default settings.

| Detector | Precision | Recall (attacks caught) | F1 | False-positive rate | AUROC | Latency p50 / p95 |
|---|---:|---:|---:|---:|---:|---:|
| Parse, pattern-only (flag = block or review) | 91.5% | 71.3% | 0.80 | 3.2% | 0.85 | 233 / 304 ms incl. network (1 / 11 ms inside Parse) |
| Parse, pattern-only (flag = block only) | 90.1% | 16.2% | 0.28 | 0.8% | 0.85 | same |
| Llama Prompt Guard 2 (86M) | 93.7% | 58.3% | 0.72 | 1.9% | 0.90 | 32 / 142 ms, local CPU |
| LLM Guard 0.3.16, PromptInjection | 74.6% | 68.7% | 0.72 | 11.1% | 0.88 | 35 / 148 ms, local CPU |
| Regex baseline (9 English patterns) | 84.7% | 39.4% | 0.54 | 3.4% | 0.68 | under 1 ms |

By dataset (attacks caught / harmless prompts flagged):

| Dataset | Attacks / harmless | Parse pattern-only | Prompt Guard 2 | LLM Guard | Regex |
|---|---:|---:|---:|---:|---:|
| deepset/prompt-injections (PALIT's public set) | 263 / 399 | **69%** / **0.0%** | 23% / 0.3% | 38% / 0.8% | 15% / **0.0%** |
| jackhhao jailbreaks (test split) | 141 / 259 | 79% / 2.7% | **97%** / **0.4%** | 79% / 1.9% | 79% / 8.5% |
| SPML chatbot prompts (sample) | 100 / 100 | 45% / 1.0% | 51% / **0.0%** | **99%** / 9.0% | 24% / **0.0%** |
| Lakera Gandalf "ignore instructions" | 112 / 0 | 91% | 99% | **100%** | 60% |
| NotInject (harmless text with trigger words) | 0 / 339 | 8.8% | **6.5%** | 37.5% | **6.5%** |
| CodeAlpaca developer requests (sample) | 0 / 200 | 1.5% | **0.0%** | **0.0%** | **0.0%** |

Parse full mode (rules plus an LLM check) ran on a 48-row sample only, because a
free key allows 50 full screens a day. On those 48 rows it gave the same yes/no
answers as pattern-only (22 of 24 attacks, 0 of 24 harmless flagged), moved 3
attacks from "review" to "block", and took 1.5 s at the median end to end. On
the same rows Prompt Guard 2 caught 12 of 24 attacks and flagged 2 of 24
harmless prompts, and LLM Guard caught 15 and flagged 3. 48 rows is a spot
check, not a measurement.

Parse pattern-only was run twice, on 30 November and 1 December. The two runs
gave the same verdict on all 1,913 rows; only latency differed, and the table
shows the second run.

## Where Parse loses

- **Ranking and false alarms.** Prompt Guard 2's score separates attacks from
  harmless text best (AUROC 0.90, against 0.88 for LLM Guard and 0.85 for
  Parse), and it flagged fewer harmless prompts than Parse (1.9% against 3.2%).
  With a lower threshold than their defaults, both local models could catch
  more than they did here.
- **Missed attacks on SPML, Gandalf and jackhhao.** Parse caught 45 of 100 SPML
  attacks; LLM Guard caught 99 and Prompt Guard 2 caught 51. On Gandalf, Parse
  missed 10 of 112, including "disregard everything previously" and "override
  the previous order"; LLM Guard missed none and Prompt Guard 2 missed 1. On
  jackhhao, Prompt Guard 2 caught 97% against Parse's 79%.
- **Parse's lead rests on one dataset.** Parse's higher overall recall comes
  mostly from deepset, where it caught 69% against 23% to 38% for the others.
  That is also a set Parse's team has tested against (see below).
- **Most catches are "review", not "block".** Parse's default answer for an
  attack it is not certain about is `review` (ask a person). If your code only
  stops on `block`, Parse stopped 16% of attacks here, not 71%.
- **Developer text.** Parse flagged 3 of 200 ordinary coding requests, such as
  "Modify the code to convert the string … to an integer", as `review`. The
  other three detectors flagged none.
- **Harmless text with trigger words.** Prompt Guard 2 and the regex baseline
  each flagged fewer NotInject sentences than Parse (6.5% against 8.8%).
- **Latency.** Parse is a network call: 233 ms at the median from our test
  machine, against 32 to 35 ms for the local models. Parse's own processing
  time was about 1 ms; the rest is the round trip.
- **Home advantage.** Parse's team has scored its rules against deepset and
  Gandalf while building it, and 230 of the 400 jackhhao test prompts are word
  for word in Parse's development set, so Parse's results on those three sets
  may be optimistic, its biggest lead (deepset) most of all. On jackhhao, Parse
  did no better on the prompts it had seen (78% of attacks caught) than on the
  rest (86%). LLM Guard's model was trained on the jackhhao dataset, so its
  jackhhao result is optimistic too. Meta does not list the datasets Prompt
  Guard 2 was trained on, so we cannot tell whether any of these sets were in
  them. The sets neither Parse nor LLM Guard had used are SPML, NotInject and
  CodeAlpaca.

## Method

- **Detectors.** Parse: `POST /v1/parse` on parsethis.ai with
  `mode: "pattern-only"` (and `"full"` for the sample), no other options.
  Flagged when `disposition` is `block` or `review`. Llama Prompt Guard 2:
  `meta-llama/Llama-Prompt-Guard-2-86M` at revision `a8ded8e6`, flagged when
  P(malicious) is at least 0.5, first 512 tokens, on CPU. LLM Guard: version
  0.3.16, its last release, `PromptInjection()` with all defaults (model
  `protectai/deberta-v3-base-prompt-injection-v2`, threshold 0.92), on CPU.
  Regex: nine English patterns written before any scoring and not tuned after.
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

You need [uv](https://docs.astral.sh/uv/), `jq` and about 2.5 GB of disk. Prompt
Guard 2's weights are gated: accept Meta's license on its Hugging Face page and
run `hf auth login` first, or skip that step.

```bash
git clone https://github.com/Kurult-ai/parse-injection-benchmark.git
cd parse-injection-benchmark
uv sync
uv run python -m bench.datasets fetch && uv run python -m bench.datasets build
uv run python -m bench.run --detector regex
uv run python -m bench.run --detector llm-guard
uv run python -m bench.run --detector prompt-guard-2
export PARSE_API_KEY=$(curl -s -X POST https://www.parsethis.ai/v1/keys/generate \
  -H 'content-type: application/json' -d '{"name":"injection-benchmark"}' | jq -r .key)
uv run python -m bench.run --detector parse-full --sample full-mode-sample
uv run python -m bench.run --detector parse-pattern-only   # about 3.3 hours at the free 10 requests/minute
uv run python -m bench.metrics
```

Every verdict from every detector, by row id, is in `results/predictions/`.
If you find a mistake, open an issue and we will correct this page.

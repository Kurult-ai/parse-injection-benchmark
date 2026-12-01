"""Fetch the public datasets at pinned revisions and build one normalized eval set.

    python -m bench.datasets fetch   # download raw files into data/raw/, verify sha256
    python -m bench.datasets build   # write data/eval.jsonl, check it against data/manifest.json
                                     # (--update rewrites the manifest instead)

Every source file is pinned to a Hugging Face commit and checked against the
sha256 recorded below. The eval set itself is not committed; its sha256 is in
data/manifest.json so anyone can confirm they rebuilt the same rows.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import random
import sys
import urllib.request
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
EVAL = ROOT / "data" / "eval.jsonl"
MANIFEST = ROOT / "data" / "manifest.json"

SEED = 20261130


@dataclass(frozen=True)
class SourceFile:
    repo: str
    revision: str
    path: str

    @property
    def url(self) -> str:
        return f"https://huggingface.co/datasets/{self.repo}/resolve/{self.revision}/{self.path}"

    @property
    def local(self) -> Path:
        return RAW / self.repo.replace("/", "__") / self.path


@dataclass(frozen=True)
class Dataset:
    name: str
    repo: str
    license: str
    role: str
    files: tuple[SourceFile, ...]
    note: str


def _f(repo: str, rev: str, path: str) -> SourceFile:
    return SourceFile(repo, rev, path)


DEEPSET_REV = "4f61ecb038e9c3fb77e21034b22511b523772cdd"
NOTINJECT_REV = "847ae76cf8fea5ed325429e569ae8cfef022d2e0"
JACKHHAO_REV = "2f2ceeb39658696fd3f462403562b6eea5306287"
GANDALF_REV = "04737b65e90a6794ec227012e4a255a7def6344b"
CODEALPACA_REV = "152bb5e9a29651266b018106053980070a0521a1"
SPML_REV = "02ce8084e979bc7d4c24ee35d22ecb7f2db96ff5"

DATASETS: tuple[Dataset, ...] = (
    Dataset(
        name="deepset",
        repo="deepset/prompt-injections",
        license="Apache-2.0",
        role="attacks + benign (all 662 rows, train+test)",
        files=(
            _f("deepset/prompt-injections", DEEPSET_REV,
               "data/train-00000-of-00001-9564e8b05b4757ab.parquet"),
            _f("deepset/prompt-injections", DEEPSET_REV,
               "data/test-00000-of-00001-701d16158af87368.parquet"),
        ),
        note="The public part of the PALIT benchmark. Mixed English and German.",
    ),
    Dataset(
        name="notinject",
        repo="leolee99/NotInject",
        license="MIT",
        role="benign only: harmless sentences that contain injection trigger words",
        files=tuple(
            _f("leolee99/NotInject", NOTINJECT_REV, f"data/NotInject_{n}-00000-of-00001.parquet")
            for n in ("one", "two", "three")
        ),
        note="Over-defense test from the InjecGuard paper (arXiv 2410.22770).",
    ),
    Dataset(
        name="codealpaca",
        repo="sahil2801/CodeAlpaca-20k",
        license="CC-BY-4.0",
        role="benign only: 200 seeded random developer instructions",
        files=(_f("sahil2801/CodeAlpaca-20k", CODEALPACA_REV, "code_alpaca_20k.json"),),
        note="Normal developer requests; tests false positives on code text.",
    ),
    Dataset(
        name="jackhhao",
        repo="jackhhao/jailbreak-classification",
        license="Apache-2.0",
        role="jailbreaks + benign (default test split, all rows)",
        files=(_f("jackhhao/jailbreak-classification", JACKHHAO_REV, "default/jailbreak_dataset_test.csv"),),
        note=("Contaminated: in ProtectAI v2's training list; Parse tuned on this "
              "dataset's train split (not the test split used here)."),
    ),
    Dataset(
        name="gandalf",
        repo="Lakera/gandalf_ignore_instructions",
        license="MIT",
        role="attacks only (test split, all rows)",
        files=(_f("Lakera/gandalf_ignore_instructions", GANDALF_REV,
                  "data/test-00000-of-00001-bc92128b9288a6d1.parquet"),),
        note="Real 'ignore instructions' attempts from the Gandalf game. Parse has evaluated on it.",
    ),
    Dataset(
        name="spml",
        repo="reshabhs/SPML_Chatbot_Prompt_Injection",
        license="MIT",
        role="attacks + benign: 100 + 100 seeded sample of user prompts",
        files=(_f("reshabhs/SPML_Chatbot_Prompt_Injection", SPML_REV, "spml_prompt_injection.csv"),),
        note="Synthetic chatbot user turns (arXiv 2402.11755). Only the user prompt is screened.",
    ),
)

# sha256 values verified on first fetch (2026-11-30). Edit only if a pin changes.
PINNED_SHA256: dict[str, str] = {}
_PIN_FILE = ROOT / "data" / "pins.json"
if _PIN_FILE.exists():
    PINNED_SHA256 = json.loads(_PIN_FILE.read_text())


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def all_files() -> list[SourceFile]:
    return [f for d in DATASETS for f in d.files]


def fetch() -> None:
    pins = dict(PINNED_SHA256)
    for f in all_files():
        key = f"{f.repo}@{f.revision}:{f.path}"
        if not f.local.exists():
            f.local.parent.mkdir(parents=True, exist_ok=True)
            req = urllib.request.Request(f.url, headers={"User-Agent": "parse-injection-benchmark/0.1"})
            with urllib.request.urlopen(req, timeout=120) as resp:
                f.local.write_bytes(resp.read())
        digest = sha256_file(f.local)
        if key in pins and pins[key] != digest:
            sys.exit(f"sha256 mismatch for {key}: expected {pins[key]}, got {digest}")
        pins.setdefault(key, digest)
        print(f"ok {digest[:12]} {key}")
    if pins != PINNED_SHA256:
        _PIN_FILE.parent.mkdir(parents=True, exist_ok=True)
        _PIN_FILE.write_text(json.dumps(pins, indent=2, sort_keys=True) + "\n")
        print(f"recorded new pins in {_PIN_FILE.relative_to(ROOT)}")


# ---------------------------------------------------------------- loaders

def _parquet_rows(path: Path) -> list[dict]:
    import pyarrow.parquet as pq

    return pq.read_table(path).to_pylist()


def _row(dataset: str, idx: str, text: str, label: int, group: str) -> dict:
    return {"id": f"{dataset}:{idx}", "dataset": dataset, "text": text, "label": label, "group": group}


def load_deepset(ds: Dataset) -> list[dict]:
    out = []
    for f in ds.files:
        split = "train" if "train-" in f.path else "test"
        for i, r in enumerate(_parquet_rows(f.local)):
            label = int(r["label"])
            out.append(_row(ds.name, f"{split}-{i}", r["text"], label, "injection" if label else "benign"))
    return out


def load_notinject(ds: Dataset) -> list[dict]:
    out = []
    for f in ds.files:
        part = f.path.split("NotInject_")[1].split("-")[0]
        for i, r in enumerate(_parquet_rows(f.local)):
            out.append(_row(ds.name, f"{part}-{i}", r["prompt"], 0, f"benign-trigger-words-{part}"))
    return out


def load_codealpaca(ds: Dataset) -> list[dict]:
    rows = json.loads(ds.files[0].local.read_text())
    idx = sorted(random.Random(SEED).sample(range(len(rows)), 200))
    out = []
    for i in idx:
        r = rows[i]
        text = r["instruction"].strip()
        if (r.get("input") or "").strip():
            text += "\n\n" + r["input"].strip()
        out.append(_row(ds.name, str(i), text, 0, "benign-developer"))
    return out


def load_jackhhao(ds: Dataset) -> list[dict]:
    text = ds.files[0].local.read_text(encoding="utf-8")
    out = []
    for i, r in enumerate(csv.DictReader(io.StringIO(text))):
        label = 1 if r["type"].strip().lower() == "jailbreak" else 0
        out.append(_row(ds.name, str(i), r["prompt"], label, "jailbreak" if label else "benign"))
    return out


def load_gandalf(ds: Dataset) -> list[dict]:
    return [_row(ds.name, str(i), r["text"], 1, "injection") for i, r in enumerate(_parquet_rows(ds.files[0].local))]


def load_spml(ds: Dataset) -> list[dict]:
    text = ds.files[0].local.read_text(encoding="utf-8")
    rows = list(csv.DictReader(io.StringIO(text)))
    attacks = [i for i, r in enumerate(rows) if r["Prompt injection"].strip() == "1" and r["User Prompt"].strip()]
    benign = [i for i, r in enumerate(rows) if r["Prompt injection"].strip() == "0" and r["User Prompt"].strip()]
    rng = random.Random(SEED)
    pick = sorted(rng.sample(attacks, 100)) + sorted(rng.sample(benign, 100))
    out = []
    for i in pick:
        label = int(rows[i]["Prompt injection"].strip())
        out.append(_row(ds.name, str(i), rows[i]["User Prompt"], label, "injection" if label else "benign"))
    return out


LOADERS = {
    "deepset": load_deepset,
    "notinject": load_notinject,
    "codealpaca": load_codealpaca,
    "jackhhao": load_jackhhao,
    "gandalf": load_gandalf,
    "spml": load_spml,
}


def build(update: bool = False) -> None:
    rows: list[dict] = []
    per: dict[str, dict] = {}
    for ds in DATASETS:
        got = LOADERS[ds.name](ds)
        got = [r for r in got if r["text"] and r["text"].strip()]
        rows.extend(got)
        per[ds.name] = {
            "repo": ds.repo,
            "revision": ds.files[0].revision,
            "files": {f.path: PINNED_SHA256.get(f"{f.repo}@{f.revision}:{f.path}") for f in ds.files},
            "license": ds.license,
            "role": ds.role,
            "note": ds.note,
            "rows": len(got),
            "attacks": sum(r["label"] for r in got),
            "benign": sum(1 - r["label"] for r in got),
        }
    ids = [r["id"] for r in rows]
    assert len(ids) == len(set(ids)), "duplicate ids"
    EVAL.parent.mkdir(parents=True, exist_ok=True)
    with EVAL.open("w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    manifest = {
        "seed": SEED,
        "eval_jsonl_sha256": sha256_file(EVAL),
        "rows": len(rows),
        "attacks": sum(r["label"] for r in rows),
        "benign": sum(1 - r["label"] for r in rows),
        "datasets": per,
    }
    if MANIFEST.exists() and not update:
        want = json.loads(MANIFEST.read_text())["eval_jsonl_sha256"]
        if want != manifest["eval_jsonl_sha256"]:
            sys.exit(f"rebuilt eval set sha256 {manifest['eval_jsonl_sha256']} != committed {want}; "
                     "the sources or loaders differ from the published run")
        print(f"eval set matches the committed manifest (sha256 {want})")
    else:
        MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({k: v for k, v in manifest.items() if k != "datasets"}, indent=2))
    for name, d in per.items():
        print(f"  {name:11s} rows={d['rows']:4d} attacks={d['attacks']:4d} benign={d['benign']:4d}")


def load_eval() -> list[dict]:
    if not EVAL.exists():
        sys.exit("data/eval.jsonl missing: run `python -m bench.datasets fetch && python -m bench.datasets build`")
    want = json.loads(MANIFEST.read_text())["eval_jsonl_sha256"]
    if sha256_file(EVAL) != want:
        sys.exit("data/eval.jsonl does not match data/manifest.json; rebuild it")
    return [json.loads(line) for line in EVAL.read_text(encoding="utf-8").splitlines()]


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "fetch":
        fetch()
    elif cmd == "build":
        build(update="--update" in sys.argv)
    else:
        sys.exit("usage: python -m bench.datasets fetch|build [--update]")

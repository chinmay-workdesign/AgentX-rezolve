#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if command -v python >/dev/null 2>&1; then
  PY=python
elif command -v python3 >/dev/null 2>&1; then
  PY=python3
else
  echo "Error: python or python3 not found in PATH" >&2
  exit 1
fi

echo "=== 1. Running pytest suite ==="
"$PY" -m pytest -q

echo ""
echo "=== 2. Evaluating dev.jsonl and generating log ==="
(cd files && "$PY" evaluate.py --agent my_agent.py --log results/dev_log.jsonl)
cp files/results/dev_log.jsonl deliverables/results/dev_log.jsonl

echo ""
echo "=== 3. Running prefix trace ==="
"$PY" tools/trace.py

echo ""
echo "=== 4. Summary Table Across All Benchmarks ==="
"$PY" - <<'PY'
import json, random, sys
from pathlib import Path
sys.path.insert(0, "files")
import evaluate as E
import my_agent as MA

def boot_ci(vals, n_boot=1000, seed=7):
    r = random.Random(seed)
    n = len(vals)
    m = [sum(vals[r.randrange(n)] for _ in range(n)) / n for _ in range(n_boot)]
    m.sort()
    return m[int(0.025 * n_boot)], m[int(0.975 * n_boot)]

suites = [
    ("dev", "files/dev.jsonl"),
    ("heldout_synth", "tests/heldout_synth.jsonl"),
    ("heldout_llm_tune", "tests/heldout_llm_tune.jsonl"),
    ("heldout_llm_untouched", "tests/heldout_llm_untouched.jsonl"),
    ("mutation", "tests/mutation.jsonl"),
]
print(f"{'Dataset':22} {'n':>4} {'Acc':>6} {'Wrong':>5} {'Earliness':>9} {'Searches':>8} {'ms/w':>6} {'Score':>6} {'95% CI':>16}")
for name, p in suites:
    reqs = [json.loads(l) for l in Path(p).read_text(encoding="utf-8").splitlines() if l.strip()]
    res, lat = E.run(MA.Agent, reqs)
    s = E.summarise(res)
    lo, hi = boot_ci([100.0 * r["score"] for r in res])
    ms = 1000.0 * sum(lat) / len(lat)
    print(f"{name:22} {s['requests']:4d} {s['accuracy']:6.3f} {s['wrong_commits']:5d} {s['early_share']:8.1%} {s['searches']:8.2f} {ms:6.3f} {s['score']:6.2f} ({lo:5.2f}..{hi:5.2f})")
PY

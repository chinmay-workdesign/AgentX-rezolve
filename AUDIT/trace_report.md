# Prefix Trace & Error Taxonomy Report

- **Agent**: `files/my_agent.py`
- **Dataset**: `dev.jsonl` (300 requests)
- **Measured**: accuracy `1.000`, wrong commits `0`, earliness `3.8%` (`0.54` words), searches/req `1.49` (wasted `0.49`), **SCORE `41.33`**
- **Oracle Ceiling Score** (commit at `earliest`, 0 wasted): **`49.78`** (`16.3%` earliness)
- **Estimated No-Lookahead Safe Ceiling** (after final slot stabilizes + 1-word guard): **`43.75`**

## 1. Error & Earliness-Loss Taxonomy

| Cause | Requests | Avg Score Pts Lost / Total | 3 Example Requests |
|---|---:|---:|---|
| `policy_too_conservative:pending` | 128 | 4.42 | `dev-0002` (earliest=7/16, commit=15, blocker=hold:pending); `dev-0003` (earliest=9/14, commit=13, blocker=hold:pending); `dev-0007` (earliest=6/11, commit=None, blocker=hold:pending) |
| `policy_too_conservative:tail_hazard` | 28 | 1.32 | `dev-0006` (earliest=9/12, commit=12, blocker=hold:tail_hazard); `dev-0025` (earliest=7/10, commit=10, blocker=hold:tail_hazard); `dev-0030` (earliest=11/14, commit=14, blocker=hold:tail_hazard) |
| `policy_too_conservative:delay` | 85 | 1.28 | `dev-0005` (earliest=16/16, commit=None, blocker=wait:delay_or_budget); `dev-0009` (earliest=9/9, commit=None, blocker=wait:delay_or_budget); `dev-0010` (earliest=13/13, commit=None, blocker=wait:delay_or_budget) |
| `extra_searches` | 138 | 0.98 | `dev-0002` (searches=2 wasted=1); `dev-0004` (searches=2 wasted=1); `dev-0014` (searches=2 wasted=1) |
| `policy_too_conservative:min_slots` | 17 | 0.77 | `dev-0050` (earliest=12/12, commit=None, blocker=wait:below_min_slots); `dev-0056` (earliest=15/15, commit=None, blocker=wait:below_min_slots); `dev-0076` (earliest=4/6, commit=None, blocker=wait:below_min_slots) |
| `other` | 31 | 0.63 | `dev-0001` (earliest=14/18, commit=15, blocker=already_committed); `dev-0004` (earliest=9/15, commit=10, blocker=already_committed); `dev-0008` (earliest=10/14, commit=11, blocker=already_committed) |

## 2. Oracle Gap Analysis

Total gap between Oracle (`49.78`) and measured score (`41.33`) = **`8.44` points**:

| Dominant Blocker After `earliest` | Requests | Share |
|---|---:|---:|
| `hold:pending` | 128 | 44.3% |
| `wait:delay_or_budget` | 85 | 29.4% |
| `already_committed` | 31 | 10.7% |
| `hold:tail_hazard` | 28 | 9.7% |
| `wait:below_min_slots` | 17 | 5.9% |

### Interpretation
- **Trailing-correction asymmetry**: Under `-1.0` wrong-commit penalty (`2.5x` the `+0.4` accuracy reward), committing at `earliest` without waiting 1 word causes 14–17 wrong commits on `dev.jsonl`, losing more points than the earliness gained.
- **Avoidable parser/policy conservatism**: The gap between our no-lookahead estimate (`43.75`) and actual (`41.33`) is **`2.42` points**, driven primarily by `MIN_SLOTS=4` blocking 3-slot requests, `pending` holding on finished trailing phrases, and `tail_hazard` holding on post-constraint closers.
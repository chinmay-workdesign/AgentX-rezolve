# Prefix Trace & Error Taxonomy Report

- **Agent**: `X:\Proj\Techfest\files\my_agent.py`
- **Dataset**: `dev.jsonl` (300 requests)
- **Measured**: accuracy `1.000`, wrong commits `0`, earliness `7.4%` (`1.03` words), searches/req `1.05` (wasted `0.05`), **SCORE `44.33`**
- **Oracle Ceiling Score** (commit at `earliest`, 0 wasted): **`49.78`** (`16.3%` earliness)
- **Estimated No-Lookahead Safe Ceiling** (after final slot stabilizes + 1-word guard): **`44.63`**

## 1. Error & Earliness-Loss Taxonomy

| Cause | Requests | Avg Score Pts Lost / Total | 3 Example Requests |
|---|---:|---:|---|
| `policy_too_conservative:pending` | 43 | 1.65 | `dev-0007` (earliest=6/11, commit=None, blocker=hold:pending); `dev-0018` (earliest=8/9, commit=None, blocker=hold:pending); `dev-0024` (earliest=7/9, commit=9, blocker=hold:pending) |
| `other` | 91 | 1.63 | `dev-0001` (earliest=14/18, commit=15, blocker=already_committed); `dev-0004` (earliest=9/15, commit=10, blocker=already_committed); `dev-0006` (earliest=9/12, commit=10, blocker=already_committed) |
| `policy_too_conservative:delay` | 117 | 1.35 | `dev-0003` (earliest=9/14, commit=12, blocker=wait:delay_or_budget); `dev-0005` (earliest=16/16, commit=None, blocker=wait:delay_or_budget); `dev-0009` (earliest=9/9, commit=None, blocker=wait:delay_or_budget) |
| `policy_too_conservative:min_slots` | 14 | 0.54 | `dev-0044` (earliest=12/12, commit=None, blocker=wait:below_min_slots); `dev-0076` (earliest=4/6, commit=None, blocker=wait:below_min_slots); `dev-0091` (earliest=4/6, commit=None, blocker=wait:below_min_slots) |
| `policy_too_conservative:tail_hazard` | 18 | 0.29 | `dev-0002` (earliest=7/16, commit=15, blocker=hold:tail_hazard); `dev-0067` (earliest=12/14, commit=13, blocker=hold:tail_hazard); `dev-0068` (earliest=11/12, commit=12, blocker=hold:tail_hazard) |
| `extra_searches` | 14 | 0.09 | `dev-0064` (searches=2 wasted=1); `dev-0079` (searches=2 wasted=1); `dev-0094` (searches=2 wasted=1) |

## 2. Oracle Gap Analysis

Total gap between Oracle (`49.78`) and measured score (`44.33`) = **`5.45` points**:

| Dominant Blocker After `earliest` | Requests | Share |
|---|---:|---:|
| `wait:delay_or_budget` | 117 | 41.3% |
| `already_committed` | 91 | 32.2% |
| `hold:pending` | 43 | 15.2% |
| `hold:tail_hazard` | 18 | 6.4% |
| `wait:below_min_slots` | 14 | 4.9% |

### Interpretation
- **Trailing-correction asymmetry**: Under `-1.0` wrong-commit penalty (`2.5x` the `+0.4` accuracy reward), committing at `earliest` without waiting 1 word causes 14–17 wrong commits on `dev.jsonl`, losing more points than the earliness gained.
- **Avoidable parser/policy conservatism**: The gap between our no-lookahead estimate (`44.63`) and actual (`44.33`) is **`0.30` points**, driven primarily by `MIN_SLOTS=4` blocking 3-slot requests, `pending` holding on finished trailing phrases, and `tail_hazard` holding on post-constraint closers.
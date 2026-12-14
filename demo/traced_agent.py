"""Read-only execution tracer wrapping `files/my_agent.Agent` and `files/evaluate.BaselineAgent`.

Never modifies `files/*` agent behavior or search budget accounting. Uses a proxy
`TracedTools` wrapper to record every real counted search and pairs each word
step with parser explanations from `demo.explain`.
"""
from pathlib import Path
import sys
import time
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parent.parent
FILES_DIR = ROOT / "files"
if str(FILES_DIR) not in sys.path:
    sys.path.insert(0, str(FILES_DIR))

import agent_core as AC  # noqa: E402
import evaluate as E  # noqa: E402
import my_agent as MA  # noqa: E402
import search as S  # noqa: E402

from demo.explain import explain_prefix  # noqa: E402

_CATALOGUE_CACHE: Optional[List[Dict[str, Any]]] = None


def get_catalogue() -> List[Dict[str, Any]]:
    global _CATALOGUE_CACHE
    if _CATALOGUE_CACHE is None:
        _CATALOGUE_CACHE = S.load_catalogue()
    return _CATALOGUE_CACHE


def matching_catalogue_indices(filters: Optional[Dict[str, Any]], rows: Optional[List[Dict[str, Any]]] = None) -> List[int]:
    """Return sorted 0-based catalogue row indices matching `filters` (zero search cost)."""
    cat = rows if rows is not None else get_catalogue()
    f = {k: v for k, v in (filters or {}).items() if v is not None}
    want = {k: str(f[k]).lower() for k in S.FILTER_FIELDS if k in f}
    max_p = f.get("max_price")
    min_p = f.get("min_price")
    indices: List[int] = []
    for idx, p in enumerate(cat):
        if any(p[k].lower() != v for k, v in want.items()):
            continue
        if max_p is not None and p["price"] > max_p:
            continue
        if min_p is not None and p["price"] < min_p:
            continue
        indices.append(idx)
    return indices


class TracedTools:
    """Drop-in replacement for `evaluate.Tools` capturing real search calls & timings."""

    def __init__(self, catalogue: Optional[List[Dict[str, Any]]] = None):
        self.searches = 0
        self.calls: List[Dict[str, Any]] = []
        self._catalogue = catalogue if catalogue is not None else get_catalogue()
        self._phase = "observe"
        self._word_idx = 0

    def search(self, query: str = "", filters: Optional[Dict[str, Any]] = None, k: int = 10):
        t0 = time.perf_counter_ns()
        hits = S.search(query, filters, k)
        elapsed_us = round((time.perf_counter_ns() - t0) / 1000, 1)
        self.searches += 1
        total_matching = len(matching_catalogue_indices(filters, self._catalogue))
        self.calls.append(
            {
                "call_id": len(self.calls) + 1,
                "word_idx": self._word_idx,
                "phase": self._phase,
                "query": query,
                "filters": dict(filters or {}),
                "k": k,
                "hits_count": len(hits),
                "total_matching": total_matching,
                "top_hits": [
                    {
                        "product_id": h["product_id"],
                        "title": h["title"],
                        "brand": h["brand"],
                        "category": h["category"],
                        "colour": h["colour"],
                        "size": h["size"],
                        "price": h["price"],
                    }
                    for h in hits[:3]
                ],
                "cached": False,
                "ms": round(elapsed_us / 1000, 3),
                "us": elapsed_us,
            }
        )
        return hits

    def record_search(self, n: int = 1):
        self.searches += n


def _product_card(p: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "product_id": p["product_id"],
        "title": p["title"],
        "brand": p["brand"],
        "category": p["category"],
        "colour": p["colour"],
        "size": p["size"],
        "price": p["price"],
        "description": p.get("description", ""),
    }


def _plain_reasoning(
    word: str,
    word_idx: int,
    slots: Dict[str, Any],
    prev_slots: Dict[str, Any],
    meta: Dict[str, Any],
    candidate_count: int,
    commit_now: Optional[str],
    committed_before: Optional[str],
    gates: List[Dict[str, Any]],
    new_calls: List[Dict[str, Any]],
    cache_hit: bool,
    budget_blocked: bool,
    delay: int,
    uniq_at: Optional[int],
    min_slots: int,
) -> str:
    changes = []
    for k, v in slots.items():
        if k not in prev_slots:
            label = "budget" if k == "max_price" else ("min price" if k == "min_price" else k)
            disp = f"₹{v}" if "price" in k else str(v)
            changes.append(f"added {label} ({disp})")
        elif prev_slots[k] != v:
            label = "budget" if k == "max_price" else ("min price" if k == "min_price" else k)
            disp_old = f"₹{prev_slots[k]}" if "price" in k else str(prev_slots[k])
            disp_new = f"₹{v}" if "price" in k else str(v)
            changes.append(f"updated {label} from {disp_old} to {disp_new}")
    for k in prev_slots:
        if k not in slots:
            label = "budget" if k == "max_price" else k
            changes.append(f"cleared {label}")

    head = f"Word {word_idx} (“{word}”) " + (", ".join(changes) if changes else "kept existing filters")
    if commit_now:
        return f"{head}. Narrowed to 1 product and passed every safety check — committed to {commit_now}."
    if committed_before:
        if new_calls:
            return f"{head}. Already committed to {committed_before}; checked the new constraint against it."
        return f"{head}. Choice {committed_before} stays locked."

    if meta["open_corr"]:
        return f"{head}. Shopper started correcting an earlier detail — pausing commits until the new value arrives."
    if meta["pending"]:
        return f"{head}. This phrase looks incomplete — waiting for the next word before narrowing further."
    if meta["low_confidence"]:
        return f"{head}. Unclear or conflicting wording detected — holding back to avoid a wrong commit."
    if len(slots) < min_slots:
        return f"{head}. {len(slots)} of {min_slots} required filters filled so far ({candidate_count} items match); skipping search to save budget."

    search_note = ""
    if new_calls:
        search_note = f" Checked catalogue ({candidate_count} matching items)."
    elif cache_hit:
        search_note = f" Answered from an earlier search result, no new search ({candidate_count} matching items)."
    elif budget_blocked:
        search_note = " Search budget reached during streaming; waiting for sentence end."

    if meta["tail_hazard"] and not MA.is_confirming_word(word) and candidate_count == 1:
        return f"{head}.{search_note} Only 1 match left, but this word often starts a late correction — waiting one more word."
    if candidate_count == 1 and uniq_at is not None and (word_idx - uniq_at) < delay:
        wait_rem = delay - (word_idx - uniq_at)
        return f"{head}.{search_note} Narrowed to 1 product — holding {wait_rem} more clean word(s) to confirm."
    if candidate_count == 0:
        return f"{head}.{search_note} Zero catalogue items match every filter together; will relax constraints cleanly at the end if needed."
    return f"{head}.{search_note} {candidate_count} items still fit these filters."


def run_baseline(text_or_words: Any) -> Dict[str, Any]:
    """Run the frozen `evaluate.BaselineAgent` on the same words for side-by-side comparison."""
    words = text_or_words if isinstance(text_or_words, list) else [w for w in str(text_or_words).strip().split() if w]
    cat = get_catalogue()
    tools = TracedTools(cat)
    agent = E.BaselineAgent(tools)
    agent.start("demo-baseline")

    t0 = time.perf_counter_ns()
    for idx, w in enumerate(words, 1):
        tools._word_idx = idx
        tools._phase = "observe"
        agent.observe(w)
    tools._phase = "finish"
    tools._word_idx = len(words)
    final_pid = agent.finish()
    total_ms = round((time.perf_counter_ns() - t0) / 1_000_000, 3)

    final_product = next((_product_card(p) for p in cat if p["product_id"] == final_pid), None)
    return {
        "agent": "BaselineAgent",
        "total_words": len(words),
        "committed_word_index": None,
        "committed_pid": None,
        "final_pid": final_pid,
        "final_product": final_product,
        "early_words": 0,
        "searches": tools.searches,
        "wasted": max(0, tools.searches - 1),
        "total_ms": total_ms,
        "search_calls": tools.calls,
        "filters": tools.calls[0]["filters"] if tools.calls else {},
    }


def run_traced_request(
    text: str,
    delay: int = 1,
    min_slots: int = 4,
    max_wasted_searches: int = 4,
    use_semantic_fallback: bool = False,
    include_baseline: bool = False,
) -> Dict[str, Any]:
    """Trace `my_agent.Agent` word-by-word plus `finish()`, returning rich animation frames."""
    words = [w for w in text.strip().split() if w]
    cat = get_catalogue()
    if not words:
        return {
            "words": [],
            "frames": [],
            "catalogue_total": len(cat),
            "committed_word_index": None,
            "committed_pid": None,
            "final_pid": None,
            "final_product": None,
            "early_words": 0,
            "total_words": 0,
            "searches": 0,
            "wasted": 0,
            "search_calls": [],
            "finish_trace": {"used_cached_unique": False, "relax_steps": [], "final_pid": None},
            "baseline": run_baseline([]) if include_baseline else None,
        }

    tools = TracedTools(cat)
    agent = MA.Agent(
        tools,
        delay=max(0, min(3, delay)),
        min_slots=max(1, min(5, min_slots)),
        max_wasted_searches=max(0, min(10, max_wasted_searches)),
        use_semantic_fallback=use_semantic_fallback,
    )
    agent.start("demo-trace")

    frames: List[Dict[str, Any]] = []
    prev_slots: Dict[str, Any] = {}
    committed_idx: Optional[int] = None
    committed_pid: Optional[str] = None

    for idx, word in enumerate(words, 1):
        tools._word_idx = idx
        tools._phase = "observe"
        calls_before = len(tools.calls)
        was_committed_before = agent.committed is not None

        # Pre-measure sub-stages strictly read-only for microsecond waterfall breakdown
        t_pre0 = time.perf_counter_ns()
        AC._preprocess(words[:idx])
        pre_us = round((time.perf_counter_ns() - t_pre0) / 1000, 1)

        t_obs0 = time.perf_counter_ns()
        out = agent.observe(word)
        obs_us = round((time.perf_counter_ns() - t_obs0) / 1000, 1)

        t_exp0 = time.perf_counter_ns()
        exp = explain_prefix(words[:idx], use_semantic_fallback=use_semantic_fallback)
        exp_us = round((time.perf_counter_ns() - t_exp0) / 1000, 1)

        slots, meta = agent.last_trace if agent.last_trace else (out.get("filters", {}), {})
        # Unrecognised words that turn out to be the product's model name do not block a commit.
        low_conf_block = bool(meta.get("low_confidence")) and not agent.model_words_ok
        new_calls = tools.calls[calls_before:]
        search_us = round(sum(c["us"] for c in new_calls), 1)
        parse_est_us = round(max(1.0, obs_us - search_us), 1)

        # Match candidate count strictly from catalogue without consuming search budget
        match_indices = matching_catalogue_indices(slots, cat)
        candidate_count = len(match_indices)
        cat_counts: Dict[str, int] = {}
        for m_i in match_indices:
            c_name = cat[m_i]["category"]
            cat_counts[c_name] = cat_counts.get(c_name, 0) + 1

        slots_key = tuple(sorted(slots.items()))
        cache_hit = bool(
            not new_calls
            and not (meta["pending"] or meta["open_corr"] or low_conf_block)
            and not was_committed_before
            and len(slots) >= agent.slots_needed
            and slots_key in agent.cache
        )
        budget_blocked = bool(
            not new_calls
            and not cache_hit
            and not (meta["pending"] or meta["open_corr"] or low_conf_block)
            and not was_committed_before
            and len(slots) >= agent.slots_needed
            and agent.searches_used >= agent.max_wasted_searches
        )

        commit_now = out.get("commit") if isinstance(out, dict) else None
        if commit_now and committed_idx is None:
            committed_idx = idx
            committed_pid = commit_now

        # Purpose/recipient words ("for my brother") are not correction markers: the gate lets them confirm.
        tail_hold = meta["tail_hazard"] and not MA.is_confirming_word(word)
        unique_hit_ok = candidate_count == 1
        hold_elapsed = (idx - agent.uniq_at) if agent.uniq_at is not None else 0
        delay_ok = (not tail_hold) and (agent.uniq_at is not None) and (hold_elapsed >= agent.delay)
        hard_blocked = meta["pending"] or meta["open_corr"] or low_conf_block

        gates = [
            {
                "id": "no_pending",
                "label": "Thought complete",
                "passed": not meta["pending"],
                "detail": "Waiting for the next word to finish this phrase" if meta["pending"] else "Phrase looks complete",
            },
            {
                "id": "no_open_corr",
                "label": "No open correction",
                "passed": not meta["open_corr"],
                "detail": "Correction started — waiting for replacement value" if meta["open_corr"] else "No unfinished edit",
            },
            {
                "id": "no_low_confidence",
                "label": "Wording clear",
                "passed": not low_conf_block,
                "detail": (
                    "Unclear or conflicting terms spotted"
                    if low_conf_block
                    else ("Extra words match the product's model name" if agent.model_words_ok else "Words understood clearly")
                ),
            },
            {
                "id": "min_slots",
                "label": f"At least {agent.slots_needed} filters",
                "passed": len(slots) >= agent.slots_needed,
                "detail": f"{len(slots)} of {agent.slots_needed} filters extracted",
            },
            {
                "id": "unique_hit",
                "label": "Narrowed to 1 item",
                "passed": unique_hit_ok,
                "detail": (
                    "Exact 1 product matches"
                    if candidate_count == 1
                    else (f"{candidate_count} items still match" if candidate_count > 1 else "0 items match all constraints")
                ),
            },
            {
                "id": "hazard_delay_survived",
                "label": "Tail-pause clear",
                "passed": delay_ok if (not hard_blocked and len(slots) >= agent.slots_needed and unique_hit_ok) else False,
                "detail": (
                    "Tail word may lead into a late edit — holding"
                    if tail_hold
                    else (
                        f"Delay hold passed ({hold_elapsed}/{agent.delay})"
                        if delay_ok
                        else (f"Holding {hold_elapsed}/{agent.delay} extra word(s)" if unique_hit_ok else "Needs unique match first")
                    )
                ),
            },
            {
                "id": "ready_to_lock",
                "label": "Unlocked & safe",
                "passed": True if commit_now else (not was_committed_before and not hard_blocked and len(slots) >= agent.slots_needed and unique_hit_ok and delay_ok),
                "detail": (
                    f"Already locked {agent.committed}"
                    if was_committed_before
                    else ("Ready to commit" if commit_now else "Waiting on upstream gates")
                ),
            },
        ]

        if commit_now:
            decision = "commit"
        elif was_committed_before:
            decision = "committed"
        elif hard_blocked or tail_hold or (unique_hit_ok and not delay_ok):
            decision = "hold"
        elif budget_blocked:
            decision = "blocked"
        else:
            decision = "wait"

        reasoning = _plain_reasoning(
            word=word,
            word_idx=idx,
            slots=slots,
            prev_slots=prev_slots,
            meta=dict(meta, low_confidence=low_conf_block),
            candidate_count=candidate_count,
            commit_now=commit_now,
            committed_before=agent.committed if was_committed_before else None,
            gates=gates,
            new_calls=new_calls,
            cache_hit=cache_hit,
            budget_blocked=budget_blocked,
            delay=agent.delay,
            uniq_at=agent.uniq_at,
            min_slots=agent.slots_needed,
        )

        frames.append(
            {
                "index": idx,
                "word": word,
                "prefix": " ".join(words[:idx]),
                "slots": dict(slots),
                "confidence": meta["confidence"],
                "decision": decision,
                "commit": commit_now,
                "committed_pid_so_far": agent.committed,
                "timing_us": {
                    "preprocess": pre_us,
                    "parse": parse_est_us,
                    "search": search_us,
                    "observe_total": obs_us,
                    "explain": exp_us,
                },
                "gates": gates,
                "candidate_count": candidate_count,
                "matching_indices": match_indices,
                "category_counts": cat_counts,
                "search_calls": new_calls,
                "cache_hit": cache_hit,
                "budget_blocked": budget_blocked,
                "searches_so_far": tools.searches,
                "flags": {
                    "pending": meta["pending"],
                    "open_corr": meta["open_corr"],
                    "tail_hazard": tail_hold,
                    "low_confidence": low_conf_block,
                    "ambiguous": meta["ambiguous"],
                },
                "unknown_tokens": meta["unknown_tokens"],
                "word_step": exp["word_steps"][-1] if exp["word_steps"] else None,
                "tokens": exp["tokens"],
                "events": exp["events"],
                "numbers": exp["numbers"],
                "reasoning": reasoning,
            }
        )
        prev_slots = dict(slots)

    # Final finish() call
    tools._phase = "finish"
    tools._word_idx = len(words)
    finish_calls_before = len(tools.calls)
    t_fin0 = time.perf_counter_ns()
    final_pid = agent.finish() or committed_pid
    finish_us = round((time.perf_counter_ns() - t_fin0) / 1000, 1)
    finish_calls = tools.calls[finish_calls_before:]

    final_product = next((_product_card(p) for p in cat if p["product_id"] == final_pid), None)
    early_words = (len(words) - committed_idx) if (committed_idx and final_pid == committed_pid) else 0

    return {
        "words": words,
        "frames": frames,
        "catalogue_total": len(cat),
        "committed_word_index": committed_idx,
        "committed_pid": committed_pid,
        "final_pid": final_pid,
        "final_product": final_product,
        "early_words": early_words,
        "total_words": len(words),
        "searches": tools.searches,
        "wasted": max(0, tools.searches - 1),
        "would_be_contradictions": agent.would_be_contradictions,
        "search_calls": tools.calls,
        "finish_trace": {
            "finish_us": finish_us,
            "used_cached_unique": len(finish_calls) == 0 and final_pid is not None,
            "finish_calls": finish_calls,
            "final_pid": final_pid,
        },
        "baseline": run_baseline(words) if include_baseline else None,
        "config": {
            "delay": agent.delay,
            "min_slots": agent.min_slots,
            "max_wasted_searches": agent.max_wasted_searches,
            "use_semantic_fallback": agent.use_semantic_fallback,
        },
    }

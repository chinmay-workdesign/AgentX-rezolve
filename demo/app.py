"""FastAPI streaming demo server for AgentX Challenge 1 (Anticipatory Commerce).

Run with:
    python demo/app.py
or:
    python -m uvicorn demo.app:app --host 127.0.0.1 --port 8000
"""
import json
import os
from pathlib import Path
import random
import re
import sys
import threading
import time
from typing import Any, Dict, List, Optional
import uuid

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field, field_validator
from starlette.middleware.trustedhost import TrustedHostMiddleware

ROOT = Path(__file__).resolve().parent.parent
FILES_DIR = ROOT / "files"
for _p in (str(ROOT), str(FILES_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import agent_core  # noqa: E402
import evaluate as E  # noqa: E402
import my_agent as MA  # noqa: E402
import search as S  # noqa: E402
from demo.traced_agent import get_catalogue, run_baseline, run_traced_request  # noqa: E402

STATIC_HTML = Path(__file__).with_name("static") / "index.html"

# --- Abuse limits: parse() re-reads every prefix (O(n^2)), so request size must be bounded ---
MAX_TEXT_CHARS = 2000
MAX_WORDS = 200
MAX_FUNNEL_STEPS = 500
MAX_EVAL_JOBS_KEPT = 20


def _env_flag(name: str) -> bool:
    return os.environ.get(name, "0").lower() in ("1", "true", "yes")


app = FastAPI(title="AgentX Anticipatory Commerce Demo")

# DNS-rebinding guard: only answer to local Host headers unless extra hosts are opted in
# (e.g. SHELFWARD_ALLOWED_HOSTS="192.168.1.20,demo.local" for a LAN demo).
_ALLOWED_HOSTS = ["127.0.0.1", "localhost", "testserver"] + [
    h.strip() for h in os.environ.get("SHELFWARD_ALLOWED_HOSTS", "").split(",") if h.strip()
]
app.add_middleware(TrustedHostMiddleware, allowed_hosts=_ALLOWED_HOSTS)


def _check_word_cap(text: str) -> str:
    if len(text.split()) > MAX_WORDS:
        raise ValueError(f"request too long: at most {MAX_WORDS} words")
    return text


def _require_semantic_allowed(flag: bool) -> None:
    """The semantic fallback writes a disk cache (and may call remote APIs); never let clients toggle it freely."""
    if flag and not _env_flag("SHELFWARD_DEMO_ALLOW_SEMANTIC"):
        raise HTTPException(
            status_code=403,
            detail="use_semantic_fallback is disabled on this server (set SHELFWARD_DEMO_ALLOW_SEMANTIC=1 to enable).",
        )


class StreamRequest(BaseModel):
    text: str = Field(..., max_length=MAX_TEXT_CHARS)
    delay: int = 1
    min_slots: int = 4
    max_wasted_searches: int = 4
    use_semantic_fallback: bool = False

    @field_validator("text")
    @classmethod
    def check_word_cap(cls, v: str) -> str:
        return _check_word_cap(v)


@app.get("/", response_class=HTMLResponse)
def index():
    return STATIC_HTML.read_text(encoding="utf-8")


@app.post("/api/simulate")
def simulate(req: StreamRequest):
    """Run the real Agent word-by-word over `req.text` and return full step trace."""
    _require_semantic_allowed(req.use_semantic_fallback)
    words: List[str] = [w for w in req.text.strip().split() if w]
    if not words:
        return {
            "words": [],
            "steps": [],
            "final_product": None,
            "committed_word_index": None,
            "early_words": 0,
            "searches": 0,
            "wasted": 0,
        }

    tools = E.Tools()
    agent = MA.Agent(
        tools,
        delay=max(0, min(3, req.delay)),
        min_slots=max(1, min(5, req.min_slots)),
        max_wasted_searches=max(0, min(10, req.max_wasted_searches)),
        use_semantic_fallback=req.use_semantic_fallback,
    )
    agent.start("demo-live")

    steps = []
    committed_idx: Optional[int] = None
    committed_pid: Optional[str] = None

    for idx, word in enumerate(words, 1):
        t0 = time.perf_counter()
        out = agent.observe(word)
        latency_ms = round((time.perf_counter() - t0) * 1000, 3)
        _, meta = agent_core.parse(words[:idx], use_semantic_fallback=req.use_semantic_fallback)
        commit_now = out.get("commit") if isinstance(out, dict) else None
        if commit_now and committed_idx is None:
            committed_idx = idx
            committed_pid = commit_now
        steps.append(
            {
                "index": idx,
                "word": word,
                "filters": out.get("filters", {}) if isinstance(out, dict) else {},
                "confidence": out.get("confidence", 0.0) if isinstance(out, dict) else 0.0,
                "commit": commit_now,
                "searches_so_far": tools.searches,
                "latency_ms": latency_ms,
                "flags": {
                    "pending": meta["pending"],
                    "open_corr": meta["open_corr"],
                    "tail_hazard": meta["tail_hazard"] and not MA.is_confirming_word(word),
                    "low_confidence": meta["low_confidence"] and not agent.model_words_ok,
                },
                "unknown_tokens": meta["unknown_tokens"],
            }
        )

    final_pid = agent.finish() or committed_pid
    final_product = None
    if final_pid:
        # Look up product metadata for display card only (after agent decision is complete)
        final_product = next((dict(p) for p in _get_catalogue_rows() if p["product_id"] == final_pid), None)

    early_words = (len(words) - committed_idx) if (committed_idx and final_pid == committed_pid) else 0
    return {
        "words": words,
        "steps": steps,
        "committed_word_index": committed_idx,
        "committed_pid": committed_pid,
        "final_pid": final_pid,
        "final_product": final_product,
        "early_words": early_words,
        "total_words": len(words),
        "searches": tools.searches,
        "wasted": max(0, tools.searches - 1),
    }


_CATALOGUE_ROWS = None


def _get_catalogue_rows():
    global _CATALOGUE_ROWS
    if _CATALOGUE_ROWS is None:
        _CATALOGUE_ROWS = S.load_catalogue()
    return _CATALOGUE_ROWS


class FunnelRequest(BaseModel):
    filter_steps: List[Dict[str, Any]] = Field(..., max_length=MAX_FUNNEL_STEPS)


def _price_bound(filters: Dict[str, Any], key: str) -> Optional[float]:
    v = filters.get(key)
    if v is None:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        raise HTTPException(status_code=422, detail=f"{key} must be numeric")


@app.post("/api/funnel")
def candidate_funnel(req: FunnelRequest):
    """Demo-only visualization endpoint counting matching catalogue rows per step."""
    rows = _get_catalogue_rows()
    counts = []
    for filters in req.filter_steps:
        want = {
            k: str(filters[k]).lower()
            for k in S.FILTER_FIELDS
            if filters.get(k) is not None
        }
        max_price = _price_bound(filters, "max_price")
        min_price = _price_bound(filters, "min_price")
        cnt = 0
        for p in rows:
            if any(p[k].lower() != v for k, v in want.items()):
                continue
            if max_price is not None and p["price"] > max_price:
                continue
            if min_price is not None and p["price"] < min_price:
                continue
            cnt += 1
        counts.append(cnt)
    return {"total": len(rows), "counts": counts}


@app.get("/api/benchmark")
def benchmark_summary():
    """Load real dev_log.jsonl metrics if available (never hardcoded)."""
    candidates = [
        ROOT / "files" / "results" / "dev_log.jsonl",
        ROOT / "deliverables" / "results" / "dev_log.jsonl",
    ]
    log_path = next((p for p in candidates if p.exists()), None)
    if log_path is None:
        return {"available": False}
    rows = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not rows:
        return {"available": False}
    summary = E.summarise(rows)
    fa = E.filter_accuracy(rows)
    by_tag = []
    tags = sorted({t for r in rows for t in r.get("tags", [])}) + ["plain"]
    for tag in tags:
        subset = [r for r in rows if (tag in r.get("tags", [])) or (tag == "plain" and not r.get("tags"))]
        if subset:
            s = E.summarise(subset)
            by_tag.append({"tag": tag, **s})
    return {
        "available": True,
        "source": str(log_path.name),
        "summary": summary,
        "by_tag": by_tag,
        "filter_accuracy": fa[1] if fa else None,
    }


# ---------------------------------------------------------------------------
# Additive "Under the hood" read-only trace & catalogue inspection endpoints
# ---------------------------------------------------------------------------


class TraceRequest(StreamRequest):
    include_baseline: bool = True


class BaselineRequest(BaseModel):
    text: str = Field(..., max_length=MAX_TEXT_CHARS)

    @field_validator("text")
    @classmethod
    def check_word_cap(cls, v: str) -> str:
        return _check_word_cap(v)


@app.post("/api/trace")
def trace_stream(req: TraceRequest):
    """Run the real Agent + read-only tracer word-by-word and return rich inspection frames."""
    _require_semantic_allowed(req.use_semantic_fallback)
    return run_traced_request(
        text=req.text,
        delay=req.delay,
        min_slots=req.min_slots,
        max_wasted_searches=req.max_wasted_searches,
        use_semantic_fallback=req.use_semantic_fallback,
        include_baseline=req.include_baseline,
    )


@app.post("/api/baseline")
def baseline_run(req: BaselineRequest):
    """Run frozen BaselineAgent over the same input for side-by-side comparison."""
    return run_baseline(req.text)


_DEV_REQUESTS_CACHE: Optional[List[Dict[str, Any]]] = None


@app.get("/api/dev_requests")
def dev_requests():
    """Return all dev.jsonl cases for Dev Replay + optional Evaluation Overlay."""
    global _DEV_REQUESTS_CACHE
    if _DEV_REQUESTS_CACHE is None:
        dev_path = FILES_DIR / "dev.jsonl"
        rows = [json.loads(line) for line in dev_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        _DEV_REQUESTS_CACHE = [
            {
                "id": r["id"],
                "text": r["text"],
                "words": r["words"],
                "filters": r.get("filters", {}),
                "target": r.get("target"),
                "earliest": r.get("earliest"),
                "tags": r.get("tags", []),
            }
            for r in rows
        ]
    return {"total": len(_DEV_REQUESTS_CACHE), "requests": _DEV_REQUESTS_CACHE}


@app.get("/api/catalogue_summary")
def catalogue_summary():
    """Return the 1,074 catalogue rows indexed for the 16-category Shelf Field."""
    cat = get_catalogue()
    categories: Dict[str, Dict[str, Any]] = {}
    items = []
    for idx, p in enumerate(cat):
        cname = p["category"]
        if cname not in categories:
            categories[cname] = {"category": cname, "count": 0, "min_price": p["price"], "max_price": p["price"]}
        c = categories[cname]
        c["count"] += 1
        c["min_price"] = min(c["min_price"], p["price"])
        c["max_price"] = max(c["max_price"], p["price"])
        items.append(
            {
                "idx": idx,
                "id": p["product_id"],
                "title": p["title"],
                "category": cname,
                "colour": p["colour"],
                "brand": p["brand"],
                "size": p["size"],
                "price": p["price"],
            }
        )
    ordered_cats = sorted(categories.values(), key=lambda x: (-x["count"], x["category"]))
    return {"total": len(cat), "categories": ordered_cats, "items": items}


# ---------------------------------------------------------------------------
# Robustness Lab mutations & Live Evaluation Runner
# ---------------------------------------------------------------------------


class MutateRequest(BaseModel):
    text: str = Field(..., max_length=MAX_TEXT_CHARS)
    mutation: str = Field("typo", max_length=40)


_MUTATE_SYNONYMS = {
    "sneakers": "trainers",
    "running shoes": "jogging kicks",
    "sandals": "flip flops",
    "t-shirts": "tee",
    "t-shirt": "tee",
    "hoodie": "pullover",
    "jacket": "windbreaker",
    "jeans": "denims",
    "backpacks": "rucksack",
    "backpack": "rucksack",
    "kurta": "kurti",
    "navy": "dark blue",
    "maroon": "burgundy",
    "grey": "charcoal",
    "white": "off-white",
    "black": "jet black",
}


@app.post("/api/mutate")
def mutate_request_text(req: MutateRequest):
    """Apply a realistic label-preserving perturbation for Robustness Lab stress-testing."""
    text = req.text.strip()
    kind = req.mutation
    if not text:
        return {"original": text, "mutated": text, "mutation": kind, "description": "Empty input unchanged."}

    words = text.split()
    mutated = text
    desc = ""

    if kind == "typo":
        done = False
        out_words = []
        for w in words:
            m = re.match(r"^([A-Za-z]{5,})([^A-Za-z]*)$", w)
            if m and not done and w.lower() not in ("under", "within", "below", "between", "hundred", "thousand", "casual", "forty", "fifty", "please"):
                core, tail = m.group(1), m.group(2)
                idx = max(1, len(core) // 2)
                # Swap two middle characters cleanly
                swapped = core[:idx - 1] + core[idx] + core[idx - 1] + core[idx + 1:]
                out_words.append(swapped + tail)
                done = True
            else:
                out_words.append(w)
        if not done and len(words) >= 2:
            w = words[-1]
            if len(w) >= 4:
                out_words[-1] = w[0] + w[2] + w[1] + w[3:]
        mutated = " ".join(out_words)
        desc = "Swapped adjacent letters in a content word to test fuzzy typo recovery."
    elif kind == "synonym":
        lowered = text.lower()
        replaced = text
        for src, dst in _MUTATE_SYNONYMS.items():
            if re.search(rf"\b{re.escape(src)}\b", lowered):
                replaced = re.sub(rf"\b{re.escape(src)}\b", dst, text, count=1, flags=re.IGNORECASE)
                break
        if replaced == text:
            replaced = text + " budget" if "within" in lowered else "looking for " + text
        mutated = replaced
        desc = "Swapped a category or colour term for a less common synonym."
    elif kind == "glued_size":
        mutated = re.sub(r"\bsize\s+(\d{1,2})\b", r"\1uk", text, flags=re.IGNORECASE)
        mutated = re.sub(r"\bsize\s+(xs|s|m|l|xl|xxl)\b", r"size:\1", mutated, flags=re.IGNORECASE)
        if mutated == text:
            mutated = re.sub(r"\b(\d{1,2})\s*uk\b", r"uk\1", mutated, flags=re.IGNORECASE)
        desc = "Glued size indicators (e.g. 'size 7' -> '7uk', 'size M' -> 'size:M')."
    elif kind == "trailing_edit":
        if "size " in text.lower() or "uk" in text.lower():
            mutated = f"{text}, actually sorry I meant maroon"
        else:
            mutated = f"{text}, oops make that grey instead"
        desc = "Appended a realistic late correction at the end of the request."
    elif kind == "filler":
        mid = max(1, len(words) // 2)
        mutated = " ".join(words[:mid] + ["yaar", "basically"] + words[mid:])
        desc = "Inserted Hinglish/conversational filler words mid-stream."
    elif kind == "reorder":
        if len(words) >= 6:
            mid = len(words) // 2
            mutated = " ".join(words[mid:] + ["—"] + words[:mid])
        desc = "Reordered request clauses so price/size arrive before product category."
    else:
        desc = "Returned input unchanged."

    return {"original": text, "mutated": mutated, "mutation": kind, "description": desc}


class EvalRunRequest(BaseModel):
    dataset: str = "dev"


_EVAL_JOBS: Dict[str, Dict[str, Any]] = {}
_EVAL_LOCK = threading.Lock()


def _resolve_dataset_path(name: str) -> tuple[Path, str]:
    mapping = {
        "dev": (FILES_DIR / "dev.jsonl", "Development set (300 requests)"),
        "heldout_untouched": (ROOT / "tests" / "heldout_llm_untouched.jsonl", "Untouched held-out split"),
        "heldout_synth": (ROOT / "tests" / "heldout_synth.jsonl", "Synthetic held-out suite"),
        "mutation": (ROOT / "tests" / "mutation.jsonl", "Adversarial mutation suite"),
    }
    if name not in mapping:
        raise HTTPException(status_code=400, detail=f"Unknown dataset: {name}")
    p, label = mapping[name]
    if not p.exists():
        raise HTTPException(status_code=404, detail=f"Dataset not found: {p.name}")
    return p, label


def _execute_eval_job(job_id: str, dataset_name: str, path: Path, label: str):
    try:
        requests = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        total = len(requests)
        with _EVAL_LOCK:
            _EVAL_JOBS[job_id]["total"] = total

        # Run Shelfward word-by-word incrementally so UI can watch live progress
        tools = E.Tools()
        agent = MA.Agent(tools)
        results = []
        per_word = []
        for idx, req in enumerate(requests, 1):
            tools.searches = 0
            agent.start(req["id"])
            commits, current, reported = [], None, None
            for t, word in enumerate(req["words"], 1):
                t0 = time.perf_counter()
                out = agent.observe(word)
                per_word.append(time.perf_counter() - t0)
                if out is None:
                    continue
                if out.get("commit") and out["commit"] != current:
                    current = out["commit"]
                    commits.append((t, current))
                if out.get("filters") is not None:
                    reported = out["filters"]
            final = agent.finish() or current
            results.append(E.score_one(req, commits, final, tools.searches, reported))
            if idx % 20 == 0 or idx == total:
                with _EVAL_LOCK:
                    _EVAL_JOBS[job_id]["done"] = idx

        summary = E.summarise(results)
        fa = E.filter_accuracy(results)
        by_tag = []
        tags = sorted({t for r in results for t in r.get("tags", [])}) + ["plain"]
        for tag in tags:
            subset = [r for r in results if (tag in r.get("tags", [])) or (tag == "plain" and not r.get("tags"))]
            if subset:
                by_tag.append({"tag": tag, **E.summarise(subset)})

        base_results, _ = E.run(E.BaselineAgent, requests)
        base_summary = E.summarise(base_results)
        p95_ms = sorted(per_word)[int(0.95 * (len(per_word) - 1))] * 1000 if per_word else 0.0

        with _EVAL_LOCK:
            _EVAL_JOBS[job_id].update(
                {
                    "status": "done",
                    "done": total,
                    "dataset": dataset_name,
                    "label": label,
                    "summary": summary,
                    "baseline_summary": base_summary,
                    "by_tag": by_tag,
                    "filter_accuracy": fa[1] if fa else None,
                    "p95_word_ms": round(p95_ms, 3),
                }
            )
    except Exception as exc:  # pragma: no cover
        with _EVAL_LOCK:
            _EVAL_JOBS[job_id]["status"] = "error"
            _EVAL_JOBS[job_id]["error"] = str(exc)


@app.post("/api/eval_run")
def start_eval_run(req: EvalRunRequest):
    """Launch an asynchronous background `evaluate.py`-identical run on a selected split."""
    path, label = _resolve_dataset_path(req.dataset)
    job_id = uuid.uuid4().hex[:10]
    with _EVAL_LOCK:
        if any(j.get("status") == "running" for j in _EVAL_JOBS.values()):
            raise HTTPException(status_code=409, detail="An evaluation run is already in progress.")
        # Bounded job history: evict the oldest finished jobs
        while len(_EVAL_JOBS) >= MAX_EVAL_JOBS_KEPT:
            _EVAL_JOBS.pop(next(iter(_EVAL_JOBS)))
        _EVAL_JOBS[job_id] = {
            "job_id": job_id,
            "status": "running",
            "dataset": req.dataset,
            "label": label,
            "done": 0,
            "total": 0,
        }
    t = threading.Thread(target=_execute_eval_job, args=(job_id, req.dataset, path, label), daemon=True)
    t.start()
    return {"job_id": job_id, "status": "running", "dataset": req.dataset, "label": label}


@app.get("/api/eval_run/{job_id}")
def get_eval_run(job_id: str):
    """Poll status and real metrics of a background evaluation run."""
    with _EVAL_LOCK:
        job = _EVAL_JOBS.get(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Evaluation job not found")
        return dict(job)




if __name__ == "__main__":
    import uvicorn

    uvicorn.run("demo.app:app", host="127.0.0.1", port=8000, reload=False)

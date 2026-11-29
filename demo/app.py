"""FastAPI streaming demo server for AgentX Challenge 1 (Anticipatory Commerce).

Run with:
    python demo/app.py
or:
    python -m uvicorn demo.app:app --host 127.0.0.1 --port 8000
"""
import json
from pathlib import Path
import sys
import time
from typing import Any, Dict, List, Optional

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parent.parent
FILES_DIR = ROOT / "files"
if str(FILES_DIR) not in sys.path:
    sys.path.insert(0, str(FILES_DIR))

import agent_core  # noqa: E402
import evaluate as E  # noqa: E402
import my_agent as MA  # noqa: E402
import search as S  # noqa: E402

STATIC_HTML = Path(__file__).with_name("static") / "index.html"

app = FastAPI(title="AgentX Anticipatory Commerce Demo")


class StreamRequest(BaseModel):
    text: str
    delay: int = 1
    min_slots: int = 4
    max_wasted_searches: int = 4
    use_semantic_fallback: bool = False


@app.get("/", response_class=HTMLResponse)
def index():
    return STATIC_HTML.read_text(encoding="utf-8")


@app.post("/api/simulate")
def simulate(req: StreamRequest):
    """Run the real Agent word-by-word over `req.text` and return full step trace."""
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
                    "tail_hazard": meta["tail_hazard"],
                    "low_confidence": meta["low_confidence"],
                },
                "unknown_tokens": meta["unknown_tokens"],
            }
        )

    final_pid = agent.finish() or committed_pid
    final_product = None
    if final_pid:
        # Look up product metadata for display card only (after agent decision is complete)
        hits = S.search("", {}, k=2000)
        for p in hits:
            if p["product_id"] == final_pid:
                final_product = p
                break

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
    filter_steps: List[Dict[str, Any]]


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
        max_price = filters.get("max_price")
        cnt = 0
        for p in rows:
            if any(p[k].lower() != v for k, v in want.items()):
                continue
            if max_price is not None and p["price"] > max_price:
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


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("demo.app:app", host="127.0.0.1", port=8000, reload=False)

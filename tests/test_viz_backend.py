"""Backend tests for the read-only Shelfward "Under the hood" inspection layer."""
import json
from pathlib import Path
import sys

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
FILES_DIR = ROOT / "files"
for p in (str(ROOT), str(FILES_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import agent_core  # noqa: E402
from demo.app import StreamRequest, app, simulate  # noqa: E402
from demo.explain import explain_prefix  # noqa: E402
from demo.traced_agent import run_traced_request  # noqa: E402

client = TestClient(app)


def test_explain_prefix_parity_all_dev_requests():
    """Every prefix of every dev.jsonl request must explain the exact same slots as `agent_core.parse()`."""
    dev_path = FILES_DIR / "dev.jsonl"
    requests = [json.loads(line) for line in dev_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(requests) == 300

    prefixes_checked = 0
    for req in requests:
        words = req["words"]
        for k in range(1, len(words) + 1):
            pref = words[:k]
            gold_slots, gold_meta = agent_core.parse(pref)
            exp = explain_prefix(pref)
            assert exp["slots"] == gold_slots, f"{req['id']} prefix {k}: slots mismatch"
            assert exp["slots_explained"] == gold_slots, f"{req['id']} prefix {k}: slots_explained mismatch {exp['slots_explained']} != {gold_slots}"
            assert exp["meta"] == gold_meta, f"{req['id']} prefix {k}: meta mismatch"
            prefixes_checked += 1
    assert prefixes_checked > 3000


def test_traced_agent_matches_real_simulate_parity():
    """TracedAgent wrapper must match `my_agent.Agent` decisions, commits, filters, and search count."""
    samples = [
        "",
        "sneakers",
        "hi, I want Loomsy navy blue casual sneakers within forty five hundred, size 7 if you have it",
        "show me maroon size M, oops, XS Tanaro kurta max 1500 for a wedding",
        "mujhe blue running shoes chahiye size 9 under saadhe teen hazaar, sorry 8 UK",
        "looking for black Strydo trainers under 2k maybe in size 9 if available",
        "black Kesar Lome watch budget 1500",
        "मुझे नीले रंग की टी-शर्ट चाहिए साइज M में 900 तक",
    ]
    for text in samples:
        sim = simulate(StreamRequest(text=text))
        tr = run_traced_request(text=text, include_baseline=True)
        assert tr["words"] == sim["words"]
        assert tr["committed_word_index"] == sim["committed_word_index"]
        assert tr["committed_pid"] == sim.get("committed_pid")
        assert tr["final_pid"] == sim.get("final_pid")
        assert tr["searches"] == sim["searches"]
        assert tr["wasted"] == sim["wasted"]
        assert len(tr["frames"]) == len(sim["steps"])
        for fr, st in zip(tr["frames"], sim["steps"]):
            assert fr["word"] == st["word"]
            assert fr["slots"] == st["filters"]
            assert fr["commit"] == st["commit"]
            assert fr["searches_so_far"] == st["searches_so_far"]
            for fk in ("pending", "open_corr", "tail_hazard", "low_confidence"):
                assert fr["flags"][fk] == st["flags"][fk]


def test_agent_isolation_files_never_imports_demo():
    """Frozen agent modules in `files/` must never reference or import `demo/`."""
    for py_file in sorted(FILES_DIR.glob("*.py")):
        src = py_file.read_text(encoding="utf-8")
        assert "demo" not in src.lower(), f"Frozen file {py_file.name} references demo"


def test_catalogue_summary_and_funnel_parity():
    """Catalogue Shelf Field counts must match `/api/funnel` counts identically across every frame."""
    res_cat = client.get("/api/catalogue_summary")
    assert res_cat.status_code == 200
    cat_data = res_cat.json()
    assert cat_data["total"] == 1074
    assert len(cat_data["categories"]) == 16
    assert len(cat_data["items"]) == 1074

    text = "hi, I want Loomsy navy blue casual sneakers within forty five hundred, size 7 if you have it"
    res_tr = client.post("/api/trace", json={"text": text, "include_baseline": True})
    assert res_tr.status_code == 200
    tr = res_tr.json()
    assert tr["baseline"] is not None
    assert tr["baseline"]["early_words"] == 0

    filter_steps = [f["slots"] for f in tr["frames"]]
    res_fun = client.post("/api/funnel", json={"filter_steps": filter_steps})
    assert res_fun.status_code == 200
    funnel = res_fun.json()
    assert funnel["total"] == 1074
    for f, f_cnt in zip(tr["frames"], funnel["counts"]):
        assert f["candidate_count"] == f_cnt
        assert len(f["matching_indices"]) == f_cnt
        assert sum(f["category_counts"].values()) == f_cnt


def test_dev_requests_and_baseline_endpoints():
    """Dev Replay & Baseline endpoints return expected structured payloads."""
    res_dev = client.get("/api/dev_requests")
    assert res_dev.status_code == 200
    dev = res_dev.json()
    assert dev["total"] == 300
    assert dev["requests"][0]["id"] == "dev-0001"
    assert "earliest" in dev["requests"][0]

    res_base = client.post("/api/baseline", json={"text": "show me maroon size M Tanaro kurta max 1500"})
    assert res_base.status_code == 200
    base = res_base.json()
    assert base["agent"] == "BaselineAgent"
    assert base["searches"] >= 1
    assert base["early_words"] == 0


def test_mutate_and_live_eval_endpoints():
    """Robustness Lab mutation and Live Evaluation Runner endpoints work with real data."""
    res_mut = client.post(
        "/api/mutate",
        json={"text": "hi, I want Loomsy navy sneakers within 4500, size 7", "mutation": "typo"},
    )
    assert res_mut.status_code == 200
    mdata = res_mut.json()
    assert mdata["mutated"] != mdata["original"]

    res_start = client.post("/api/eval_run", json={"dataset": "heldout_untouched"})
    assert res_start.status_code == 200
    job_id = res_start.json()["job_id"]

    import time

    final_job = None
    for _ in range(80):
        poll = client.get(f"/api/eval_run/{job_id}")
        assert poll.status_code == 200
        j = poll.json()
        if j["status"] == "done":
            final_job = j
            break
        time.sleep(0.05)

    assert final_job is not None
    assert final_job["summary"]["requests"] > 0
    assert final_job["baseline_summary"]["requests"] == final_job["summary"]["requests"]
    assert len(final_job["by_tag"]) >= 1


# ---------------------------------------------------------------------------
# Security audit regressions (AUDIT/SECURITY_AND_STATE_AUDIT.md S1-S6)
# ---------------------------------------------------------------------------
def test_audit_s1_oversized_requests_rejected():
    too_many_words = " ".join(["black"] * 201)
    for path in ("/api/simulate", "/api/trace", "/api/baseline"):
        assert client.post(path, json={"text": too_many_words}).status_code == 422
        assert client.post(path, json={"text": "x" * 2001}).status_code == 422
    assert client.post("/api/funnel", json={"filter_steps": [{}] * 501}).status_code == 422


def test_audit_s3_semantic_fallback_not_client_toggleable(monkeypatch):
    monkeypatch.delenv("SHELFWARD_DEMO_ALLOW_SEMANTIC", raising=False)
    body = {"text": "black sneakers", "use_semantic_fallback": True}
    assert client.post("/api/simulate", json=body).status_code == 403
    assert client.post("/api/trace", json=body).status_code == 403


def test_audit_s4_untrusted_host_rejected():
    assert client.get("/api/benchmark", headers={"host": "evil.example"}).status_code == 400


def test_audit_s6_funnel_honours_min_price():
    res = client.post(
        "/api/funnel",
        json={"filter_steps": [{"category": "sneakers"}, {"category": "sneakers", "min_price": 3000}]},
    )
    assert res.status_code == 200
    all_cnt, min_cnt = res.json()["counts"]
    from demo.traced_agent import matching_catalogue_indices

    assert min_cnt == len(matching_catalogue_indices({"category": "sneakers", "min_price": 3000}))
    assert min_cnt < all_cnt
    assert client.post("/api/funnel", json={"filter_steps": [{"max_price": "abc"}]}).status_code == 422


def test_audit_s1_single_concurrent_eval_run(monkeypatch):
    import demo.app as A

    with A._EVAL_LOCK:
        A._EVAL_JOBS["busy"] = {"job_id": "busy", "status": "running"}
    try:
        assert client.post("/api/eval_run", json={"dataset": "dev"}).status_code == 409
    finally:
        with A._EVAL_LOCK:
            A._EVAL_JOBS.pop("busy", None)

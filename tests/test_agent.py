"""Unit and regression test suite for Anticipatory Commerce agent."""
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parent.parent
FILES_DIR = ROOT / "files"
sys.path.insert(0, str(FILES_DIR))

import agent_core  # noqa: E402
import evaluate as E  # noqa: E402
import lex  # noqa: E402
import my_agent as MA  # noqa: E402


# ---------------------------------------------------------------------------
# 1. Number & budget parsing
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "text, expected_price",
    [
        ("under 1500", 1500),
        ("less than 2.5k", 2500),
        ("within Rs. 1,500", 1500),
        ("up to ₹1500", 1500),
        ("<2000", 2000),
        ("<=2500", 2500),
        ("2,000 rupees max", 2000),
        ("under 15 hundred", 1500),
        ("forty five hundred", 4500),
        ("four thousand five hundred. one more thing", 4500),
        ("satrah sau ke andar", 1700),
        ("pandrah sau se kam", 1500),
        ("bees sau ke andar", 2000),
        ("ek teen hazaar ke andar", 3000),
        ("saadhe teen hazaar", 3500),
        ("dedh hazaar", 1500),
        ("dhai hazaar", 2500),
        ("one and a half thousand", 1500),
        ("under 1,500/-", 1500),
        ("2000-2500", 2500),
        ("sawa hazaar ke andar", 1250),
        ("paune do hazaar ke andar", 1750),
    ],
)
def test_number_parsing(text, expected_price):
    slots, _ = agent_core.parse(text.split())
    assert slots.get("max_price") == expected_price


# ---------------------------------------------------------------------------
# 2. Size parsing
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "text, expected_size",
    [
        ("size 9", "9"),
        ("UK 10", "10"),
        ("10 UK", "10"),
        ("UK size 8", "8"),
        ("size: L", "L"),
        ("size-M", "M"),
        ("size=XL", "XL"),
        ("30 waist", "30"),
        ("waist: 34", "34"),
        ("W32", "32"),
        ("numero 9", "9"),
        ("9 number", "9"),
        ("das number", "10"),
        ("extra large", "XL"),
        ("extra small", "XS"),
        ("double XL", "XXL"),
        ("double extra large", "XXL"),
        ("2XL", "XXL"),
        ("2 XL", "XXL"),
        ("size medium", "M"),
        ("uk m hoodie", "M"),
        ("my size is 9", "9"),
        ("my size is around 9", "9"),
        ("size would be XL", "XL"),
        ("my size is m", "M"),
        ("my waist is around 32", "32"),
        ("shoe size is eight", "8"),
        ("my uk size is 10", "10"),
        ("size is extra large", "XL"),
        ("size toh 9 hai", "9"),
        ("I wear 9", "9"),
        ("I usually wear m", "M"),
        ("I usually wear double XL", "XXL"),
    ],
)
def test_size_parsing(text, expected_size):
    from demo.explain import explain_prefix

    words = text.split()
    slots, _ = agent_core.parse(words)
    assert slots.get("size") == expected_size
    assert explain_prefix(words)["slots"] == slots


# ---------------------------------------------------------------------------
# 3. Corrections & late constraints
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "text, expected",
    [
        ("size M, oops, XS", {"size": "XS"}),
        ("Zentrail, sorry, from Urbanyx", {"brand": "Urbanyx"}),
        ("olive size eight actually six slides", {"colour": "olive", "size": "6", "category": "sandals"}),
        ("make that XXL tee", {"size": "XXL", "category": "t-shirts"}),
        ("no, change that to extra large", {"size": "XL"}),
        ("nahi, in olive", {"colour": "olive"}),
        ("matlab only Loomsy", {"brand": "Loomsy"}),
        ("size 8, I mean size 7", {"size": "7"}),
        ("black sorry not black, white", {"colour": "white"}),
        ("running shoes not black", {"category": "running shoes"}),
        ("size 9 running shoes, need 8 pairs", {"size": "9", "category": "running shoes"}),
        ("show me Keser Loom black kurta", {"brand": "Kesar Loom", "colour": "black", "category": "kurtas"}),
    ],
)
def test_correction_handling(text, expected):
    slots, meta = agent_core.parse(text.split())
    for k, v in expected.items():
        assert slots.get(k) == v
    if "not black" not in text:
        assert meta["open_corr"] is False


def test_edge_state_machines():
    slots, meta = agent_core.parse("black Pacevo running shoes size 9 under 4000 make sure".split())
    assert meta["open_corr"] is False
    assert slots["brand"] == "Pacevo"

    slots_clr, meta_clr = agent_core.parse("Zentrail black slides size 8, actually any brand".split())
    assert "brand" not in slots_clr
    assert meta_clr["open_corr"] is False

    slots_neg, _ = agent_core.parse("running shoes not black".split())
    assert "colour" not in slots_neg

    # Glued sizes, emoji, Devanagari, budget 'cap', min_price, ambiguity, false-positive markers
    s_uk, _ = agent_core.parse("black sneakers UK10 9uk under 3000".split())
    assert s_uk["size"] == "9" and s_uk["max_price"] == 3000

    s_em, m_em = agent_core.parse("black👟 sneakers🔥 size 9".split())
    assert s_em == {"colour": "black", "category": "sneakers", "size": "9"}
    assert m_em["unknown_tokens"] == []

    s_dev, _ = agent_core.parse("काला sneakers size ९ under १५००".split())
    assert s_dev == {"colour": "black", "category": "sneakers", "size": "9", "max_price": 1500}

    s_cap, _ = agent_core.parse("pitch black lower size: extra large Rs. 750 cap".split())
    assert s_cap["category"] == "track pants" and s_cap["max_price"] == 750

    s_min, _ = agent_core.parse("black sneakers between 1000 and 2000".split())
    assert s_min["min_price"] == 1000 and s_min["max_price"] == 2000

    s_noth, _ = agent_core.parse("trainers nothing over 6500".split())
    assert s_noth.get("max_price") == 6500 and "min_price" not in s_noth

    s_bag, _ = agent_core.parse("small black Carrafel backpack under 2000".split())
    assert s_bag["category"] == "backpacks" and "size" not in s_bag

    _, m_cw = agent_core.parse("black Pacevo running shoes size 9 under 4000 can't wait".split())
    assert m_cw["open_corr"] is False

    s_nb, m_nb = agent_core.parse("black sneakers size 9 under 3000 no brand preference".split())
    assert "brand" not in s_nb and m_nb["open_corr"] is False

    # Statement-style size safety: pending mid-clause, negation, 'casual wear', and 'or' ambiguity
    s_half, m_half = agent_core.parse("sneakers under 5000 my size is".split())
    assert "size" not in s_half and m_half["pending"] is True

    s_done, m_done = agent_core.parse("Loomsy black sneakers under 5000 my size is 9".split())
    assert s_done["size"] == "9" and m_done["pending"] is False

    s_not9, _ = agent_core.parse("black sneakers size 9, size is not 9".split())
    assert "size" not in s_not9

    s_cw_wear, _ = agent_core.parse("casual wear black sneakers for 7 days".split())
    assert "size" not in s_cw_wear

    s_sor1, m_sor1 = agent_core.parse("black sneakers my size is 8 or 9".split())
    assert s_sor1["size"] == "9" and m_sor1["ambiguous"] is True and m_sor1["low_confidence"] is True

    s_sor2, m_sor2 = agent_core.parse("blue kurta my size is m or l".split())
    assert s_sor2["size"] == "L" and m_sor2["ambiguous"] is True and m_sor2["low_confidence"] is True

    # Ambiguous 'or' must block commits
    tools = E.Tools()
    ag = MA.Agent(tools, delay=1, min_slots=4)
    ag.start("or-ambig")
    commits = [ag.observe(w).get("commit") for w in "Loomsy black or navy sneakers size 7 under 4500 for travel".split()]
    assert not any(commits)

    # State reset + empty request
    ag.start("empty-req")
    assert ag.finish() is None


def test_lex_canonical_and_compound_colours_and_finish_drop_one():
    import lex as L
    from demo.explain import explain_prefix

    # Every canonical catalogue colour/category must map strictly to itself
    for c in L.COLOURS:
        assert L.COLOUR_SYN.get(c) == c
    for cat in L.CATEGORIES:
        assert L.CAT_SYN.get(cat) == cat

    # Filler-bridged 2-word colours resolve uniformly with explain parity
    for text, expected_col in [
        ("forest maybe green jacket", "green"),
        ("charcoal uh grey joggers", "grey"),
        ("sky pls blue kurta", "blue"),
        ("navy maybe blue sneakers", "navy"),
    ]:
        words = text.split()
        slots, meta = agent_core.parse(words)
        assert slots.get("colour") == expected_col
        assert meta["unknown_tokens"] == []
        assert explain_prefix(words)["slots"] == slots

    # finish() single-slot drop-one preserves size & brand when colour misses (e.g. tight wrong colour)
    tools = E.Tools()
    ag = MA.Agent(tools, delay=1, min_slots=4)
    ag.start("drop-one-colour")
    for w in "Loomsy gold sneakers size 7 under 4500".split():
        ag.observe(w)
    # P0086/P0108/P0115 etc: Loomsy sneakers size 7 under 4500 exist in black/navy/olive/white; none in gold.
    # Dropping colour alone keeps size=7 & brand=Loomsy instead of destroying size first.
    fin = ag.finish()
    hits_gold_dropped = tools.search("", {"brand": "Loomsy", "category": "sneakers", "size": "7", "max_price": 4500}, k=10)
    assert fin in {h["product_id"] for h in hits_gold_dropped}

    # Hindi/Hinglish oblique colour inflections & everyday nouns
    for htxt, hwant in [
        ("Mujhe hare rang mein joote chahiye mera size 10 hai do hazaar ke andar", {"colour": "green", "category": "sneakers", "size": "10", "max_price": 2000}),
        ("मुझे हरे रंग में जूते चाहिए मेरा साइज 10 है दो हजार के अंदर", {"colour": "green", "category": "sneakers", "size": "10", "max_price": 2000}),
        ("neele rang ki ghadi chahiye", {"colour": "blue", "category": "watches"}),
        ("peele kurte size M", {"colour": "yellow", "category": "kurtas", "size": "M"}),
        ("bhoore batua do hazaar tak", {"colour": "brown", "category": "wallets", "max_price": 2000}),
    ]:
        hw = htxt.split()
        hsl, hmeta = agent_core.parse(hw)
        assert hsl == hwant
        assert hmeta["unknown_tokens"] == []
        assert explain_prefix(hw)["slots"] == hsl


# ---------------------------------------------------------------------------
# 4. Pending, open correction, tail hazard, and unknown-token abstention
# ---------------------------------------------------------------------------
def test_pending_and_hazard_flags():
    assert agent_core.parse(["navy"])[1]["pending"] is True
    assert agent_core.parse(["kesar"])[1]["pending"] is True
    assert agent_core.parse(["under"])[1]["pending"] is True
    assert agent_core.parse(["four", "thousand"])[1]["pending"] is True
    assert agent_core.parse(["extra"])[1]["pending"] is True
    assert agent_core.parse(["Rs."])[1]["pending"] is True

    for marker in ("oops,", "sorry,", "wait,", "no,", "matlab"):
        _, m = agent_core.parse(["black", "slides", marker])
        assert m["open_corr"] is True

    for filler in ("for", "as", "I"):
        _, m = agent_core.parse(["black", "slides", "size", "8", filler])
        assert m["tail_hazard"] is True


def test_unknown_token_blocks_early_commit():
    tools = E.Tools()
    agent = MA.Agent(tools, delay=1, min_slots=4, max_wasted_searches=4, use_semantic_fallback=False)
    agent.start("u-1")
    # 'purple' is not in catalogue colours; must flag low_confidence and block commit
    words = ["show", "me", "Pacevo", "purple", "sneakers", "size", "9", "under", "4000", "please"]
    commits = []
    for w in words:
        out = agent.observe(w)
        assert "filters" in out and "confidence" in out
        assert 0.0 <= out["confidence"] <= 1.0
        if "commit" in out:
            commits.append(out["commit"])
    assert commits == []
    _, meta = agent_core.parse(words, use_semantic_fallback=False)
    assert meta["low_confidence"] is True
    assert "purple" in meta["unknown_tokens"]


def test_fuzzy_safety_rejects_false_matches():
    slots, meta = agent_core.parse(["show", "me", "Pacevo", "blouse"])
    assert "colour" not in slots
    assert meta["low_confidence"] is True


# ---------------------------------------------------------------------------
# 5. Search budget, caching, and runtime isolation
# ---------------------------------------------------------------------------
def test_search_budget_and_finish_cache_reuse():
    for budget in (0, 1, 2):
        tools = E.Tools()
        agent = MA.Agent(tools, delay=1, min_slots=4, max_wasted_searches=budget)
        agent.start("budget-1")
        words = ["show", "me", "black", "Pacevo", "running", "shoes", "size", "9", "under", "4000", "please"]
        for w in words:
            agent.observe(w)
        pid = agent.finish()
        assert pid == "P0063"
        assert tools.searches <= budget + 1


def test_committed_lookup_reused_in_finish():
    tools = E.Tools()
    agent = MA.Agent(tools, delay=1, min_slots=4, max_wasted_searches=4)
    agent.start("reuse-1")
    words = [
        "hi,", "I", "want", "Loomsy", "navy", "blue", "casual", "sneakers",
        "within", "forty", "five", "hundred,", "size", "7", "if", "you", "have", "it",
    ]
    committed = None
    for w in words:
        out = agent.observe(w)
        if "commit" in out:
            committed = out["commit"]
    searches_before_finish = tools.searches
    final_pid = agent.finish()
    assert committed == "P0086"
    assert final_pid == "P0086"
    assert tools.searches == searches_before_finish


def test_no_runtime_catalogue_or_dataset_reads():
    agent_src = (FILES_DIR / "my_agent.py").read_text(encoding="utf-8")
    core_src = (FILES_DIR / "agent_core.py").read_text(encoding="utf-8")
    lex_src = (FILES_DIR / "lex.py").read_text(encoding="utf-8")
    for src in (agent_src, core_src):
        assert "load_catalogue" not in src
        assert "catalogue.csv" not in src
        assert "dev.jsonl" not in src
        assert "heldout_synth.jsonl" not in src
    assert "del _CAT" in lex_src


def _stream(words):
    tools = E.Tools()
    agent = MA.Agent(tools, delay=1, min_slots=4, max_wasted_searches=4, use_semantic_fallback=False)
    agent.start("stream")
    commits = []
    for i, w in enumerate(words, 1):
        out = agent.observe(w)
        if out.get("commit"):
            commits.append((i, w, out["commit"]))
    return commits, agent.finish(), tools.searches


def test_purpose_word_confirms_unique_product():
    # "for my brother" opens a recipient clause, not a correction: "for" is the confirming word.
    commits, final, _ = _stream("I want Loomsy navy blue casual sneakers under 4500, size 7 for my brother".split())
    assert commits == [(12, "for", "P0086")]
    assert final == "P0086"


def test_correction_marker_still_blocks_commit():
    commits, final, _ = _stream("I want Loomsy navy blue casual sneakers under 4500, size 7 sorry I meant size 8".split())
    assert commits == []
    assert final == "P0087"


def test_narrower_slot_state_answered_from_earlier_result():
    # One search returns every candidate for 4 slots; the budget and later words narrow it locally.
    words = "hi, I want Loomsy navy blue casual sneakers within forty five hundred, size 7 if you have it".split()
    commits, final, searches = _stream(words)
    assert [c[2] for c in commits] == ["P0086"]
    assert final == "P0086"
    assert searches == 1


def test_model_name_breaks_ties_at_the_end():
    # No brand said: two olive S hoodies fit, the model word "Fleece" picks the right one.
    commits, final, searches = _stream("looking for the Fleece Hoodie hoodie in olive small".split())
    assert final == "P0678"
    assert searches == 1


def test_model_name_word_does_not_block_a_unique_commit():
    # "Comet" is not in the vocabulary, but it is part of the unique product's own name.
    words = "do you have the Strydo Comet runners in blue size 11 UK for my brother".split()
    commits, final, _ = _stream(words)
    assert commits and commits[0][0] < len(words)
    assert commits[0][2] == final


def test_unrelated_unknown_word_still_blocks():
    commits, _, _ = _stream("show me Pacevo purple sneakers size 9 under 4000 please".split())
    assert commits == []


def test_ambiguous_category_word_tries_sibling_category():
    # "trainers" reads as sneakers; Strydo makes no grey sneakers, so the same family is tried
    # before any spoken detail is dropped.
    _, final, _ = _stream("office ke liye Strydo brand charcoal trainers 9 number, dekhna tha".split())
    assert final == "P0033"


def test_sizeless_product_commits_on_brand_category_colour():
    commits, final, searches = _stream("get me white headphones by Wavlo nothing too flashy".split())
    assert commits == [(7, "nothing", "P0994")]
    assert final == "P0994" and searches == 1


def test_harmless_phrase_start_and_unit_suffix_are_not_pending():
    _, m = agent_core.parse("XS Tanaro kurta".split())
    assert m["pending"] is False and m["harmless_tail"] is True
    _, m = agent_core.parse("size 8 UK".split())
    assert m["pending"] is False and m["unit_suffix"] is True
    commits, _, _ = _stream("I want Tanaro maroon kurta XS for a wedding".split())
    assert commits == [(7, "for", "P0553")]


def test_hyphenated_catalogue_colour_maps_to_itself():
    for c in lex.COLOURS:
        if " " in c:
            assert lex.COLOUR_SYN[c.replace(" ", "-")] == c


# ---------------------------------------------------------------------------
# 6. Full benchmark regression assertions
# ---------------------------------------------------------------------------
def test_regression_dev_jsonl():
    with open(FILES_DIR / "dev.jsonl", encoding="utf-8") as fh:
        dev = [json.loads(line) for line in fh if line.strip()]
    results, _ = E.run(MA.Agent, dev)
    s = E.summarise(results)
    assert s["wrong_commits"] == 0
    assert s["accuracy"] >= 0.99
    fa = E.filter_accuracy(results)
    assert fa is not None
    assert all(v >= 0.99 for v in fa[1].values())


def test_regression_heldout_synth():
    with open(ROOT / "tests" / "heldout_synth.jsonl", encoding="utf-8") as fh:
        heldout = [json.loads(line) for line in fh if line.strip()]
    assert len(heldout) >= 300
    results, _ = E.run(MA.Agent, heldout)
    s = E.summarise(results)
    assert s["wrong_commits"] == 0
    assert s["accuracy"] >= 0.99
    fa = E.filter_accuracy(results)
    assert fa is not None
    assert all(v >= 0.99 for v in fa[1].values())


def test_regression_heldout_llm_tune():
    with open(ROOT / "tests" / "heldout_llm_tune.jsonl", encoding="utf-8") as fh:
        tune = [json.loads(line) for line in fh if line.strip()]
    results, _ = E.run(MA.Agent, tune)
    s = E.summarise(results)
    assert s["wrong_commits"] == 0
    assert s["accuracy"] >= 0.98


def test_regression_mutation():
    with open(ROOT / "tests" / "mutation.jsonl", encoding="utf-8") as fh:
        mut = [json.loads(line) for line in fh if line.strip()]
    results, _ = E.run(MA.Agent, mut)
    s = E.summarise(results)
    assert s["wrong_commits"] == 0
    assert s["accuracy"] >= 0.99


def test_demo_fastapi_endpoints():
    from fastapi.testclient import TestClient

    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from demo.app import app

    client = TestClient(app)
    r_home = client.get("/")
    assert r_home.status_code == 200
    assert "Shelfward" in r_home.text
    assert "Rezolve" not in r_home.text and "rezolve" not in r_home.text

    r_sim = client.post(
        "/api/simulate",
        json={
            "text": "hi, I want Kudova slides in black, budget eight hundred, size 8, I mean size 7 for my brother",
            "delay": 1,
            "min_slots": 4,
            "max_wasted_searches": 4,
        },
    )
    assert r_sim.status_code == 200
    data = r_sim.json()
    assert data["final_pid"] == "P0207"
    assert data["steps"][-1]["filters"]["size"] == "7"

    r_fun = client.post("/api/funnel", json={"filter_steps": [s["filters"] for s in data["steps"]]})
    assert r_fun.status_code == 200
    fdata = r_fun.json()
    assert fdata["total"] == 1074
    assert fdata["counts"][-1] == 1

    r_bench = client.get("/api/benchmark")
    assert r_bench.status_code == 200


# ---------------------------------------------------------------------------
# Security & state-machine audit regressions (AUDIT/SECURITY_AND_STATE_AUDIT.md)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "text",
    [
        "black Strydo sneakers under " + "9" * 400,
        "I wear " + "9" * 400,
        "sneakers " + "9" * 400 + "-" + "9" * 400,
        "sneakers under " + "9" * 306 + "k",
    ],
)
def test_audit_b1_non_finite_numbers_do_not_crash(text):
    slots, _ = agent_core.parse(text.split())
    assert "max_price" not in slots and "min_price" not in slots and "size" not in slots
    tools = E.Tools()
    agent = MA.Agent(tools)
    agent.start("overflow")
    for w in text.split():
        agent.observe(w)
    agent.finish()


@pytest.mark.parametrize(
    "text, slot, expected",
    [
        ("black Strydo sandals size 9 made of jute under 3000 thanks", "category", "sandals"),
        ("Northweft backpack in jute grey under 3000 thanks", "category", "backpacks"),
        ("white hoodie with soft pile lining Urbanyx size M under 2500 thanks", "colour", "white"),
        ("black Urbanyx hoodie size M price lower than 2500", "category", "hoodies"),
        ("black Urbanyx hoodie size M, watch the budget, under 2500", "category", "hoodies"),
        ("I want a watch for my dad under 3000", "category", "watches"),
        ("black lower 1500 size M", "category", "track pants"),
    ],
)
def test_audit_b2_b3_homographs_do_not_overwrite_slots(text, slot, expected):
    slots, _ = agent_core.parse(text.split())
    assert slots.get(slot) == expected


def test_audit_b2_jute_does_not_flip_correct_final_answer():
    text = "black Strydo sandals size 9 made of jute under 3000 thanks"
    tools = E.Tools()
    agent = MA.Agent(tools)
    agent.start("jute")
    commits = [o["commit"] for o in (agent.observe(w) for w in text.split()) if o.get("commit")]
    final = agent.finish()
    assert all(c == final for c in commits)


def test_audit_b4_clearing_price_clears_min_and_max():
    slots, _ = agent_core.parse("Strydo sneakers 1000-3000 forget the price".split())
    assert "min_price" not in slots and "max_price" not in slots


def test_audit_b5_devanagari_danda_is_punctuation():
    slots, meta = agent_core.parse("मुझे काले जूते चाहिए साइज 9 है।".split())
    assert meta["unknown_tokens"] == []
    assert slots == {"colour": "black", "category": "sneakers", "size": "9"}


def test_audit_s5_generic_env_names_do_not_change_policy(monkeypatch):
    import importlib

    monkeypatch.setenv("DELAY", "0")
    monkeypatch.setenv("MIN_SLOTS", "1")
    monkeypatch.setenv("SHELFWARD_MAX_WASTED_SEARCHES", "not-a-number")
    mod = importlib.reload(MA)
    try:
        assert (mod.DELAY, mod.MIN_SLOTS, mod.MAX_WASTED_SEARCHES) == (1, 4, 4)
    finally:
        monkeypatch.delenv("DELAY")
        monkeypatch.delenv("MIN_SLOTS")
        monkeypatch.delenv("SHELFWARD_MAX_WASTED_SEARCHES")
        importlib.reload(MA)

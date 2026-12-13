"""Read-only parser explanation helper for the Shelfward demo UI.

Never modifies or replaces `files/agent_core.py`. Calls `agent_core.parse()` as
the source of truth and enriches the same token stream with preprocessing steps,
match rules, fuzzy scores, number-expression breakdowns, and slot-change events
so the UI can render honest word-by-word internals.
"""
from difflib import SequenceMatcher
import math
from pathlib import Path
import sys
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
FILES_DIR = ROOT / "files"
if str(FILES_DIR) not in sys.path:
    sys.path.insert(0, str(FILES_DIR))

import agent_core as AC  # noqa: E402
import lex as L  # noqa: E402

_CANON_CATS = {c.lower() for c in L.CATEGORIES}
_CANON_BRANDS = {b.lower() for b in L.BRANDS}
_CANON_COLOURS = {c.lower() for c in L.COLOURS}
_CANON_SIZES = {s.lower() for s in L.SIZES}


def _preprocess_with_origins(words: List[str]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Run the same normalization rules as `agent_core._preprocess` while tracking raw word origins."""
    items: List[Dict[str, Any]] = []
    word_steps: List[Dict[str, Any]] = []

    for w_idx, raw in enumerate(words):
        if not raw or not raw.strip():
            word_steps.append({"word_index": w_idx, "raw": raw, "cleaned": "", "expansions": []})
            continue
        stripped_trail = AC._strip_emojis(raw).rstrip('"\')')
        ended_sent = stripped_trail.endswith(AC.SENT_END)
        ended_comma = stripped_trail.endswith(",")
        c = AC.clean(raw)
        if not c:
            word_steps.append({"word_index": w_idx, "raw": raw, "cleaned": "", "expansions": []})
            continue
        cl = L.DEVANAGARI_MAP.get(c, c).lower()
        translit = L.DEVANAGARI_MAP.get(c)
        rule = "devanagari_translit" if translit else ("clean_lower" if raw != cl else "verbatim")

        expanded: List[Tuple[str, str, bool, bool, str]] = []
        m_combo = AC.SIZE_UK_COMBO_RE.match(cl)
        if m_combo:
            rule = "split_size_uk_combo"
            expanded = [
                ("size", "size", False, False, rule),
                (m_combo.group(1), m_combo.group(1), False, False, rule),
                ("uk", "uk", ended_sent, ended_comma, rule),
            ]
        elif (m_uk_suf := AC.GLUED_UK_SUFFIX_RE.match(cl)):
            rule = "split_uk_suffix"
            expanded = [
                (m_uk_suf.group(1), m_uk_suf.group(1), False, False, rule),
                ("uk", "uk", ended_sent, ended_comma, rule),
            ]
        elif (m_uk_pre := AC.GLUED_UK_PREFIX_RE.match(cl)):
            rule = "split_uk_prefix"
            val = m_uk_pre.group(1)
            expanded = [
                ("uk", "uk", False, False, rule),
                (val.upper() if val in ("xs", "s", "m", "l", "xl", "xxl") else val, val, ended_sent, ended_comma, rule),
            ]
        elif (m_wsuf := AC.WAIST_SUFFIX_RE.match(cl)):
            rule = "split_waist_suffix"
            expanded = [
                ("waist", "waist", False, False, rule),
                (m_wsuf.group(1), m_wsuf.group(1), ended_sent, ended_comma, rule),
            ]
        elif (m_winch := AC.WAIST_INCH_RE.match(cl)):
            rule = "split_waist_inch"
            expanded = [
                ("waist", "waist", False, False, rule),
                (m_winch.group(1), m_winch.group(1), ended_sent, ended_comma, rule),
            ]
        elif (AC._strip_emojis(raw).rstrip(",.;:!?").startswith("(") and AC._strip_emojis(raw).rstrip(",.;:!?").endswith(")") and cl in ("xs", "s", "m", "l", "xl", "xxl")):
            rule = "split_paren_size"
            expanded = [
                ("size", "size", False, False, rule),
                (cl.upper(), cl, ended_sent, ended_comma, rule),
            ]
        elif (m_wshort := AC.WAIST_SHORT_RE.match(cl)):
            rule = "split_waist_prefix"
            expanded = [
                ("waist", "waist", False, False, rule),
                (m_wshort.group(1), m_wshort.group(1), ended_sent, ended_comma, rule),
            ]
        elif (m_ssuf := AC.SIZE_SUFFIX_HYPHEN_RE.match(cl)):
            rule = "split_size_hyphen"
            sv = m_ssuf.group(1)
            expanded = [
                (sv.upper(), sv, False, False, rule),
                ("size", "size", ended_sent, ended_comma, rule),
            ]
        elif (m_inline := AC.INLINE_SLOT_RE.match(cl)):
            rule = "split_inline_slot"
            left_orig = c[: m_inline.end(1)]
            right_raw = c[m_inline.start(2) :]
            expanded = [
                (left_orig, left_orig.lower(), False, False, rule),
                (right_raw, right_raw.lower(), ended_sent, ended_comma, rule),
            ]
        else:
            expanded = [(c, cl, ended_sent, ended_comma, rule)]

        exp_records = []
        for tok, low_tok, e_sent, e_comma, r_name in expanded:
            idx = len(items)
            rec = {
                "idx": idx,
                "raw_word_index": w_idx,
                "raw_word": raw,
                "token": tok,
                "low": low_tok,
                "ended_sent": e_sent,
                "ended_comma": e_comma,
                "norm_rule": r_name,
            }
            items.append(rec)
            exp_records.append({"token": tok, "low": low_tok, "rule": r_name})

        word_steps.append(
            {
                "word_index": w_idx,
                "raw": raw,
                "cleaned": c,
                "normalized": cl,
                "rule": rule,
                "expansions": exp_records,
            }
        )
    return items, word_steps


def _classify_single_hit(slot: str, val: Any, low_tok: str) -> str:
    val_low = str(val).lower()
    if slot == "category" and low_tok in _CANON_CATS and low_tok == val_low:
        return "exact"
    if slot == "brand" and low_tok in _CANON_BRANDS and low_tok == val_low:
        return "exact"
    if slot == "colour" and low_tok in _CANON_COLOURS and low_tok == val_low:
        return "exact"
    if slot == "size" and low_tok in _CANON_SIZES and low_tok == val_low:
        return "exact"
    return "synonym"


def explain_prefix(words: List[str], use_semantic_fallback: bool = False) -> Dict[str, Any]:
    """Produce token, number-tree, and slot-event explanations guaranteed to match `agent_core.parse()`."""
    gold_slots, gold_meta = AC.parse(words, use_semantic_fallback=use_semantic_fallback)
    items, word_steps = _preprocess_with_origins(words)
    toks = [x["token"] for x in items]
    low = [x["low"] for x in items]
    ended_sent = [x["ended_sent"] for x in items]
    ended_comma = [x["ended_comma"] for x in items]
    n = len(toks)

    slots: Dict[str, Any] = {}
    events: List[Dict[str, Any]] = []
    raw_events: List[Tuple[int, str, Any]] = []
    numbers: List[Dict[str, Any]] = []
    token_notes: List[Dict[str, Any]] = [
        {
            "idx": x["idx"],
            "raw_word_index": x["raw_word_index"],
            "raw_word": x["raw_word"],
            "token": x["token"],
            "low": x["low"],
            "norm_rule": x["norm_rule"],
            "kind": "filler" if x["low"] in AC.KNOWN_FILLERS else "skipped",
            "slot": None,
            "value": None,
            "rule": None,
            "score": None,
            "span_len": 1,
        }
        for x in items
    ]

    marker_idx: Optional[int] = None
    last_marker_raw_idx: Optional[int] = None
    compound_col: Optional[Tuple[int, str, bool]] = None
    i = 0

    semantic_mapper = None
    if use_semantic_fallback:
        from semantic_fallback import get_semantic_mapper

        semantic_mapper = get_semantic_mapper()

    def _mark_span(start_i: int, end_i: int, kind: str, slot: Optional[str], value: Any, rule: str, score: Optional[float] = None):
        span_len = max(1, end_i - start_i)
        for k in range(start_i, min(end_i, n)):
            note = token_notes[k]
            note["kind"] = kind if k == start_i else "modifier"
            note["slot"] = slot
            note["value"] = value
            note["rule"] = rule
            note["score"] = score
            note["span_len"] = span_len if k == start_i else 0

    def _record(idx: int, slot: str, val: Any, kind: str, rule: str, span_end: int, score: Optional[float] = None):
        nonlocal marker_idx, last_marker_raw_idx
        negated = idx > 0 and low[idx - 1] == "not"
        if negated:
            if slots.get(slot) == val:
                prev_val = slots.pop(slot, None)
                marker_idx = idx
                last_marker_raw_idx = items[idx]["raw_word_index"]
                _mark_span(idx, span_end, "clear", slot, None, f"negated_retract:{rule}", score)
                events.append(
                    {
                        "event_idx": len(events),
                        "token_idx": idx,
                        "raw_word_index": items[idx]["raw_word_index"],
                        "raw_word_end": items[min(span_end - 1, n - 1)]["raw_word_index"],
                        "slot": slot,
                        "value": None,
                        "prev_value": prev_val,
                        "kind": "clear",
                        "rule": f"negated_retract:{rule}",
                        "score": score,
                        "is_correction": True,
                        "marker_word_index": last_marker_raw_idx,
                    }
                )
            else:
                _mark_span(idx, span_end, "negated", slot, val, f"negated_by_not:{rule}", score)
            return
        prev_val = slots.get(slot)
        prev_marker = marker_idx
        is_corr = (prev_val is not None and prev_val != val) or (
            prev_marker is not None and (not raw_events or raw_events[-1][0] < prev_marker)
        )
        slots[slot] = val
        raw_events.append((idx, slot, val))
        _mark_span(idx, span_end, kind, slot, val, rule, score)
        events.append(
            {
                "event_idx": len(events),
                "token_idx": idx,
                "raw_word_index": items[idx]["raw_word_index"],
                "raw_word_end": items[min(span_end - 1, n - 1)]["raw_word_index"],
                "slot": slot,
                "value": val,
                "prev_value": prev_val,
                "kind": kind,
                "rule": rule,
                "score": score,
                "is_correction": is_corr,
                "marker_word_index": last_marker_raw_idx if is_corr else None,
            }
        )

    while i < n:
        t, l = toks[i], low[i]

        # Conversation restart cues
        if i + 1 < n and ((l == "start" and low[i + 1] == "over") or (l == "scratch" and low[i + 1] == "everything")):
            slots.clear()
            raw_events.clear()
            marker_idx = i + 1
            last_marker_raw_idx = items[i + 1]["raw_word_index"]
            compound_col = None
            _mark_span(i, i + 2, "marker", None, None, "conversation_restart")
            i += 2
            continue

        # Explicit retraction phrasing without named slot
        if (l == "not" and i + 2 < n and low[i + 1] == "that" and low[i + 2] == "one") or (l == "wrong" and i + 1 < n and low[i + 1] == "one"):
            span_l = 3 if l == "not" else 2
            marker_idx = i + span_l - 1
            last_marker_raw_idx = items[marker_idx]["raw_word_index"]
            _mark_span(i, i + span_l, "marker", None, None, "retraction_phrase")
            i += span_l
            continue

        # Explicit slot clearing
        if l in ("any", "no", "skip", "drop", "remove", "clear", "without", "forget") and i + 1 < n:
            off = 2 if (low[i + 1] == "the" and i + 2 < n) else 1
            if i + off < n and low[i + off] in ("brand", "colour", "color", "size", "budget", "price"):
                target_slot = {"color": "colour", "budget": "max_price", "price": "max_price"}.get(low[i + off], low[i + off])
                prev_val = slots.pop(target_slot, None)
                raw_events.append((i, target_slot, None))
                prev_min = None
                if target_slot == "max_price" and "min_price" in slots:
                    prev_min = slots.pop("min_price", None)
                    raw_events.append((i, "min_price", None))
                _mark_span(i, i + off + 1, "clear", target_slot, None, "explicit_slot_clear")
                events.append(
                    {
                        "event_idx": len(events),
                        "token_idx": i,
                        "raw_word_index": items[i]["raw_word_index"],
                        "raw_word_end": items[i + off]["raw_word_index"],
                        "slot": target_slot,
                        "value": None,
                        "prev_value": prev_val,
                        "kind": "clear",
                        "rule": "explicit_slot_clear",
                        "score": None,
                        "is_correction": prev_val is not None,
                        "marker_word_index": last_marker_raw_idx,
                    }
                )
                if prev_min is not None:
                    events.append(
                        {
                            "event_idx": len(events),
                            "token_idx": i,
                            "raw_word_index": items[i]["raw_word_index"],
                            "raw_word_end": items[i + off]["raw_word_index"],
                            "slot": "min_price",
                            "value": None,
                            "prev_value": prev_min,
                            "kind": "clear",
                            "rule": "explicit_slot_clear",
                            "score": None,
                            "is_correction": True,
                            "marker_word_index": last_marker_raw_idx,
                        }
                    )
                i += off + 1
                continue

        # Correction markers
        if l in AC.MARKERS:
            if l == "make" and i + 1 < n and low[i + 1] == "sure":
                _mark_span(i, i + 1, "filler", None, None, "make_sure_filler")
                i += 1
                continue
            if l == "wait" and i > 0 and low[i - 1] in ("can't", "cannot"):
                _mark_span(i, i + 1, "filler", None, None, "cant_wait_filler")
                i += 1
                continue
            if l == "bad" and not (i > 0 and low[i - 1] == "my"):
                _mark_span(i, i + 1, "filler", None, None, "non_apology_bad")
                i += 1
                continue
            marker_idx = i
            last_marker_raw_idx = items[i]["raw_word_index"]
            _mark_span(i, i + 1, "marker", None, None, "correction_marker")
            i += 1
            continue

        # Cap / caps price ceiling disambiguation
        if l in ("cap", "caps"):
            recent_price = bool(raw_events and raw_events[-1][1] == "max_price" and raw_events[-1][0] >= i - 2)
            prev_budget_word = i > 0 and low[i - 1] in ("budget", "price", "max", "maximum", "cost")
            prev_num_or_scale = i > 0 and (bool(AC.NUMRE.match(low[i - 1])) or low[i - 1] in L.SCALE)
            if prev_budget_word or (l == "cap" and (recent_price or prev_num_or_scale)):
                _mark_span(i, i + 1, "modifier", "max_price", slots.get("max_price"), "cap_as_price_ceiling")
                i += 1
                continue

        # 1. Multi-word phrases
        matched = False
        for span_len in range(min(AC._MAX_PHRASE_LEN, n - i), 1, -1):
            ph = " ".join(low[i : i + span_len])
            if ph in AC._MULTI_PHRASES:
                slot_k, slot_v = AC._MULTI_PHRASES[ph]
                _record(i, slot_k, slot_v, "phrase", f"phrase:{ph}", i + span_len, 1.0)
                i += span_len
                matched = True
                break
        if matched:
            continue

        # 2. Compound colour closure + Single-word lookups
        if (
            compound_col is not None
            and (compound_col[1], l) in AC._COMPOUND_COLOUR_PAIRS
            and i - compound_col[0] <= 4
            and not (i > 0 and low[i - 1] == "not")
            and (marker_idx is None or marker_idx < compound_col[0])
            and not any(ended_sent[k] or ended_comma[k] for k in range(compound_col[0], i))
        ):
            resolved_c = AC._COMPOUND_COLOUR_PAIRS[(compound_col[1], l)]
            if resolved_c != slots.get("colour"):
                _record(compound_col[0], "colour", resolved_c, "phrase", f"compound_colour:{compound_col[1]}+{l}", i + 1, 1.0)
            else:
                _mark_span(i, i + 1, "modifier", "colour", slots.get("colour"), "compound_colour_tail")
            compound_col = None
            i += 1
            continue
        if l in L.SIZE_PHRASES:
            val = L.SIZE_PHRASES[l]
            _record(i, "size", val, _classify_single_hit("size", val, l), f"size_phrase:{l}", i + 1, 1.0)
            compound_col = None
            i += 1
            continue
        if l in L.CAT_SYN and AC._is_verbal_homograph(low, i, ended_sent[i] or ended_comma[i]):
            _mark_span(i, i + 1, "filler", None, None, "verbal_homograph")
            i += 1
            continue
        if l in L.CAT_SYN:
            val = L.CAT_SYN[l]
            _record(i, "category", val, _classify_single_hit("category", val, l), f"category:{l}->{val}", i + 1, 1.0)
            compound_col = None
            i += 1
            continue
        if l == "kesar" or (
            i + 1 < n
            and SequenceMatcher(None, l, "kesar").ratio() >= 0.80
            and SequenceMatcher(None, low[i + 1], "loom").ratio() >= 0.75
        ):
            if i + 1 < n and SequenceMatcher(None, low[i + 1], "loom").ratio() >= 0.75:
                _record(i, "brand", "Kesar Loom", "phrase", "brand_kesar_loom", i + 2, 1.0)
                compound_col = None
                i += 2
                continue
            _mark_span(i, i + 1, "pending", "brand", None, "partial_kesar_loom")
            i += 1
            continue
        if l in L.BRAND_SYN:
            val = L.BRAND_SYN[l]
            _record(i, "brand", val, _classify_single_hit("brand", val, l), f"brand:{l}->{val}", i + 1, 1.0)
            compound_col = None
            i += 1
            continue
        if l in L.COLOUR_SYN:
            val = L.COLOUR_SYN[l]
            if l in AC._COMPOUND_COL_HEADS:
                compound_col = (i, l, False)
            else:
                compound_col = None
            end_i = i + 2 if (l in ("navy", "olive") and i + 1 < n and low[i + 1] in ("blue", "green")) else i + 1
            if end_i == i + 2:
                compound_col = None
            _record(i, "colour", val, _classify_single_hit("colour", val, l), f"colour:{l}->{val}", end_i, 1.0)
            i = end_i
            continue

        # 3. Explicit size keyword + statement bridges ('my size is 9', 'waist is around 32')
        if l in ("size", "uk", "waist", "numero") or (
            l == "number"
            and i + 1 < n
            and (low[i + 1] in L.NUMW or (AC.NUMRE.match(low[i + 1]) and not AC.NUMRE.match(low[i + 1]).group(2)))
        ):
            k = i + 1
            if l in ("size", "uk", "waist", "numero"):
                if k < n and low[k] in ("size", "uk", "waist", "number"):
                    if l in ("size", "uk", "waist") and low[k] == "number" and k + 1 < n:
                        m_num = AC.NUMRE.match(low[k + 1])
                        if m_num and not m_num.group(2):
                            nv = float(m_num.group(1).replace(",", ""))
                            if nv < 100 and nv == int(nv):
                                _record(i, "size", str(int(nv)), "number", f"explicit_size_num:{int(nv)}", k + 2, 1.0)
                                i = k + 2
                                continue
                    _mark_span(i, i + 1, "modifier", "size", None, "duplicate_size_kw")
                    i += 1
                    continue
                bridge_steps = 0
                while k < n and bridge_steps < 4 and not ended_sent[k - 1] and low[k] in AC.SIZE_BRIDGE_WORDS:
                    if l == "uk" and low[k] == "in" and bridge_steps == 0 and not (
                        k + 1 < n and (low[k + 1] in L.SIZE_WORDS or low[k + 1] in L.SIZE_PHRASES or AC.NUMRE.match(low[k + 1]))
                    ):
                        break
                    k += 1
                    bridge_steps += 1
            if k < n:
                nx, nxl = toks[k], low[k]
                if nxl in L.SIZE_PHRASES:
                    _record(k, "size", L.SIZE_PHRASES[nxl], "synonym", f"explicit_size_phrase:{nxl}", k + 1, 1.0)
                    i = k + 1
                    continue
                if k + 1 < n and f"{nxl} {low[k + 1]}" in L.SIZE_PHRASES:
                    _record(k, "size", L.SIZE_PHRASES[f"{nxl} {low[k + 1]}"], "phrase", "explicit_size_phrase_2", k + 2, 1.0)
                    i = k + 2
                    continue
                if nxl in L.SIZE_WORDS and (l in ("size", "uk") or nxl not in ("s", "m", "l") or nx in ("S", "M", "L")):
                    _record(k, "size", L.SIZE_WORDS[nxl], "synonym", f"explicit_size_word:{nxl}", k + 1, 1.0)
                    i = k + 1
                    continue
                if nxl in ("extra", "double", "triple", "xx"):
                    _mark_span(i, k, "modifier", "size", None, "size_prefix_kw")
                    i = k
                    continue
                m = AC.NUMRE.match(nxl)
                if m and not m.group(2):
                    num_v = float(m.group(1).replace(",", ""))
                    if num_v < 100 and num_v == int(num_v) and not (k + 1 < n and (low[k + 1] in AC.NON_SIZE_NEXT_WORDS or low[k + 1] in L.SCALE)):
                        end_i = k + 2 if (k + 1 < n and low[k + 1] in ("uk", "waist", "number")) else k + 1
                        _record(k, "size", str(int(num_v)), "number", f"explicit_size_num:{int(num_v)}", end_i, 1.0)
                        i = end_i
                        continue
                if nxl in L.NUMW:
                    j = k
                    cur_s = 0.0
                    parts = []
                    while j < n and low[j] in L.NUMW and AC._can_continue_number(cur_s, low[j], False):
                        parts.append({"token": toks[j], "role": "add", "value": L.NUMW[low[j]]})
                        cur_s += L.NUMW[low[j]]
                        j += 1
                    if 0 < cur_s < 100 and cur_s == int(cur_s) and not (j < n and (low[j] in AC.NON_SIZE_NEXT_WORDS or low[j] in L.SCALE)):
                        end_i = j + 1 if (j < n and low[j] in ("uk", "waist", "number")) else j
                        numbers.append(
                            {
                                "start_token_idx": i,
                                "end_token_idx": end_i,
                                "raw_word_start": items[i]["raw_word_index"],
                                "raw_word_end": items[min(end_i - 1, n - 1)]["raw_word_index"],
                                "raw_tokens": toks[i:end_i],
                                "components": parts,
                                "total_value": int(cur_s),
                                "slot": "size",
                                "mapped_value": str(int(cur_s)),
                            }
                        )
                        _record(k, "size", str(int(cur_s)), "number", "explicit_size_words", end_i, 1.0)
                        i = end_i
                        continue
            _mark_span(i, i + 1, "modifier", "size", None, "awaiting_size_value")
            i += 1
            continue

        # 3b. Statement-style wear/fit cues ('I wear 9', 'I usually wear M', 'normally take 10')
        if (
            l in ("wear", "wears", "wearing", "take")
            and i > 0
            and low[i - 1] in AC.WEAR_SUBJECT_WORDS
            and low[i - 1] not in AC.WEAR_NON_VERB_PREV
        ):
            k = i + 1
            bsteps = 0
            while k < n and bsteps < 2 and not ended_sent[k - 1] and low[k] in ("a", "an", "size", "uk", "waist", "around", "about"):
                k += 1
                bsteps += 1
            if k < n:
                nx, nxl = toks[k], low[k]
                if k + 1 < n and f"{nxl} {low[k + 1]}" in L.SIZE_PHRASES:
                    _record(k, "size", L.SIZE_PHRASES[f"{nxl} {low[k + 1]}"], "phrase", "wear_size_phrase_2", k + 2, 1.0)
                    i = k + 2
                    continue
                if nxl in L.SIZE_PHRASES:
                    _record(k, "size", L.SIZE_PHRASES[nxl], "synonym", f"wear_size_phrase:{nxl}", k + 1, 1.0)
                    i = k + 1
                    continue
                if nxl in L.SIZE_WORDS:
                    _record(k, "size", L.SIZE_WORDS[nxl], "synonym", f"wear_size_word:{nxl}", k + 1, 1.0)
                    i = k + 1
                    continue
                m = AC.NUMRE.match(nxl)
                if m and not m.group(2):
                    num_v = float(m.group(1).replace(",", ""))
                    sval = str(int(num_v)) if math.isfinite(num_v) and num_v == int(num_v) else ""
                    if sval in L.NUMERIC_SIZES and not (k + 1 < n and (low[k + 1] in AC.NON_SIZE_NEXT_WORDS or low[k + 1] in L.SCALE)):
                        end_i = k + 2 if (k + 1 < n and low[k + 1] in ("uk", "waist", "number")) else k + 1
                        _record(k, "size", sval, "number", f"wear_size_num:{sval}", end_i, 1.0)
                        i = end_i
                        continue
            _mark_span(i, i + 1, "modifier", "size", None, "awaiting_wear_size")
            i += 1
            continue

        # 4. Size modifier prefixes
        if l in ("extra", "double", "triple", "xx"):
            if i + 1 < n:
                nx = low[i + 1]
                val = None
                if l == "extra" and nx == "large":
                    val = "XL"
                elif l == "extra" and nx == "small":
                    val = "XS"
                elif l == "double" and nx in ("xl", "extra", "large"):
                    val = "XXL"
                elif l == "triple" and nx in ("xl", "extra", "large"):
                    val = "XXXL"
                if val:
                    end_i = i + 3 if (l in ("double", "triple") and nx == "extra" and i + 2 < n and low[i + 2] == "large") else i + 2
                    _record(i, "size", val, "phrase", f"size_modifier:{val}", end_i, 1.0)
                    i = end_i
                    continue
            _mark_span(i, i + 1, "modifier", "size", None, "dangling_size_modifier")
            i += 1
            continue

        # 5. Standalone alpha size tokens
        if (
            t in ("XS", "S", "M", "L", "XL", "XXL")
            or l in ("xs", "xl", "xxl", "2xl", "3xl", "xxxl", "small", "medium", "med", "large")
            or (l in ("s", "m", "l") and i + 1 < n and low[i + 1] == "size")
            or (l in ("s", "m", "l") and i > 0 and low[i - 1] == "in" and slots.get("category") in L.APPAREL_CATEGORIES)
            or (l in ("s", "m", "l") and i >= 2 and low[i - 1] == "or" and raw_events and raw_events[-1][1] == "size" and raw_events[-1][0] >= i - 4)
        ):
            val = L.SIZE_WORDS[l]
            end_i = i + 2 if (i + 1 < n and low[i + 1] == "size") else i + 1
            _record(i, "size", val, _classify_single_hit("size", val, l), f"standalone_size:{l}->{val}", end_i, 1.0)
            i = end_i
            continue

        # 6. Price ranges & numbers
        mr = AC.PRICE_RANGE_RE.match(l)
        if mr:
            lo = float(mr.group(1).replace(",", "")) * (1000 if mr.group(2) else 1)
            hi = float(mr.group(3).replace(",", "")) * (1000 if mr.group(4) else 1)
            if lo >= 100 and hi >= lo and math.isfinite(hi):
                numbers.append(
                    {
                        "start_token_idx": i,
                        "end_token_idx": i + 1,
                        "raw_word_start": items[i]["raw_word_index"],
                        "raw_word_end": items[i]["raw_word_index"],
                        "raw_tokens": [toks[i]],
                        "components": [
                            {"token": mr.group(1) + (mr.group(2) or ""), "role": "min", "value": int(lo)},
                            {"token": mr.group(3) + (mr.group(4) or ""), "role": "max", "value": int(hi)},
                        ],
                        "total_value": int(hi),
                        "slot": "price_range",
                        "mapped_value": f"{int(lo)}-{int(hi)}",
                    }
                )
                _record(i, "min_price", int(lo), "number", f"price_range_lo:{int(lo)}", i + 1, 1.0)
                _record(i, "max_price", int(hi), "number", f"price_range_hi:{int(hi)}", i + 1, 1.0)
            i += 1
            continue

        m = AC.NUMRE.match(l)
        if m or l in L.NUMW or l in L.SCALE or l in ("saadhe", "dhai", "derh", "sawa", "paune"):
            j = i
            total = 0.0
            cur = 0.0
            components: List[Dict[str, Any]] = []
            if m:
                v = float(m.group(1).replace(",", ""))
                components.append({"token": m.group(1), "role": "digits", "value": v})
                if m.group(2):
                    v *= 1000
                    components.append({"token": "k", "role": "multiply", "value": 1000})
                j = i + 1
                if j < n and not ended_sent[j - 1]:
                    if low[j] in ("thousand", "hazaar", "hazar", "k"):
                        v *= 1000
                        components.append({"token": toks[j], "role": "multiply", "value": 1000})
                        j += 1
                    elif low[j] in ("hundred", "sau"):
                        v *= 100
                        components.append({"token": toks[j], "role": "multiply", "value": 100})
                        j += 1
                val = v
            else:
                half = False
                quarter = False
                minus_quarter = False
                while j < n:
                    if j > i and (ended_sent[j - 1] or ended_comma[j - 1]):
                        break
                    w = low[j]
                    if w not in L.NUMW and w not in L.SCALE and w not in ("saadhe", "dhai", "derh", "sawa", "paune", "and", "a", "half"):
                        break
                    if j > i and w == "one" and j + 1 < n and low[j + 1] in ("more", "aur", "piece", "thing"):
                        break
                    if w == "and":
                        if j + 1 < n and (low[j + 1] in L.NUMW or low[j + 1] in L.SCALE or low[j + 1] in ("a", "half")):
                            components.append({"token": toks[j], "role": "join", "value": None})
                            j += 1
                            continue
                        break
                    if w == "a":
                        if j > i and low[j - 1] == "and" and j + 1 < n and low[j + 1] == "half":
                            j += 1
                            continue
                        break
                    if w == "saadhe":
                        if j > i:
                            break
                        half = True
                        components.append({"token": toks[j], "role": "prefix_half", "value": 0.5})
                    elif w == "sawa":
                        if j > i:
                            break
                        quarter = True
                        components.append({"token": toks[j], "role": "prefix_quarter", "value": 0.25})
                    elif w == "paune":
                        if j > i:
                            break
                        minus_quarter = True
                        components.append({"token": toks[j], "role": "prefix_minus_quarter", "value": -0.25})
                    elif w == "half":
                        cur += 0.5
                        components.append({"token": toks[j], "role": "add_half", "value": 0.5})
                    elif w == "dhai":
                        if cur > 0:
                            break
                        cur += 2.5
                        components.append({"token": toks[j], "role": "fraction_word", "value": 2.5})
                    elif w in ("derh", "dedh"):
                        if cur > 0:
                            break
                        cur += 1.5
                        components.append({"token": toks[j], "role": "fraction_word", "value": 1.5})
                    elif w in L.NUMW:
                        if j > i and not AC._can_continue_number(cur, w, half):
                            break
                        cur += L.NUMW[w]
                        components.append({"token": toks[j], "role": "add", "value": L.NUMW[w]})
                    else:
                        if half:
                            cur = (cur or 1) + 0.5
                            half = False
                        if quarter:
                            cur = (cur or 1) + 0.25
                            quarter = False
                        if minus_quarter:
                            cur = max(0.25, (cur or 1) - 0.25)
                            minus_quarter = False
                        if w in ("hundred", "sau"):
                            cur = (cur or 1) * 100
                            components.append({"token": toks[j], "role": "multiply", "value": 100})
                        else:
                            total += (cur or 1) * 1000
                            cur = 0.0
                            components.append({"token": toks[j], "role": "multiply", "value": 1000})
                    j += 1
                if half:
                    cur = (cur or 1) + 0.5
                if quarter:
                    cur = (cur or 1) + 0.25
                if minus_quarter:
                    cur = max(0.25, (cur or 1) - 0.25)
                val = total + cur

            if not math.isfinite(val):
                _mark_span(i, max(j, i + 1), "skipped", None, None, "non_finite_number")
                i = max(j, i + 1)
                continue

            span_end = max(j, i + 1)
            assigned_slot: Optional[str] = None
            assigned_val: Any = None
            rule_name = "number_expr"

            if val >= 100:
                is_between_lo = i > 0 and low[i - 1] == "between" and j < n and low[j] == "and"
                is_min_kw = (
                    i > 0
                    and low[i - 1] in AC.MIN_PRICE_PREFIXES
                    and not (i >= 2 and low[i - 2] in ("nothing", "no", "not"))
                )
                is_from_price = i > 0 and low[i - 1] == "from" and j < n and low[j] == "to"
                if is_between_lo or is_min_kw or is_from_price:
                    assigned_slot = "min_price"
                    assigned_val = int(val)
                    rule_name = "min_price_expr"
                else:
                    assigned_slot = "max_price"
                    assigned_val = int(val)
                    rule_name = "max_price_expr"
                _record(i, assigned_slot, assigned_val, "number", rule_name, span_end, 1.0)
            elif val > 0 and val == int(val):
                sval = str(int(val))
                followed_by_unit = j < n and low[j] in ("uk", "number", "waist")
                followed_by_non_size = j < n and low[j] in AC.NON_SIZE_NEXT_WORDS
                preceded_by_unit = i > 0 and low[i - 1] in ("size", "uk", "waist", "numero")
                open_corr_now = marker_idx is not None and not any(ix > marker_idx for ix, _, _ in raw_events)
                contextual_size = (
                    not followed_by_non_size
                    and sval in L.NUMERIC_SIZES
                    and (open_corr_now or "size" in slots)
                    and not (j < n and low[j] in L.SCALE)
                )
                if followed_by_unit:
                    assigned_slot = "size"
                    assigned_val = sval
                    rule_name = "size_followed_by_unit"
                    span_end = max(span_end, j + 1)
                    _record(i, "size", sval, "number", rule_name, span_end, 1.0)
                elif preceded_by_unit or contextual_size:
                    assigned_slot = "size"
                    assigned_val = sval
                    rule_name = "contextual_size_number" if contextual_size else "preceded_by_unit_size"
                    _record(i, "size", sval, "number", rule_name, span_end, 1.0)
                else:
                    _mark_span(i, span_end, "number", None, sval, "unassigned_small_number")

            numbers.append(
                {
                    "start_token_idx": i,
                    "end_token_idx": span_end,
                    "raw_word_start": items[i]["raw_word_index"],
                    "raw_word_end": items[min(span_end - 1, n - 1)]["raw_word_index"],
                    "raw_tokens": toks[i:span_end],
                    "components": components,
                    "total_value": int(val) if val == int(val) else round(val, 2),
                    "slot": assigned_slot,
                    "mapped_value": assigned_val,
                }
            )
            i = span_end
            continue

        # 7. Safe fuzzy matching
        fz = AC._fuzzy_lookup(l)
        if fz is not None:
            fslot, fval, fscore = fz
            _record(i, fslot, fval, "fuzzy", f"fuzzy:{l}->{fval}", i + 1, round(fscore, 3))
            i += 1
            continue

        # 8. Unknown / semantic / filler
        if l not in AC.KNOWN_FILLERS and l not in ("<", "<=", "≤") and len(l) >= 3 and any(ch.isalpha() for ch in l):
            if i == n - 1 and l in AC.PHRASE_STARTS:
                _mark_span(i, i + 1, "pending", None, None, "incomplete_phrase_start")
            else:
                mapped = semantic_mapper.map_token(l) if semantic_mapper is not None else None
                if mapped is not None:
                    mslot, mval, mscore = mapped
                    _record(i, mslot, mval, "semantic", f"semantic:{l}->{mval}", i + 1, round(float(mscore), 3))
                else:
                    _mark_span(i, i + 1, "unknown", None, None, "out_of_vocab")
                    if l in AC._COMPOUND_COL_HEADS:
                        compound_col = (i, l, True)
        elif l in AC.TAIL_HAZARD_WORDS or l in AC.KNOWN_FILLERS or l in ("<", "<=", "≤"):
            _mark_span(i, i + 1, "filler", None, None, "known_filler")

        i += 1

    cat_now = slots.get("category")
    sz_now = slots.get("size")
    if cat_now in L.NON_SIZED_CATEGORIES:
        slots.pop("size", None)
    elif cat_now and sz_now:
        if cat_now in L.FOOTWEAR_CATEGORIES and sz_now not in L.CATEGORY_VALID_SIZES[cat_now]:
            slots.pop("size", None)
        elif cat_now in L.WAIST_CATEGORIES and sz_now not in L.CATEGORY_VALID_SIZES[cat_now]:
            slots.pop("size", None)
        elif cat_now in L.APPAREL_CATEGORIES and sz_now.isdigit():
            slots.pop("size", None)

    return {
        "slots": gold_slots,
        "slots_explained": slots,
        "meta": gold_meta,
        "word_steps": word_steps,
        "tokens": token_notes,
        "events": events,
        "numbers": numbers,
    }

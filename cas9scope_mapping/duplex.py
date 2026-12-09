"""Pure sequence guide–target duplex alignment (independent of PDB mapping).

The engine aligns guide RNA 5'→3' against target TS positions traversed in
descending original 5'→3' coordinates. Scores are engineering parameters,
not probabilities or claims about Cas9 activity.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterator, Mapping
import hashlib
import json
from types import MappingProxyType


ALGORITHM_VERSION = "guide_target_duplex_dp_v1"
SCORE_PROFILE_ID = "guide_target_global"
SCORE_PROFILE_VERSION = "1.0.0"
MAX_OPTIMAL_TRACEBACKS = 10_000
DNA_ALPHABET = set("ACGTRYSWKMBDHVN")
RNA_ALPHABET = set("ACGURYSWKMBDHVN")
_IUPAC_DNA: dict[str, frozenset[str]] = {
    "A": frozenset("A"), "C": frozenset("C"), "G": frozenset("G"), "T": frozenset("T"),
    "R": frozenset("AG"), "Y": frozenset("CT"), "S": frozenset("GC"), "W": frozenset("AT"),
    "K": frozenset("GT"), "M": frozenset("AC"), "B": frozenset("CGT"), "D": frozenset("AGT"),
    "H": frozenset("ACT"), "V": frozenset("ACG"), "N": frozenset("ACGT"),
}
_IUPAC_RNA = {key: frozenset("U" if base == "T" else base for base in value) for key, value in _IUPAC_DNA.items()}
_IUPAC_RNA["U"] = frozenset("U")
WC = frozenset({("A", "T"), ("U", "A"), ("C", "G"), ("G", "C")})
SCORE: Mapping[str, int] = MappingProxyType({"match": 2, "definite_mismatch": -3, "gap_open": -5, "gap_extend": -1})


class DuplexInputError(ValueError):
    def __init__(self, code: str, message_zh: str, details: dict[str, Any] | None = None):
        super().__init__(message_zh)
        self.code, self.message_zh, self.details = code, message_zh, details or {}


class DuplexTracebackOverflow(RuntimeError):
    def __init__(self, count_lower_bound: int, limit: int = MAX_OPTIMAL_TRACEBACKS):
        super().__init__("最优 traceback 数量超过上限")
        self.details = {
            "overflow": True, "candidate_limit": limit,
            "candidate_count_lower_bound": count_lower_bound, "candidate_count_exact": None,
            "count_unit": "distinct_optimal_traceback_signature",
            "counting_scope": "single_request_single_interval_single_scoring_profile",
            "search_complete": False, "returned_candidates_complete": False,
            "analysis_status": "overflow",
        }


@dataclass(frozen=True)
class _Cell:
    score: int
    predecessors: tuple[tuple[int, int, str], ...]
    optimal_path_count: int


def normalize_and_validate(raw: str, molecule_type: str, field_name: str) -> str:
    if not isinstance(raw, str):
        raise DuplexInputError("invalid_input", f"{field_name} 必须是文本。")
    normalized = "".join(raw.split()).upper()
    if not normalized:
        raise DuplexInputError("invalid_input", f"{field_name} 不能为空。", {"field": field_name})
    alphabet = RNA_ALPHABET if molecule_type == "RNA" else DNA_ALPHABET
    invalid = []
    sequence_position = 0
    for offset, char in enumerate(raw, 1):
        if char.isspace():
            continue
        sequence_position += 1
        if char.upper() not in alphabet:
            reason = "RNA 不允许 T" if molecule_type == "RNA" and char.upper() == "T" else "DNA 不允许 U" if molecule_type == "DNA" and char.upper() == "U" else "非 IUPAC 核酸字符"
            invalid.append({"raw_offset": offset, "sequence_position": sequence_position, "character": char, "reason": reason})
    if invalid:
        raise DuplexInputError("invalid_input", f"{field_name} 含非法字符；原始输入未被修改。", {"field": field_name, "invalid_characters": invalid})
    return normalized


def classify_pair(guide_base: str, target_base: str) -> tuple[str, str, int]:
    """Return relation, certainty, engineering score for an RNA/DNA column."""
    gs, ts = _IUPAC_RNA[guide_base], _IUPAC_DNA[target_base]
    possible = any((g, t) in WC for g in gs for t in ts)
    singleton = len(gs) == 1 and len(ts) == 1
    if singleton and possible:
        return "wc_compatible", "definite", SCORE["match"]
    if singleton:
        return "definite_mismatch", "definite", SCORE["definite_mismatch"]
    if possible:
        return "ambiguous_pair", "ambiguous", 0
    return "no_canonical_pair_possible", "ambiguous", SCORE["definite_mismatch"]


def _put(cell: dict[tuple[int, int, str], _Cell], key: tuple[int, int, str], options: list[tuple[int, tuple[tuple[int, int, str], ...]]]) -> None:
    if not options:
        return
    best = max(score for score, _ in options)
    pred = tuple(sorted({p for score, ps in options if score == best for p in ps}))
    # Every predecessor denotes a disjoint final operation/state, so path counts
    # add. We need only distinguish <= budget from overflow; saturating prevents
    # combinatorially large Python integers from accumulating across the grid.
    cell[key] = _Cell(best, pred, min(MAX_OPTIMAL_TRACEBACKS + 1, sum(cell[p].optimal_path_count for p in pred)))


def _optimal_path_count(cells: dict[tuple[int, int, str], _Cell], ends: list[tuple[int, int, str]], cap: int | None = None) -> int:
    """Count distinct traceback paths represented by disjoint terminal states.

    DP predecessor construction deduplicates identical predecessor identities,
    and operation/state transitions are one-to-one with an ordered path
    signature. Optional saturation is useful for preflight budget checks.
    """
    total = sum(cells[end].optimal_path_count for end in ends)
    return min(total, cap) if cap is not None else total


def _analysis_identity(request: dict[str, Any]) -> str:
    """Stable identity for one analysis configuration and its declared inputs.

    request_id is intentionally excluded: retrying the same declared analysis
    must not change its identity. The path signature remains configuration-free.
    """
    identity = {
        "algorithm_version": ALGORITHM_VERSION,
        "scoring_profile_id": SCORE_PROFILE_ID,
        "scoring_profile_version": SCORE_PROFILE_VERSION,
        "scoring_parameters": dict(SCORE),
        "terminal_policy": "global_affine_penalty_no_free_ends",
        "request": {key: value for key, value in request.items() if key != "request_id"},
    }
    payload = json.dumps(identity, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _tracebacks(cells: dict[tuple[int, int, str], _Cell], ends: list[tuple[int, int, str]], guide_positions: list[int], target_positions: list[int], guide: str, target_view: str, limit: int) -> Iterator[list[tuple[str, int | None, int | None]]]:
    """Lazy complete traceback enumeration from the optimal-path DAG."""
    emitted = 0
    origin = (0, 0, "P")
    for end in sorted(ends):
        # Explicit DFS avoids Python recursion limits on long but valid sequences.
        stack: list[tuple[tuple[int, int, str], int]] = [(end, 0)]
        path_reverse: list[tuple[str, int | None, int | None]] = []
        while stack:
            node, next_index = stack[-1]
            if node == origin:
                emitted += 1
                if emitted > limit:
                    raise DuplexTracebackOverflow(limit + 1, limit)
                yield list(reversed(path_reverse))
                stack.pop()
                if path_reverse:
                    path_reverse.pop()
                continue
            preds = cells[node].predecessors
            if next_index >= len(preds):
                stack.pop()
                if path_reverse:
                    path_reverse.pop()
                continue
            stack[-1] = (node, next_index + 1)
            i, j, state = node
            if state == "P": op = ("paired", guide_positions[i - 1], target_positions[j - 1])
            elif state == "G": op = ("guide_only_gap", guide_positions[i - 1], None)
            else: op = ("target_only_gap", None, target_positions[j - 1])
            pi, pj, ps = preds[next_index]
            path_reverse.append(op)
            stack.append(((pi, pj, ps), 0))


def _build_candidate(path: list[tuple[str, int | None, int | None]], guide: str, target: str, guide_raw_bases: list[str], target_raw_bases: list[str], target_positions: list[int], start: int, end: int, score: int, ordinal: int) -> dict[str, Any]:
    columns: list[dict[str, Any]] = []
    for col_index, (operation, gp, tp) in enumerate(path, 1):
        gb = guide[gp - 1] if gp is not None else None
        tb = target[tp - 1] if tp is not None else None
        g_raw = guide_raw_bases[gp - 1] if gp is not None else None
        t_raw = target_raw_bases[tp - 1] if tp is not None else None
        if operation == "paired":
            relation, certainty, _ = classify_pair(gb, tb)
            col_op = "paired_column"
        else:
            relation, certainty = "unpaired", "not_applicable"
            col_op = operation
        columns.append({
            "alignment_column": col_index, "operation": col_op,
            "guide_position_5_to_3": gp, "guide_base_raw": g_raw, "guide_base_normalized": gb,
            "target_position_5_to_3": tp, "target_base_raw": t_raw, "target_base_normalized": tb,
            "target_interval_local_position": (tp - start + 1) if tp is not None else None,
            "pair_relation": relation, "base_certainty": certainty,
            "pam_proximal_position": None,
        })
    signature_payload = [(c["operation"], c["guide_position_5_to_3"], c["target_position_5_to_3"]) for c in columns]
    signature = hashlib.sha256(json.dumps(signature_payload, separators=(",", ":")).encode()).hexdigest()
    guide_position_map = [{"position_5_to_3": c["guide_position_5_to_3"], "alignment_column": c["alignment_column"], "operation": c["operation"]} for c in columns if c["guide_position_5_to_3"] is not None]
    target_position_map = [{"position_5_to_3": c["target_position_5_to_3"], "interval_local_position": c["target_interval_local_position"], "alignment_column": c["alignment_column"], "operation": c["operation"]} for c in columns if c["target_position_5_to_3"] is not None]
    paired = [c for c in columns if c["operation"] == "paired_column"]
    relation_counts = {k: sum(c["pair_relation"] == k for c in paired) for k in ("wc_compatible", "definite_mismatch", "ambiguous_pair", "no_canonical_pair_possible")}
    mismatch_runs: list[dict[str, Any]] = []
    run: list[dict[str, Any]] = []
    def flush_run() -> None:
        nonlocal run
        if run:
            mismatch_runs.append({"guide_positions_5_to_3": [x["guide_position_5_to_3"] for x in run], "target_positions_5_to_3": [x["target_position_5_to_3"] for x in run], "alignment_columns": [x["alignment_column"] for x in run]})
            run = []
    for c in columns:
        if c["pair_relation"] == "definite_mismatch": run.append(c)
        else: flush_run()
    flush_run()
    gap_runs: list[dict[str, Any]] = []
    i = 0
    while i < len(columns):
        if columns[i]["operation"] not in ("guide_only_gap", "target_only_gap"):
            i += 1; continue
        kind = columns[i]["operation"]
        j = i + 1
        while j < len(columns) and columns[j]["operation"] == kind: j += 1
        terminal = i == 0 or j == len(columns)
        anchors = []
        if i > 0 and columns[i - 1]["operation"] == "paired_column": anchors.append(columns[i - 1])
        if j < len(columns) and columns[j]["operation"] == "paired_column": anchors.append(columns[j])
        internal = not terminal and len(anchors) == 2
        gap_columns = columns[i:j]
        bulge_type = "putative_rna_bulge" if kind == "guide_only_gap" else "putative_dna_bulge"
        gap_runs.append({
            "gap_run_id": f"gap-{len(gap_runs)+1}", "gap_side": "guide" if kind == "guide_only_gap" else "target",
            "alignment_columns": [c["alignment_column"] for c in gap_columns],
            "guide_positions_5_to_3": [c["guide_position_5_to_3"] for c in gap_columns if c["guide_position_5_to_3"] is not None],
            "target_positions_5_to_3": [c["target_position_5_to_3"] for c in gap_columns if c["target_position_5_to_3"] is not None],
            "terminal_status": "terminal" if terminal else "internal",
            "bulge_candidate": internal,
            "candidate_type": bulge_type if internal else None,
            "anchors": [{"alignment_column": a["alignment_column"], "guide_position_5_to_3": a["guide_position_5_to_3"], "target_position_5_to_3": a["target_position_5_to_3"], "pair_relation": a["pair_relation"]} for a in anchors],
        })
        i = j
    two_sided_guide_positions = {c["guide_position_5_to_3"] for c in paired}
    two_sided_target_positions = {c["target_position_5_to_3"] for c in paired}
    guide_total, target_total = len(guide), end - start + 1
    complete_coverage = len(two_sided_guide_positions) == guide_total and len(two_sided_target_positions) == target_total
    return {
        "candidate_id": f"duplex-{ordinal}-{signature[:12]}", "alignment_score": score,
        "optimal_traceback_signature": signature, "alignment_columns": columns,
        "position_mappings": {"guide": guide_position_map, "target": target_position_map},
        "mismatch_runs": mismatch_runs, "gap_runs": gap_runs,
        "bulge_candidates": [{"event_id": f"{signature[:12]}:{g['gap_run_id']}", "candidate_type": g["candidate_type"], "gap_run_id": g["gap_run_id"], "anchors": g["anchors"]} for g in gap_runs if g["bulge_candidate"]],
        "summary": {
            "input_guide_length": guide_total, "input_target_interval_length": target_total,
            "two_sided_alignment_column_count": len(paired),
            "guide_positions_in_two_sided_columns": len(two_sided_guide_positions),
            "target_positions_in_two_sided_columns": len(two_sided_target_positions),
            "two_sided_alignment_coverage_status": "all_positions_have_two_sided_columns" if complete_coverage else "some_positions_without_two_sided_column",
            "alignment_consumption_status": "all_interval_positions_consumed",
            "pair_relation_counts": relation_counts,
            "definite_mismatch_count": relation_counts["definite_mismatch"],
            "algorithmic_gap_run_count": len(gap_runs),
            "putative_bulge_candidate_count": sum(g["bulge_candidate"] for g in gap_runs),
        },
    }


def analyze_duplex(request: dict[str, Any]) -> dict[str, Any]:
    """Validate and analyze one explicit guide / target interval request."""
    if request.get("duplex_schema_version") != "1.0":
        raise DuplexInputError("unsupported_version", "仅支持 duplex_schema_version=1.0。", {"supported_versions": ["1.0"]})
    guide = normalize_and_validate(request.get("guide", {}).get("sequence_raw", ""), "RNA", "guide.sequence_raw")
    target = normalize_and_validate(request.get("target", {}).get("sequence_raw", ""), "DNA", "target.sequence_raw")
    g = request["guide"]; t = request["target"]
    if g.get("molecule_type") != "RNA": raise DuplexInputError("unsupported_parameter", "Guide spacer 必须是 RNA。")
    if g.get("orientation") != "5_to_3" or t.get("orientation") != "5_to_3": raise DuplexInputError("unsupported_parameter", "Guide 与 Target TS 必须明确声明为 5′→3′；本版不推断方向。")
    if g.get("completeness") != "complete": raise DuplexInputError("unsupported_parameter", "本版要求完整 Guide spacer；不会补齐部分序列。", {"source_completeness": g.get("completeness")})
    if t.get("molecule_type") != "DNA" or t.get("strand_role") != "TS": raise DuplexInputError("unsupported_parameter", "Target 必须明确为 DNA Target Strand（TS）。")
    interval = t.get("interval") or {}
    start, end = interval.get("start"), interval.get("end")
    if not isinstance(start, int) or isinstance(start, bool) or not isinstance(end, int) or isinstance(end, bool) or start < 1 or end < start or end > len(target):
        raise DuplexInputError("invalid_input", "Target interval 必须是完整 TS 序列上的有效 1-based inclusive 区间。", {"start": start, "end": end, "target_length": len(target)})
    if interval.get("coordinate_system") not in (None, "target_ts_5_to_3_1_based_inclusive"):
        raise DuplexInputError("unsupported_parameter", "不支持的 Target interval 坐标体系。")
    target_positions = list(range(end, start - 1, -1))
    target_view = "".join(target[p - 1] for p in target_positions)
    n, m = len(guide), len(target_view)
    if n * m > 100_000:
        raise DuplexInputError("unsupported_parameter", "输入区间过长，超出当前 DP 资源限制；请提供更短的明确分析区间。", {"max_dp_cells": 100_000, "guide_length": n, "target_interval_length": m})
    # State P=paired, G=guide-only gap (consumes guide), T=target-only gap (consumes target).
    cells: dict[tuple[int, int, str], _Cell] = {(0, 0, "P"): _Cell(0, (), 1)}
    for i in range(n + 1):
        for j in range(m + 1):
            if i == 0 and j == 0: continue
            if i > 0 and j > 0:
                _, _, pair_score = classify_pair(guide[i - 1], target_view[j - 1])
                opts = [(cells[(i - 1, j - 1, s)].score + pair_score, ((i - 1, j - 1, s),)) for s in "PGT" if (i - 1, j - 1, s) in cells]
                _put(cells, (i, j, "P"), opts)
            if i > 0:
                opts = []
                if (i - 1, j, "P") in cells: opts.append((cells[(i - 1, j, "P")].score + SCORE["gap_open"], ((i - 1, j, "P"),)))
                if (i - 1, j, "G") in cells: opts.append((cells[(i - 1, j, "G")].score + SCORE["gap_extend"], ((i - 1, j, "G"),)))
                _put(cells, (i, j, "G"), opts)
            if j > 0:
                opts = []
                if (i, j - 1, "P") in cells: opts.append((cells[(i, j - 1, "P")].score + SCORE["gap_open"], ((i, j - 1, "P"),)))
                if (i, j - 1, "T") in cells: opts.append((cells[(i, j - 1, "T")].score + SCORE["gap_extend"], ((i, j - 1, "T"),)))
                _put(cells, (i, j, "T"), opts)
    ends = [(n, m, s) for s in "PGT" if (n, m, s) in cells]
    best_score = max(cells[x].score for x in ends)
    optimal_ends = [x for x in ends if cells[x].score == best_score]
    # A traceback signature is uniquely determined by its ordered operation
    # and consumed positions. Each DP path has a unique predecessor sequence;
    # terminal states are disjoint by final operation. Count before building the
    # comparatively large per-column response objects.
    optimal_path_count = _optimal_path_count(cells, optimal_ends, MAX_OPTIMAL_TRACEBACKS + 1)
    if optimal_path_count > MAX_OPTIMAL_TRACEBACKS:
        raise DuplexTracebackOverflow(MAX_OPTIMAL_TRACEBACKS + 1, MAX_OPTIMAL_TRACEBACKS)
    guide_raw_bases = [c for c in g["sequence_raw"] if not c.isspace()]
    target_raw_bases = [c for c in t["sequence_raw"] if not c.isspace()]
    analysis_id = _analysis_identity(request)
    candidates = []
    seen_signatures: set[str] = set()
    for path in _tracebacks(cells, optimal_ends, list(range(1, n + 1)), target_positions, guide, target_view, MAX_OPTIMAL_TRACEBACKS):
        path_payload = json.dumps(path, separators=(",", ":"))
        path_identity = hashlib.sha256(path_payload.encode()).hexdigest()
        if path_identity in seen_signatures:
            continue
        seen_signatures.add(path_identity)
        candidate = _build_candidate(path, guide, target, guide_raw_bases, target_raw_bases, target_positions, start, end, best_score, len(candidates) + 1)
        # candidate_id is scoped to this complete analysis; the exposed path
        # signature retains its historic meaning and remains path-only.
        candidate["candidate_id"] = hashlib.sha256(f"{analysis_id}:{candidate['optimal_traceback_signature']}".encode()).hexdigest()
        candidates.append(candidate)
    if len(candidates) != optimal_path_count:
        raise RuntimeError("DP traceback count and distinct path signatures disagree")
    g_metadata = {"source": g.get("source", "user_supplied"), "source_reference": g.get("source_reference"), "source_completeness": "complete", "completeness_basis": "user_declared", "source_sequence_status": "not_assessed", "orientation": "5_to_3", "orientation_evidence": "user_declared"}
    t_metadata = {"source": t.get("source", "user_supplied"), "source_reference": t.get("source_reference"), "source_completeness": t.get("completeness", "unknown"), "completeness_basis": "user_declared", "source_sequence_status": "not_assessed", "orientation": "5_to_3", "orientation_evidence": "user_declared", "strand_role": "TS"}
    return {
        "duplex_schema_version": "1.0", "request_id": request.get("request_id"), "analysis_id": analysis_id,
        "algorithm_version": ALGORITHM_VERSION,
        "scoring_profile": {"profile_id": SCORE_PROFILE_ID, "profile_version": SCORE_PROFILE_VERSION, "parameters": dict(SCORE), "gap_formula": "gap_open + (k - 1) * gap_extend", "terminal_policy": "global_affine_penalty_no_free_ends", "note": "工程评分，不是概率或生物学最优值"},
        "guide": {"sequence_raw": g["sequence_raw"], "sequence_normalized": guide, "molecule_type": "RNA", **g_metadata},
        "target": {"sequence_raw": t["sequence_raw"], "sequence_normalized": target, "molecule_type": "DNA", "interval": {"start": start, "end": end, "coordinate_system": "target_ts_5_to_3_1_based_inclusive", "status": "explicit_user_declared", "length": m}, **t_metadata},
        "analysis_evidence_source": "user_supplied", "analysis_conclusion_scope": "sequence_level_only_no_experimental_activity_or_structural_claim",
        "pam_annotation": {"status": "unknown", "pam_proximal_position": None, "pam_distal_position": None},
        "alignment_consumption_status": "all_interval_positions_consumed", "optimal_candidate_count": len(candidates), "candidates": candidates,
        "warnings": ["双侧 alignment column 仅表示算法位置对应，不证明真实物理碱基配对。", "本次结果仅为序列层面分析，不推断实验活性、PAM 或结构支持。"],
    }

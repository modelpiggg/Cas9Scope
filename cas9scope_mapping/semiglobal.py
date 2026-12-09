"""Versioned all-optimal global/semi-global sequence aligner.

This module is deliberately separate from alignment.py: API v1.1 keeps its
historical PairwiseAligner scores and auto exact->local behavior.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from Bio import __version__ as BIOPYTHON_VERSION


IUPAC_DNA = {
    "A": frozenset("A"), "C": frozenset("C"), "G": frozenset("G"), "T": frozenset("T"),
    "R": frozenset("AG"), "Y": frozenset("CT"), "S": frozenset("GC"), "W": frozenset("AT"),
    "K": frozenset("GT"), "M": frozenset("AC"), "B": frozenset("CGT"), "D": frozenset("AGT"),
    "H": frozenset("ACT"), "V": frozenset("ACG"), "N": frozenset("ACGT"),
}
IUPAC_RNA = {
    "A": frozenset("A"), "C": frozenset("C"), "G": frozenset("G"), "U": frozenset("U"),
    "R": frozenset("AG"), "Y": frozenset("CU"), "S": frozenset("GC"), "W": frozenset("AU"),
    "K": frozenset("GU"), "M": frozenset("AC"), "B": frozenset("CGU"), "D": frozenset("AGU"),
    "H": frozenset("ACU"), "V": frozenset("ACG"), "N": frozenset("ACGU"),
}

PROFILES = {
    "legacy_v1_1": {"match": 2.0, "mismatch": -1.0, "gap_open": -3.0, "gap_extend": -0.25},
    "semi_global_v1": {"match": 2.0, "mismatch": -3.0, "gap_open": -5.0, "gap_extend": -1.0},
}
MAX_CANDIDATES = 10_000
_EPS = 1e-9


class CandidateLimitExceeded(RuntimeError):
    def __init__(self, lower_bound: int = MAX_CANDIDATES + 1):
        self.details = {
            "overflow": True,
            "candidate_limit": MAX_CANDIDATES,
            "candidate_count_lower_bound": lower_bound,
            "candidate_count_exact": False,
            "count_unit": "distinct_mapping_hypothesis",
            "counting_scope": ["pdb_id", "model_id", "label_asym_id", "orientation", "reference_region", "optimal_traceback"],
            "search_complete": False,
            "returned_candidates_complete": False,
            "mapping_status": "not_assessed",
        }
        super().__init__("候选数量超过单请求 10,000 项上限；搜索未完成且未返回截断候选。")


@dataclass(frozen=True)
class V12Alignment:
    score: float
    columns: list[dict[str, Any]]
    orientation: str
    reference_region_start: int | None
    reference_region_end: int | None
    traceback_signature: str
    parameters: dict[str, Any]


def _score_bases(q: str, r: str, q_type: str, r_type: str, pairing_mode: str, profile: dict[str, float]):
    q, r = q.upper(), r.upper()
    cross_type = pairing_mode == "rna_dna_pairing" and q_type != r_type
    if cross_type:
        q = "T" if q == "U" else q
        r = "T" if r == "U" else r
    qsets = IUPAC_DNA if cross_type else IUPAC_RNA if q_type == "RNA" else IUPAC_DNA
    rsets = IUPAC_DNA if cross_type else IUPAC_RNA if r_type == "RNA" else IUPAC_DNA
    if q not in qsets or r not in rsets:
        return profile["mismatch"], "definite", "incompatible"
    a, b = qsets[q], rsets[r]
    if not (a & b):
        return profile["mismatch"], "definite", "incompatible"
    if len(a) == len(b) == 1 and a == b:
        return profile["match"], "definite", "identical"
    return 0.0, "ambiguous", "compatible_but_indeterminate"


def _complement(seq: str, molecule_type: str) -> str:
    table = str.maketrans("ACGTRYSWKMBDHVN" if molecule_type == "DNA" else "ACGURYSWKMBDHVN",
                          "TGCAYRSWMKVHDBN" if molecule_type == "DNA" else "UGCAYRSWMKVHDBN")
    return seq.translate(table)[::-1]


def align_v12(
    query: str,
    reference: str,
    query_molecule_type: str,
    reference_molecule_type: str,
    method: str = "semi_global",
    direction: str = "5_to_3",
    allow_reverse_complement: bool = True,
    pairing_mode: str = "same_type",
    profile_name: str = "semi_global_v1",
    max_candidates: int = MAX_CANDIDATES,
    input_positions_are_raw: bool = True,
) -> list[V12Alignment]:
    """Return every optimal traceback for one physical reference region.

    Semi-global requires every query base to participate; reference prefix and
    suffix are free and emitted as explicit overhang columns. Global charges
    all gaps. Local is intentionally not accepted in v1.2 until its endpoint
    semantics receive a separately frozen contract.
    """
    if method not in {"global", "semi_global", "exact"}:
        raise ValueError("v1.2 当前支持 exact、global、semi_global；local 尚未冻结端点语义。")
    if query_molecule_type not in {"DNA", "RNA"} or reference_molecule_type not in {"DNA", "RNA"}:
        raise ValueError("molecule type must be DNA or RNA")
    if pairing_mode not in {"same_type", "rna_dna_pairing"}:
        raise ValueError("unsupported pairing_mode")
    if query_molecule_type != reference_molecule_type and pairing_mode != "rna_dna_pairing":
        raise ValueError("cross-molecule comparison requires rna_dna_pairing")
    profile = PROFILES.get(profile_name)
    if profile is None:
        raise ValueError("unsupported alignment_config_version")
    if not query or not reference:
        return []
    raw_compact_query = "".join(query.split())
    compact_query = raw_compact_query.upper()
    q = compact_query
    ref = "".join(reference.split()).upper()
    if direction == "3_to_5":
        q = q[::-1]
    elif direction not in {"5_to_3", "unknown"}:
        raise ValueError("unsupported sequence direction")
    orientations = [("forward_5_to_3", q)]
    if direction == "unknown":
        if not allow_reverse_complement:
            raise ValueError("unknown direction requires independent forward and reverse-complement searches")
        orientations.append(("reverse_complement_5_to_3", _complement(q, query_molecule_type)))
    elif allow_reverse_complement:
        rc = _complement(q, query_molecule_type)
        orientations.append(("reverse_complement_5_to_3", rc))

    out: list[V12Alignment] = []
    for orientation, oriented in orientations:
        if method == "exact":
            # Exact comparison still uses IUPAC certainty semantics and enumerates overlaps.
            for start in range(0, len(ref) - len(oriented) + 1):
                if all(_comparison_base(a, query_molecule_type, reference_molecule_type, pairing_mode) ==
                       _comparison_base(b, query_molecule_type, reference_molecule_type, pairing_mode)
                       for a, b in zip(oriented, ref[start:start + len(oriented)])):
                    cols = []
                    for k, (a, b) in enumerate(zip(oriented, ref[start:start + len(oriented)]), 1):
                        rawpos = _raw_position(k, len(q), orientation, direction, input_positions_are_raw)
                        _, certainty, relation = _score_bases(a, b, query_molecule_type, reference_molecule_type, pairing_mode, profile)
                        cols.append({"alignment_column": k, "input_position": rawpos, "query_position_original": rawpos,
                                     "query_position_oriented": k, "reference_position": start+k,
                                     "raw_base": raw_compact_query[rawpos-1] if 1 <= rawpos <= len(raw_compact_query) else a,
                                     "normalized_base": q[_oriented_to_normalized(k, len(q), orientation)-1],
                                     "oriented_base": a, "comparison_base": _comparison_base(a, query_molecule_type, reference_molecule_type, pairing_mode),
                                     "reference_base": b, "operation": "aligned_pair" if certainty == "definite" and relation == "identical" else "ambiguous_pair",
                                     "base_certainty": certainty, "base_relation": relation})
                    exact_score=sum(profile["match"] if c["base_certainty"]=="definite" else 0.0 for c in cols)
                    out.append(V12Alignment(float(exact_score), cols, orientation, start+1,
                                            start+len(oriented), f"exact:{start+1}:{start+len(oriented)}", _params(profile_name, profile, method)))
                    if len(out)>max_candidates:
                        raise CandidateLimitExceeded()
            continue

        out.extend(_dynamic_program(oriented, ref, raw_compact_query, q, orientation, direction,
                                    query_molecule_type, reference_molecule_type, pairing_mode,
                                    method, profile_name, profile, max_candidates - len(out), input_positions_are_raw))
        if len(out) > max_candidates:
            raise CandidateLimitExceeded()
    return out


def _params(profile_name, profile, method):
    return {"alignment_config_version": profile_name, "match": profile["match"], "mismatch": profile["mismatch"],
            "gap_open": profile["gap_open"], "gap_extend": profile["gap_extend"],
            "affine_gap_formula": "gap_open + (k - 1) * gap_extend",
            "terminal_policy": "query_global_reference_both_ends_free" if method in {"semi_global", "exact"} else "both_sequences_global",
            "alignment_method": method, "biopython_version": BIOPYTHON_VERSION}


def _dynamic_program(oriented, ref, raw_query, normalized_query, orientation, direction,
                     qtype, rtype, pairing_mode, method, profile_name, profile, budget, raw_positions):
    """Affine DP with a paired/unpaired flag so every mapping overlaps a base pair."""
    m,n=len(oriented),len(ref)
    if m*max(1,n)>15_000_000:
        raise ValueError("比对矩阵超过安全计算规模；未执行截断搜索。请缩短序列或限定参考链。")
    # States 0..2 are paths without a diagonal pair; 3..5 have at least one.
    # Within each group: M=diagonal, I=query insertion, D=reference deletion.
    neg=float("-inf"); cells=(m+1)*(n+1); ptr=bytearray(cells*6)
    prev=[[neg]*(n+1) for _ in range(6)]
    if method=="semi_global":
        prev[0]=[0.0]*(n+1)  # free reference prefix, no query bases consumed
    else:
        prev[0][0]=0.0
        for j in range(1,n+1):
            vals=(prev[0][j-1],prev[1][j-1],prev[2][j-1])
            costs=(profile["gap_open"],profile["gap_open"],profile["gap_extend"])
            value=max(v+c for v,c in zip(vals,costs)); prev[2][j]=value
            mask=0
            for st,(v,c) in enumerate(zip(vals,costs)):
                if v!=neg and abs(v+c-value)<=_EPS: mask|=1<<st
            ptr[(j)*6+2]=mask
    for i in range(1,m+1):
        curr=[[neg]*(n+1) for _ in range(6)]
        # A query-only prefix is charged, but cannot itself count as a mapping.
        vals=(prev[0][0],prev[1][0],prev[2][0]); costs=(profile["gap_open"],profile["gap_extend"],profile["gap_open"])
        value=max(v+c for v,c in zip(vals,costs)); curr[1][0]=value
        mask=0
        for st,(v,c) in enumerate(zip(vals,costs)):
            if v!=neg and abs(v+c-value)<=_EPS: mask|=1<<st
        ptr[(i*(n+1))*6+1]=mask
        for j in range(1,n+1):
            idx=(i*(n+1)+j)*6
            delta,_,_=_score_bases(oriented[i-1],ref[j-1],qtype,rtype,pairing_mode,profile)
            vals=tuple(prev[s][j-1] for s in range(6)); value=max(v+delta for v in vals); curr[3][j]=value
            mask=0
            for st,v in enumerate(vals):
                if v!=neg and abs(v+delta-value)<=_EPS: mask|=1<<st
            ptr[idx+3]=mask
            for dest,base in ((1,0),(4,3)):
                src=(base,base+1,base+2); costs=(profile["gap_open"],profile["gap_extend"],profile["gap_open"])
                vals=tuple(prev[s][j] for s in src); value=max(v+c for v,c in zip(vals,costs)); curr[dest][j]=value
                mask=0
                for st,(v,c) in enumerate(zip(vals,costs)):
                    if v!=neg and abs(v+c-value)<=_EPS: mask|=1<<(src[st])
                ptr[idx+dest]=mask
            for dest,base in ((2,0),(5,3)):
                src=(base,base+1,base+2); costs=(profile["gap_open"],profile["gap_open"],profile["gap_extend"])
                vals=tuple(curr[s][j-1] for s in src); value=max(v+c for v,c in zip(vals,costs)); curr[dest][j]=value
                mask=0
                for st,(v,c) in enumerate(zip(vals,costs)):
                    if v!=neg and abs(v+c-value)<=_EPS: mask|=1<<(src[st])
                ptr[idx+dest]=mask
        # Maintain diagonal-to-column transitions for every state at j=0 are impossible.
        prev=curr

    if method=="semi_global":
        endpoints=[(st,j,prev[st][j]) for j in range(n+1) for st in (3,4)]
    else:
        endpoints=[(st,n,prev[st][n]) for st in (3,4,5)]
    best=max((x[2] for x in endpoints),default=neg)
    if best==neg:return []
    endpoints=[(st,j) for st,j,score in endpoints if abs(score-best)<=_EPS]
    stack=[(m,j,st,[]) for st,j in endpoints]; results=[]; seen=set()
    while stack:
        i,j,state,rev_edges=stack.pop()
        terminal=(i==0 and state==0 and (method=="semi_global" or j==0))
        if terminal:
            path=list(reversed(rev_edges)); start_j=j; columns=[]; col_no=0
            for rpos in range(1,start_j+1):
                col_no+=1; columns.append({"alignment_column":col_no,"input_position":None,"query_position_original":None,"query_position_oriented":None,"reference_position":rpos,
                    "raw_base":None,"normalized_base":None,"oriented_base":None,"comparison_base":None,"reference_base":ref[rpos-1],
                    "operation":"reference_left_overhang","base_certainty":"not_applicable","base_relation":"gap"})
            for op,qi,rj in path:
                col_no+=1
                if op==0:
                    qb,rb=oriented[qi-1],ref[rj-1]; _,certainty,relation=_score_bases(qb,rb,qtype,rtype,pairing_mode,profile)
                    rawpos=_raw_position(qi,len(normalized_query),orientation,direction,raw_positions); normpos=_oriented_to_normalized(qi,len(normalized_query),orientation)
                    rawbase=raw_query[rawpos-1] if 1<=rawpos<=len(raw_query) else normalized_query[normpos-1]
                    operation="aligned_pair" if certainty=="definite" and relation=="identical" else "substitution" if certainty=="definite" else "ambiguous_pair"
                    columns.append({"alignment_column":col_no,"input_position":rawpos,"query_position_original":rawpos,"query_position_oriented":qi,"reference_position":rj,"raw_base":rawbase,
                        "normalized_base":normalized_query[normpos-1],"oriented_base":qb,"comparison_base":_comparison_base(qb,qtype,rtype,pairing_mode),
                        "reference_base":rb,"operation":operation,"base_certainty":certainty,"base_relation":relation})
                elif op==1:
                    rawpos=_raw_position(qi,len(normalized_query),orientation,direction,raw_positions); normpos=_oriented_to_normalized(qi,len(normalized_query),orientation)
                    rawbase=raw_query[rawpos-1] if 1<=rawpos<=len(raw_query) else normalized_query[normpos-1]
                    _, insertion_certainty, _ = _score_bases(oriented[qi-1],oriented[qi-1],qtype,qtype,"same_type",profile)
                    columns.append({"alignment_column":col_no,"input_position":rawpos,"query_position_original":rawpos,"query_position_oriented":qi,"reference_position":None,"raw_base":rawbase,
                        "normalized_base":normalized_query[normpos-1],"oriented_base":oriented[qi-1],"comparison_base":_comparison_base(oriented[qi-1],qtype,rtype,pairing_mode),
                        "reference_base":None,"operation":"query_insertion","base_certainty":insertion_certainty,"base_relation":"gap"})
                else:
                    columns.append({"alignment_column":col_no,"input_position":None,"query_position_original":None,"query_position_oriented":None,"reference_position":rj,"raw_base":None,
                        "normalized_base":None,"oriented_base":None,"comparison_base":None,"reference_base":ref[rj-1],
                        "operation":"reference_deletion","base_certainty":"not_applicable","base_relation":"gap"})
            end_j=path[-1][2] if path else start_j
            if method=="semi_global":
                for rpos in range(end_j+1,n+1):
                    col_no+=1; columns.append({"alignment_column":col_no,"input_position":None,"query_position_original":None,"query_position_oriented":None,"reference_position":rpos,
                        "raw_base":None,"normalized_base":None,"oriented_base":None,"comparison_base":None,"reference_base":ref[rpos-1],
                        "operation":"reference_right_overhang","base_certainty":"not_applicable","base_relation":"gap"})
            signature="|".join(f"{c['operation']}:{c['input_position']}:{c['reference_position']}" for c in columns)
            if signature in seen:continue
            seen.add(signature)
            if len(seen)>budget:raise CandidateLimitExceeded()
            mapped=[c["reference_position"] for c in columns if c["input_position"] is not None and c["reference_position"] is not None]
            results.append(V12Alignment(float(best),columns,orientation,min(mapped),max(mapped),signature,_params(profile_name,profile,method)))
            continue
        idx=(i*(n+1)+j)*6+state; mask=ptr[idx]; op=state%3
        edge=(op,i,j)
        if op==0:
            if i==0 or j==0:continue
            for previous in range(6):
                if mask&(1<<previous):stack.append((i-1,j-1,previous,rev_edges+[edge]))
        elif op==1:
            if i==0:continue
            for previous in range(6):
                if mask&(1<<previous):stack.append((i-1,j,previous,rev_edges+[edge]))
        else:
            if j==0:continue
            for previous in range(6):
                if mask&(1<<previous):stack.append((i,j-1,previous,rev_edges+[edge]))
    return results


def _oriented_to_normalized(position, length, orientation):
    return length-position+1 if orientation == "reverse_complement_5_to_3" else position


def _raw_position(position, length, orientation, direction, raw_positions):
    normpos=_oriented_to_normalized(position,length,orientation)
    return length-normpos+1 if direction=="3_to_5" else normpos


def _comparison_base(base, qtype, rtype, pairing_mode):
    return "T" if pairing_mode=="rna_dna_pairing" and qtype!=rtype and base=="U" else base

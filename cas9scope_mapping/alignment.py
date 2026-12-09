from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from Bio.Align import PairwiseAligner

from .preprocess import base_relation, prepare_sequence


class AlignmentEnumerationLimit(RuntimeError):
    pass


@dataclass
class AlignmentCandidate:
    method: str
    orientation: str
    score: float | None
    columns: list[dict[str, Any]]
    mismatch_count: int
    gap_count: int
    alignment_length: int
    input_coverage: float
    reference_coverage: float
    parameters: dict[str, Any]
    traceback_index: int


def all_exact_occurrences(reference: str, query: str) -> list[int]:
    if not query or len(query) > len(reference):
        return []
    return [i for i in range(len(reference)-len(query)+1) if reference.startswith(query, i)]


def _aligner(method: str, match: float, mismatch: float, open_gap: float, extend_gap: float) -> PairwiseAligner:
    a=PairwiseAligner()
    a.mode="global" if method=="global" else "local"
    a.match_score=match; a.mismatch_score=mismatch
    a.open_gap_score=open_gap; a.extend_gap_score=extend_gap
    return a


def _columns_from_alignment(alignment, query: str, reference: str, query_original_length: int, orientation: str, method: str) -> list[dict]:
    cols=[]; qcoords, rcoords=alignment.coordinates
    col_index=0
    for k in range(len(qcoords)-1):
        q0,q1=int(qcoords[k]),int(qcoords[k+1]); r0,r1=int(rcoords[k]),int(rcoords[k+1])
        dq,dr=q1-q0,r1-r0
        steps=max(dq,dr)
        for offset in range(steps):
            qp=q0+offset if dq else None
            rp=r0+offset if dr else None
            qi=(query_original_length-qp) if qp is not None and orientation=="reverse_complement_5_to_3" else (qp+1 if qp is not None else None)
            qchar=query[qp] if qp is not None else None
            rchar=reference[rp] if rp is not None else None
            operation="insertion" if rp is None else "deletion" if qp is None else "match" if qchar==rchar else "substitution"
            relation=base_relation(qchar,rchar)
            if operation in {"match","substitution"} and relation=="compatible_but_indeterminate":
                operation="ambiguous_match"
            col_index+=1
            cols.append({"alignment_column":col_index,"input_position":qi,"reference_position":rp+1 if rp is not None else None,"input_symbol":qchar,"reference_symbol":rchar,"operation":operation,"base_relation":relation})
    return cols


def align_sequences(query: str, reference: str, molecule_type: str, direction: str="5_to_3", method: str="auto", allow_reverse_complement: bool=True, pairing_mode: str="same_type", match: float=2.0, mismatch: float=-1.0, open_gap: float=-3.0, extend_gap: float=-0.25, max_optimal_alignments: int=10000) -> list[AlignmentCandidate]:
    """Return all exact placements or all best-scoring pairwise traceback candidates."""
    if method not in {"auto","exact","global","local"}:
        raise ValueError("method must be auto, exact, global, or local")
    prepared=prepare_sequence(query,molecule_type,direction,make_reverse_complement=allow_reverse_complement)
    candidates=[]
    orientations=[("forward_5_to_3",prepared.normalized)]
    if allow_reverse_complement and prepared.reverse_complement!=prepared.normalized:
        orientations.append(("reverse_complement_5_to_3",prepared.reverse_complement))
    if method in {"auto","exact"}:
        for orientation, oriented in orientations:
            # DNA/RNA T-U pairing is opt-in and only used in a comparison view.
            comparable=oriented
            ref_comparable=reference
            if pairing_mode=="rna_dna_pairing":
                if molecule_type.upper()=="RNA": comparable=comparable.replace("U","T")
                ref_comparable=ref_comparable.replace("U","T")
            for start in all_exact_occurrences(ref_comparable,comparable):
                cols=[]
                for j,(qchar,rchar) in enumerate(zip(comparable,ref_comparable[start:start+len(comparable)]),1):
                    qpos=len(prepared.normalized)-j+1 if orientation.startswith("reverse") else j
                    op="ambiguous_match" if qchar in "NRYWSKMDHV" or rchar in "NRYWSKMDHV" else "match"
                    cols.append({"alignment_column":j,"input_position":qpos,"reference_position":start+j,"input_symbol":oriented[j-1],"reference_symbol":reference[start+j-1],"operation":op,"base_relation":base_relation(oriented[j-1],reference[start+j-1])})
                ambiguous=any(c["operation"]=="ambiguous_match" for c in cols)
                candidates.append(AlignmentCandidate("exact",orientation,None,cols,0,0,len(cols),1.0,len(cols)/len(reference) if reference else 0.0,{},len(candidates)))
        if candidates or method=="exact":
            return candidates
    results=[]
    aligner_method="global" if method=="global" else "local"
    aligner=_aligner(aligner_method,match,mismatch,open_gap,extend_gap)
    for orientation, oriented in orientations:
        # Only explicit cross-molecule pairing enables T/U equivalence.
        comparable=oriented; ref_comparable=reference
        if pairing_mode=="rna_dna_pairing":
            if molecule_type.upper()=="RNA": comparable=comparable.replace("U","T")
            ref_comparable=ref_comparable.replace("U","T")
        aligns=aligner.align(comparable,ref_comparable)
        count=len(aligns)
        if count>max_optimal_alignments:
            raise AlignmentEnumerationLimit(f"{count} optimal {aligner_method} alignments exceed limit {max_optimal_alignments}; no candidate was silently selected")
        for index,alignment in enumerate(aligns):
            columns=_columns_from_alignment(alignment,comparable,ref_comparable,len(prepared.normalized),orientation,aligner_method)
            aligned=[c for c in columns if c["input_position"] is not None or c["reference_position"] is not None]
            mismatches=sum(c["operation"]=="substitution" for c in columns)
            gaps=sum(c["operation"] in {"insertion","deletion"} for c in columns)
            qcov=len({c["input_position"] for c in columns if c["input_position"] is not None})/len(prepared.normalized)
            rcov=len({c["reference_position"] for c in columns if c["reference_position"] is not None})/len(reference) if reference else 0
            results.append(AlignmentCandidate(aligner_method,orientation,float(alignment.score),columns,mismatches,gaps,len(aligned),qcov,rcov,{"match":match,"mismatch":mismatch,"open_gap":open_gap,"extend_gap":extend_gap},index))
    if not results:
        return []
    best=max(c.score for c in results)
    return [c for c in results if c.score==best]

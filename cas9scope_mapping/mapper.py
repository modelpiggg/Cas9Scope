from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any

from . import SCHEMA_VERSION, __version__
from .adapter import Chain, DataAdapter, DataIntegrityError, Structure
from .alignment import AlignmentCandidate, align_sequences
from .semiglobal import CandidateLimitExceeded, _comparison_base, _score_bases, align_v12


def _jsonable(value):
    if hasattr(value, "__dataclass_fields__"):
        return {k:_jsonable(getattr(value,k)) for k in value.__dataclass_fields__}
    if isinstance(value,dict): return {str(k):_jsonable(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)): return [_jsonable(v) for v in value]
    return value


def _coord_residue(chain: Chain, label_seq_id: int):
    if label_seq_id<1 or label_seq_id>len(chain.residues): return None
    return chain.residues[label_seq_id-1]


def _coordinate_status(residue) -> str:
    """Keep coordinate availability separate from chemical component identity."""
    if residue is None:
        return "not_assessed"
    if residue.coordinate_presence:
        return "observed"
    return "not_assessed" if residue.coordinate_status == "not_assessed" else "unobserved"


_PAIRED_OPERATIONS = {"aligned_pair", "substitution", "ambiguous_pair"}


def _assign_v12_mapping_blocks(columns: list[dict[str, Any]], candidate_id: str) -> None:
    """Assign blocks to contiguous query/reference paired runs within one candidate.

    A gap or terminal overhang ends a block. The candidate identity already includes
    PDB, model, label chain, orientation, reference interval and traceback, so block
    identifiers cannot collapse physical chains or alternative paths.
    """
    block_number = 0
    previous = None
    for column in columns:
        column["alignment_id"] = candidate_id
        paired = (
            column.get("operation") in _PAIRED_OPERATIONS
            and column.get("query_position_oriented") is not None
            and column.get("reference_position") is not None
        )
        if not paired:
            column["mapping_block_id"] = None
            previous = None
            continue
        qpos = column["query_position_oriented"]
        rpos = column["reference_position"]
        if previous is None or qpos != previous[0] + 1 or rpos != previous[1] + 1:
            block_number += 1
        column["mapping_block_id"] = f"{candidate_id}:block_{block_number:03d}"
        previous = (qpos, rpos)


def _validate_v12_candidate_columns(
    columns: list[dict[str, Any]], query_length: int, reference_length: int,
    candidate_id: str, method: str, orientation: str, direction: str,
    pdb_id: str, model_id: str, label_asym_id: str, auth_asym_id: str,
    raw_query: str | None = None, normalized_query: str | None = None,
    oriented_query: str | None = None, reference_sequence: str | None = None,
    query_molecule_type: str | None = None, reference_molecule_type: str | None = None,
    pairing_mode: str = "same_type", scoring_parameters: dict[str, Any] | None = None,
) -> None:
    """Raise on internally inconsistent per-nucleotide provenance; never repair it."""
    column_indices = [c.get("alignment_column") for c in columns]
    if sorted(column_indices) != list(range(1, len(columns) + 1)):
        raise DataIntegrityError(f"{candidate_id}: alignment columns are missing, duplicated, or not 1-based")
    query_raw = [c.get("query_position_original") for c in columns if c.get("query_position_original") is not None]
    query_oriented = [c.get("query_position_oriented") for c in columns if c.get("query_position_oriented") is not None]
    expected_query = list(range(1, query_length + 1))
    if sorted(query_raw) != expected_query or sorted(query_oriented) != expected_query:
        raise DataIntegrityError(f"{candidate_id}: query positions are missing, duplicated, or outside the input sequence")
    if query_oriented != expected_query:
        raise DataIntegrityError(f"{candidate_id}: query-consuming columns are not in strictly increasing oriented order")
    references_in_column_order = [c.get("reference_position") for c in columns if c.get("reference_position") is not None]
    if any(right != left + 1 for left, right in zip(references_in_column_order, references_in_column_order[1:])):
        raise DataIntegrityError(f"{candidate_id}: reference-consuming columns are not strictly increasing and contiguous")
    expected_column_indices = list(range(1, len(columns) + 1))
    if column_indices != expected_column_indices:
        raise DataIntegrityError(f"{candidate_id}: alignment columns are not emitted in alignment order")
    sequences_supplied = all(value is not None for value in (raw_query, normalized_query, oriented_query, reference_sequence,
                                                              query_molecule_type, reference_molecule_type, scoring_parameters))
    if any(value is not None for value in (raw_query, normalized_query, oriented_query, reference_sequence,
                                           query_molecule_type, reference_molecule_type, scoring_parameters)) and not sequences_supplied:
        raise DataIntegrityError(f"{candidate_id}: base validation requires all query/reference sequences and scoring context")
    for column in columns:
        op = column.get("operation")
        q = column.get("query_position_original")
        oriented = column.get("query_position_oriented")
        r = column.get("reference_position")
        if q is not None and column.get("input_position") != q:
            raise DataIntegrityError(f"{candidate_id}: input_position and query_position_original disagree")
        if oriented is not None:
            normalized_position = query_length - oriented + 1 if orientation == "reverse_complement_5_to_3" else oriented
            expected_original = query_length - normalized_position + 1 if direction == "3_to_5" else normalized_position
            if q != expected_original:
                raise DataIntegrityError(f"{candidate_id}: oriented-to-original query position conversion is not reversible")
            if sequences_supplied:
                normpos = query_length - oriented + 1 if orientation == "reverse_complement_5_to_3" else oriented
                if column.get("raw_base") != raw_query[q - 1]:
                    raise DataIntegrityError(f"{candidate_id}: raw_base disagrees with original query position")
                if column.get("normalized_base") != normalized_query[normpos - 1]:
                    raise DataIntegrityError(f"{candidate_id}: normalized_base disagrees with oriented position")
                if column.get("oriented_base") != oriented_query[oriented - 1]:
                    raise DataIntegrityError(f"{candidate_id}: oriented_base disagrees with oriented query sequence")
                expected_comparison = _comparison_base(oriented_query[oriented - 1], query_molecule_type,
                                                       reference_molecule_type, pairing_mode)
                if column.get("comparison_base") != expected_comparison:
                    raise DataIntegrityError(f"{candidate_id}: comparison_base disagrees with pairing mode")
        if op == "query_insertion" and (q is None or r is not None):
            raise DataIntegrityError(f"{candidate_id}: query insertion must consume query only")
        if op == "reference_deletion" and (q is not None or r is None):
            raise DataIntegrityError(f"{candidate_id}: reference deletion must consume reference only")
        if op in _PAIRED_OPERATIONS and (q is None or r is None):
            raise DataIntegrityError(f"{candidate_id}: paired operation lacks query or reference position")
        if q is not None and op not in (_PAIRED_OPERATIONS | {"query_insertion"}):
            raise DataIntegrityError(f"{candidate_id}: query position is attached to a non-query-consuming operation")
        if q is None and op in (_PAIRED_OPERATIONS | {"query_insertion"}):
            raise DataIntegrityError(f"{candidate_id}: query-consuming operation has no query position")
        if op in {"reference_left_overhang", "reference_right_overhang"} and (q is not None or r is None):
            raise DataIntegrityError(f"{candidate_id}: reference overhang has invalid query/reference consumption")
        if r is not None and not (1 <= r <= reference_length):
            raise DataIntegrityError(f"{candidate_id}: reference position outside registered polymer sequence")
        if r is not None and sequences_supplied and column.get("reference_base") != reference_sequence[r - 1]:
            raise DataIntegrityError(f"{candidate_id}: reference_base disagrees with reference position")
        if sequences_supplied and op in _PAIRED_OPERATIONS:
            score, certainty, relation = _score_bases(oriented_query[oriented - 1], reference_sequence[r - 1],
                                                       query_molecule_type, reference_molecule_type, pairing_mode,
                                                       scoring_parameters)
            expected_operation = "aligned_pair" if certainty == "definite" and relation == "identical" else "substitution" if certainty == "definite" else "ambiguous_pair"
            if (column.get("operation"), column.get("base_certainty"), column.get("base_relation")) != (expected_operation, certainty, relation):
                raise DataIntegrityError(f"{candidate_id}: operation/base certainty conflicts with nucleotide comparison")
        if sequences_supplied and op == "query_insertion":
            _, certainty, _ = _score_bases(oriented_query[oriented - 1], oriented_query[oriented - 1],
                                           query_molecule_type, query_molecule_type, "same_type", scoring_parameters)
            if column.get("base_certainty") != certainty:
                raise DataIntegrityError(f"{candidate_id}: query insertion certainty conflicts with its IUPAC symbol")
        if op == "ambiguous_pair" and column.get("base_certainty") != "ambiguous":
            raise DataIntegrityError(f"{candidate_id}: ambiguous pair was emitted with definite certainty")
        if column.get("base_certainty") == "ambiguous" and op in {"aligned_pair", "substitution"}:
            raise DataIntegrityError(f"{candidate_id}: ambiguous nucleotide was labeled as a definite pair/substitution")
        identity = column.get("physical_residue_identity")
        if identity is not None and (
            identity.get("pdb_id") != pdb_id or identity.get("model_id") != model_id
            or identity.get("label_asym_id") != label_asym_id
            or identity.get("auth_asym_id") != auth_asym_id
            or identity.get("label_seq_id") != column.get("label_seq_id")
            or identity.get("auth_seq_id") != column.get("auth_seq_id")
            or identity.get("insertion_code") != column.get("insertion_code")
        ):
            raise DataIntegrityError(f"{candidate_id}: physical residue identity disagrees with its alignment column")
    references = [c["reference_position"] for c in columns if c.get("reference_position") is not None]
    if len(references) != len(set(references)):
        raise DataIntegrityError(f"{candidate_id}: a reference polymer position is consumed more than once")
    if method != "exact" and sorted(references) != list(range(1, reference_length + 1)):
        raise DataIntegrityError(f"{candidate_id}: reference positions are missing or consumed more than once")


def _blocks(columns):
    blocks=[]; current=[]; last_i=last_r=None
    for col in columns:
        i,r=col["input_position"],col["reference_position"]
        if i is None or r is None:
            if current: blocks.append(current); current=[]; last_i=last_r=None
            continue
        if current and (i!=last_i+1 or r!=last_r+1):
            blocks.append(current); current=[]
        current.append(col); last_i,last_r=i,r
    if current: blocks.append(current)
    for index,block in enumerate(blocks,1):
        for col in block: col["mapping_block_id"]=f"block_{index:03d}"
    return blocks


def _candidate_status(candidate: AlignmentCandidate, candidate_count: int, query: str, role: str) -> str:
    if candidate_count>1: return "ambiguous"
    if any(c["operation"]=="ambiguous_match" for c in candidate.columns): return "ambiguous"
    mapped={c["input_position"] for c in candidate.columns if c["input_position"] is not None and c["reference_position"] is not None}
    if not mapped: return "no_sequence_match"
    if len(mapped)<len(query) or candidate.gap_count or candidate.mismatch_count: return "partial"
    if role=="unknown": return "unresolved"
    return "exact_unique"


def _viewer_selection(structure: Structure, chain: Chain, residue, model_id: str, model_index: int):
    if residue is None or not residue.coordinate_presence: return None
    component_kind="special_component" if residue.chemical_component_class in {"special_chemical_component","nonstandard_or_unclassified"} else "standard_nucleotide"
    return {"pdb_id":structure.pdb_id,"model_id":model_id,"model_index":model_index,"label_asym_id":chain.label_asym_id,"label_seq_id":residue.label_seq_id,"auth_asym_id":chain.auth_asym_id,"auth_seq_id":residue.auth_seq_id,"insertion_code":residue.insertion_code or "","component_id":residue.component_id,"component_kind":component_kind,"residue_selection":True,"atom_names":[],"coordinate_status":"observed","coordinate_presence":residue.coordinate_presence}


def map_sequence(adapter: DataAdapter, raw_sequence: str, molecule_type: str, direction: str="5_to_3", pdb_ids: list[str] | None=None, roles: list[str] | None=None, label_asym_ids: list[str] | None=None, allow_reverse_complement: bool=True, method: str="auto", pairing_mode: str="same_type", condition: str | None=None) -> dict[str, Any]:
    structures=adapter.load_structures()
    selected=[structures[p] for p in (pdb_ids or list(structures)) if p in structures]
    seqhash=hashlib.sha256(raw_sequence.encode("utf-8")).hexdigest()
    all_candidates=[]
    for structure in selected:
        for chain in structure.chains:
            if roles and chain.biological_role not in roles: continue
            if label_asym_ids and chain.label_asym_id not in label_asym_ids: continue
            if molecule_type.upper()=="DNA" and chain.polymer_type not in {"DNA"}: continue
            if molecule_type.upper()=="RNA" and chain.polymer_type not in {"RNA"}: continue
            if condition and condition.lower() not in " ".join([structure.title,chain.biological_role]).lower(): continue
            if chain.sequence_5_to_3 is None:
                all_candidates.append({"error":"reference sequence direction is unresolved","pdb_id":structure.pdb_id,"label_asym_id":chain.label_asym_id,"mapping_status":"unresolved"})
                continue
            # Enumeration/data-integrity errors must reach the API layer. Turning them
            # into empty candidates would incorrectly present an operational failure as
            # a biological no-match result.
            aligns=align_sequences(raw_sequence,chain.sequence_5_to_3,molecule_type,direction,method,allow_reverse_complement,pairing_mode)
            for cand in aligns:
                blocks=_blocks(cand.columns)
                status=_candidate_status(cand,len(aligns),raw_sequence.replace(" ","").upper(),chain.biological_role)
                positions=[]; selections=[]
                models=sorted({m for r in chain.residues for m in r.atom_count_by_model},key=lambda x:int(x) if x.isdigit() else x)
                model_id=models[0] if models else "1"
                model_index=models.index(model_id) if model_id in models else 0
                residue_by_pos={int(r.label_seq_id):r for r in chain.residues}
                for col in cand.columns:
                    rp=col["reference_position"]
                    residue=residue_by_pos.get(rp) if rp else None
                    if rp:
                        col["label_seq_id"]=residue.label_seq_id if residue else str(rp)
                        col["auth_seq_id"]=residue.auth_seq_id if residue else None
                    col["coordinate_status"]=_coordinate_status(residue)
                    col["component_id"]=residue.component_id if residue else None
                    col["component_kind"]=("special_component" if residue.chemical_component_class in {"special_chemical_component","nonstandard_or_unclassified"} else "standard_nucleotide") if residue else None
                    col["mapping_status"]=status if rp is not None else "unresolved"
                    col["mapping_orientation"]=cand.orientation
                    col["mapping_method"]=cand.method
                    col["source_reference"]={"kind":"PDB_deposited_polymer","pdb_id":structure.pdb_id,"file_sha256":structure.file_hash}
                    positions.append({k:col.get(k) for k in ["input_position","alignment_column","reference_position","label_seq_id","auth_seq_id","mapping_status","coordinate_status","mapping_orientation","mapping_method","mapping_block_id","source_reference"]})
                    sel=_viewer_selection(structure,chain,residue,model_id,model_index)
                    if sel: selections.append(sel)
                mapped_input={p["input_position"] for p in positions if p["input_position"] is not None and p["reference_position"] is not None}
                n_input=len("".join(raw_sequence.split()))
                for input_pos in range(1,n_input+1):
                    if input_pos not in mapped_input:
                        positions.append({"input_position":input_pos,"alignment_column":None,"reference_position":None,"label_seq_id":None,"auth_seq_id":None,"mapping_status":"partial" if status!="no_sequence_match" else status,"coordinate_status":"not_assessed","mapping_orientation":cand.orientation,"mapping_method":cand.method,"mapping_block_id":None,"source_reference":{"kind":"PDB_deposited_polymer","pdb_id":structure.pdb_id,"file_sha256":structure.file_hash}})
                positions.sort(key=lambda p:(p["input_position"] is None,p["input_position"] or 0,p["alignment_column"] or 0))
                preview_residue_identities=[]
                seen_preview=set()
                for sel in selections:
                    identity={key:sel[key] for key in ("pdb_id","model_id","label_asym_id","label_seq_id","auth_asym_id","auth_seq_id","insertion_code")}
                    identity.update({"coordinate_status":"observed","coordinate_presence":True})
                    physical_key=(identity["pdb_id"],identity["model_id"],identity["label_asym_id"],identity["label_seq_id"])
                    if physical_key not in seen_preview and sel.get("coordinate_presence") and sel.get("coordinate_status")=="observed":
                        preview_residue_identities.append(identity); seen_preview.add(physical_key)
                selection_keys=[(x["pdb_id"],x["model_id"],x["label_asym_id"],x["label_seq_id"]) for x in selections]
                selection_identity_unique=len(selection_keys)==len(set(selection_keys))
                safe_selections=selections if status=="exact_unique" and selection_identity_unique and all(x.get("coordinate_status")=="observed" and x.get("coordinate_presence") for x in selections) else []
                stats={"alignment_length":cand.alignment_length,"mismatch_count":cand.mismatch_count,"gap_count":cand.gap_count,"input_coverage":cand.input_coverage,"reference_coverage":cand.reference_coverage,"score":cand.score,"optimal_alignment_count":len(aligns),"parameters":cand.parameters}
                all_candidates.append({"schema_version":SCHEMA_VERSION,"mapping_id":f"{structure.pdb_id}_{chain.label_asym_id}_{cand.orientation}_{cand.traceback_index}","mapping_status":status,
                    "input":{"raw_sequence":raw_sequence,"normalized_sequence":"".join(raw_sequence.split()).upper(),"molecule_type":molecule_type.upper(),"direction":direction,"sha256":seqhash},
                    "reference":{"pdb_id":structure.pdb_id,"label_asym_id":chain.label_asym_id,"auth_asym_id":chain.auth_asym_id,"entity_id":chain.entity_id,"role":chain.biological_role,"sequence_source":"PDB_deposited_polymer","logical_strand_id":chain.logical_strand_id,"segment_id":chain.segment_id},
                    "alignment":{"method":cand.method,"orientation":cand.orientation,**stats,"columns":cand.columns},"positions":positions,
                    "viewer_selection_policy":"automatic_exact_unique" if status=="exact_unique" and safe_selections else "user_choice_required" if status=="partial" and preview_residue_identities else "not_selectable",
                    "preview_residue_identities":preview_residue_identities if status=="partial" else [],
                    "viewer_selections":safe_selections,"highlight_ranges":_highlight_ranges(safe_selections),
                    "confidence":{"level":"high" if status=="exact_unique" and chain.confidence=="high" else "unresolved" if status in {"unresolved","ambiguous"} else "medium","evidence_factors":[f"chain_role_confidence:{chain.confidence}",f"mapping_status:{status}",f"coordinate_mapped:{len(selections)}"],"not_a_probability":True},
                    "provenance":{"adapter_version":adapter.adapter_version,"algorithm_version":__version__,"reference_file_sha256":structure.file_hash,"generated_at":datetime.now(timezone.utc).isoformat()}})
    if not all_candidates or all("error" in x for x in all_candidates):
        return {"schema_version":SCHEMA_VERSION,"mapping_status":"no_sequence_match","candidates":all_candidates,"input_sha256":seqhash,"provenance":adapter.provenance}
    successful=[x for x in all_candidates if "error" not in x]
    hits=[x for x in successful if x["mapping_status"]!="no_sequence_match"]
    if not hits: top="no_sequence_match"
    elif len(hits)>1: top="ambiguous"
    else: top=hits[0]["mapping_status"]
    if top in {"ambiguous","unresolved"}:
        for candidate in successful:
            candidate["viewer_selections"]=[]
            candidate["highlight_ranges"]=[]
            candidate["viewer_selection_policy"]="not_selectable"
    return {"schema_version":SCHEMA_VERSION,"mapping_status":top,"candidates":successful,"provenance":adapter.provenance}


def map_sequence_v12(
    adapter: DataAdapter,
    raw_sequence: str,
    molecule_type: str,
    direction: str = "5_to_3",
    orientation_status: str = "unknown",
    pdb_ids: list[str] | None = None,
    role: str | None = None,
    label_asym_id: str | None = None,
    allow_reverse_complement: bool = True,
    method: str = "semi_global",
    pairing_mode: str = "same_type",
    profile_name: str = "semi_global_v1",
    analysis_evidence_source: str = "user_supplied",
    source_sequence_status: str = "not_assessed",
    source_reference: dict[str, Any] | None = None,
    request_id: str | None = None,
) -> dict[str, Any]:
    """Map a v1.2 query without changing the legacy v1.1 mapper."""
    structures = adapter.load_structures()
    ids = [p for p in (pdb_ids or list(structures)) if p in structures]
    compact = "".join(raw_sequence.split()).upper()
    normalized = compact[::-1] if direction == "3_to_5" else compact
    if orientation_status == "unresolved":
        return {
            "schema_version": "1.2", "request_id": request_id, "mapping_status": "unresolved",
            "orientation_status": "unresolved", "normalized_sequence": compact,
            "analysis_evidence_source": analysis_evidence_source, "source_sequence_status": source_sequence_status,
            "alignment_candidates": [], "alignment_columns": [], "position_mappings": [], "molstar_selections": [],
            "highlight_ranges": [], "warnings": ["来源方向为 unresolved；未尝试自动选择方向。"],
            "unresolved": [{"reason": "orientation_unresolved", "source_orientation_evidence": source_reference}],
        }

    candidates: list[dict[str, Any]] = []
    unresolved_references: list[dict[str, Any]] = []
    for pdb_id in ids:
        structure = structures[pdb_id]
        for chain in structure.chains:
            if chain.polymer_type not in {"DNA", "RNA"}:
                continue
            if role not in (None, "unknown") and chain.biological_role != role:
                continue
            if label_asym_id is not None and chain.label_asym_id != label_asym_id:
                continue
            if chain.sequence_5_to_3 is None:
                unresolved_references.append({"pdb_id":pdb_id,"label_asym_id":chain.label_asym_id,
                                              "auth_asym_id":chain.auth_asym_id,"entity_id":chain.entity_id,
                                              "reason":"reference_sequence_orientation_unresolved"})
                continue
            alignments = align_v12(
                compact, chain.sequence_5_to_3, molecule_type, chain.polymer_type,
                method=method, direction=direction, allow_reverse_complement=allow_reverse_complement,
                pairing_mode=pairing_mode, profile_name=profile_name,
                max_candidates=10_000-len(candidates),
            )
            models = structure.model_ids or ["1"]
            if len(candidates)+len(alignments)*len(models)>10_000:
                # Every traceback/model pair has a distinct candidate identity;
                # overflow before expanding large response objects.
                raise CandidateLimitExceeded(10_001)
            residue_by_id = {int(r.label_seq_id): r for r in chain.residues if r.label_seq_id.isdigit()}
            for model_index, model_id in enumerate(models):
                for alignment in alignments:
                    signature=alignment.traceback_signature
                    mapping_identity={"pdb_id":pdb_id,"model_id":str(model_id),"label_asym_id":chain.label_asym_id,
                                      "mapping_orientation":alignment.orientation,"reference_region_start":alignment.reference_region_start,
                                      "reference_region_end":alignment.reference_region_end,"optimal_traceback_signature":signature}
                    cid=hashlib.sha256(json.dumps(mapping_identity,sort_keys=True).encode()).hexdigest()[:16]
                    columns = [dict(col) for col in alignment.columns]
                    physical_positions=[]; selections=[]
                    for col in columns:
                        rp=col.get("reference_position")
                        residue=residue_by_id.get(rp) if rp is not None else None
                        if rp is not None and residue is None:
                            raise DataIntegrityError(f"{pdb_id}/{chain.label_asym_id}: reference position {rp} has no registered residue identity")
                        if residue is not None and residue.label_seq_id != str(rp):
                            raise DataIntegrityError(f"{pdb_id}/{chain.label_asym_id}: label_seq_id disagrees with reference polymer position {rp}")
                        observed=bool(residue and residue.atom_count_by_model.get(str(model_id),0)>0)
                        col["label_seq_id"]=residue.label_seq_id if residue else None
                        col["auth_seq_id"]=residue.auth_seq_id if residue else None
                        col["insertion_code"]=residue.insertion_code if residue else None
                        col["coordinate_status"]="observed" if observed else "unobserved" if residue else "not_assessed"
                        col["component_id"]=residue.component_id if residue else None
                        col["chemical_component_class"]=residue.chemical_component_class if residue else None
                        col["component_kind"]=("special_component" if residue.chemical_component_class in {"special_chemical_component","nonstandard_or_unclassified"} else "standard_nucleotide") if residue else None
                        identity=None
                        if residue:
                            identity={"pdb_id":pdb_id,"model_id":str(model_id),"label_asym_id":chain.label_asym_id,
                                      "label_seq_id":residue.label_seq_id,"auth_asym_id":chain.auth_asym_id,
                                      "auth_seq_id":residue.auth_seq_id,"insertion_code":residue.insertion_code}
                            if identity not in physical_positions:
                                physical_positions.append(identity)
                            if observed:
                                selections.append({**identity,"model_index":model_index,"coordinate_status":"observed",
                                                   "component_id":residue.component_id,"residue_selection":True,"atom_names":[]})
                        col["physical_residue_identity"]=identity
                        col["pdb_id"]=pdb_id
                        col["model_id"]=str(model_id)
                        col["model_index"]=model_index
                        col["auth_asym_id"]=chain.auth_asym_id
                        col["entity_id"]=chain.entity_id
                        col["query_id"]=request_id
                        col["molecule_type"]=molecule_type
                        col["sequence_orientation"]=direction
                        col["orientation_status"]=orientation_status
                        col["analysis_evidence_source"]=analysis_evidence_source
                        col["source_sequence_status"]=source_sequence_status
                        col["alignment_score"]=alignment.score
                        col["mapping_status"]=None
                        col["mapping_orientation"]=alignment.orientation
                        col["mapping_method"]=method
                        col["alignment_config_version"]=alignment.parameters.get("alignment_config_version")
                        col["optimal_traceback_signature"]=signature
                        col["source_reference"]=source_reference or {"kind":"PDB_deposited_polymer","pdb_id":pdb_id,"file_sha256":structure.file_hash}
                    _assign_v12_mapping_blocks(columns,cid)
                    normalized_for_validation = compact[::-1] if direction == "3_to_5" else compact
                    oriented_for_validation = normalized_for_validation
                    if alignment.orientation == "reverse_complement_5_to_3":
                        from .semiglobal import _complement
                        oriented_for_validation = _complement(normalized_for_validation, molecule_type)
                    _validate_v12_candidate_columns(
                        columns, len(compact), chain.sequence_length, cid, method, alignment.orientation, direction,
                        pdb_id, str(model_id), chain.label_asym_id, chain.auth_asym_id,
                        raw_query=compact, normalized_query=normalized_for_validation,
                        oriented_query=oriented_for_validation, reference_sequence=chain.sequence_5_to_3,
                        query_molecule_type=molecule_type, reference_molecule_type=chain.polymer_type,
                        pairing_mode=pairing_mode, scoring_parameters=alignment.parameters,
                    )
                    has_ambiguous=any(c.get("base_certainty")=="ambiguous" for c in columns)
                    has_gaps=any(c["operation"] in {"query_insertion","reference_deletion"} for c in columns)
                    has_substitution=any(c["operation"]=="substitution" for c in columns)
                    query_columns=[c for c in columns if c.get("input_position") is not None]
                    full_pairs=len(query_columns)==len(compact) and all(c.get("reference_position") is not None for c in query_columns)
                    mapping_status="exact_unique" if full_pairs and not has_ambiguous and not has_gaps and not has_substitution else "partial"
                    for col in columns:
                        col["mapping_status"]=mapping_status
                    role_status="verified" if chain.confidence=="high" and chain.role_evidence else "unresolved"
                    position_mappings=[]
                    for col in columns:
                        if col.get("input_position") is None:
                            continue
                        position_mappings.append({
                            "query_id":request_id,"query_position_original":col.get("query_position_original"),
                            "query_position_oriented":col.get("query_position_oriented"),
                            "molecule_type":molecule_type,"sequence_orientation":direction,
                            "orientation_status":orientation_status,"source_sequence_status":source_sequence_status,
                            "analysis_evidence_source":analysis_evidence_source,"alignment_score":alignment.score,
                            "input_position":col.get("input_position"),"alignment_id":cid,"alignment_column":col["alignment_column"],
                            "reference_position":col.get("reference_position"),"label_seq_id":col.get("label_seq_id"),
                            "pdb_id":pdb_id,"model_id":str(model_id),"label_asym_id":chain.label_asym_id,
                            "auth_asym_id":chain.auth_asym_id,
                            "auth_seq_id":col.get("auth_seq_id"),"insertion_code":(col.get("physical_residue_identity") or {}).get("insertion_code"),
                            "component_id":col.get("component_id"),"component_kind":col.get("component_kind"),
                            "mapping_status":mapping_status,
                            "coordinate_status":col["coordinate_status"],"mapping_orientation":alignment.orientation,
                            "mapping_method":method,"mapping_block_id":col.get("mapping_block_id"),
                            "source_reference":col.get("source_reference"),"physical_residue_identity":col.get("physical_residue_identity"),
                            "operation":col["operation"],"base_certainty":col.get("base_certainty","not_applicable"),
                            "raw_base":col.get("raw_base"),"normalized_base":col.get("normalized_base"),
                            "oriented_base":col.get("oriented_base"),"comparison_base":col.get("comparison_base"),
                        })
                    selection_keys=[(x["pdb_id"],x["model_id"],x["label_asym_id"],x["label_seq_id"]) for x in selections]
                    selection_identity_unique=len(selection_keys)==len(set(selection_keys))
                    safe_selections=selections if mapping_status=="exact_unique" and selection_identity_unique and all(x.get("coordinate_status")=="observed" for x in selections) else []
                    observed_preview=[]
                    seen_preview=set()
                    for col in columns:
                        identity=col.get("physical_residue_identity")
                        if col.get("input_position") is None or col.get("coordinate_status")!="observed" or not identity:
                            continue
                        key=(identity["pdb_id"],identity["model_id"],identity["label_asym_id"],identity["label_seq_id"])
                        if key not in seen_preview:
                            observed_preview.append({**identity,"coordinate_status":"observed","coordinate_presence":True}); seen_preview.add(key)
                    candidates.append({
                        "candidate_id":cid,"mapping_identity":mapping_identity,"mapping_status":mapping_status,
                        "candidate_ambiguity":[],"orientation_status":orientation_status,
                        "mapping_orientation":alignment.orientation,"analysis_evidence_source":analysis_evidence_source,
                        "source_sequence_status":source_sequence_status,"role_evidence_status":role_status,
                        "pdb_id":pdb_id,"model_id":str(model_id),"model_index":model_index,
                        "label_asym_id":chain.label_asym_id,"auth_asym_id":chain.auth_asym_id,"entity_id":chain.entity_id,
                        "biological_role":chain.biological_role,"role_evidence":chain.role_evidence,
                        "reference":{"pdb_id":pdb_id,"model_id":str(model_id),"label_asym_id":chain.label_asym_id,
                                     "auth_asym_id":chain.auth_asym_id,"entity_id":chain.entity_id,"polymer_type":chain.polymer_type,
                                     "sequence_length":chain.sequence_length,"sequence_sha256":hashlib.sha256(chain.sequence_5_to_3.encode("ascii")).hexdigest(),
                                     "source_url":structure.source_url,"structure_file_sha256":structure.file_hash,
                                     "sequence_source":"PDB_deposited_polymer"},
                        "alignment":{"method":method,"score":alignment.score,"parameters":alignment.parameters,
                                     "alignment_length":len(columns),"mismatch_count":sum(c["operation"]=="substitution" for c in columns),
                                     "gap_count":sum(c["operation"] in {"query_insertion","reference_deletion"} for c in columns),
                                     "columns":columns,"reference_region_start":alignment.reference_region_start,
                                     "reference_region_end":alignment.reference_region_end,"traceback_signature":signature},
                        "position_mappings":position_mappings,"physical_residue_identity":physical_positions,
                        "viewer_selection_policy":"automatic_exact_unique" if safe_selections else "user_choice_required" if mapping_status=="partial" and observed_preview else "not_selectable",
                        "preview_residue_identities":observed_preview if mapping_status=="partial" else [],
                        "molstar_selections":safe_selections,"highlight_ranges":_highlight_ranges(safe_selections),
                        "confidence_factors":[{"factor":"sequence_relation","value":"ambiguous" if has_ambiguous else "gapped" if has_gaps else "substitution" if has_substitution else "exact"},
                                               {"factor":"candidate_identity","value":"physical_chain_model_region_traceback"},
                                               {"factor":"role_evidence","value":role_status}],
                    })

    if not candidates:
        top="unresolved" if unresolved_references else "no_sequence_match"
        ambiguity=["unresolved_reference_search"] if unresolved_references else "none"
    else:
        if len(candidates)>1:
            top="ambiguous"
            dims=set()
            if len({c["mapping_orientation"] for c in candidates})>1: dims.add("multiple_orientations")
            if len({c["pdb_id"] for c in candidates})>1: dims.add("multiple_structures")
            if len({(c["pdb_id"],c["model_id"],c["label_asym_id"]) for c in candidates})>1: dims.add("multiple_chains")
            if len({(c["alignment"]["reference_region_start"],c["alignment"]["reference_region_end"]) for c in candidates})>1: dims.add("multiple_regions")
            if len({c["mapping_identity"]["optimal_traceback_signature"] for c in candidates})>1: dims.add("multiple_tracebacks")
            ambiguity=sorted(dims) or ["combined"]
        else:
            top=candidates[0]["mapping_status"]
            ambiguity="none"
    if unresolved_references:
        top="unresolved"
        dims=set(ambiguity if isinstance(ambiguity,list) else ([] if ambiguity=="none" else [ambiguity]))
        dims.add("unresolved_reference_search")
        ambiguity=sorted(dims)
    for candidate in candidates:
        candidate["candidate_ambiguity"]=ambiguity if isinstance(ambiguity,list) else ([] if ambiguity=="none" else [ambiguity])
        if len(candidates)>1 or unresolved_references:
            candidate["molstar_selections"]=[]
            candidate["highlight_ranges"]=[]
            candidate["viewer_selection_policy"]="not_selectable"
    columns=[{"candidate_id":candidate["candidate_id"],**col} for candidate in candidates for col in candidate["alignment"]["columns"]]
    mappings=[{"candidate_id":candidate["candidate_id"],**p} for candidate in candidates for p in candidate["position_mappings"]]
    selections=[s for candidate in candidates for s in candidate["molstar_selections"]] if top=="exact_unique" and len(candidates)==1 and not unresolved_references else []
    warnings=[]
    if method=="semi_global":
        warnings.append("Semi-global 总会返回策略内最优路径；评分不是生物学置信概率，未设置近似命中阈值。")
    if direction=="unknown":
        warnings.append("输入方向未知；正向和反向互补方向分别搜索，分数不用于判定实验方向。")
    return {
        "schema_version":"1.2","request_id":request_id,"sequence_raw":raw_sequence,"normalized_sequence":compact,
        "oriented_sequence_5_to_3":normalized,"molecule_type":molecule_type,"sequence_orientation":direction,
        "orientation_status":orientation_status,"analysis_evidence_source":analysis_evidence_source,
        "source_sequence_status":source_sequence_status,"source_reference":source_reference,
        "provenance":{"adapter_version":adapter.adapter_version,"algorithm_version":"semi_global_v1",
                      "source_files":adapter.provenance,"orientation_provenance":{"source_orientation_evidence":(source_reference or {}).get("orientation_evidence"),
                      "user_orientation_declaration":direction,"user_candidate_confirmation":None}},
        "alignment_parameters":candidates[0]["alignment"]["parameters"] if candidates else {
            "alignment_config_version": "semi_global_v1" if method=="semi_global" else profile_name,
            "alignment_method":method,"terminal_policy":"query_global_reference_both_ends_free" if method=="semi_global" else "both_sequences_global"},
        "alignment_candidates":candidates,"alignment_columns":columns,"position_mappings":mappings,
        "mapping_status":top,"candidate_ambiguity":ambiguity,"molstar_selections":selections,
        "viewer_selection_policy":"automatic_exact_unique" if top=="exact_unique" and selections else "user_choice_required" if top=="partial" and candidates and candidates[0].get("preview_residue_identities") else "not_selectable",
        "highlight_ranges":_highlight_ranges(selections),"warnings":warnings,"unresolved":unresolved_references,
        "confidence_factors":[{"factor":"alignment_score","value":c["alignment"]["score"],"not_a_probability":True} for c in candidates],
    }


def map_experimental_oligo(adapter: DataAdapter, oligo_id: str, pdb_id: str) -> dict[str, Any]:
    oligo=next((o for o in adapter.load_oligos() if o.oligo_id==oligo_id),None)
    if oligo is None: raise KeyError(f"unknown oligo_id {oligo_id}")
    if oligo.completeness=="partial" or not oligo.normalized_sequence:
        return {"schema_version":SCHEMA_VERSION,"mapping_status":"unresolved","mapping_source":"experimental_oligo","oligo_id":oligo_id,"reason":"source sequence is partial or unresolved; no PDB sequence is used to complete it","positions":[]}
    structures=adapter.load_structures(); structure=structures[pdb_id]
    rows=[r for r in adapter.load_verified_oligo_residue_rows() if r["pdb_id"]==pdb_id and r["experimental_oligo_id"]==oligo_id]
    grouped=defaultdict(list)
    for row in rows: grouped[row["label_asym_id"]].append(row)
    mapped_blocks=[]
    for label,items in grouped.items():
        chain=next(c for c in structure.chains if c.label_asym_id==label)
        byblock=defaultdict(list)
        for row in items:
            if row["mapping_status"]=="exact_unique" and row["oligo_position"] is not None:
                byblock[row["mapping_block_id"]].append(row)
        for block_id,blockrows in byblock.items():
            blockrows.sort(key=lambda r:r["oligo_position"])
            positions=[]; selections=[]
            for row in blockrows:
                residue=chain.residues[int(row["label_seq_id"])-1]
                positions.append({"input_position":row["oligo_position"],"alignment_column":row["oligo_position"],"reference_position":int(row["label_seq_id"]),"label_seq_id":row["label_seq_id"],"auth_seq_id":row["auth_seq_id"],"mapping_status":"partial","coordinate_status":residue.coordinate_status,"mapping_orientation":row["mapping_orientation"],"mapping_method":row["mapping_method"],"mapping_block_id":block_id,"source_reference":row["evidence"]})
                model_id=next(iter(residue.atom_count_by_model),"1"); model_index=0
                sel=_viewer_selection(structure,chain,residue,model_id,model_index)
                if sel: selections.append(sel)
            mapped_blocks.append({"pdb_id":pdb_id,"label_asym_id":label,"auth_asym_id":chain.auth_asym_id,"entity_id":chain.entity_id,"role":chain.biological_role,"logical_strand_id":chain.logical_strand_id,"segment_id":chain.segment_id,"mapping_block_id":block_id,"mapping_status":"partial","mapping_orientation":"forward_5_to_3","positions":positions,"viewer_selections":selections,"highlight_ranges":_highlight_ranges(selections)})
    # Preserve structural residues whose source-oligo correspondence was explicitly
    # unresolved/ambiguous; do not infer their oligo positions from neighboring rows.
    target_role=oligo.strand_role
    for chain in structure.chains:
        if chain.biological_role!=target_role: continue
        known={(b["label_asym_id"],p["reference_position"]) for b in mapped_blocks for p in b["positions"]}
        unresolved=[]
        for row in adapter.load_verified_oligo_residue_rows():
            if row["pdb_id"]!=pdb_id or row["label_asym_id"]!=chain.label_asym_id or row["experimental_oligo_id"] or row["mapping_status"] not in {"ambiguous","unresolved"}: continue
            if (chain.label_asym_id,int(row["label_seq_id"])) in known: continue
            residue=chain.residues[int(row["label_seq_id"])-1]
            unresolved.append({"input_position":None,"alignment_column":None,"reference_position":int(row["label_seq_id"]),"label_seq_id":row["label_seq_id"],"auth_seq_id":row["auth_seq_id"],"mapping_status":row["mapping_status"],"coordinate_status":residue.coordinate_status,"mapping_orientation":"unresolved","mapping_method":"source_reconciliation_unresolved","mapping_block_id":None,"source_reference":row["evidence"]})
        if unresolved:
            mapped_blocks.append({"pdb_id":pdb_id,"label_asym_id":chain.label_asym_id,"auth_asym_id":chain.auth_asym_id,"entity_id":chain.entity_id,"role":chain.biological_role,"logical_strand_id":chain.logical_strand_id,"segment_id":chain.segment_id,"mapping_block_id":None,"mapping_status":"unresolved","mapping_orientation":"unresolved","positions":sorted(unresolved,key=lambda p:int(p["label_seq_id"])),"viewer_selections":[],"highlight_ranges":[]})
    if not mapped_blocks:
        return {"schema_version":SCHEMA_VERSION,"mapping_status":"unresolved","mapping_source":"experimental_oligo","oligo_id":oligo_id,"positions":[],"reason":"no verified oligo-to-residue rows for this oligo and structure"}
    mappedcount=sum(1 for b in mapped_blocks for p in b["positions"] if p["input_position"] is not None)
    overall_status="unresolved" if mappedcount==0 else "partial" if mappedcount<len(oligo.normalized_sequence) or oligo.completeness!="complete" else "exact_unique"
    warnings=[] if oligo.completeness=="complete" else ["实验 oligo 完整度在来源 manifest 中未声明；仅返回已有核验区间，不表示全长 oligo 已完全映射。"]
    return {"schema_version":SCHEMA_VERSION,"mapping_status":overall_status,"mapping_source":"experimental_oligo","oligo":{"oligo_id":oligo.oligo_id,"sequence_source":"experimental_oligo","sequence_length":oligo.sequence_length,"source_reference":oligo.source_reference,"verification_status":oligo.verification_status,"completeness":oligo.completeness,"raw_sequence":oligo.raw_sequence,"normalized_sequence":oligo.normalized_sequence,"normalization_steps":oligo.normalization_steps},"warnings":warnings,"pdb_id":pdb_id,"logical_strand_id":mapped_blocks[0]["logical_strand_id"] if len({b["logical_strand_id"] for b in mapped_blocks})==1 else None,"segments":mapped_blocks,"physical_chain_merge":False,"provenance":{"adapter_version":adapter.adapter_version,"algorithm_version":__version__,"generated_at":datetime.now(timezone.utc).isoformat()}}


def reverse_map_selection(mapping_result: dict[str, Any], pdb_id: str, model_id: str, label_asym_id: str, label_seq_id: str) -> dict[str, Any]:
    """Map a Mol* residue key back to every input position in this result."""
    matches=[]
    for candidate in mapping_result.get("candidates",[]):
        if "positions" not in candidate: continue
        ref=candidate.get("reference",{})
        if ref.get("pdb_id")!=pdb_id or ref.get("label_asym_id")!=label_asym_id: continue
        for p in candidate["positions"]:
            if str(p.get("label_seq_id"))==str(label_seq_id) and p.get("reference_position") is not None:
                matches.append({"input_position":p.get("input_position"),"alignment_column":p.get("alignment_column"),"reference_position":p.get("reference_position"),"mapping_status":p.get("mapping_status"),"coordinate_status":p.get("coordinate_status"),"mapping_orientation":p.get("mapping_orientation"),"mapping_block_id":p.get("mapping_block_id")})
    for segment in mapping_result.get("segments",[]):
        if segment.get("pdb_id")!=pdb_id or segment.get("label_asym_id")!=label_asym_id: continue
        for p in segment.get("positions",[]):
            if str(p.get("label_seq_id"))==str(label_seq_id):
                matches.append({"input_position":p.get("input_position"),"alignment_column":p.get("alignment_column"),"reference_position":p.get("reference_position"),"mapping_status":p.get("mapping_status"),"coordinate_status":p.get("coordinate_status"),"mapping_orientation":p.get("mapping_orientation"),"mapping_block_id":p.get("mapping_block_id")})
    # model_id is retained as part of the reverse request and does not substitute for label numbering.
    return {"pdb_id":pdb_id,"model_id":str(model_id),"label_asym_id":label_asym_id,"label_seq_id":str(label_seq_id),"auth_numbering_used_for_lookup":False,"mapping_status":"no_sequence_match" if not matches else "ambiguous" if len(matches)>1 else matches[0]["mapping_status"],"positions":matches}


def _highlight_ranges(selections):
    grouped=defaultdict(list)
    for s in selections: grouped[(s["model_id"],s["label_asym_id"])].append(str(s["label_seq_id"]))
    result=[]
    for (model,chain),ids in grouped.items():
        nums=sorted(set(int(x) for x in ids))
        if not nums: continue
        start=prev=nums[0]
        for n in nums[1:]:
            if n!=prev+1:
                result.append({"model_id":model,"label_asym_id":chain,"label_seq_id_start":str(start),"label_seq_id_end":str(prev)}); start=n
            prev=n
        result.append({"model_id":model,"label_asym_id":chain,"label_seq_id_start":str(start),"label_seq_id_end":str(prev)})
    return result

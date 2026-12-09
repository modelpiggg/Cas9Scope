"""Evidence-preserving Guide/Target sequence-to-structure projection v1.0."""
from __future__ import annotations

import hashlib
import json
from itertools import product
from typing import Any

from .adapter import Chain, DataAdapter, DataIntegrityError
from .duplex import analyze_duplex
from .mapper import map_sequence_v12

MAX_PROJECTION_HYPOTHESES = 256


class ProjectionInputError(ValueError):
    def __init__(self, code: str, message_zh: str, details: dict[str, Any] | None = None):
        self.code, self.message_zh, self.details = code, message_zh, details or {}
        super().__init__(message_zh)


class ProjectionOverflow(RuntimeError):
    def __init__(self, count_lower_bound: int, count_exact: int | None = None):
        self.count_lower_bound, self.count_exact = count_lower_bound, count_exact
        # ``count`` is retained as an exact-count convenience for callers/tests.
        # Overflow detection uses a grouped count before any Cartesian product is built.
        self.count = count_exact if count_exact is not None else count_lower_bound
        super().__init__(f"projection hypotheses at least {count_lower_bound} exceeds {MAX_PROJECTION_HYPOTHESES}")


def _hash(value: Any) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _residue(chain: Chain, label_seq_id: str):
    return next((r for r in chain.residues if r.label_seq_id == str(label_seq_id)), None)


def _identity(pdb_id: str, model_id: str, chain: Chain, residue) -> dict[str, Any]:
    model_observed = int(residue.atom_count_by_model.get(str(model_id), 0)) > 0
    return {
        "pdb_id": pdb_id, "model_id": str(model_id), "label_asym_id": chain.label_asym_id,
        "label_seq_id": residue.label_seq_id, "auth_asym_id": chain.auth_asym_id,
        "auth_seq_id": residue.auth_seq_id, "insertion_code": residue.insertion_code,
        "component_id": residue.component_id,
        "component_kind": "standard_nucleotide" if residue.chemical_component_class == "standard_nucleotide" else "special_component",
        "coordinate_status": "observed" if model_observed else "unobserved",
    }


def _position_row(side: str, position: int, base: str, source: str, source_status: str,
                  candidate_id: str, mapping_status: str, mapping_method: str,
                  mapping_orientation: str, block_id: str | None, identity: dict[str, Any] | None,
                  reference_base: str | None = None) -> dict[str, Any]:
    return {
        "projection_position_id": _hash([side, candidate_id, position])[:24],
        "side": side, "original_position": position, "interval_local_position": None,
        "raw_base": base, "normalized_base": base.upper(), "source": source,
        "source_sequence_status": source_status, "mapping_candidate_id": candidate_id,
        "mapping_method": mapping_method, "mapping_orientation": mapping_orientation,
        "mapping_block_id": block_id, "mapping_status": mapping_status,
        "coordinate_status": identity["coordinate_status"] if identity else "not_assessed",
        "physical_residue_identity": identity, "reference_base": reference_base,
        "reference_sequence_concordance": _concordance(base, reference_base, identity),
    }


def _concordance(query_base: str, reference_base: str | None, identity: dict[str, Any] | None) -> str:
    if identity and identity.get("component_id") == "GTP":
        return "not_comparable_special_component"
    if reference_base is None:
        return "not_assessed"
    q, r = query_base.upper(), reference_base.upper()
    if q == r:
        return "same_symbol"
    # Projection checks sequence identity only. T/U equivalence is intentionally not inferred.
    return "different_symbol"


def _model_ids(structure) -> list[str]:
    return structure.model_ids or ["1"]


def _direct_pdb_mapping(adapter: DataAdapter, side: str, sequence: str, request: dict[str, Any]) -> list[dict[str, Any]]:
    pid, label = request["pdb_id"], request.get("label_asym_id")
    if pid not in adapter.load_structures():
        raise ProjectionInputError("structure_not_found", "未找到指定 PDB 结构。", {"pdb_id": pid})
    structure = adapter.load_structures()[pid]
    chain = next((c for c in structure.chains if c.label_asym_id == label), None)
    if chain is None:
        raise ProjectionInputError("chain_not_found", "指定 label_asym_id 不属于该结构。", {"pdb_id": pid, "label_asym_id": label})
    expected_role = "gRNA" if side == "guide" else "TS"
    if chain.biological_role != expected_role or chain.polymer_type != ("RNA" if side == "guide" else "DNA"):
        raise ProjectionInputError("unsupported_parameter", "所选结构链的已核验分子类型或角色与投影侧不一致。", {"expected_role": expected_role, "observed_role": chain.biological_role, "polymer_type": chain.polymer_type})
    if not chain.sequence_5_to_3 or chain.sequence_orientation.get("status") != "declared_in_chain_manifest":
        raise ProjectionInputError("unsupported_parameter", "该结构链缺少已核验的 5′→3′登记序列。", {"pdb_id": pid, "label_asym_id": label})
    if chain.sequence_5_to_3 != sequence:
        raise ProjectionInputError("invalid_input", "Duplex 输入序列与指定 PDB deposited polymer 序列不一致；未执行近似自映射。", {"pdb_id": pid, "label_asym_id": label})
    rows = []
    for model_id in _model_ids(structure):
        cid = _hash([pid, model_id, label, "pdb_deposited", sequence])[:24]
        positions = []
        for i, base in enumerate(sequence, 1):
            residue = _residue(chain, str(i))
            identity = _identity(pid, model_id, chain, residue) if residue else None
            positions.append(_position_row(side, i, base, "pdb_deposited", "verified", cid, "exact_unique" if identity else "unresolved", "deposited_self_mapping", "forward_5_to_3", f"{cid}:block_001", identity, residue.canonical if residue else None))
        rows.append({"candidate_id": cid, "mapping_status": "exact_unique" if all(p["physical_residue_identity"] for p in positions) else "unresolved", "pdb_id": pid, "model_id": model_id, "label_asym_ids": [label], "positions": positions, "source": "pdb_deposited", "source_sequence_status": "verified", "source_completeness": "complete", "source_reference": {"source_type": "PDB_deposited_polymer", "url": structure.source_url, "pdb_id": pid, "label_asym_id": label, "auth_asym_id": chain.auth_asym_id, "file_sha256": structure.file_hash}, "role_evidence_status": "verified" if chain.confidence == "high" else "unresolved"})
    return rows


def _experimental_mapping(adapter: DataAdapter, side: str, sequence: str, request: dict[str, Any]) -> list[dict[str, Any]]:
    pid, oligo_id = request["pdb_id"], request.get("oligo_id")
    oligo = next((o for o in adapter.load_oligos() if o.oligo_id == oligo_id), None)
    expected_role = "gRNA" if side == "guide" else "TS"
    if oligo is None:
        raise ProjectionInputError("invalid_input", "实验 oligo ID 不存在于可信服务端 manifest。", {"oligo_id": oligo_id})
    if oligo.strand_role != expected_role or oligo.molecule_type_status != "verified" or oligo.molecule_type != ("RNA" if side == "guide" else "DNA"):
        raise ProjectionInputError("unsupported_parameter", "实验 oligo 的已核验角色或分子类型不适用于该投影侧。", {"oligo_id": oligo_id})
    if oligo.completeness == "partial" or not oligo.normalized_sequence:
        raise ProjectionInputError("unsupported_parameter", "该实验 oligo 仅部分披露或没有序列；不能作为完整 duplex side 的实验来源。", {"oligo_id": oligo_id, "completeness": oligo.completeness})
    if sequence != oligo.normalized_sequence:
        raise ProjectionInputError("data_integrity_error", "Duplex 序列与可信实验 oligo 记录不一致；未将其升级为实验来源。", {"oligo_id": oligo_id})
    if pid not in adapter.load_structures():
        raise ProjectionInputError("structure_not_found", "未找到指定 PDB 结构。", {"pdb_id": pid})
    structure = adapter.load_structures()[pid]
    exact_rows = [r for r in adapter.load_verified_oligo_residue_rows() if r.get("pdb_id") == pid and r.get("experimental_oligo_id") == oligo_id and r.get("alignment_status") == "exact_unique" and r.get("oligo_position")]
    if not exact_rows:
        return [{"candidate_id": _hash([pid, oligo_id, "unresolved"])[:24], "mapping_status": "unresolved", "pdb_id": pid, "model_id": _model_ids(structure)[0], "label_asym_ids": [], "positions": [_position_row(side, i, b, "experimental_oligo", "partially_verified", _hash([pid, oligo_id])[:24], "unresolved", "verified_oligo_crosswalk", "unresolved", None, None) for i, b in enumerate(sequence, 1)], "source": "experimental_oligo", "source_sequence_status": "partially_verified", "unresolved": ["没有该 PDB/oligo 的 exact_unique 逐位 crosswalk"]}]
    by_pos: dict[int, list[dict[str, Any]]] = {}
    for row in exact_rows:
        by_pos.setdefault(int(row["oligo_position"]), []).append(row)
    if any(len(v) != 1 for v in by_pos.values()):
        raise DataIntegrityError(f"{pid}/{oligo_id}: trusted crosswalk reuses an oligo position")
    chain_by_label = {c.label_asym_id: c for c in structure.chains}
    rows = []
    for model_id in _model_ids(structure):
        cid = _hash([pid, model_id, oligo_id, sorted((p, r[0]["label_asym_id"], r[0]["label_seq_id"]) for p, r in by_pos.items())])[:24]
        pos_rows = []
        for i, base in enumerate(sequence, 1):
            match = by_pos.get(i, [])
            identity = None; block = None; orientation = "unresolved"; method = "verified_oligo_crosswalk"; reference_base = None; map_status = "unresolved"
            if match:
                row = match[0]; chain = chain_by_label.get(row["label_asym_id"]); residue = _residue(chain, row["label_seq_id"]) if chain else None
                if chain is None or residue is None:
                    raise DataIntegrityError(f"{pid}/{oligo_id}: crosswalk references missing chain/residue {row['label_asym_id']}:{row['label_seq_id']}")
                if row.get("oligo_base") and str(row["oligo_base"]).upper() != base.upper():
                    raise DataIntegrityError(f"{pid}/{oligo_id}:{i}: crosswalk source base contradicts manifest sequence")
                if row.get("mapping_orientation") != "forward_5_to_3":
                    raise DataIntegrityError(f"{pid}/{oligo_id}:{i}: crosswalk orientation is not verified forward_5_to_3")
                deposited_base = chain.sequence_5_to_3[int(row["label_seq_id"]) - 1]
                if row.get("pdb_base") and str(row["pdb_base"]).upper() != deposited_base.upper():
                    raise DataIntegrityError(f"{pid}/{oligo_id}:{i}: crosswalk deposited base contradicts the chain polymer sequence")
                identity = _identity(pid, model_id, chain, residue); block = row.get("mapping_block_id") or f"{cid}:{chain.label_asym_id}"; orientation = row.get("mapping_orientation") or "forward_5_to_3"; reference_base = row.get("pdb_base") or residue.canonical; map_status = "exact_unique"
            pos_rows.append(_position_row(side, i, base, "experimental_oligo", "verified" if oligo.verification_status == "verified" else "partially_verified", cid, map_status, method, orientation, block, identity, reference_base))
        labels = sorted({p["physical_residue_identity"]["label_asym_id"] for p in pos_rows if p["physical_residue_identity"]})
        status = "exact_unique" if len(pos_rows) == len(sequence) and all(p["physical_residue_identity"] for p in pos_rows) else "partial"
        rows.append({"candidate_id": cid, "mapping_status": status, "pdb_id": pid, "model_id": model_id, "label_asym_ids": labels, "positions": pos_rows, "source": "experimental_oligo", "source_sequence_status": "verified" if oligo.verification_status == "verified" else "partially_verified", "source_completeness": oligo.completeness, "source_reference": oligo.source_reference, "oligo_id": oligo_id, "physical_topology": "multiple_physical_chain_blocks" if len(labels) > 1 else "single_physical_chain", "role_evidence_status": "verified" if oligo.verification_status == "verified" else "unresolved"})
    return rows


def _user_mapping(adapter: DataAdapter, side: str, sequence: str, molecule_type: str, mapping: dict[str, Any], role: str) -> list[dict[str, Any]]:
    pid = mapping["pdb_id"]
    if pid not in adapter.load_structures():
        raise ProjectionInputError("structure_not_found", "未找到指定 PDB 结构。", {"pdb_id": pid})
    label = mapping.get("label_asym_id")
    if label is not None and not any(c.label_asym_id == label for c in adapter.load_structures()[pid].chains):
        raise ProjectionInputError("chain_not_found", "指定 label_asym_id 不属于该结构。", {"pdb_id": pid, "label_asym_id": label})
    raw = map_sequence_v12(adapter, sequence, molecule_type, "5_to_3", "unknown", pdb_ids=[pid], role=role, label_asym_id=label, allow_reverse_complement=mapping.get("allow_reverse_complement", True), method=mapping.get("alignment_method", "semi_global"), pairing_mode="rna_dna_pairing", profile_name="semi_global_v1", analysis_evidence_source="user_supplied", source_sequence_status="not_assessed")
    structures = adapter.load_structures(); cands = {x.get("candidate_id"): x for x in raw.get("alignment_candidates", [])}
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for p in raw.get("position_mappings", []):
        key = (str(p.get("candidate_id")), str(p.get("model_id") or "1")); grouped.setdefault(key, []).append(p)
    result = []
    for (candidate_id, model_id), positions in sorted(grouped.items()):
        metadata = cands.get(candidate_id, {})
        converted = []
        for p in positions:
            ident = p.get("physical_residue_identity")
            identity = None
            if ident and p.get("label_asym_id") and p.get("label_seq_id"):
                chain = next((c for c in structures[pid].chains if c.label_asym_id == p["label_asym_id"]), None)
                residue = _residue(chain, p["label_seq_id"]) if chain else None
                if residue: identity = _identity(pid, model_id, chain, residue)
            reference_base = None
            if identity:
                chain = next((c for c in structures[pid].chains if c.label_asym_id == identity["label_asym_id"]), None)
                residue = _residue(chain, identity["label_seq_id"]) if chain else None
                reference_base = residue.canonical if residue else None
            converted.append(_position_row(side, int(p["query_position_original"]), str(p.get("raw_base") or sequence[int(p["query_position_original"])-1]), "user_supplied", "not_assessed", candidate_id, p.get("mapping_status", "unresolved"), p.get("mapping_method", "semi_global"), p.get("mapping_orientation", "unresolved"), p.get("mapping_block_id"), identity, reference_base))
        result.append({"candidate_id": candidate_id, "mapping_status": metadata.get("mapping_status", raw.get("mapping_status", "unresolved")), "pdb_id": pid, "model_id": model_id, "label_asym_ids": sorted({p["physical_residue_identity"]["label_asym_id"] for p in converted if p["physical_residue_identity"]}), "positions": converted, "source": "user_supplied", "source_sequence_status": "not_assessed", "mapping_orientation": metadata.get("mapping_orientation", "unresolved"), "role_evidence_status": metadata.get("role_evidence_status", "not_assessed"), "source_reference": metadata.get("reference")})
    if not result:
        cid = _hash([pid, side, sequence, "no_match"])[:24]
        result = [{"candidate_id": cid, "mapping_status": raw.get("mapping_status", "no_sequence_match"), "pdb_id": pid, "model_id": _model_ids(structures[pid])[0], "label_asym_ids": [], "positions": [_position_row(side, i, b, "user_supplied", "not_assessed", cid, raw.get("mapping_status", "no_sequence_match"), mapping.get("alignment_method", "semi_global"), "unresolved", None, None) for i, b in enumerate(sequence, 1)], "source": "user_supplied", "source_sequence_status": "not_assessed"}]
    return result


def _side_candidates(adapter: DataAdapter, side: str, sequence: str, molecule_type: str, mapping: dict[str, Any], role: str):
    source = mapping["source"]
    if source == "pdb_deposited": return _direct_pdb_mapping(adapter, side, sequence, mapping)
    if source == "experimental_oligo": return _experimental_mapping(adapter, side, sequence, mapping)
    return _user_mapping(adapter, side, sequence, molecule_type, mapping, role)


def project_guide_target(adapter: DataAdapter, request: dict[str, Any]) -> dict[str, Any]:
    """Recompute Duplex v1.0 and independently map both sides before joining columns."""
    duplex = analyze_duplex(request["duplex_request_snapshot"])
    if duplex["analysis_id"] != request["expected_analysis_id"]:
        raise ProjectionInputError("data_integrity_error", "Duplex analysis_id 与请求快照重算结果不一致。", {"expected_analysis_id": request["expected_analysis_id"], "computed_analysis_id": duplex["analysis_id"]})
    candidate = next((c for c in duplex["candidates"] if c["candidate_id"] == request["candidate_id"]), None)
    if candidate is None:
        raise ProjectionInputError("invalid_input", "candidate_id 不属于该 Duplex analysis。", {"candidate_id": request["candidate_id"]})
    guide, target = duplex["guide"], duplex["target"]
    gm, tm = request["guide_mapping"], request["target_mapping"]
    if gm["pdb_id"] != tm["pdb_id"]:
        raise ProjectionInputError("unsupported_parameter", "同一 Mol* projection 的 Guide 与 Target 必须映射到同一 PDB。", {"guide_pdb_id": gm["pdb_id"], "target_pdb_id": tm["pdb_id"]})
    guide_cands = _side_candidates(adapter, "guide", guide["sequence_normalized"], "RNA", gm, "gRNA")
    target_cands = _side_candidates(adapter, "target", target["sequence_normalized"], "DNA", tm, "TS")
    for candidate_mapping in guide_cands:
        candidate_mapping.setdefault("source_completeness", guide.get("source_completeness"))
    for candidate_mapping in target_cands:
        candidate_mapping.setdefault("source_completeness", target.get("source_completeness"))
    # Count compatible joint hypotheses before materializing their Cartesian product.
    guide_models: dict[tuple[str, str], int] = {}
    target_models: dict[tuple[str, str], int] = {}
    for candidate_mapping in guide_cands:
        key = (candidate_mapping["pdb_id"], candidate_mapping["model_id"])
        guide_models[key] = guide_models.get(key, 0) + 1
    for candidate_mapping in target_cands:
        key = (candidate_mapping["pdb_id"], candidate_mapping["model_id"])
        target_models[key] = target_models.get(key, 0) + 1
    compatible_count = sum(count * target_models.get(key, 0) for key, count in guide_models.items())
    if compatible_count > MAX_PROJECTION_HYPOTHESES:
        raise ProjectionOverflow(MAX_PROJECTION_HYPOTHESES + 1, compatible_count)
    combos = [(g, t) for g in guide_cands for t in target_cands if g["pdb_id"] == t["pdb_id"] and g["model_id"] == t["model_id"]]
    if not combos:
        raise ProjectionInputError("unsupported_parameter", "两侧映射没有共享的 PDB/model，不能构造同一结构投影。", {"compatible_hypotheses": 0})
    side_positions: list[dict[str, Any]] = []
    projection_candidates = []
    target_start = duplex["target"]["interval"]["start"]
    target_end = duplex["target"]["interval"]["end"]
    for g, t in combos:
        model_ids = _model_ids(adapter.load_structures()[g["pdb_id"]])
        if g["model_id"] not in model_ids:
            raise DataIntegrityError(f"Projection mapping references unknown model_id {g['model_id']} in {g['pdb_id']}")
        model_index = model_ids.index(g["model_id"])
        for p in t["positions"]:
            p["interval_local_position"] = p["original_position"] - target_start + 1 if target_start <= p["original_position"] <= target_end else None
        side_positions.extend(g["positions"]); side_positions.extend(t["positions"])
        all_pos = {("guide", p["original_position"]): p for p in g["positions"]}
        all_pos.update({("target", p["original_position"]): p for p in t["positions"]})
        used_guide = {col["guide_position_5_to_3"] for col in candidate["alignment_columns"] if col.get("guide_position_5_to_3") is not None}
        used_target = {col["target_position_5_to_3"] for col in candidate["alignment_columns"] if col.get("target_position_5_to_3") is not None}
        relevant_positions = [p for p in g["positions"] if p["original_position"] in used_guide] + [p for p in t["positions"] if p["original_position"] in used_target]
        columns = []
        selected_identities = []
        for col in candidate["alignment_columns"]:
            gp = col.get("guide_position_5_to_3"); tp = col.get("target_position_5_to_3")
            gr = all_pos.get(("guide", gp)) if gp is not None else None
            tr = all_pos.get(("target", tp)) if tp is not None else None
            gids = gr.get("physical_residue_identity") if gr else None
            tids = tr.get("physical_residue_identity") if tr else None
            columns.append({
                "alignment_column": col["alignment_column"], "operation": col["operation"], "pair_relation": col["pair_relation"], "base_certainty": col["base_certainty"],
                "guide_projection_ref": gr["projection_position_id"] if gr else None, "target_projection_ref": tr["projection_position_id"] if tr else None,
                "guide_physical_residue": gids, "target_physical_residue": tids,
                "reference_sequence_concordance": {"guide": gr["reference_sequence_concordance"] if gr else "unpaired", "target": tr["reference_sequence_concordance"] if tr else "unpaired"},
                "selection_availability": {"guide": bool(gids and gids["coordinate_status"] == "observed"), "target": bool(tids and tids["coordinate_status"] == "observed")},
                "molstar_selections": [],
                "structural_claim_scope": "sequence_reference_position_projection_only",
            })
        candidates_status = [g["mapping_status"], t["mapping_status"]]
        any_ambiguous = any(s == "ambiguous" for s in candidates_status) or len(guide_cands) > 1 or len(target_cands) > 1 or any(p["mapping_status"] == "ambiguous" for p in relevant_positions)
        mapped_count = sum(bool(p["physical_residue_identity"]) for p in relevant_positions)
        missing_count = len(relevant_positions) - mapped_count
        unresolved = bool(relevant_positions) and mapped_count == 0 or any(s == "unresolved" for s in candidates_status) and mapped_count == 0
        partial = g["mapping_status"] == "partial" or t["mapping_status"] == "partial" or (mapped_count > 0 and missing_count > 0) or any(p["mapping_status"] == "partial" for p in relevant_positions)
        observed_count = sum(bool(p["physical_residue_identity"] and p["coordinate_status"] == "observed") for p in relevant_positions)
        if any_ambiguous: status, selection_status = "ambiguous", "blocked_ambiguous"
        elif unresolved: status, selection_status = "unresolved", "blocked_unresolved"
        elif partial:
            status = "projected_partial"
            selection_status = "user_preview_only" if request.get("preview_partial") and observed_count else "not_requested" if not request.get("preview_partial") else "no_coordinate"
        elif observed_count == 0: status, selection_status = "projected_unique_no_coordinate", "no_coordinate"
        else: status, selection_status = "projected_unique", "available"
        if selection_status in {"available", "user_preview_only"}:
            for p in g["positions"] + t["positions"]:
                ident = p.get("physical_residue_identity")
                if ident and ident["coordinate_status"] == "observed" and ident not in selected_identities:
                    selected_identities.append(ident)
            for projected_column in columns:
                pair = [projected_column.get("guide_physical_residue"), projected_column.get("target_physical_residue")]
                projected_column["molstar_selections"] = [dict(identity, model_index=model_index, coordinate_presence=True) for identity in pair if identity and identity.get("coordinate_status") == "observed"]
        labels = {x for x in (g.get("label_asym_ids", []) + t.get("label_asym_ids", []))}
        topology = "multiple_physical_chain_blocks" if len(labels) > 2 or (g.get("physical_topology") == "multiple_physical_chain_blocks") or (t.get("physical_topology") == "multiple_physical_chain_blocks") else "single_physical_chain"
        pid, model_id = g["pdb_id"], g["model_id"]
        proj_id = _hash([duplex["analysis_id"], candidate["candidate_id"], g["candidate_id"], t["candidate_id"], pid, model_id])[:32]
        projection_candidates.append({
            "projection_candidate_id": proj_id, "guide_mapping_candidate_id": g["candidate_id"], "target_mapping_candidate_id": t["candidate_id"],
            "projection_status": status, "selection_status": selection_status, "physical_topology": topology,
            "pdb_id": pid, "model_id": model_id,
            "guide_position_refs": [p["projection_position_id"] for p in g["positions"]], "target_position_refs": [p["projection_position_id"] for p in t["positions"]],
            "alignment_columns": columns,
            "molstar_selections": [dict(x, model_index=model_index, coordinate_presence=True) for x in selected_identities],
            "highlight_ranges": [],
            "unresolved": ([{"side": side, "position": p["original_position"], "mapping_status": p["mapping_status"]} for side, cand, used in (("guide", g, used_guide), ("target", t, used_target)) for p in cand["positions"] if p["original_position"] in used and p["mapping_status"] in {"unresolved", "no_sequence_match", "ambiguous"}]),
        })
    first = projection_candidates[0] if len(projection_candidates) == 1 else None
    all_labels = {p["physical_residue_identity"]["label_asym_id"] for p in side_positions if p.get("physical_residue_identity")}
    outer_status = first["projection_status"] if first else "ambiguous"
    outer_selection = first["selection_status"] if first else "blocked_ambiguous"
    structures = adapter.load_structures()
    source_hashes = {name: digest for name, digest in adapter.provenance["source_files"].items() if name in {
        "data/manifests/chain_role_manifest.json", "data/manifests/experimental_oligo_manifest.json",
        "data/manifests/oligo_molecule_type_evidence.v1.json", "data/reports/residue_coordinate_inventory.csv",
        "data/reports/oligo_pdb_alignment.csv", f"data/structures/{gm['pdb_id']}.metadata.json", f"data/structures/{gm['pdb_id']}.cif",
    }}
    source_hashes["projection_pdb_cif_sha256"] = structures[gm["pdb_id"]].file_hash
    provenance = {"guide": {"source": gm["source"], "source_sequence_status": guide_cands[0]["source_sequence_status"], "source_completeness": guide_cands[0].get("source_completeness"), "role_evidence_status": guide_cands[0].get("role_evidence_status", "not_assessed"), "candidate_ids": [x["candidate_id"] for x in guide_cands]}, "target": {"source": tm["source"], "source_sequence_status": target_cands[0]["source_sequence_status"], "source_completeness": target_cands[0].get("source_completeness"), "role_evidence_status": target_cands[0].get("role_evidence_status", "not_assessed"), "candidate_ids": [x["candidate_id"] for x in target_cands]}, "adapter": adapter.provenance}
    warnings = ["投影仅表示输入 Duplex 位置与 PDB deposited polymer/实验来源 crosswalk 的序列位置对应；不证明输入核酸存在于该实验结构。", "Mismatch 与 putative bulge 属于序列分析结果，不构成结构观察。", "PAM 未分析，PAM-relative 编号保持 null。"]
    if request.get("preview_partial"):
        warnings.append("当前显示的是算法候选位置，尚未获得实验来源核验，不代表已确认的生物学映射。")
    return {
        "projection_schema_version": "1.0", "request_id": request["request_id"], "projection_id": _hash([request["request_id"], duplex["analysis_id"], request["candidate_id"], [x["projection_candidate_id"] for x in projection_candidates]])[:32],
        "duplex_analysis_id": duplex["analysis_id"], "duplex_candidate_id": candidate["candidate_id"], "projection_status": outer_status, "selection_status": outer_selection,
        "physical_topology": (first["physical_topology"] if first else "not_assessed"), "pdb_id": gm["pdb_id"], "model_id": first["model_id"] if first else None,
        "mapping_provenance": provenance, "mapping_candidates": {"guide": guide_cands, "target": target_cands}, "projection_candidates": projection_candidates,
        "side_positions": side_positions, "alignment_columns": first["alignment_columns"] if first else [], "molstar_selections": first["molstar_selections"] if first else [], "highlight_ranges": [],
        "warnings": warnings, "unresolved": [u for c in projection_candidates for u in c["unresolved"]], "source_hashes": source_hashes,
    }

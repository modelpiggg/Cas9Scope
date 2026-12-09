from __future__ import annotations

from pathlib import Path
import json
import re

import pytest

from backend.main import _projection_payload_result
from backend.schemas import GuideTargetProjectionRequest, GuideTargetProjectionResponse, ProjectionError
from cas9scope_mapping.adapter import DataAdapter
from cas9scope_mapping.duplex import analyze_duplex
from cas9scope_mapping.projection import project_guide_target

ROOT = Path(__file__).resolve().parents[1]


def _snapshot(guide: str, target: str, start: int = 1, end: int | None = None):
    end = len(target) if end is None else end
    return {
        "duplex_schema_version": "1.0", "request_id": "projection-test-duplex",
        "guide": {"sequence_raw": guide, "molecule_type": "RNA", "orientation": "5_to_3", "source": "user_supplied", "completeness": "complete"},
        "target": {"sequence_raw": target, "molecule_type": "DNA", "orientation": "5_to_3", "strand_role": "TS", "source": "user_supplied", "completeness": "unknown", "interval": {"start": start, "end": end, "coordinate_system": "target_ts_5_to_3_1_based_inclusive"}},
        "scoring_profile_id": "guide_target_global", "scoring_profile_version": "1.0.0", "max_optimal_tracebacks": 10000,
    }


def _projection_request(adapter: DataAdapter, pdb_id: str, guide: str, target: str, guide_source: dict, target_source: dict, start: int = 1, end: int | None = None, preview_partial: bool = False):
    snapshot = _snapshot(guide, target, start, end)
    duplex = analyze_duplex(snapshot)
    return {
        "projection_schema_version": "1.0", "request_id": f"projection-{pdb_id}",
        "duplex_request_snapshot": snapshot, "expected_analysis_id": duplex["analysis_id"],
        "candidate_id": duplex["candidates"][0]["candidate_id"],
        "guide_mapping": {"source": "pdb_deposited", "pdb_id": pdb_id, "label_asym_id": guide_source["label_asym_id"], "alignment_method": "exact", "allow_reverse_complement": False},
        "target_mapping": target_source, "preview_partial": preview_partial,
    }


@pytest.fixture(scope="module")
def adapter():
    return DataAdapter(ROOT)


def test_all_four_deposited_structures_project_independent_sides(adapter):
    for pdb_id in ("7S4U", "7S4V", "7S4X", "5F9R"):
        structure = adapter.load_structures()[pdb_id]
        guide_chain = next(c for c in structure.chains if c.biological_role == "gRNA")
        target_chain = next(c for c in structure.chains if c.biological_role == "TS")
        request = _projection_request(adapter, pdb_id, guide_chain.sequence_5_to_3, target_chain.sequence_5_to_3,
            {"label_asym_id": guide_chain.label_asym_id},
            {"source": "pdb_deposited", "pdb_id": pdb_id, "label_asym_id": target_chain.label_asym_id, "alignment_method": "exact", "allow_reverse_complement": False})
        result = project_guide_target(adapter, request)
        checked = GuideTargetProjectionResponse.model_validate(result)
        assert checked.pdb_id == pdb_id
        assert checked.duplex_analysis_id == request["expected_analysis_id"]
        assert len(checked.alignment_columns) == len(result["projection_candidates"][0]["alignment_columns"])
        assert all(identity.coordinate_status == "observed" for identity in checked.molstar_selections)
        for column in checked.alignment_columns:
            for identity in (column.guide_physical_residue, column.target_physical_residue):
                if identity:
                    assert identity.pdb_id == pdb_id
                    assert identity.label_asym_id and identity.label_seq_id
                    assert identity.auth_asym_id is not None


def test_7s4u_unobserved_residues_remain_mapped_without_selection(adapter):
    structure = adapter.load_structures()["7S4U"]
    guide = next(c for c in structure.chains if c.biological_role == "gRNA")
    target = next(c for c in structure.chains if c.biological_role == "TS")
    request = _projection_request(adapter, "7S4U", guide.sequence_5_to_3, target.sequence_5_to_3,
        {"label_asym_id": guide.label_asym_id}, {"source": "pdb_deposited", "pdb_id": "7S4U", "label_asym_id": target.label_asym_id, "alignment_method": "exact", "allow_reverse_complement": False})
    result = project_guide_target(adapter, request)
    target_rows = [p for p in result["side_positions"] if p["side"] == "target"]
    missing = [p for p in target_rows if p["coordinate_status"] == "unobserved"]
    assert len(missing) == 4
    assert all(p["physical_residue_identity"] is not None for p in missing)
    assert all(p["physical_residue_identity"] not in result["molstar_selections"] for p in missing)


def test_7s4v_experimental_crosswalk_keeps_unconfirmed_guide_region_unmapped(adapter):
    structure = adapter.load_structures()["7S4V"]
    guide_chain = next(c for c in structure.chains if c.biological_role == "gRNA")
    oligo = next(o for o in adapter.load_oligos() if o.oligo_id == "Bravo2022_12-14MM_TS")
    snapshot = _snapshot(guide_chain.sequence_5_to_3, oligo.normalized_sequence, 1, len(oligo.normalized_sequence))
    duplex = analyze_duplex(snapshot)
    request = {
        "projection_schema_version": "1.0", "request_id": "projection-7S4V-experimental-ts",
        "duplex_request_snapshot": snapshot, "expected_analysis_id": duplex["analysis_id"],
        "candidate_id": duplex["candidates"][0]["candidate_id"],
        "guide_mapping": {"source": "pdb_deposited", "pdb_id": "7S4V", "label_asym_id": guide_chain.label_asym_id, "alignment_method": "exact", "allow_reverse_complement": False},
        "target_mapping": {"source": "experimental_oligo", "pdb_id": "7S4V", "oligo_id": oligo.oligo_id, "alignment_method": "semi_global", "allow_reverse_complement": True},
        "preview_partial": True,
    }
    result = project_guide_target(adapter, request)
    rows = {row["original_position"]: row for row in result["side_positions"] if row["side"] == "target"}
    # The published 55-nt TS only crosswalks oligo positions 17–42 to label C 8–33.
    assert all(rows[pos]["mapping_status"] == "unresolved" for pos in range(1, 17))
    assert all(rows[pos]["physical_residue_identity"] is None for pos in range(1, 17))
    assert (rows[17]["physical_residue_identity"]["label_asym_id"], rows[17]["physical_residue_identity"]["label_seq_id"]) == ("C", "8")
    assert (rows[42]["physical_residue_identity"]["label_asym_id"], rows[42]["physical_residue_identity"]["label_seq_id"]) == ("C", "33")
    assert result["projection_candidates"][0]["projection_status"] == "projected_partial"
    assert result["projection_candidates"][0]["selection_status"] == "user_preview_only"


def test_7s4x_experimental_ts_crosswalk_keeps_c_and_d_as_separate_blocks(adapter):
    structure = adapter.load_structures()["7S4X"]
    guide = next(c for c in structure.chains if c.biological_role == "gRNA")
    oligo = next(o for o in adapter.load_oligos() if o.oligo_id == "Bravo2022_18-20MM_TS")
    request = _projection_request(adapter, "7S4X", guide.sequence_5_to_3, oligo.normalized_sequence,
        {"label_asym_id": guide.label_asym_id},
        {"source": "experimental_oligo", "pdb_id": "7S4X", "oligo_id": oligo.oligo_id, "alignment_method": "semi_global", "allow_reverse_complement": True},
        7, 42, True)
    result = project_guide_target(adapter, request)
    assert result["physical_topology"] == "multiple_physical_chain_blocks"
    target_rows = {p["original_position"]: p for p in result["side_positions"] if p["side"] == "target"}
    assert (target_rows[7]["physical_residue_identity"]["label_asym_id"], target_rows[7]["physical_residue_identity"]["auth_asym_id"], target_rows[7]["physical_residue_identity"]["label_seq_id"]) == ("C", "C", "1")
    assert (target_rows[22]["physical_residue_identity"]["label_asym_id"], target_rows[22]["physical_residue_identity"]["label_seq_id"]) == ("C", "16")
    assert (target_rows[23]["physical_residue_identity"]["label_asym_id"], target_rows[23]["physical_residue_identity"]["auth_asym_id"], target_rows[23]["physical_residue_identity"]["label_seq_id"]) == ("D", "c", "1")
    assert (target_rows[42]["physical_residue_identity"]["label_asym_id"], target_rows[42]["physical_residue_identity"]["label_seq_id"]) == ("D", "20")
    assert len({target_rows[p]["mapping_block_id"] for p in (7, 22, 23, 42)}) == 2
    assert target_rows[22]["physical_residue_identity"]["label_seq_id"] != target_rows[23]["physical_residue_identity"]["label_seq_id"]
    assert result["projection_candidates"][0]["selection_status"] == "user_preview_only"
    assert "不代表已确认" in " ".join(result["warnings"])


def test_5f9r_gtp_identity_and_117_118_coordinate_absence_are_preserved(adapter):
    structure = adapter.load_structures()["5F9R"]
    guide = next(c for c in structure.chains if c.biological_role == "gRNA")
    target = next(c for c in structure.chains if c.biological_role == "TS")
    request = _projection_request(adapter, "5F9R", guide.sequence_5_to_3, target.sequence_5_to_3,
        {"label_asym_id": guide.label_asym_id}, {"source": "pdb_deposited", "pdb_id": "5F9R", "label_asym_id": target.label_asym_id, "alignment_method": "exact", "allow_reverse_complement": False})
    result = project_guide_target(adapter, request)
    guide_rows = {p["original_position"]: p for p in result["side_positions"] if p["side"] == "guide"}
    assert guide_rows[1]["physical_residue_identity"]["component_id"] == "GTP"
    assert guide_rows[1]["physical_residue_identity"]["component_kind"] == "special_component"
    assert guide_rows[1]["coordinate_status"] == "observed"
    for position in (117, 118):
        assert guide_rows[position]["physical_residue_identity"] is not None
        assert guide_rows[position]["coordinate_status"] == "unobserved"
        assert guide_rows[position]["physical_residue_identity"] not in result["molstar_selections"]


def test_projection_rejects_duplex_analysis_id_mismatch(adapter):
    structure = adapter.load_structures()["7S4U"]
    guide = next(c for c in structure.chains if c.biological_role == "gRNA")
    target = next(c for c in structure.chains if c.biological_role == "TS")
    request = _projection_request(adapter, "7S4U", guide.sequence_5_to_3, target.sequence_5_to_3,
        {"label_asym_id": guide.label_asym_id}, {"source": "pdb_deposited", "pdb_id": "7S4U", "label_asym_id": target.label_asym_id, "alignment_method": "exact", "allow_reverse_complement": False})
    request["expected_analysis_id"] = "tampered"
    with pytest.raises(ValueError, match="analysis_id"):
        project_guide_target(adapter, request)


def test_projection_endpoint_has_independent_versioned_error_contract():
    status, payload = _projection_payload_result({"projection_schema_version": "9.9", "request_id": "bad-version"})
    assert status == 422, payload
    assert payload["projection_schema_version"] == "1.0"
    assert payload["error_code"] == "unsupported_version"
    bad_interval = {
        "projection_schema_version": "1.0", "request_id": "bad-interval",
        "duplex_request_snapshot": _snapshot("AUGC", "ACGT"), "expected_analysis_id": "x", "candidate_id": "x",
        "guide_mapping": {"source": "user_supplied", "pdb_id": "7S4U"},
        "target_mapping": {"source": "user_supplied", "pdb_id": "7S4U"},
    }
    bad_interval["duplex_request_snapshot"]["target"]["interval"]["start"] = True
    status, payload = _projection_payload_result(bad_interval)
    assert status == 422
    assert payload["error_code"] == "invalid_input"


def test_projection_json_schemas_match_pydantic_and_typescript_contract():
    from backend.schemas import ProjectionError
    root = ROOT / "schemas"
    pairs = [
        ("projection-request-v1.0.schema.json", GuideTargetProjectionRequest),
        ("projection-response-v1.0.schema.json", GuideTargetProjectionResponse),
        ("projection-error-v1.0.schema.json", ProjectionError),
    ]
    for filename, model in pairs:
        saved = json.loads((root / filename).read_text(encoding="utf-8"))
        expected = model.model_json_schema()
        expected["$schema"] = "https://json-schema.org/draft/2020-12/schema"
        assert saved == expected
    schema = json.loads((root / "projection-response-v1.0.schema.json").read_text(encoding="utf-8"))
    ts = (ROOT / "frontend/src/workbench/projectionApi.ts").read_text(encoding="utf-8")
    def walk(node):
        if isinstance(node, dict):
            for key, value in node.get("properties", {}).items():
                assert re.search(rf"\b{re.escape(key)}\??\s*:", ts), f"TypeScript Projection type omits {key}"
                walk(value)
            if isinstance(node.get("items"), dict): walk(node["items"])
            for branch in node.get("anyOf", []): walk(branch)
            for definition in node.get("$defs", {}).values(): walk(definition)
            if "$ref" in node:
                walk(schema.get("$defs", {}).get(node["$ref"].rsplit("/", 1)[-1], {}))
    walk(schema)


def test_projection_hypothesis_budget_256_and_257_is_atomic(adapter, monkeypatch):
    import cas9scope_mapping.projection as projection_module
    structure = adapter.load_structures()["7S4U"]
    guide = next(c for c in structure.chains if c.biological_role == "gRNA")
    target = next(c for c in structure.chains if c.biological_role == "TS")
    base = _projection_request(adapter, "7S4U", "A", "T", {"label_asym_id": guide.label_asym_id},
        {"source": "user_supplied", "pdb_id": "7S4U", "label_asym_id": target.label_asym_id, "alignment_method": "exact", "allow_reverse_complement": False})

    def make_candidates(side_count):
        def fake(_adapter, side, _sequence, _molecule_type, mapping, _role):
            return [{"candidate_id": f"{side}-{index}", "mapping_status": "exact_unique", "pdb_id": "7S4U", "model_id": "1", "label_asym_ids": [mapping.get("label_asym_id") or "C"], "positions": [], "source": "user_supplied", "source_sequence_status": "not_assessed"} for index in range(side_count[0 if side == "guide" else 1])]
        return fake

    monkeypatch.setattr(projection_module, "_side_candidates", make_candidates((16, 16)))
    accepted = project_guide_target(adapter, base)
    assert len(accepted["projection_candidates"]) == 256
    monkeypatch.setattr(projection_module, "_side_candidates", make_candidates((257, 1)))
    with pytest.raises(projection_module.ProjectionOverflow) as overflow:
        project_guide_target(adapter, base)
    assert overflow.value.count == 257
    assert overflow.value.count_lower_bound == 257
    assert overflow.value.count_exact == 257


def test_ambiguous_projection_hypotheses_have_no_implicit_primary_candidate(adapter, monkeypatch):
    import cas9scope_mapping.projection as projection_module
    structure = adapter.load_structures()["7S4U"]
    guide = next(c for c in structure.chains if c.biological_role == "gRNA")
    target = next(c for c in structure.chains if c.biological_role == "TS")
    request = _projection_request(adapter, "7S4U", guide.sequence_5_to_3, target.sequence_5_to_3,
        {"label_asym_id": guide.label_asym_id}, {"source": "pdb_deposited", "pdb_id": "7S4U", "label_asym_id": target.label_asym_id, "alignment_method": "exact", "allow_reverse_complement": False})

    def fake(_adapter, side, sequence, _molecule_type, mapping, _role):
        values = []
        for index in range(2 if side == "guide" else 1):
            positions = []
            for position, base in enumerate(sequence, 1):
                positions.append({"projection_position_id": f"{side}-{index}-{position}", "side": side, "original_position": position,
                    "interval_local_position": None, "raw_base": base, "normalized_base": base, "source": "user_supplied",
                    "source_sequence_status": "not_assessed", "mapping_candidate_id": f"{side}-{index}", "mapping_method": "semi_global",
                    "mapping_orientation": "forward_5_to_3", "mapping_block_id": f"block-{index}", "mapping_status": "exact_unique",
                    "coordinate_status": "not_assessed", "physical_residue_identity": None, "reference_base": None,
                    "reference_sequence_concordance": "not_assessed"})
            values.append({"candidate_id": f"{side}-{index}", "mapping_status": "exact_unique", "pdb_id": "7S4U", "model_id": "1",
                "label_asym_ids": [mapping.get("label_asym_id") or "B"], "positions": positions, "source": "user_supplied", "source_sequence_status": "not_assessed"})
        return values

    monkeypatch.setattr(projection_module, "_side_candidates", fake)
    result = project_guide_target(adapter, request)
    checked = GuideTargetProjectionResponse.model_validate(result)
    assert checked.projection_status == "ambiguous"
    assert checked.selection_status == "blocked_ambiguous"
    assert checked.alignment_columns == []
    assert checked.molstar_selections == []
    assert checked.model_id is None
    assert len(checked.projection_candidates) == 2


def test_projection_overflow_api_reports_exact_count_without_partial_result(adapter, monkeypatch):
    import cas9scope_mapping.projection as projection_module
    structure = adapter.load_structures()["7S4U"]
    guide_chain = next(c for c in structure.chains if c.biological_role == "gRNA")
    target_chain = next(c for c in structure.chains if c.biological_role == "TS")
    from backend.schemas import GuideTargetDuplexRequest
    snapshot = _snapshot("AUGC", "ACGT")
    snapshot = GuideTargetDuplexRequest.model_validate(snapshot).model_dump(mode="json")
    duplex = analyze_duplex(snapshot)
    body = {
        "projection_schema_version": "1.0", "request_id": "overflow-api",
        "duplex_request_snapshot": snapshot, "expected_analysis_id": duplex["analysis_id"],
        "candidate_id": duplex["candidates"][0]["candidate_id"],
        "guide_mapping": {"source": "user_supplied", "pdb_id": "7S4U", "label_asym_id": guide_chain.label_asym_id},
        "target_mapping": {"source": "user_supplied", "pdb_id": "7S4U", "label_asym_id": target_chain.label_asym_id},
    }

    def fake(_adapter, side, _sequence, _molecule_type, mapping, _role):
        count = 257 if side == "guide" else 1
        return [{"candidate_id": f"{side}-{i}", "mapping_status": "exact_unique", "pdb_id": "7S4U", "model_id": "1",
                 "label_asym_ids": [mapping.get("label_asym_id") or "B"], "positions": [], "source": "user_supplied",
                 "source_sequence_status": "not_assessed"} for i in range(count)]

    monkeypatch.setattr(projection_module, "_side_candidates", fake)
    status, payload = _projection_payload_result(body)
    assert status == 422, payload
    assert payload["error_code"] == "candidate_limit_exceeded"
    assert payload["details"]["candidate_count_lower_bound"] == 257
    assert payload["details"]["candidate_count_exact"] == 257
    assert payload["details"]["returned_candidates_complete"] is False
    assert "projection_candidates" not in payload
    assert "molstar_selections" not in payload

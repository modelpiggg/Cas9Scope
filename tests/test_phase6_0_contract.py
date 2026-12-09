import json
import unittest
from pathlib import Path
from unittest.mock import patch

from pydantic import ValidationError

from backend.main import AnalysisRequest, app, _mapping_from_sequence_v11
from backend.schemas import ApiError, AnalysisResponse
from cas9scope_mapping.adapter import DataAdapter, DataIntegrityError, sha256
from cas9scope_mapping.alignment import AlignmentEnumerationLimit
from cas9scope_mapping.mapper import map_experimental_oligo
from tests.asgi_client import SyncASGIClient

ROOT = Path(__file__).resolve().parents[1]


class Phase60ContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.adapter = DataAdapter(ROOT)
        cls.structures = cls.adapter.load_structures()
        cls.oligos = {o.oligo_id: o for o in cls.adapter.load_oligos()}
        cls.client = SyncASGIClient(app)

    def test_four_structures_and_cif_hashes_match_source_metadata(self):
        self.assertEqual(set(self.structures), {"7S4U", "7S4V", "7S4X", "5F9R"})
        for pdb_id, structure in self.structures.items():
            self.assertEqual(structure.file_hash, sha256(ROOT / "data" / "structures" / f"{pdb_id}.cif"))
            self.assertEqual(len(structure.chains), 5 if pdb_id == "7S4X" else 4)
            for chain in structure.chains:
                self.assertEqual(len(chain.sequence_normalized), chain.sequence_length)
                self.assertEqual(len(chain.residues), chain.sequence_length)
                self.assertIsNotNone(chain.label_asym_id)
                self.assertIsNotNone(chain.auth_asym_id)
                self.assertIsNotNone(chain.entity_id)

    def test_raw_normalized_and_orientation_are_separate(self):
        oligo = self.oligos["Bravo2022_on_target_TS"]
        self.assertIn("/6-FAM/", oligo.raw_sequence)
        self.assertNotEqual(oligo.raw_sequence, oligo.normalized_sequence)
        self.assertIn("remove_leading_modification_label:6-FAM", oligo.normalization_steps)
        chain = next(c for c in self.structures["7S4U"].chains if c.label_asym_id == "B")
        self.assertEqual(chain.sequence_raw, chain.sequence_normalized)
        self.assertEqual(chain.sequence_5_to_3, chain.sequence_normalized)
        self.assertEqual(chain.sequence_orientation["status"], "declared_in_chain_manifest")
        protein = next(c for c in self.structures["7S4U"].chains if c.polymer_type == "protein")
        self.assertIsNone(protein.sequence_5_to_3)
        self.assertEqual(protein.sequence_orientation["standard_direction"], "unknown")

    def test_manifest_completeness_is_not_inferred_and_guide_stays_partial(self):
        self.assertTrue(all(o.completeness == "unknown" for oid, o in self.oligos.items() if oid != "Bravo2022_sgRNA_construct"))
        guide = self.oligos["Bravo2022_sgRNA_construct"]
        self.assertEqual(guide.completeness, "partial")
        self.assertEqual(guide.verification_status, "partial_source_sequence_only")

    def test_5f9r_has_no_fabricated_experimental_oligo(self):
        self.assertFalse(any("5F9R" in o.oligo_id or "Jiang" in o.oligo_id for o in self.oligos.values()))
        result = _mapping_from_sequence_v11(AnalysisRequest(
            pdb_id="5F9R", sequence_raw="GGCGCAUAAAGA", molecule_type="RNA", role="gRNA",
            label_asym_id="B", reverse_complement=False, alignment_method="exact",
            sequence_source="custom",
        ))
        self.assertEqual(result["sequence_source"], "custom")
        self.assertEqual(result["candidates"][0]["reference"]["sequence_source"], "PDB_deposited_polymer")

    def test_7s4x_physical_chains_and_5f9r_gtp_identity_are_preserved(self):
        ts = [c for c in self.structures["7S4X"].chains if c.biological_role == "TS"]
        self.assertEqual({(c.label_asym_id, c.auth_asym_id) for c in ts}, {("C", "C"), ("D", "c")})
        self.assertNotEqual(ts[0].label_asym_id, ts[1].label_asym_id)
        rna = next(c for c in self.structures["5F9R"].chains if c.label_asym_id == "B")
        gtp = next(r for r in rna.residues if r.label_seq_id == "1")
        self.assertEqual((gtp.component_id, gtp.chemical_component_class, gtp.coordinate_status), ("GTP", "special_chemical_component", "special_component"))
        self.assertTrue(gtp.coordinate_presence)
        self.assertEqual([r.coordinate_status for r in rna.residues[-2:]], ["unobserved", "unobserved"])

    def test_request_aliases_contract_fields_and_reject_unrecognized_parameters(self):
        legacy = AnalysisRequest(pdb_id="7S4U", sequence="ACGT", molecule_type="DNA", direction="5_to_3", method="exact")
        self.assertEqual((legacy.sequence_raw, legacy.sequence_orientation, legacy.alignment_method), ("ACGT", "5_to_3", "exact"))
        with self.assertRaises(ValidationError):
            AnalysisRequest(pdb_id="7S4U", sequence_raw="ACGT", molecule_type="DNA", ignored_parameter=True)
        with self.assertRaises(ValidationError):
            AnalysisRequest(pdb_id="7S4U", sequence_raw="ACGT", molecule_type="DNA", sequence_source="experimental_oligo")

    def test_response_has_versioned_contract_and_full_physical_identity(self):
        chain = next(c for c in self.structures["7S4U"].chains if c.label_asym_id == "C")
        request = AnalysisRequest(pdb_id="7S4U", sequence_raw=chain.sequence_5_to_3, molecule_type="DNA", role="TS", label_asym_id="C", reverse_complement=False, alignment_method="exact")
        result = _mapping_from_sequence_v11(request)
        parsed = AnalysisResponse.model_validate(result)
        self.assertEqual(parsed.schema_version, "1.1")
        self.assertEqual(parsed.request_id, request.request_id)
        self.assertEqual(parsed.sequence_source, "custom")
        self.assertTrue(parsed.alignment_columns)
        self.assertTrue(parsed.position_mappings)
        self.assertTrue(parsed.molstar_selections)
        identity = parsed.physical_residue_identity[0]
        self.assertEqual((identity.pdb_id, identity.model_id, identity.label_asym_id), ("7S4U", "1", "C"))

    def test_http_api_accepts_and_returns_canonical_v1_1_fields(self):
        response = self.client.post("/api/mappings/sequence", json={
            "request_id":"phase60-http-fixture","sequence_source":"custom","sequence_raw":"ACGT",
            "molecule_type":"DNA","sequence_orientation":"5_to_3","role":"TS","pdb_id":"7S4U",
            "label_asym_id":"C","alignment_method":"exact","reverse_complement":False,
            "pairing_mode":"same_type","experimental_condition":None,"source_reference":None,
        })
        self.assertEqual(response.status_code, 200, response.text)
        body=response.json()
        self.assertEqual((body["schema_version"],body["request_id"],body["sequence_source"]),("1.1","phase60-http-fixture","custom"))
        self.assertIn("alignment_columns",body)
        self.assertIn("position_mappings",body)
        self.assertIn("physical_residue_identity",body)

    def test_http_validation_errors_use_machine_and_chinese_fields_without_echoing_sequence(self):
        response = self.client.post("/api/mappings/sequence", json={
            "pdb_id":"7S4U","sequence_raw":"ACGX_PRIVATE_SENTINEL","molecule_type":"DNA"
        })
        self.assertEqual(response.status_code, 422)
        body=response.json()
        self.assertEqual(body["error_code"],"invalid_input")
        self.assertTrue(body["message_zh"])
        self.assertNotIn("ACGX_PRIVATE_SENTINEL", response.text)

    def test_versioned_json_schemas_are_parseable_and_cover_contract_fields(self):
        expected={
            "analysis-request-v1.1.schema.json":{"request_id","sequence_source","sequence_raw","molecule_type","sequence_orientation","role","pdb_id","label_asym_id","alignment_method","reverse_complement","pairing_mode","experimental_condition","source_reference"},
            "analysis-response-v1.1.schema.json":{"schema_version","request_id","sequence_raw","normalized_sequence","molecule_type","input_orientation","normalized_orientation","normalization_steps","sequence_source","provenance","alignment_parameters","alignment_candidates","alignment_columns","position_mappings","mapping_status","coordinate_status","physical_residue_identity","molstar_selections","highlight_ranges","warnings","unresolved","confidence_factors"},
            "api-error-v1.1.schema.json":{"schema_version","request_id","error_code","message_zh","details"},
        }
        for filename,fields in expected.items():
            schema=json.loads((ROOT/"schemas"/filename).read_text(encoding="utf-8"))
            self.assertTrue(fields.issubset(set(schema["properties"])),filename)

    def test_experimental_oligo_mapping_is_marked_partial_when_completeness_unknown(self):
        oligo = self.oligos["Bravo2022_12-14MM_TS"]
        request = AnalysisRequest(
            pdb_id="7S4U", sequence_raw=oligo.normalized_sequence, molecule_type="DNA", role="TS",
            sequence_source="experimental_oligo", source_reference={"oligo_id":oligo.oligo_id},
        )
        result = map_experimental_oligo(self.adapter, oligo.oligo_id, "7S4U")
        self.assertEqual(result["mapping_source"], "experimental_oligo")
        self.assertEqual(result["mapping_status"], "partial")
        self.assertEqual(result["oligo"]["completeness"], "unknown")
        self.assertTrue(result["warnings"])
        self.assertTrue(any(p["input_position"] == 3 for segment in result["segments"] for p in segment["positions"]))

    def test_error_schema_and_candidate_limit_are_not_no_match(self):
        for code in ("invalid_input", "unsupported_parameter", "structure_not_found", "chain_not_found", "no_sequence_match", "ambiguous", "candidate_limit_exceeded", "data_integrity_error", "internal_error"):
            model = ApiError(error_code=code, message_zh="核验用错误", details={})
            self.assertEqual(model.error_code, code)
        with patch("backend.main.map_sequence", side_effect=AlignmentEnumerationLimit("10001 optimal alignments exceed limit 10000")):
            response = self.client.post("/api/mappings/sequence", json={"pdb_id":"7S4U","sequence_raw":"ACGT","molecule_type":"DNA"})
        self.assertEqual(response.status_code, 422)
        body = response.json()
        self.assertEqual(body["error_code"], "candidate_limit_exceeded")
        self.assertNotEqual(body["error_code"], "no_sequence_match")

    def test_data_integrity_error_is_a_structured_api_error(self):
        with patch("backend.main.adapter.load_structures", side_effect=DataIntegrityError("fixture hash mismatch")):
            response = self.client.get("/api/structures")
        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.json()["error_code"], "data_integrity_error")

    def test_http_oligo_type_is_taken_from_verified_server_evidence(self):
        oligo = self.oligos["Bravo2022_12-14MM_TS"]
        self.assertEqual((oligo.molecule_type, oligo.molecule_type_status), ("DNA", "verified"))
        response = self.client.post("/api/mappings/sequence", json={
            "request_id":"forged-oligo-type","sequence_source":"experimental_oligo",
            "sequence_raw":oligo.normalized_sequence,"molecule_type":"RNA","sequence_orientation":"5_to_3",
            "role":"TS","pdb_id":"7S4U","alignment_method":"auto","reverse_complement":True,
            "pairing_mode":"same_type","source_reference":{"oligo_id":oligo.oligo_id},
        })
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["error_code"], "invalid_input")
        self.assertIn("服务端核验", response.json()["message_zh"])

    def test_frontend_declares_contract_fields_and_error_codes(self):
        types = (ROOT / "frontend" / "src" / "workbench" / "types.ts").read_text(encoding="utf-8")
        for field in ("request_id", "sequence_source", "sequence_raw", "sequence_orientation", "pairing_mode", "alignment_candidates", "position_mappings", "physical_residue_identity", "molstar_selections", "candidate_limit_exceeded"):
            self.assertIn(field, types)


if __name__ == "__main__":
    unittest.main()

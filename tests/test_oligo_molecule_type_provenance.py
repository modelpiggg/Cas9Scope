import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.main import app
from cas9scope_mapping.adapter import DataAdapter
from tests.asgi_client import SyncASGIClient

ROOT = Path(__file__).resolve().parents[1]


class OligoMoleculeTypeProvenanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.adapter = DataAdapter(ROOT)
        cls.oligos = {o.oligo_id: o for o in cls.adapter.load_oligos()}
        cls.client = SyncASGIClient(app)

    def test_all_twelve_bravo_ts_nts_are_primary_table_cross_referenced_as_dna(self):
        dna = [o for o in self.oligos.values() if o.oligo_id != "Bravo2022_sgRNA_construct"]
        self.assertEqual(len(dna), 12)
        for oligo in dna:
            with self.subTest(oligo=oligo.oligo_id):
                self.assertEqual((oligo.molecule_type, oligo.molecule_type_status), ("DNA", "verified"))
                evidence = oligo.molecule_type_evidence
                self.assertEqual(evidence["evidence_source_id"], "bravo_2022_methods_and_ed_table_1")
                self.assertEqual(evidence["source_row"], f"{oligo.condition} {oligo.strand_role}")
                self.assertIn("Methods > Nucleic acid preparation", evidence["evidence_location"])

    def test_paper_sequence_crosswalk_preserves_the_15_17_nts_discrepancy(self):
        oligo = self.oligos["Bravo2022_15-17MM_NTS"]
        evidence = oligo.molecule_type_evidence
        self.assertEqual(oligo.molecule_type, "DNA")
        self.assertEqual(evidence["sequence_match_status"], "mismatch")
        self.assertEqual(len(evidence["source_sequence_as_printed"].replace(" ", "")), 59)
        self.assertEqual(oligo.sequence_length, 62)
        self.assertTrue(any("逐字对应待复核" in note for note in oligo.notes))

    def test_sgrna_type_is_rna_partial_spacer_is_preserved_and_scaffold_is_not_added(self):
        guide = self.oligos["Bravo2022_sgRNA_construct"]
        self.assertEqual((guide.molecule_type, guide.molecule_type_status), ("RNA", "verified"))
        self.assertEqual(guide.completeness, "partial")
        self.assertEqual(guide.normalized_sequence, "GACGCAUAAAGUAGACGC")
        self.assertIsNone(json.loads((ROOT / "data/manifests/experimental_oligo_manifest.json").read_text(encoding="utf-8"))["guide_construct"]["full_sequence"])
        self.assertEqual(guide.molecule_type_evidence["sequence_match_status"], "mismatch")
        self.assertIn("20 nt spacer", guide.molecule_type_evidence["sequence_discrepancy_note"])

    def test_missing_or_unverified_evidence_stays_null_without_role_or_base_guess(self):
        with tempfile.TemporaryDirectory() as tmp:
            temp_root = Path(tmp)
            target = temp_root / "data" / "manifests"
            target.mkdir(parents=True)
            shutil.copy(ROOT / "data/manifests/experimental_oligo_manifest.json", target)
            evidence_path = target / "oligo_molecule_type_evidence.v1.json"
            evidence = json.loads((ROOT / "data/manifests/oligo_molecule_type_evidence.v1.json").read_text(encoding="utf-8"))
            evidence["records"] = [r for r in evidence["records"] if r["oligo_id"] != "Bravo2022_on_target_TS"]
            guide = next(r for r in evidence["records"] if r["oligo_id"] == "Bravo2022_sgRNA_construct")
            guide["verification_status"] = "unresolved"
            guide["molecule_type"] = None
            evidence_path.write_text(json.dumps(evidence), encoding="utf-8")
            adapted = {o.oligo_id: o for o in DataAdapter(temp_root).load_oligos()}
            self.assertIsNone(adapted["Bravo2022_on_target_TS"].molecule_type)
            self.assertEqual(adapted["Bravo2022_on_target_TS"].molecule_type_status, "unknown")
            self.assertIsNone(adapted["Bravo2022_sgRNA_construct"].molecule_type)

    def test_api_rejects_oligo_without_server_evidence_even_if_client_claims_dna(self):
        with tempfile.TemporaryDirectory() as tmp:
            temp_root = Path(tmp)
            target = temp_root / "data" / "manifests"
            target.mkdir(parents=True)
            shutil.copy(ROOT / "data/manifests/experimental_oligo_manifest.json", target)
            evidence_path = target / "oligo_molecule_type_evidence.v1.json"
            evidence = json.loads((ROOT / "data/manifests/oligo_molecule_type_evidence.v1.json").read_text(encoding="utf-8"))
            evidence["records"] = [r for r in evidence["records"] if r["oligo_id"] != "Bravo2022_on_target_TS"]
            evidence_path.write_text(json.dumps(evidence), encoding="utf-8")
            temporary_adapter = DataAdapter(temp_root)
            request = {
                "sequence_source": "experimental_oligo", "sequence_raw": self.oligos["Bravo2022_on_target_TS"].normalized_sequence,
                "molecule_type": "DNA", "sequence_orientation": "5_to_3", "role": "TS", "pdb_id": "7S4U",
                "alignment_method": "auto", "reverse_complement": True, "pairing_mode": "same_type",
                "source_reference": {"oligo_id": "Bravo2022_on_target_TS"},
            }
            with patch("backend.main.adapter", temporary_adapter):
                response = self.client.post("/api/mappings/sequence", json=request)
            self.assertEqual(response.status_code, 422)
            self.assertEqual(response.json()["error_code"], "invalid_input")
            self.assertIn("缺少可用的原始文献分子类型证据", response.json()["message_zh"])

    def test_api_oligo_list_exposes_derived_evidence_separately_from_manifest_status(self):
        response = self.client.get("/api/oligos")
        self.assertEqual(response.status_code, 200)
        entries = {item["oligo_id"]: item for item in response.json()["oligos"]}
        self.assertEqual(entries["Bravo2022_12-14MM_TS"]["molecule_type"], "DNA")
        self.assertEqual(entries["Bravo2022_12-14MM_TS"]["molecule_type_status"], "verified")
        self.assertEqual(entries["Bravo2022_12-14MM_TS"]["verification_status"], "transcribed_from_primary_pdf; length retained as printed; no correction applied")
        self.assertEqual(entries["Bravo2022_sgRNA_construct"]["completeness"], "partial")

    def test_evidence_backed_dna_oligo_can_submit_and_response_keeps_evidence(self):
        oligo = self.oligos["Bravo2022_12-14MM_TS"]
        response = self.client.post("/api/mappings/sequence", json={
            "request_id": "oligo-dna-provenance-acceptance",
            "sequence_source": "experimental_oligo",
            "sequence_raw": oligo.normalized_sequence,
            "molecule_type": "DNA",
            "sequence_orientation": "5_to_3",
            "role": "TS",
            "pdb_id": "7S4U",
            "label_asym_id": None,
            "alignment_method": "auto",
            "reverse_complement": True,
            "pairing_mode": "same_type",
            "experimental_condition": None,
            "source_reference": {"oligo_id": oligo.oligo_id},
        })
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["sequence_source"], "experimental_oligo")
        self.assertEqual(body["molecule_type"], "DNA")
        self.assertEqual(body["provenance"]["molecule_type_evidence"]["verification_status"], "verified")
        self.assertEqual(body["provenance"]["molecule_type_evidence"]["molecule_type"], "DNA")


if __name__ == "__main__":
    unittest.main()

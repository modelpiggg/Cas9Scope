import csv
import io
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
IDS = ("7S4U", "7S4V", "7S4X", "5F9R")


class ChainRoleAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads((DATA / "manifests/chain_role_manifest.json").read_text(encoding="utf-8"))
        cls.audit = json.loads((DATA / "reports/chain_role_audit.json").read_text(encoding="utf-8"))
        cls.coverage = list(csv.DictReader(io.StringIO((DATA / "reports/coordinate_coverage_by_chain.csv").read_text(encoding="utf-8-sig"))))
        cls.sequence_rows = list(csv.DictReader(io.StringIO((DATA / "reports/chain_sequence_audit.csv").read_text(encoding="utf-8-sig"))))

    def test_json_and_four_structures_load(self):
        self.assertEqual([x["pdb_id"] for x in self.manifest["structures"]], list(IDS))
        self.assertEqual([x["pdb_id"] for x in self.audit["structures"]], list(IDS))

    def test_label_auth_entity_ids_preserved(self):
        for entry in self.manifest["structures"]:
            for chain in entry["chains"]:
                self.assertTrue(chain["label_asym_id"])
                self.assertTrue(chain["auth_asym_id"])
                self.assertTrue(chain["entity_id"])
        xchains = self.by_pdb("7S4X")
        d = next(c for c in xchains if c["label_asym_id"] == "D")
        self.assertEqual(d["auth_asym_id"], "c")

    def test_all_registered_residues_are_retained_with_coordinate_flags(self):
        for entry in self.audit["structures"]:
            for chain in entry["chains"]:
                self.assertEqual(chain["polymer_sequence_length"], chain["scheme_residue_count"])
                self.assertEqual(len(chain["residues"]), chain["polymer_sequence_length"])
                for residue in chain["residues"]:
                    self.assertIn("has_coordinates", residue)

    def test_known_roles_are_supported_and_not_length_inferred(self):
        for entry in self.manifest["structures"]:
            for chain in entry["chains"]:
                self.assertIn(chain["role"], {"protein", "gRNA", "TS", "NTS", "unknown"})
                self.assertIn(chain["confidence"], {"high", "medium", "low"})
                self.assertTrue(chain["role_evidence"])
        self.assertEqual({c["label_asym_id"]: c["role"] for c in self.by_pdb("5F9R")}, {"A": "protein", "B": "gRNA", "C": "TS", "D": "NTS"})

    def test_five_f9r_guide_and_target_are_reverse_complementary(self):
        result = self.alignment("5F9R")
        self.assertEqual(result["best_20nt_sequence_windows_by_hamming_distance"][0]["mismatch_count"], 0)
        self.assertEqual(result["best_20nt_sequence_windows_by_hamming_distance"][0]["target_5to3_start_1based_in_comparison_string"], 11)
        by_chain = {c["label_asym_id"]: c for c in self.by_pdb("5F9R")}
        ts = by_chain["C"]["polymer_sequence"]
        nts = by_chain["D"]["polymer_sequence"]
        complement = str.maketrans("ACGT", "TGCA")
        self.assertEqual(ts.translate(complement)[::-1], nts)

    def test_7s4v_mismatch_positions_reproduced_from_sequence(self):
        result = self.alignment("7S4V")
        best = result["best_20nt_sequence_windows_by_hamming_distance"][0]
        self.assertEqual(best["mismatch_count"], 3)
        self.assertEqual(best["guide_positions_with_sequence_mismatch"], [7, 8, 9])

    def test_7s4x_two_ts_chains_remain_distinct(self):
        ts = [c for c in self.by_pdb("7S4X") if c["role"] == "TS"]
        self.assertEqual([(x["label_asym_id"], x["auth_asym_id"], x["entity_id"]) for x in ts], [("C", "C", "3"), ("D", "c", "4")])
        self.assertEqual([x["polymer_sequence_length"] for x in ts], [16, 20])
        contacts = self.alignment("7S4X")["guide_target_base_contacts_within_4_2A"]
        self.assertTrue(any(x["chain_b_label_asym_id"] == "C" for x in contacts))
        self.assertTrue(any(x["chain_b_label_asym_id"] == "D" for x in contacts))

    def test_5f9r_gtp_is_polymer_position_one_with_coordinates(self):
        row = next(r for r in self.sequence_rows if r["pdb_id"] == "5F9R" and r["label_asym_id"] == "B" and r["label_seq_id"] == "1")
        self.assertEqual(row["mon_id"], "GTP")
        self.assertEqual(row["auth_seq_id"], "1")
        self.assertEqual(row["has_coordinates"], "True")
        self.assertEqual(row["atom_record_count"], "32")

    def test_uncertain_bases_are_preserved(self):
        n_rows = [r for r in self.sequence_rows if r["entity_sequence_letter"] == "N"]
        self.assertGreater(len(n_rows), 0)
        self.assertTrue(all(r["chemical_base"] == "N" for r in n_rows))
        self.assertTrue(all(r["uncertain_or_noncanonical"] == "True" for r in n_rows))

    def test_coverage_recomputes_from_registered_and_observed_counts(self):
        for row in self.coverage:
            if row["label_asym_id"].startswith("C+D"):
                self.assertAlmostEqual(float(row["coverage_fraction"]), 1.0)
            else:
                expected = int(row["coordinate_residues"]) / int(row["registered_length"])
                self.assertAlmostEqual(float(row["coverage_fraction"]), expected, places=6)

    def by_pdb(self, pdb):
        return next(x["chains"] for x in self.manifest["structures"] if x["pdb_id"] == pdb)

    def alignment(self, pdb):
        return json.loads((DATA / f"reports/sequence_alignment/{pdb}/alignment.json").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()

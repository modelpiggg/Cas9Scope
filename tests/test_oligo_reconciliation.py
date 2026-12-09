import csv
import json
import unittest
from pathlib import Path

from Bio.PDB.MMCIF2Dict import MMCIF2Dict
from scripts.reconcile_oligo_sequences import all_occurrences

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"


class OligoReconciliationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads((DATA / "manifests/experimental_oligo_manifest.json").read_text(encoding="utf-8"))
        cls.summary = json.loads((DATA / "reports/sequence_reconciliation_summary.json").read_text(encoding="utf-8"))
        cls.chains = json.loads((DATA / "manifests/chain_role_manifest.json").read_text(encoding="utf-8"))
        cls.oligos = {o["oligo_id"]: o for o in cls.manifest["oligos"]}

    def chain(self, pid, label):
        structure = next(s for s in self.chains["structures"] if s["pdb_id"] == pid)
        return next(c for c in structure["chains"] if c["label_asym_id"] == label)

    def test_source_oligo_lengths_and_real_sequence(self):
        for o in self.manifest["oligos"]:
            self.assertEqual(o["length_nt"], len(o["normalized_sequence_5_to_3"]))
        ts = self.oligos["Bravo2022_12-14MM_TS"]["normalized_sequence_5_to_3"]
        self.assertEqual(len(ts), 55)
        self.assertEqual(ts[30:33], "AAT")
        on = self.oligos["Bravo2022_on_target_TS"]["normalized_sequence_5_to_3"]
        self.assertEqual([(i+1,a,b) for i,(a,b) in enumerate(zip(on,ts)) if a!=b],[(31,"T","A"),(32,"T","A"),(33,"A","T")])
        # Printed table length anomalies remain explicit; do not truncate to 55.
        self.assertEqual(self.oligos["Bravo2022_12-14MM_NTS"]["length_nt"], 59)

    def test_all_exact_occurrences_include_overlaps(self):
        self.assertEqual(all_occurrences("AAAAA", "AAA"), [0,1,2])

    def test_pdb_polymer_sequences_and_numbering_preserved(self):
        for s in self.chains["structures"]:
            for c in s["chains"]:
                self.assertEqual(len(c["polymer_sequence"]), c["polymer_sequence_length"])
                self.assertTrue(c["label_asym_id"])
                self.assertTrue(c["auth_asym_id"])
        self.assertNotEqual(self.chain("5F9R", "B")["label_asym_id"], self.chain("5F9R", "B")["auth_asym_id"])

    def test_7s4u_12_14_oligo_intervals_are_exact(self):
        source_ts = self.oligos["Bravo2022_12-14MM_TS"]["normalized_sequence_5_to_3"]
        source_nts = self.oligos["Bravo2022_12-14MM_NTS"]["normalized_sequence_5_to_3"]
        self.assertEqual(self.chain("7S4U", "C")["polymer_sequence"], source_ts[2:38])
        self.assertEqual(self.chain("7S4U", "D")["polymer_sequence"], source_nts[36:53])
        findings = self.summary["key_findings"]
        self.assertTrue(findings["7S4U_TS_exact_source_interval"]["exact"])
        self.assertTrue(findings["7S4U_NTS_exact_source_interval"]["exact"])

    def test_guide_source_discrepancy_is_not_silently_repaired(self):
        gu = self.chain("7S4U", "B")["polymer_sequence"]
        gv = self.chain("7S4V", "B")["polymer_sequence"]
        self.assertEqual(len(gu), 97)
        self.assertEqual(len(gv), 98)
        self.assertEqual(gv[1:], gu)
        self.assertFalse(self.manifest["guide_construct"]["normalized_spacer"] == gv[:18])
        self.assertEqual(self.manifest["guide_construct"]["full_sequence"], None)

    def test_rna_ts_orientation_and_observed_pair_mismatch_counts(self):
        # Compare 5'->3' guide with reverse-complemented same-chain TS windows.
        # These are deposited-model observations, not paper duplex-position labels.
        expected = {"7S4U": (4, [6, 7, 8, 20]), "7S4V": (3, None)}
        for pid, (count, positions) in expected.items():
            rec = json.loads((DATA / f"reports/sequence_reconciliation/{pid}/reconciliation.json").read_text(encoding="utf-8"))
            ts_result = rec["guide_and_ts"]["ts_reverse_complement_check"][0]
            best = ts_result["best_20nt_window_checks_against_pdb_guide_prefix"][0]
            self.assertEqual(best["mismatch_count"], count)
            if positions is not None:
                self.assertEqual(best["mismatch_guide_positions_5_to_3"], positions)

    def test_7sx_segments_are_separate_and_adjacent_only_in_oligo(self):
        source = self.oligos["Bravo2022_18-20MM_TS"]["normalized_sequence_5_to_3"]
        c = self.chain("7S4X", "C")["polymer_sequence"]
        d = self.chain("7S4X", "D")["polymer_sequence"]
        self.assertEqual(c, source[6:22])
        self.assertEqual(d, source[22:42])
        self.assertEqual(c + d, source[6:42])
        self.assertNotEqual(self.chain("7S4X", "C")["label_asym_id"], self.chain("7S4X", "D")["label_asym_id"])
        rec = json.loads((DATA / "reports/sequence_reconciliation/7S4X/reconciliation.json").read_text(encoding="utf-8"))
        self.assertFalse(rec["ts_segment_interpretation"]["covalent_continuity_established"])
        self.assertAlmostEqual(rec["ts_segment_interpretation"]["o3prime_to_phosphate_distance_angstrom"], 5.481, places=3)

    def test_coordinate_gaps_are_retained_in_position_table(self):
        with (DATA / "reports/oligo_pdb_alignment.csv").open(encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertIn("mapping_orientation", rows[0])
        self.assertIn("mapping_method", rows[0])
        self.assertIn("mapping_block_id", rows[0])
        self.assertTrue(any(r["pdb_id"] == "7S4U" and r["label_asym_id"] == "C" and r["coordinate_available"] == "False" for r in rows))
        self.assertTrue(any(r["pdb_id"] == "7S4V" and r["label_asym_id"] == "D" and r["alignment_status"] == "unresolved" for r in rows))
        # Unique high-confidence maps are base-consistent and cannot reuse oligo coordinates.
        seen = set()
        oligo_positions = set()
        for r in rows:
            if r["confidence"] == "high":
                key=(r["pdb_id"],r["label_asym_id"],r["label_seq_id"])
                self.assertNotIn(key,seen); seen.add(key)
                self.assertEqual(r["pdb_base"],r["oligo_base"])
                self.assertEqual(r["mapping_orientation"],"forward_5_to_3")
                self.assertTrue(r["mapping_block_id"])
                op=(r["pdb_id"],r["label_asym_id"],r["experimental_oligo_id"],r["oligo_position"])
                self.assertNotIn(op,oligo_positions); oligo_positions.add(op)

    def test_5f9r_gtp_chemistry_and_unobserved_117_118(self):
        cif = MMCIF2Dict(str(DATA / "structures/5F9R.cif"))
        scheme = cif
        rows={}
        for i, asym in enumerate(scheme["_pdbx_poly_seq_scheme.asym_id"]):
            if asym == "B" and scheme["_pdbx_poly_seq_scheme.seq_id"][i] in {"1","117","118"}:
                rows[scheme["_pdbx_poly_seq_scheme.seq_id"][i]]=scheme["_pdbx_poly_seq_scheme.mon_id"][i]
        self.assertEqual(rows["1"],"GTP")
        self.assertIn("117",rows); self.assertIn("118",rows)
        atoms={(a,s,c) for a,s,c in zip(cif["_atom_site.label_asym_id"],cif["_atom_site.label_seq_id"],cif["_atom_site.label_comp_id"])}
        self.assertIn(("B","1","GTP"),atoms)
        self.assertNotIn(("B","117","C"),atoms)
        self.assertNotIn(("B","118","G"),atoms)
        comp_index = cif["_chem_comp.id"].index("GTP")
        self.assertEqual(cif["_chem_comp.name"][comp_index],"GUANOSINE-5'-TRIPHOSPHATE")
        self.assertEqual(cif["_chem_comp.type"][comp_index],"non-polymer")
        gtp = json.loads((DATA / "reports/sequence_reconciliation/5F9R/reconciliation.json").read_text(encoding="utf-8"))["gtp_audit"]
        self.assertTrue(gtp["gtp_is_polymer_position_1"])
        self.assertEqual(gtp["gtp_coordinate_atom_count"],32)
        self.assertEqual(gtp["position_117_118_atom_coordinates"],{"117":False,"118":False})

    def test_all_json_outputs_parse_and_5f9r_mapping_is_unresolved(self):
        json.loads((DATA / "manifests/experimental_oligo_manifest.json").read_text(encoding="utf-8"))
        json.loads((DATA / "reports/sequence_reconciliation_summary.json").read_text(encoding="utf-8"))
        for pid in ("7S4U","7S4V","7S4X","5F9R"):
            rec=json.loads((DATA / f"reports/sequence_reconciliation/{pid}/reconciliation.json").read_text(encoding="utf-8"))
            for c in rec["chains"]:
                self.assertEqual(len(c["coordinate_sequence_5_to_3"]),c["coordinate_residue_count"])
        rec5=json.loads((DATA / "reports/sequence_reconciliation/5F9R/reconciliation.json").read_text(encoding="utf-8"))
        rna=next(c for c in rec5["chains"] if c["label_asym_id"]=="B")
        self.assertEqual(rna["coordinate_residues"][0]["mon_id"],"GTP")
        self.assertEqual(rna["coordinate_residues"][0]["label_seq_id"],"1")
        self.assertEqual(self.summary["key_findings"]["5F9R_experimental_oligo_mapping"],"unresolved; no exact oligo sequence assigned")

    def test_protein_coordinate_statistics_are_populated_from_full_inventory(self):
        for pid, expected in {"7S4U":1092,"7S4V":1122,"7S4X":1354,"5F9R":1362}.items():
            rec=json.loads((DATA / f"reports/sequence_reconciliation/{pid}/reconciliation.json").read_text(encoding="utf-8"))
            protein=next(c for c in rec["chains"] if c["role"]=="protein")
            self.assertEqual(protein["coordinate_residue_count"],expected)
            self.assertEqual(len(protein["coordinate_sequence_5_to_3"]),expected)
            self.assertEqual(len(protein["coordinate_residues"]),expected)


if __name__ == "__main__":
    unittest.main()

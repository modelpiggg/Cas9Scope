import json
import unittest
from pathlib import Path

from cas9scope_mapping.adapter import DataAdapter
from cas9scope_mapping.alignment import align_sequences
from cas9scope_mapping.mapper import map_experimental_oligo, map_sequence, reverse_map_selection
from cas9scope_mapping.output import validate_result, write_result
from cas9scope_mapping.preprocess import prepare_sequence

ROOT=Path(__file__).resolve().parents[1]


class MappingEngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.adapter=DataAdapter(ROOT)
        cls.structures=cls.adapter.load_structures()

    def test_adapter_v1_preserves_provenance_numbering_and_coordinate_state(self):
        self.assertEqual(len(self.structures),4)
        x=next(c for c in self.structures["7S4X"].chains if c.label_asym_id=="D")
        self.assertEqual((x.label_asym_id,x.auth_asym_id,x.entity_id),("D","c","4"))
        gtp=next(r for r in self.structures["5F9R"].chains[1].residues if r.label_seq_id=="1")
        self.assertEqual(gtp.component_id,"GTP")
        self.assertEqual(gtp.coordinate_status,"special_component")
        self.assertTrue(gtp.coordinate_presence)
        self.assertIsNone(next(r for r in self.structures["5F9R"].chains[1].residues if r.label_seq_id=="117").auth_seq_id)

    def test_sequence_preprocessing_iupac_and_illegal_symbols(self):
        dna=prepare_sequence("acgt ryn", "DNA")
        self.assertEqual(dna.normalized,"ACGTRYN")
        self.assertEqual(dna.reverse_complement,"NRYACGT")
        rna=prepare_sequence("ACGU", "RNA")
        self.assertEqual(rna.reverse_complement,"ACGU")
        with self.assertRaises(ValueError): prepare_sequence("ACGU","DNA")
        with self.assertRaises(ValueError): prepare_sequence("ACGX","DNA")

    def test_forward_exact_and_all_overlapping_occurrences_synthetic(self):
        result=align_sequences("AAAAA","AAAAAA","DNA",method="exact",allow_reverse_complement=False)
        self.assertEqual([c.columns[0]["reference_position"] for c in result],[1,2])
        self.assertEqual(align_sequences("CGT","AACGTAAA","DNA",method="exact",allow_reverse_complement=False)[0].columns[0]["reference_position"],3)

    def test_reverse_complement_orientation(self):
        result=align_sequences("AACG","CGTT","DNA",method="exact",allow_reverse_complement=True)
        self.assertEqual(len(result),1)
        self.assertEqual(result[0].orientation,"reverse_complement_5_to_3")
        self.assertEqual([c["input_position"] for c in result[0].columns],[4,3,2,1])

    def test_rna_dna_equivalence_is_opt_in(self):
        self.assertEqual(align_sequences("AUGC","GCAT","RNA",method="exact",allow_reverse_complement=True,pairing_mode="same_type"),[])
        result=align_sequences("AUGC","ATGC","RNA",method="exact",allow_reverse_complement=False,pairing_mode="rna_dna_pairing")
        self.assertEqual(len(result),1)

    def test_iupac_exact_is_not_called_definite_unique(self):
        result=map_sequence(self.adapter,"ACGN","DNA",pdb_ids=["7S4U"],roles=["TS"])
        self.assertNotEqual(result["mapping_status"],"exact_unique")

    def test_global_gap_and_multiple_optimal_alignments_synthetic(self):
        gapped=align_sequences("ACGGT","ACGT","DNA",method="global",allow_reverse_complement=False)
        self.assertTrue(any(c.gap_count==1 for c in gapped))
        ties=align_sequences("AA","A","DNA",method="global",allow_reverse_complement=False,match=2,mismatch=-5,open_gap=-1,extend_gap=-0.1)
        self.assertGreaterEqual(len(ties),2)
        self.assertEqual(len({c.score for c in ties}),1)

    def test_no_match_status_synthetic(self):
        result=align_sequences("AAAA","CCCC","DNA",method="exact",allow_reverse_complement=False)
        self.assertEqual(result,[])

    def test_7s4u_experimental_oligo_intervals_and_missing_coordinates(self):
        result=map_experimental_oligo(self.adapter,"Bravo2022_12-14MM_TS","7S4U")
        seg=result["segments"][0]
        self.assertEqual((seg["label_asym_id"],len(seg["positions"])),("C",36))
        self.assertEqual([seg["positions"][0]["input_position"],seg["positions"][-1]["input_position"]],[3,38])
        self.assertTrue(any(p["coordinate_status"]=="unobserved" for p in seg["positions"]))
        self.assertFalse(any(s["coordinate_status"]!="observed" for s in seg["viewer_selections"]))

    def test_7s4v_partial_and_unresolved_stays_partial(self):
        result=map_experimental_oligo(self.adapter,"Bravo2022_12-14MM_TS","7S4V")
        c=next(s for s in result["segments"] if s["label_asym_id"]=="C")
        self.assertEqual((c["positions"][0]["input_position"],c["positions"][-1]["input_position"]),(17,42))
        self.assertEqual(len(c["positions"]),26)
        c_unresolved=next(s for s in result["segments"] if s["label_asym_id"]=="C" and s["mapping_status"]=="unresolved")
        self.assertEqual([p["label_seq_id"] for p in c_unresolved["positions"]],[str(i) for i in range(1,8)])
        self.assertEqual(result["mapping_status"],"partial")
        nts=map_experimental_oligo(self.adapter,"Bravo2022_12-14MM_NTS","7S4V")
        self.assertEqual(nts["mapping_status"],"unresolved")
        self.assertTrue(any(s["label_asym_id"]=="D" and s["mapping_status"]=="unresolved" for s in nts["segments"]))

    def test_7s4x_logical_ts_emits_two_separate_blocks(self):
        result=map_experimental_oligo(self.adapter,"Bravo2022_18-20MM_TS","7S4X")
        self.assertEqual(result["mapping_status"],"partial")
        self.assertFalse(result["physical_chain_merge"])
        self.assertEqual([(s["label_asym_id"],s["auth_asym_id"],len(s["positions"])) for s in result["segments"]],[('C','C',16),('D','c',20)])
        self.assertNotEqual(result["segments"][0]["mapping_block_id"],result["segments"][1]["mapping_block_id"])

    def test_5f9r_partial_guide_and_gtp_identity(self):
        result=map_experimental_oligo(self.adapter,"Bravo2022_sgRNA_construct","5F9R")
        self.assertEqual(result["mapping_status"],"unresolved")
        pdb_rna=self.structures["5F9R"].chains[1]
        self.assertEqual(pdb_rna.residues[0].component_id,"GTP")
        self.assertEqual((pdb_rna.residues[116].coordinate_status,pdb_rna.residues[117].coordinate_status),("unobserved","unobserved"))

    def test_5f9r_pdb_sequence_maps_unobserved_tail_and_preserves_gtp_selection(self):
        chain=self.structures["5F9R"].chains[1]
        result=map_sequence(self.adapter,chain.sequence_5_to_3,"RNA",pdb_ids=["5F9R"],roles=["gRNA"],allow_reverse_complement=False)
        candidate=result["candidates"][0]
        self.assertEqual(candidate["mapping_status"],"exact_unique")
        self.assertEqual(candidate["positions"][116]["coordinate_status"],"unobserved")
        self.assertEqual(candidate["positions"][117]["coordinate_status"],"unobserved")
        gtp_sel=next(s for s in candidate["viewer_selections"] if s["label_seq_id"]=="1")
        self.assertEqual(gtp_sel["component_id"],"GTP")
        self.assertEqual(gtp_sel["coordinate_status"],"observed")
        self.assertEqual(gtp_sel["component_kind"],"special_component")

    def test_user_sequence_roundtrip_fields_and_molstar_selection(self):
        chain=next(c for c in self.structures["7S4U"].chains if c.label_asym_id=="C")
        result=map_sequence(self.adapter,chain.sequence_5_to_3,"DNA",pdb_ids=["7S4U"],roles=["TS"],allow_reverse_complement=False)
        self.assertEqual(result["mapping_status"],"exact_unique")
        candidate=result["candidates"][0]
        self.assertEqual(len(candidate["positions"]),len(chain.sequence_5_to_3))
        self.assertEqual(candidate["positions"][28]["label_seq_id"],"29")
        self.assertEqual(candidate["positions"][28]["auth_seq_id"],"31")
        self.assertTrue(candidate["viewer_selections"])
        reverse=reverse_map_selection(result,"7S4U","1","C","29")
        self.assertEqual(reverse["positions"][0]["input_position"],29)
        self.assertFalse(reverse["auth_numbering_used_for_lookup"])
        validate_result(result)

    def test_sequence_match_without_coordinates_has_no_viewer_selection(self):
        chain=next(c for c in self.structures["7S4U"].chains if c.label_asym_id=="C")
        query=chain.sequence_5_to_3[:4]
        # Synthetic short motif can be repeated; inspect per-position status if a chain hit is returned.
        result=map_sequence(self.adapter,query,"DNA",pdb_ids=["7S4U"],roles=["TS"],allow_reverse_complement=False)
        self.assertTrue(result["candidates"])
        c=result["candidates"][0]
        self.assertTrue(all(s["coordinate_status"]=="observed" for s in c["viewer_selections"]))

    def test_json_writer_schema_and_unresolved_no_match(self):
        result={"schema_version":"1.0","mapping_status":"no_sequence_match","candidates":[]}
        target=ROOT/".tmp_mapping_test.json"
        try:
            write_result(result,target)
            self.assertEqual(json.loads(target.read_text(encoding="utf-8"))["mapping_status"],"no_sequence_match")
        finally:
            if target.exists(): target.unlink()


if __name__=="__main__": unittest.main()

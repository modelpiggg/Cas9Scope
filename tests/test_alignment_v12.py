"""Phase 6.2.1 tests; synthetic fixtures are explicitly not experimental data."""
from __future__ import annotations

import itertools
import json
import unittest
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from backend.main import ApiContractError, _mapping_from_sequence_v12, parse_mapping_request
from cas9scope_mapping.adapter import DataAdapter
from cas9scope_mapping.alignment import align_sequences
from cas9scope_mapping.preprocess import compatible, prepare_sequence
from cas9scope_mapping.semiglobal import CandidateLimitExceeded, IUPAC_DNA, IUPAC_RNA, V12Alignment, _score_bases, align_v12
import cas9scope_mapping.semiglobal as semiglobal_module
from cas9scope_mapping.mapper import _assign_v12_mapping_blocks, _validate_v12_candidate_columns, map_sequence_v12
from backend.schemas import AnalysisRequestV12, AnalysisResponseV12, ApiErrorV12

ROOT=Path(__file__).resolve().parents[1]


def exhaustive_semiglobal(query: str, reference: str):
    """Tiny independent path enumerator for query-global/reference-overlap semantics."""
    scores=[]; rows=[]; gap_open=-5.0; gap_extend=-1.0
    def walk(i,j,last_gap,score,cols,has_pair):
        if i==len(query):
            if has_pair:
                scores.append(score); rows.append((score,tuple(cols)))
            return
        if i<len(query) and j<len(reference):
            delta=2 if query[i]==reference[j] else -3
            walk(i+1,j+1,None,score+delta,cols+[("aligned_pair" if delta==2 else "substitution",i+1,j+1)],True)
        if i<len(query):
            delta=gap_extend if last_gap=="I" else gap_open
            walk(i+1,j,"I",score+delta,cols+[("query_insertion",i+1,None)],has_pair)
        if j<len(reference):
            delta=gap_extend if last_gap=="D" else gap_open
            walk(i,j+1,"D",score+delta,cols+[("reference_deletion",None,j+1)],has_pair)
    for start in range(len(reference)+1):
        walk(0,start,None,0.0,[("reference_left_overhang",None,j+1) for j in range(start)],False)
    best=max(scores,default=None)
    return best,[columns for score,columns in rows if score==best]


def exhaustive_global(query: str, reference: str):
    """Independent exhaustive oracle for Global affine-gap path identities."""
    rows=[]
    def walk(i,j,last_gap,score,columns):
        if i==len(query) and j==len(reference):
            rows.append((score,tuple(columns))); return
        if i<len(query) and j<len(reference):
            same=query[i]==reference[j]
            walk(i+1,j+1,None,score+(2 if same else -3),columns+[("aligned_pair" if same else "substitution",i+1,j+1)])
        if i<len(query):
            walk(i+1,j,"I",score+(-1 if last_gap=="I" else -5),columns+[("query_insertion",i+1,None)])
        if j<len(reference):
            walk(i,j+1,"D",score+(-1 if last_gap=="D" else -5),columns+[("reference_deletion",None,j+1)])
    walk(0,0,None,0.0,[])
    best=max(score for score,_ in rows)
    return best,{path for score,path in rows if score==best}


class SemiGlobalV12Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.adapter=DataAdapter(ROOT)
        cls.structures=cls.adapter.load_structures()

    def test_34a_global_vs_34b_semiglobal_and_independent_oracle(self):
        global_rows=align_v12("AC","CA","DNA","DNA",method="global",direction="5_to_3",allow_reverse_complement=False)
        self.assertEqual({row.score for row in global_rows},{-6.0})
        semi=align_v12("AC","CA","DNA","DNA",method="semi_global",direction="5_to_3",allow_reverse_complement=False)
        oracle_score,oracle_paths=exhaustive_semiglobal("AC","CA")
        self.assertEqual(oracle_score,-3.0)
        self.assertEqual(len(oracle_paths),2)
        self.assertEqual({row.score for row in semi},{oracle_score})
        self.assertEqual(len(semi),len(oracle_paths))
        self.assertTrue(any(c["operation"]=="reference_left_overhang" for row in semi for c in row.columns))
        self.assertTrue(any(c["operation"]=="reference_right_overhang" for row in semi for c in row.columns))

    def test_global_complete_traceback_sets_match_independent_exhaustive_oracle(self):
        for qlen in range(1,4):
            for rlen in range(1,4):
                for qtuple in itertools.product("AC",repeat=qlen):
                    for rtuple in itertools.product("AC",repeat=rlen):
                        query="".join(qtuple); reference="".join(rtuple)
                        expected_score,expected_paths=exhaustive_global(query,reference)
                        actual=align_v12(query,reference,"DNA","DNA",method="global",direction="5_to_3",allow_reverse_complement=False)
                        actual_paths={tuple((c["operation"],c["input_position"],c["reference_position"]) for c in row.columns) for row in actual}
                        self.assertEqual({row.score for row in actual},{expected_score},(query,reference))
                        self.assertEqual(actual_paths,expected_paths,(query,reference))

    def test_global_gap_extensions_and_gap_state_switch_are_preserved(self):
        for query,reference in (("ACGT","A"),("A","ACGT"),("ACA","CAC"),("AA","A"),("ACAC","CAC")):
            score,paths=exhaustive_global(query,reference)
            actual=align_v12(query,reference,"DNA","DNA",method="global",direction="5_to_3",allow_reverse_complement=False)
            actual_paths={tuple((c["operation"],c["input_position"],c["reference_position"]) for c in row.columns) for row in actual}
            self.assertEqual({row.score for row in actual},{score},(query,reference))
            self.assertEqual(actual_paths,paths,(query,reference))

    def test_short_sequence_space_matches_exhaustive_semiglobal_oracle(self):
        alphabet="AC"
        for qlen in range(1,4):
            for rlen in range(1,4):
                for qtuple in itertools.product(alphabet,repeat=qlen):
                    for rtuple in itertools.product(alphabet,repeat=rlen):
                        query="".join(qtuple); reference="".join(rtuple)
                        expected_score,expected_paths=exhaustive_semiglobal(query,reference)
                        actual=align_v12(query,reference,"DNA","DNA",method="semi_global",direction="5_to_3",allow_reverse_complement=False)
                        self.assertEqual({x.score for x in actual},{expected_score},(query,reference))
                        self.assertEqual(len(actual),len(expected_paths),(query,reference))

    def test_31_substitution_and_32_33_gap_fixtures(self):
        subst=align_v12("ACGT","ACAT","DNA","DNA",method="global",direction="5_to_3",allow_reverse_complement=False)
        self.assertEqual({x.score for x in subst},{3.0})
        self.assertEqual(sum(c["operation"]=="substitution" for c in subst[0].columns),1)
        insertion=align_v12("ACGT","ACT","DNA","DNA",method="global",direction="5_to_3",allow_reverse_complement=False)
        self.assertEqual({x.score for x in insertion},{1.0})
        self.assertEqual(sum(c["operation"]=="query_insertion" for c in insertion[0].columns),1)
        deletion=align_v12("ACT","ACGT","DNA","DNA",method="global",direction="5_to_3",allow_reverse_complement=False)
        self.assertEqual({x.score for x in deletion},{1.0})
        self.assertEqual(sum(c["operation"]=="reference_deletion" for c in deletion[0].columns),1)
        multi=align_v12("ACGTAC","ATGTTC","DNA","DNA",method="global",direction="5_to_3",allow_reverse_complement=False)
        self.assertEqual(sum(c["operation"]=="substitution" for c in multi[0].columns),2)

    def test_35_all_optimal_tracebacks_preserved(self):
        rows=align_v12("AA","A","DNA","DNA",method="global",direction="5_to_3",allow_reverse_complement=False)
        self.assertEqual({r.score for r in rows},{-3.0})
        self.assertEqual(len(rows),2)
        self.assertEqual(len({r.traceback_signature for r in rows}),2)

    def test_candidate_paths_do_not_depend_on_biopython_aligners(self):
        actual=align_v12("AC","CA","DNA","DNA",method="semi_global",direction="5_to_3",allow_reverse_complement=False)
        with patch.object(semiglobal_module,"BIOPYTHON_VERSION","synthetic-other-version"):
            alternate=align_v12("AC","CA","DNA","DNA",method="semi_global",direction="5_to_3",allow_reverse_complement=False)
        self.assertEqual([x.traceback_signature for x in actual],[x.traceback_signature for x in alternate])
        self.assertEqual([x.parameters["biopython_version"] for x in alternate],["synthetic-other-version"]*len(alternate))

    def test_iupac_sets_are_molecule_specific_and_intersection_is_not_definite(self):
        self.assertEqual(set(IUPAC_DNA),set("ACGTRYSWKMBDHVN"))
        self.assertEqual(set(IUPAC_RNA),set("ACGURYSWKMBDHVN"))
        for code in IUPAC_DNA:
            self.assertIn(code,IUPAC_DNA)
            self.assertEqual(_score_bases(code,code,"DNA","DNA","same_type",{"match":2,"mismatch":-3,"gap_open":-5,"gap_extend":-1})[1],"definite" if len(IUPAC_DNA[code])==1 else "ambiguous")
        p={"match":2.0,"mismatch":-3.0,"gap_open":-5.0,"gap_extend":-1.0}
        self.assertEqual(_score_bases("N","A","DNA","DNA","same_type",p)[:2],(0.0,"ambiguous"))
        self.assertEqual(_score_bases("R","C","DNA","DNA","same_type",p)[0],-3.0)
        self.assertEqual(_score_bases("U","T","RNA","DNA","rna_dna_pairing",p)[0],2.0)
        self.assertEqual(_score_bases("U","T","RNA","DNA","same_type",p)[0],-3.0)
        for table,molecule in ((IUPAC_DNA,"DNA"),(IUPAC_RNA,"RNA")):
            for left,right in itertools.product(table,repeat=2):
                score,certainty,relation=_score_bases(left,right,molecule,molecule,"same_type",p)
                a,b=table[left],table[right]
                expected=(2.0,"definite","identical") if len(a)==len(b)==1 and a==b else (0.0,"ambiguous","compatible_but_indeterminate") if a&b else (-3.0,"definite","incompatible")
                self.assertEqual((score,certainty,relation),expected,(molecule,left,right))

    def test_25_rna_dna_watson_crick_compatibility_only(self):
        # Compatibility helper regression only; no guide-target duplex is built in Phase 6.2.1.
        for rna_base,dna_base in (("A","T"),("U","A"),("C","G"),("G","C")):
            self.assertIs(compatible(rna_base,dna_base,"rna_dna_complement"),True)
        self.assertIs(compatible("A","A","rna_dna_complement"),False)

    def test_rna_dna_sequence_mapping_conversion_is_opt_in(self):
        with self.assertRaisesRegex(ValueError,"cross-molecule"):
            align_v12("U","T","RNA","DNA",method="exact",direction="5_to_3",allow_reverse_complement=False,pairing_mode="same_type")
        mapped=align_v12("U","T","RNA","DNA",method="exact",direction="5_to_3",allow_reverse_complement=False,pairing_mode="rna_dna_pairing")
        self.assertEqual(mapped[0].columns[0]["raw_base"],"U")
        self.assertEqual(mapped[0].columns[0]["comparison_base"],"T")
        self.assertEqual(mapped[0].columns[0]["reference_base"],"T")

    def test_exact_iupac_is_literal_while_alignment_uses_sets(self):
        for query,reference,expected in (("R","A",False),("N","A",False),("R","R",True)):
            exact=align_v12(query,reference,"DNA","DNA",method="exact",direction="5_to_3",allow_reverse_complement=False)
            self.assertEqual(bool(exact),expected,(query,reference))
        for query,reference,certainty in (("R","A","ambiguous"),("N","A","ambiguous"),("R","R","ambiguous")):
            aligned=align_v12(query,reference,"DNA","DNA",method="global",direction="5_to_3",allow_reverse_complement=False)
            self.assertEqual(aligned[0].columns[0]["base_certainty"],certainty,(query,reference))
            self.assertEqual(aligned[0].columns[0]["raw_base"],query)

    def test_partial_v12_candidate_has_no_default_selection_and_keeps_evidence(self):
        structures=deepcopy(self.structures)
        structure=structures["7S4U"]
        chain=next(c for c in structure.chains if c.biological_role=="TS")
        chain.sequence_raw=chain.sequence_normalized=chain.sequence_5_to_3="CC"
        chain.sequence_length=2
        chain.residues=chain.residues[:2]
        chain.residues[0].atom_count_by_model={"1":1}
        chain.residues[0].coordinate_presence=True
        chain.residues[0].coordinate_status="observed"
        chain.residues[1].atom_count_by_model={"1":0}
        chain.residues[1].coordinate_presence=False
        chain.residues[1].coordinate_status="unobserved"
        fake_adapter=SimpleNamespace(adapter_version="synthetic-fixture",provenance={},load_structures=lambda:structures)
        result=map_sequence_v12(fake_adapter,"AA","DNA",direction="5_to_3",pdb_ids=["7S4U"],role="TS",label_asym_id=chain.label_asym_id,allow_reverse_complement=False,method="global",analysis_evidence_source="experimental",source_sequence_status="verified",source_reference={"orientation_evidence":"source-confirmed"})
        self.assertEqual(result["mapping_status"],"partial")
        self.assertEqual(result["viewer_selection_policy"],"user_choice_required")
        self.assertEqual(result["molstar_selections"],[])
        candidate=result["alignment_candidates"][0]
        self.assertEqual(candidate["molstar_selections"],[])
        self.assertEqual(len(candidate["preview_residue_identities"]),1)
        self.assertEqual(candidate["preview_residue_identities"][0]["coordinate_status"],"observed")
        self.assertEqual(result["source_sequence_status"],"verified")
        self.assertEqual(result["provenance"]["orientation_provenance"]["source_orientation_evidence"],"source-confirmed")

    def test_direction_candidates_are_separate_and_reverse_positions_trace_back(self):
        rows=align_v12("AAGC","GCTT","DNA","DNA",method="exact",direction="unknown",allow_reverse_complement=True)
        self.assertEqual({r.orientation for r in rows},{"reverse_complement_5_to_3"})
        self.assertEqual([c["input_position"] for c in rows[0].columns],[4,3,2,1])
        direction_3to5=align_v12("CGAA","AAGC","DNA","DNA",method="exact",direction="3_to_5",allow_reverse_complement=False)
        self.assertTrue(direction_3to5)
        self.assertEqual([c["input_position"] for c in direction_3to5[0].columns],[4,3,2,1])
        with self.assertRaisesRegex(ValueError,"requires independent"):
            align_v12("AC","AC","DNA","DNA",method="exact",direction="unknown",allow_reverse_complement=False)
        both=align_v12("TTCG","AAGC","DNA","DNA",method="exact",direction="3_to_5",allow_reverse_complement=True)
        rc=next(x for x in both if x.orientation=="reverse_complement_5_to_3")
        self.assertEqual([c["input_position"] for c in rc.columns],[1,2,3,4])

    def test_unresolved_source_orientation_does_not_search(self):
        result=map_sequence_v12(self.adapter,"AC","DNA",direction="unknown",orientation_status="unresolved",pdb_ids=["7S4U"],role="TS")
        self.assertEqual(result["mapping_status"],"unresolved")
        self.assertEqual(result["alignment_candidates"],[])
        self.assertEqual(result["molstar_selections"],[])

    def test_overlapping_exact_hits_and_physical_chain_identities(self):
        rows=align_v12("AAA","AAAA","DNA","DNA",method="exact",direction="5_to_3",allow_reverse_complement=False)
        self.assertEqual([r.reference_region_start for r in rows],[1,2])
        palindrome=align_v12("AT","AT","DNA","DNA",method="exact",direction="unknown",allow_reverse_complement=True)
        self.assertEqual({r.orientation for r in palindrome},{"forward_5_to_3","reverse_complement_5_to_3"})
        x=self.structures["7S4X"]
        c=next(c for c in x.chains if c.label_asym_id=="C")
        d=next(c for c in x.chains if c.label_asym_id=="D")
        self.assertEqual((c.auth_asym_id,d.auth_asym_id),("C","c"))
        self.assertNotEqual(("7S4X","1",c.label_asym_id,1),("7S4X","1",d.label_asym_id,1))

    def test_7s4x_same_local_number_candidates_stay_ambiguous(self):
        request=AnalysisRequestV12.model_validate({"schema_version":"1.2","sequence_raw":"A","molecule_type":"DNA","sequence_orientation":"5_to_3","pdb_id":"7S4X","role":"TS","alignment_method":"exact","reverse_complement":False})
        result=_mapping_from_sequence_v12(request)
        identities={(c["pdb_id"],c["model_id"],c["label_asym_id"],c["auth_asym_id"]) for c in result["alignment_candidates"]}
        self.assertEqual(result["mapping_status"],"ambiguous")
        self.assertTrue(any(x[2:]==("C","C") for x in identities))
        self.assertTrue(any(x[2:]==("D","c") for x in identities))
        self.assertEqual(result["molstar_selections"],[])

    def test_candidate_budget_10000_and_10001(self):
        exact=align_v12("A","A"*10_000,"DNA","DNA",method="exact",direction="5_to_3",allow_reverse_complement=False)
        self.assertEqual(len(exact),10_000)
        with self.assertRaises(CandidateLimitExceeded) as ctx:
            align_v12("A","A"*10_001,"DNA","DNA",method="exact",direction="5_to_3",allow_reverse_complement=False)
        self.assertEqual(ctx.exception.details["candidate_count_lower_bound"],10_001)
        self.assertFalse(ctx.exception.details["returned_candidates_complete"])

    def test_request_wide_candidate_budget_counts_across_structures(self):
        parameters={"alignment_config_version":"semi_global_v1"}
        def fake_align(query, reference, *_args, **_kwargs):
            columns=[{"alignment_column":i,"input_position":None,"query_position_original":None,"query_position_oriented":None,
                      "reference_position":i,"raw_base":None,"normalized_base":None,"oriented_base":None,"comparison_base":None,
                      "reference_base":base,"operation":"reference_left_overhang","base_certainty":"not_applicable","base_relation":"gap"}
                     for i,base in enumerate(reference[:-1],1)]
            columns.append({"alignment_column":len(reference),"input_position":1,"query_position_original":1,"query_position_oriented":1,
                            "reference_position":len(reference),"raw_base":"A","normalized_base":"A","oriented_base":"A",
                            "comparison_base":"A","reference_base":reference[-1],"operation":"aligned_pair",
                            "base_certainty":"definite","base_relation":"identical"})
            return [V12Alignment(2.0,columns,"forward_5_to_3",len(reference),len(reference),f"trace-{i}",parameters) for i in range(5001)]
        with patch("cas9scope_mapping.mapper.align_v12",side_effect=fake_align):
            structures=deepcopy(self.structures)
            structures["7S4U"].model_ids=["1","2"]
            wide_adapter=SimpleNamespace(adapter_version="synthetic-budget-fixture",provenance={},load_structures=lambda:structures)
            with self.assertRaises(CandidateLimitExceeded) as ctx:
                map_sequence_v12(wide_adapter,"A","DNA",direction="5_to_3",pdb_ids=["7S4U","7S4V"],role="TS",allow_reverse_complement=False,method="semi_global")
        self.assertEqual(ctx.exception.details["candidate_count_lower_bound"],10001)
        self.assertIn("pdb_id",ctx.exception.details["counting_scope"])

    def test_synthetic_multimodel_identity_is_not_collapsed(self):
        structures=deepcopy(self.structures)
        structure=structures["7S4U"]; structure.model_ids=["1","2"]; structure.model_count=2
        for chain in structure.chains:
            for residue in chain.residues:
                count=residue.atom_count_by_model.get("1",0)
                if count:
                    residue.atom_count_by_model={"1":count,"2":count}
        fake_adapter=SimpleNamespace(adapter_version="synthetic-fixture",provenance={},load_structures=lambda:structures)
        chain=next(c for c in structure.chains if c.biological_role=="TS")
        result=map_sequence_v12(fake_adapter,chain.sequence_5_to_3,"DNA",direction="5_to_3",pdb_ids=["7S4U"],role="TS",label_asym_id=chain.label_asym_id,allow_reverse_complement=False,method="exact")
        self.assertEqual(result["mapping_status"],"ambiguous")
        self.assertEqual({c["model_id"] for c in result["alignment_candidates"]},{"1","2"})
        self.assertEqual(result["molstar_selections"],[])

    def test_unresolved_reference_orientation_prevents_false_unique_result(self):
        structures=deepcopy(self.structures)
        x=structures["7S4X"]
        chain_c=next(c for c in x.chains if c.label_asym_id=="C")
        chain_d=next(c for c in x.chains if c.label_asym_id=="D")
        chain_d.sequence_5_to_3=None
        fake_adapter=SimpleNamespace(adapter_version="synthetic-fixture",provenance={},load_structures=lambda:structures)
        result=map_sequence_v12(fake_adapter,chain_c.sequence_5_to_3,"DNA",direction="5_to_3",pdb_ids=["7S4X"],role="TS",allow_reverse_complement=False,method="exact")
        self.assertEqual(result["mapping_status"],"unresolved")
        self.assertTrue(any(x["label_asym_id"]=="D" for x in result["unresolved"]))
        self.assertEqual(result["molstar_selections"],[])

    def test_real_structure_polymer_sequences_coordinates_and_gtp(self):
        for pdb_id in ("7S4U","7S4V","7S4X","5F9R"):
            self.assertTrue(self.structures[pdb_id].file_hash)
            self.assertTrue(self.structures[pdb_id].chains)
        x=self.structures["7S4X"]
        c=next(c for c in x.chains if c.label_asym_id=="C")
        d=next(c for c in x.chains if c.label_asym_id=="D")
        self.assertEqual((len(c.sequence_5_to_3),len(d.sequence_5_to_3)),(16,20))
        rna=next(c for c in self.structures["5F9R"].chains if c.polymer_type=="RNA")
        mapped=align_v12(rna.sequence_5_to_3,rna.sequence_5_to_3,"RNA","RNA",method="exact",direction="5_to_3",allow_reverse_complement=False)
        self.assertTrue(mapped)
        gtp=next(r for r in rna.residues if r.component_id=="GTP")
        self.assertTrue(gtp.coordinate_presence)
        self.assertEqual(gtp.component_id,"GTP")
        self.assertTrue(any(not r.coordinate_presence for r in rna.residues))

    def test_per_nucleotide_forward_reverse_and_round_trip_positions(self):
        cases=[
            ("AACG","AACG","5_to_3","forward_5_to_3",[1,2,3,4]),
            ("CGTT","AACG","5_to_3","reverse_complement_5_to_3",[4,3,2,1]),
            ("GCAA","AACG","3_to_5","forward_5_to_3",[4,3,2,1]),
            ("GCAA","CGTT","3_to_5","reverse_complement_5_to_3",[1,2,3,4]),
        ]
        for query,reference,direction,orientation,expected_original in cases:
            rows=align_v12(query,reference,"DNA","DNA",method="exact",direction=direction,allow_reverse_complement=True)
            hit=next(x for x in rows if x.orientation==orientation)
            self.assertEqual([c["query_position_original"] for c in hit.columns],expected_original)
            self.assertEqual([c["input_position"] for c in hit.columns],expected_original)
            self.assertEqual([c["query_position_oriented"] for c in hit.columns],[1,2,3,4])
            for col in hit.columns:
                self.assertEqual(col["query_position_original"],col["input_position"])
        unknown=align_v12("ATAT","ATAT","DNA","DNA",method="exact",direction="unknown",allow_reverse_complement=True)
        self.assertEqual({x.orientation for x in unknown},{"forward_5_to_3","reverse_complement_5_to_3"})

    def test_each_operation_and_query_coverage_invariants(self):
        rows=align_v12("ACG","TACGAA","DNA","DNA",method="semi_global",direction="5_to_3",allow_reverse_complement=False)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0].columns[0]["operation"],"reference_left_overhang")
        self.assertTrue(all(c.get("query_position_original") is None for c in rows[0].columns if c["operation"].startswith("reference_")))
        self.assertEqual([c["query_position_original"] for c in rows[0].columns if c.get("query_position_original")],[1,2,3])
        self.assertEqual([c["reference_position"] for c in rows[0].columns if c.get("reference_position")],[1,2,3,4,5,6])
        insertion=align_v12("ATCG","ACG","DNA","DNA",method="global",direction="5_to_3",allow_reverse_complement=False)
        self.assertTrue(any(c["operation"]=="query_insertion" for c in insertion[0].columns))
        ins=next(c for c in insertion[0].columns if c["operation"]=="query_insertion")
        self.assertIsNotNone(ins["query_position_original"])
        self.assertIsNone(ins["reference_position"])
        deletion=align_v12("ACG","ATCG","DNA","DNA",method="global",direction="5_to_3",allow_reverse_complement=False)
        self.assertTrue(any(c["operation"]=="reference_deletion" for c in deletion[0].columns))
        deleted=next(c for c in deletion[0].columns if c["operation"]=="reference_deletion")
        self.assertIsNone(deleted["query_position_original"])
        self.assertIsNotNone(deleted["reference_position"])
        self.assertTrue(all(len({c["alignment_column"] for c in row.columns})==len(row.columns) for row in insertion+deletion))

    def test_mapping_block_identity_splits_gaps_and_invariant_rejects_loss(self):
        columns=[
            {"operation":"aligned_pair","query_position_oriented":1,"reference_position":2},
            {"operation":"query_insertion","query_position_oriented":2,"reference_position":None},
            {"operation":"aligned_pair","query_position_oriented":3,"reference_position":3},
        ]
        _assign_v12_mapping_blocks(columns,"candidate-x")
        self.assertEqual(columns[0]["mapping_block_id"],"candidate-x:block_001")
        self.assertIsNone(columns[1]["mapping_block_id"])
        self.assertEqual(columns[2]["mapping_block_id"],"candidate-x:block_002")
        invalid=[{"operation":"aligned_pair","query_position_original":1,"query_position_oriented":1,"input_position":1,
                  "alignment_column":1,"reference_position":1,"label_seq_id":"1","auth_seq_id":"1","base_certainty":"definite"}]
        with self.assertRaisesRegex(Exception,"query positions"):
            _validate_v12_candidate_columns(invalid,2,1,"bad-candidate","global","forward_5_to_3","5_to_3","7S4U","1","A","A")

    def test_mapping_blocks_fieldwise_cover_gaps_overhangs_discontinuity_and_identity(self):
        columns=[
            {"operation":"reference_left_overhang","query_position_oriented":None,"reference_position":1},
            {"operation":"aligned_pair","query_position_oriented":1,"reference_position":2},
            {"operation":"substitution","query_position_oriented":2,"reference_position":3},
            {"operation":"query_insertion","query_position_oriented":3,"reference_position":None},
            {"operation":"query_insertion","query_position_oriented":4,"reference_position":None},
            {"operation":"aligned_pair","query_position_oriented":5,"reference_position":4},
            {"operation":"reference_deletion","query_position_oriented":None,"reference_position":5},
            {"operation":"reference_deletion","query_position_oriented":None,"reference_position":6},
            {"operation":"aligned_pair","query_position_oriented":6,"reference_position":7},
            {"operation":"aligned_pair","query_position_oriented":7,"reference_position":9},
            {"operation":"reference_right_overhang","query_position_oriented":None,"reference_position":10},
        ]
        _assign_v12_mapping_blocks(columns,"pdb-model-chain-orientation-trace")
        self.assertEqual([c["mapping_block_id"] for c in columns],[
            None,"pdb-model-chain-orientation-trace:block_001","pdb-model-chain-orientation-trace:block_001",
            None,None,"pdb-model-chain-orientation-trace:block_002",None,None,
            "pdb-model-chain-orientation-trace:block_003","pdb-model-chain-orientation-trace:block_004",None,
        ])
        for identity in ("7S4X:model1:labelC:forward:traceA","7S4X:model1:labelD:forward:traceA",
                         "7S4X:model2:labelC:forward:traceA","7S4X:model1:labelC:reverse:traceA",
                         "7S4X:model1:labelC:forward:traceB"):
            independent=[dict(c) for c in columns]
            _assign_v12_mapping_blocks(independent,identity)
            self.assertTrue(all(c.get("mapping_block_id") is None or c["mapping_block_id"].startswith(identity+":") for c in independent))

    def test_column_invariant_rejects_query_reference_order_and_base_corruption(self):
        chain=next(c for c in self.structures["7S4U"].chains if c.biological_role=="TS")
        result=map_sequence_v12(self.adapter,chain.sequence_5_to_3,"DNA",direction="5_to_3",orientation_status="verified",
                                pdb_ids=["7S4U"],role="TS",label_asym_id=chain.label_asym_id,
                                allow_reverse_complement=False,method="exact")
        candidate=result["alignment_candidates"][0]
        original=candidate["alignment"]["columns"]
        kwargs=dict(query_length=len(chain.sequence_5_to_3),reference_length=chain.sequence_length,
                    candidate_id=candidate["candidate_id"],method="exact",orientation="forward_5_to_3",direction="5_to_3",
                    pdb_id="7S4U",model_id=candidate["model_id"],label_asym_id=chain.label_asym_id,auth_asym_id=chain.auth_asym_id,
                    raw_query=chain.sequence_5_to_3,normalized_query=chain.sequence_5_to_3,oriented_query=chain.sequence_5_to_3,
                    reference_sequence=chain.sequence_5_to_3,query_molecule_type="DNA",reference_molecule_type="DNA",
                    pairing_mode="same_type",scoring_parameters=candidate["alignment"]["parameters"])
        _validate_v12_candidate_columns(original,**kwargs)
        query_swapped=[dict(c) for c in original]
        query_swapped[0]["query_position_oriented"],query_swapped[1]["query_position_oriented"] = query_swapped[1]["query_position_oriented"],query_swapped[0]["query_position_oriented"]
        with self.assertRaisesRegex(Exception,"increasing oriented order"):
            _validate_v12_candidate_columns(query_swapped,**kwargs)
        reference_swapped=[dict(c) for c in original]
        reference_swapped[0]["reference_position"],reference_swapped[1]["reference_position"] = reference_swapped[1]["reference_position"],reference_swapped[0]["reference_position"]
        with self.assertRaisesRegex(Exception,"strictly increasing"):
            _validate_v12_candidate_columns(reference_swapped,**kwargs)
        wrong_base=[dict(c) for c in original]
        wrong_base[0]["raw_base"]="N"
        with self.assertRaisesRegex(Exception,"raw_base disagrees"):
            _validate_v12_candidate_columns(wrong_base,**kwargs)

    def test_base_invariant_handles_three_to_five_and_reverse_complement_views(self):
        from cas9scope_mapping.semiglobal import _complement
        chain=next(c for c in self.structures["7S4X"].chains if c.label_asym_id=="C")
        reference=chain.sequence_5_to_3
        cases=[("forward_5_to_3",reference[::-1]),
               ("reverse_complement_5_to_3",_complement(reference,"DNA")[::-1])]
        for expected_orientation,raw_query in cases:
            result=map_sequence_v12(self.adapter,raw_query,"DNA",direction="3_to_5",orientation_status="verified",
                                    pdb_ids=["7S4X"],role="TS",label_asym_id="C",
                                    allow_reverse_complement=True,method="exact")
            self.assertEqual(result["mapping_status"],"exact_unique")
            candidate=result["alignment_candidates"][0]
            self.assertEqual(candidate["mapping_orientation"],expected_orientation)
            positions=candidate["position_mappings"]
            self.assertEqual(len(positions),len(reference))
            self.assertEqual({p["physical_residue_identity"]["label_asym_id"] for p in positions},{"C"})
            if expected_orientation=="forward_5_to_3":
                self.assertEqual((positions[0]["query_position_original"],positions[0]["query_position_oriented"]),(len(reference),1))
                self.assertEqual((positions[-1]["query_position_original"],positions[-1]["query_position_oriented"]),(1,len(reference)))
            else:
                self.assertEqual((positions[0]["query_position_original"],positions[0]["query_position_oriented"]),(1,1))
                self.assertEqual((positions[-1]["query_position_original"],positions[-1]["query_position_oriented"]),(len(reference),len(reference)))

    def test_ambiguous_exact_symbol_does_not_become_definite(self):
        rows=align_v12("R","R","DNA","DNA",method="exact",direction="5_to_3",allow_reverse_complement=False)
        self.assertEqual(rows[0].columns[0]["operation"],"ambiguous_pair")
        self.assertEqual(rows[0].columns[0]["base_certainty"],"ambiguous")

    def test_all_four_real_structures_v12_deposited_sequence_mapping(self):
        targets={
            "7S4U":next(c for c in self.structures["7S4U"].chains if c.biological_role=="TS"),
            "7S4V":next(c for c in self.structures["7S4V"].chains if c.biological_role=="TS"),
            "7S4X":next(c for c in self.structures["7S4X"].chains if c.label_asym_id=="D"),
            "5F9R":next(c for c in self.structures["5F9R"].chains if c.polymer_type=="RNA"),
        }
        for pdb_id,chain in targets.items():
            request=AnalysisRequestV12.model_validate({"schema_version":"1.2","sequence_source":"pdb_polymer","source_reference":{"label_asym_id":chain.label_asym_id},"sequence_raw":chain.sequence_5_to_3,"molecule_type":chain.polymer_type,"sequence_orientation":"5_to_3","pdb_id":pdb_id,"label_asym_id":chain.label_asym_id,"role":chain.biological_role,"alignment_method":"exact","reverse_complement":False})
            result=_mapping_from_sequence_v12(request)
            self.assertEqual(result["analysis_evidence_source"],"pdb_deposited")
            self.assertEqual(result["mapping_status"],"exact_unique" if all(col["base_certainty"]=="definite" for col in result["alignment_columns"] if col.get("input_position") is not None) else "partial")
            self.assertEqual(len(result["alignment_candidates"]),1)
            candidate=result["alignment_candidates"][0]
            self.assertEqual((candidate["pdb_id"],candidate["label_asym_id"],candidate["auth_asym_id"]),(pdb_id,chain.label_asym_id,chain.auth_asym_id))
            self.assertEqual(candidate["reference"]["sequence_length"],chain.sequence_length)
            self.assertEqual(len(candidate["position_mappings"]),len(chain.sequence_5_to_3))
            self.assertEqual([p["query_position_original"] for p in candidate["position_mappings"]],list(range(1,len(chain.sequence_5_to_3)+1)))
            self.assertTrue(all(p["physical_residue_identity"]["label_asym_id"]==chain.label_asym_id for p in candidate["position_mappings"]))
            AnalysisResponseV12.model_validate(result)

    def test_v12_real_7s4x_physical_chains_and_unobserved_positions(self):
        x=self.structures["7S4X"]
        observed=[]
        for label,auth in (("C","C"),("D","c")):
            chain=next(c for c in x.chains if c.label_asym_id==label)
            req=AnalysisRequestV12.model_validate({"schema_version":"1.2","sequence_raw":chain.sequence_5_to_3,"molecule_type":"DNA","sequence_orientation":"5_to_3","pdb_id":"7S4X","role":"TS","label_asym_id":label,"alignment_method":"exact","reverse_complement":False})
            result=_mapping_from_sequence_v12(req)
            self.assertEqual(result["mapping_status"],"exact_unique")
            self.assertEqual({s["label_asym_id"] for s in result["molstar_selections"]},{label})
            self.assertEqual({s["auth_asym_id"] for s in result["molstar_selections"]},{auth})
            observed.append(result)
        self.assertNotEqual(observed[0]["alignment_candidates"][0]["candidate_id"],observed[1]["alignment_candidates"][0]["candidate_id"])
        chain=next(c for c in self.structures["7S4U"].chains if c.biological_role=="TS")
        req=AnalysisRequestV12.model_validate({"schema_version":"1.2","sequence_raw":chain.sequence_5_to_3,"molecule_type":"DNA","sequence_orientation":"5_to_3","pdb_id":"7S4U","role":"TS","label_asym_id":chain.label_asym_id,"alignment_method":"exact","reverse_complement":False})
        result=_mapping_from_sequence_v12(req)
        self.assertTrue(any(p["coordinate_status"]=="unobserved" for p in result["position_mappings"]))
        self.assertTrue(all(s["coordinate_status"]=="observed" for s in result["molstar_selections"]))

    def test_real_reverse_candidate_maps_each_input_position_to_label_residue(self):
        chain=next(c for c in self.structures["7S4X"].chains if c.label_asym_id=="C")
        complement=str.maketrans("ACGTRYSWKMBDHVN","TGCAYRSWMKVHDBN")
        query=chain.sequence_5_to_3.translate(complement)[::-1]
        result=map_sequence_v12(self.adapter,query,"DNA",direction="5_to_3",orientation_status="verified",
                                pdb_ids=["7S4X"],role="TS",label_asym_id="C",allow_reverse_complement=True,method="exact")
        self.assertEqual(result["mapping_status"],"exact_unique")
        candidate=result["alignment_candidates"][0]
        self.assertEqual(candidate["mapping_orientation"],"reverse_complement_5_to_3")
        positions=candidate["position_mappings"]
        self.assertEqual((positions[0]["input_position"],positions[0]["query_position_oriented"],positions[0]["label_seq_id"]),(len(query),1,"1"))
        self.assertEqual((positions[-1]["input_position"],positions[-1]["query_position_oriented"],positions[-1]["label_seq_id"]),(1,len(query),str(len(query))))
        self.assertEqual(result["sequence_raw"],query)
        first_column=candidate["alignment"]["columns"][0]
        self.assertEqual((first_column["raw_base"],first_column["normalized_base"],first_column["oriented_base"]),(query[-1],query[-1],chain.sequence_5_to_3[0]))
        self.assertEqual({s["label_asym_id"] for s in result["molstar_selections"]},{"C"})

    def test_v12_response_json_schema_matches_model(self):
        saved=json.loads((ROOT/"schemas"/"analysis-response-v1.2.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(saved,AnalysisResponseV12.model_json_schema())

    def test_request_wide_candidates_keep_multiple_pdb_and_suppress_selection(self):
        request=AnalysisRequestV12.model_validate({"schema_version":"1.2","sequence_raw":"A","molecule_type":"DNA","sequence_orientation":"5_to_3","pdb_id":"7S4U","pdb_ids":["7S4U","7S4V"],"role":"TS","alignment_method":"exact","reverse_complement":False})
        result=_mapping_from_sequence_v12(request)
        self.assertEqual(result["mapping_status"],"ambiguous")
        self.assertGreaterEqual(len({c["pdb_id"] for c in result["alignment_candidates"]}),2)
        self.assertEqual(result["molstar_selections"],[])
        self.assertTrue(all(c["molstar_selections"]==[] for c in result["alignment_candidates"]))

    def test_5f9r_pdb_source_keeps_gtp_and_unobserved_tail(self):
        rna=next(c for c in self.structures["5F9R"].chains if c.polymer_type=="RNA")
        request=AnalysisRequestV12.model_validate({"schema_version":"1.2","sequence_source":"pdb_polymer","source_reference":{"label_asym_id":rna.label_asym_id},"sequence_raw":rna.sequence_5_to_3,"molecule_type":"RNA","sequence_orientation":"5_to_3","pdb_id":"5F9R","label_asym_id":rna.label_asym_id,"role":"gRNA","alignment_method":"exact","reverse_complement":False})
        result=_mapping_from_sequence_v12(request)
        self.assertEqual(result["analysis_evidence_source"],"pdb_deposited")
        self.assertEqual(result["source_sequence_status"],"verified")
        gtp=next(c for c in result["alignment_columns"] if c.get("label_seq_id")=="1")
        self.assertEqual(gtp["component_id"],"GTP")
        self.assertEqual(gtp["component_kind"],"special_component")
        self.assertEqual(gtp["coordinate_status"],"observed")
        tail=[p for p in result["position_mappings"] if p.get("label_seq_id") in {"117","118"}]
        self.assertEqual({p["coordinate_status"] for p in tail},{"unobserved"})
        self.assertFalse(any(s["label_seq_id"] in {"117","118"} for s in result["molstar_selections"]))

    def test_experimental_oligo_source_is_not_upgraded_when_completeness_unknown(self):
        oligo=next(o for o in self.adapter.load_oligos() if o.oligo_id=="Bravo2022_12-14MM_TS")
        request=AnalysisRequestV12.model_validate({"schema_version":"1.2","sequence_source":"experimental_oligo","source_reference":{"oligo_id":oligo.oligo_id},"sequence_raw":oligo.normalized_sequence,"molecule_type":"DNA","sequence_orientation":"5_to_3","pdb_id":"7S4U","role":"TS","alignment_method":"exact","reverse_complement":False})
        result=_mapping_from_sequence_v12(request)
        self.assertEqual(result["analysis_evidence_source"],"experimental")
        self.assertEqual(result["source_sequence_status"],"unresolved")
        self.assertEqual(result["source_reference"]["completeness"],"unknown")
        self.assertEqual(len(result["normalized_sequence"]),55)

    def test_partial_guide_and_15_17mm_nts_discrepancy_are_not_repaired(self):
        guide=next(o for o in self.adapter.load_oligos() if o.oligo_id=="Bravo2022_sgRNA_construct")
        self.assertEqual((guide.sequence_length,guide.completeness),(18,"partial"))
        self.assertEqual(guide.molecule_type,"RNA")
        self.assertEqual(guide.molecule_type_evidence["sequence_match_status"],"mismatch")
        guide_request=AnalysisRequestV12.model_validate({"schema_version":"1.2","sequence_source":"experimental_oligo","source_reference":{"oligo_id":guide.oligo_id},"sequence_raw":guide.normalized_sequence,"molecule_type":"RNA","sequence_orientation":"5_to_3","pdb_id":"7S4U","role":"gRNA","alignment_method":"exact","reverse_complement":False})
        guide_result=_mapping_from_sequence_v12(guide_request)
        self.assertEqual(guide_result["source_sequence_status"],"partially_verified")
        self.assertEqual(len(guide_result["normalized_sequence"]),18)
        self.assertEqual(guide_result["source_reference"]["molecule_type_evidence"]["sequence_match_status"],"mismatch")
        nts=next(o for o in self.adapter.load_oligos() if o.oligo_id=="Bravo2022_15-17MM_NTS")
        paper_seq="".join(nts.molecule_type_evidence["source_sequence_as_printed"].split()).upper()
        self.assertEqual((len(nts.normalized_sequence),len(paper_seq)),(62,59))
        self.assertEqual(nts.completeness,"unknown")

    def test_v12_api_and_v11_default_and_explicit_compatibility(self):
        chain=next(c for c in self.structures["7S4U"].chains if c.biological_role=="TS")
        base={"sequence_raw":chain.sequence_5_to_3,"molecule_type":"DNA","sequence_orientation":"5_to_3","pdb_id":"7S4U","role":"TS","label_asym_id":chain.label_asym_id,"reverse_complement":False,"pairing_mode":"same_type"}
        default_version,legacy=parse_mapping_request({**base,"alignment_method":"auto"})
        explicit_version,explicit=parse_mapping_request({**base,"schema_version":"1.1","alignment_method":"auto"})
        self.assertEqual((default_version,explicit_version),("1.1","1.1"))
        legacy_dump=legacy.model_dump(); explicit_dump=explicit.model_dump()
        legacy_dump.pop("request_id"); explicit_dump.pop("request_id")
        self.assertEqual(legacy_dump,explicit_dump)
        v12_payload={**base,"schema_version":"1.2","request_id":"synthetic-v12-request","alignment_method":"semi_global","alignment_config_version":"semi_global_v1"}
        request=AnalysisRequestV12.model_validate(v12_payload)
        _,parsed=parse_mapping_request(v12_payload)
        self.assertEqual(parsed,request)
        body=_mapping_from_sequence_v12(request)
        self.assertEqual(body["schema_version"],"1.2")
        self.assertEqual(body["analysis_evidence_source"],"user_supplied")
        self.assertEqual(body["source_sequence_status"],"not_assessed")
        self.assertEqual(body["mapping_status"],"exact_unique")
        self.assertTrue(body["molstar_selections"])
        self.assertEqual(body["alignment_parameters"]["terminal_policy"],"query_global_reference_both_ends_free")
        self.assertTrue(all(column.get("pam_proximal_position") is None for column in body["alignment_columns"]))

    def test_v12_overflow_error_schema_and_v11_auto_golden_contract(self):
        # Legacy algorithm call is an explicit compatibility golden for auto exact-first.
        self.assertEqual(align_sequences("CGT","AACGTAAA","DNA",method="auto",allow_reverse_complement=False)[0].method,"exact")
        fallback=align_sequences("ACGTT","AACGTA","DNA",method="auto",allow_reverse_complement=False)
        self.assertEqual({item.method for item in fallback},{"local"})
        self.assertEqual({item.score for item in fallback},{8.0})
        details=CandidateLimitExceeded().details
        payload=ApiErrorV12(request_id="synthetic-overflow",error_code="candidate_limit_exceeded",message_zh="候选溢出。",details=details).model_dump(mode="json")
        self.assertEqual(payload["schema_version"],"1.2")
        self.assertEqual(payload["error_code"],"candidate_limit_exceeded")
        self.assertFalse(payload["details"]["returned_candidates_complete"])

    def test_method_and_parameter_rejection_are_explicit(self):
        body={"schema_version":"1.2","sequence_raw":"AC","molecule_type":"DNA","sequence_orientation":"unknown","pdb_id":"7S4U","alignment_method":"local"}
        with self.assertRaises(ApiContractError) as ctx: parse_mapping_request(body)
        self.assertEqual(ctx.exception.code,"unsupported_parameter")
        unknown={**body,"alignment_method":"semi_global","schema_version":"9.0"}
        with self.assertRaises(ApiContractError) as ctx: parse_mapping_request(unknown)
        self.assertEqual(ctx.exception.code,"unsupported_version")
        unknown_profile={**body,"alignment_method":"global","alignment_config_version":"future-profile"}
        with self.assertRaises(ApiContractError) as ctx: parse_mapping_request(unknown_profile)
        self.assertEqual(ctx.exception.code,"unsupported_parameter")


if __name__=="__main__":
    unittest.main()

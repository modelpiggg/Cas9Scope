from __future__ import annotations

import itertools
import unittest
from unittest.mock import patch

from cas9scope_mapping import duplex


def request(guide: str, target: str, start: int = 1, end: int | None = None, guide_complete: str = "complete"):
    return {
        "duplex_schema_version": "1.0", "request_id": "synthetic-test",
        "guide": {"sequence_raw": guide, "molecule_type": "RNA", "orientation": "5_to_3", "source": "user_supplied", "completeness": guide_complete},
        "target": {"sequence_raw": target, "molecule_type": "DNA", "orientation": "5_to_3", "strand_role": "TS", "source": "user_supplied", "completeness": "complete", "interval": {"start": start, "end": len(target) if end is None else end, "coordinate_system": "target_ts_5_to_3_1_based_inclusive"}},
    }


def exhaustive_oracle(guide: str, target: str):
    """Independent recursive path enumerator for short synthetic sequences."""
    all_paths = []
    target_view = target[::-1]
    def visit(i, j, previous, score, ops):
        if i == len(guide) and j == len(target_view):
            all_paths.append((score, tuple(ops)))
            return
        if i < len(guide) and j < len(target_view):
            rel, _, val = duplex.classify_pair(guide[i], target_view[j])
            visit(i + 1, j + 1, "P", score + val, ops + [("paired", i + 1, len(target_view) - j)])
        if i < len(guide) and previous in (None, "P", "G"):
            visit(i + 1, j, "G", score + (duplex.SCORE["gap_extend"] if previous == "G" else duplex.SCORE["gap_open"]), ops + [("guide_only_gap", i + 1, None)])
        if j < len(target_view) and previous in (None, "P", "T"):
            visit(i, j + 1, "T", score + (duplex.SCORE["gap_extend"] if previous == "T" else duplex.SCORE["gap_open"]), ops + [("target_only_gap", None, len(target_view) - j)])
    visit(0, 0, None, 0, [])
    best = max(score for score, _ in all_paths)
    return best, {ops for score, ops in all_paths if score == best}


class DuplexClassificationTests(unittest.TestCase):
    def test_scoring_profile_is_immutable(self):
        with self.assertRaises(TypeError):
            duplex.SCORE["match"] = 999
        self.assertEqual(dict(duplex.SCORE), {"match": 2, "definite_mismatch": -3, "gap_open": -5, "gap_extend": -1})

    def test_analysis_and_candidate_identity_include_configuration_but_path_signature_does_not(self):
        req = request("AU", "AT")
        first = duplex.analyze_duplex(req)
        same_again = duplex.analyze_duplex({**req, "request_id": "different-request-id"})
        self.assertEqual(first["analysis_id"], same_again["analysis_id"])
        self.assertEqual(first["candidates"][0]["candidate_id"], same_again["candidates"][0]["candidate_id"])
        self.assertEqual(first["candidates"][0]["optimal_traceback_signature"], same_again["candidates"][0]["optimal_traceback_signature"])
        with patch.object(duplex, "SCORE_PROFILE_VERSION", "1.0.1"):
            another_profile_result = duplex.analyze_duplex(req)
        self.assertNotEqual(first["analysis_id"], another_profile_result["analysis_id"])
        self.assertNotEqual(first["candidates"][0]["candidate_id"], another_profile_result["candidates"][0]["candidate_id"])
        self.assertEqual(first["candidates"][0]["optimal_traceback_signature"], another_profile_result["candidates"][0]["optimal_traceback_signature"])

    def test_singleton_pair_relations_and_scores(self):
        self.assertEqual(duplex.classify_pair("A", "T"), ("wc_compatible", "definite", 2))
        self.assertEqual(duplex.classify_pair("U", "A"), ("wc_compatible", "definite", 2))
        self.assertEqual(duplex.classify_pair("C", "G"), ("wc_compatible", "definite", 2))
        self.assertEqual(duplex.classify_pair("G", "C"), ("wc_compatible", "definite", 2))
        self.assertEqual(duplex.classify_pair("A", "A"), ("definite_mismatch", "definite", -3))

    def test_iupac_possible_and_impossible_are_not_definite(self):
        self.assertEqual(duplex.classify_pair("R", "Y"), ("ambiguous_pair", "ambiguous", 0))
        self.assertEqual(duplex.classify_pair("R", "A"), ("no_canonical_pair_possible", "ambiguous", -3))
        self.assertEqual(duplex.classify_pair("N", "A"), ("ambiguous_pair", "ambiguous", 0))

    def test_complete_iupac_alphabets_and_illegal_cross_alphabet(self):
        dna = "ACGTRYSWKMBDHVN"
        rna = "ACGURYSWKMBDHVN"
        self.assertEqual(duplex.normalize_and_validate(dna, "DNA", "dna"), dna)
        self.assertEqual(duplex.normalize_and_validate(rna, "RNA", "rna"), rna)
        for seq, kind in (("U", "DNA"), ("T", "RNA"), ("A?C", "DNA")):
            with self.assertRaises(duplex.DuplexInputError) as caught:
                duplex.normalize_and_validate(seq, kind, "sequence")
            self.assertEqual(caught.exception.code, "invalid_input")
            self.assertTrue(caught.exception.details["invalid_characters"])
        self.assertEqual(duplex.normalize_and_validate(" a\n c ", "DNA", "dna"), "AC")

    def test_partial_guide_and_unknown_direction_are_rejected(self):
        with self.assertRaises(duplex.DuplexInputError):
            duplex.analyze_duplex(request("AU", "AT", guide_complete="partial"))
        value = request("AU", "AT")
        value["guide"]["orientation"] = "unknown"
        with self.assertRaises(duplex.DuplexInputError):
            duplex.analyze_duplex(value)


class DuplexAlignmentTests(unittest.TestCase):
    def test_target_interval_inclusive_and_traversed_descending(self):
        result = duplex.analyze_duplex(request("ACGU", "AACGTA", 2, 5))
        columns = result["candidates"][0]["alignment_columns"]
        self.assertEqual([c["target_position_5_to_3"] for c in columns], [5, 4, 3, 2])
        self.assertEqual([c["target_interval_local_position"] for c in columns], [4, 3, 2, 1])
        self.assertEqual([c["target_base_raw"] for c in columns], ["T", "G", "C", "A"])
        self.assertEqual(result["target"]["interval"]["start"], 2)
        self.assertEqual(result["target"]["interval"]["end"], 5)

    def test_reverse_antiparallel_walk_without_target_reverse_complement(self):
        result = duplex.analyze_duplex(request("AUGC", "GCAT"))
        cols = result["candidates"][0]["alignment_columns"]
        self.assertEqual([c["guide_position_5_to_3"] for c in cols], [1, 2, 3, 4])
        self.assertEqual([c["target_position_5_to_3"] for c in cols], [4, 3, 2, 1])
        self.assertEqual([c["pair_relation"] for c in cols], ["wc_compatible"] * 4)
        self.assertEqual([c["target_base_raw"] for c in cols], list("TACG"))
        maps = result["candidates"][0]["position_mappings"]
        self.assertEqual([row["alignment_column"] for row in maps["guide"]], [1, 2, 3, 4])
        self.assertEqual([row["alignment_column"] for row in maps["target"]], [1, 2, 3, 4])
        for row in maps["target"]:
            col = cols[row["alignment_column"] - 1]
            self.assertEqual(col["target_position_5_to_3"], row["position_5_to_3"])
            self.assertEqual(row["position_5_to_3"], 1 + row["interval_local_position"] - 1)

    def test_mismatch_columns_count_for_two_sided_coverage_not_wc(self):
        result = duplex.analyze_duplex(request("AAA", "TTG"))
        candidate = result["candidates"][0]
        summary = candidate["summary"]
        self.assertEqual(summary["two_sided_alignment_column_count"], 3)
        self.assertEqual(summary["pair_relation_counts"]["definite_mismatch"], 1)
        self.assertEqual(summary["two_sided_alignment_coverage_status"], "all_positions_have_two_sided_columns")

    def test_mismatch_runs_and_gap_bulge_anchors(self):
        result = duplex.analyze_duplex(request("AUU", "TAT"))
        self.assertIn("definite_mismatch", [c["pair_relation"] for c in result["candidates"][0]["alignment_columns"]])
        # A two-base guide insertion between paired anchors is a putative RNA bulge.
        bulged = duplex.analyze_duplex(request("AAAA", "AAA"))
        cand = next(c for c in bulged["candidates"] if c["bulge_candidates"])
        event = cand["bulge_candidates"][0]
        self.assertEqual(event["candidate_type"], "putative_rna_bulge")
        self.assertEqual(len(event["anchors"]), 2)
        target_bulged = duplex.analyze_duplex(request("AAA", "AAAA"))
        self.assertTrue(any(event["candidate_type"] == "putative_dna_bulge" for candidate in target_bulged["candidates"] for event in candidate["bulge_candidates"]))

    def test_terminal_gap_is_not_bulge(self):
        result = duplex.analyze_duplex(request("AU", "T"))
        for candidate in result["candidates"]:
            self.assertTrue(all(not g["bulge_candidate"] for g in candidate["gap_runs"]))

    def test_all_optimal_tracebacks_match_independent_short_oracle(self):
        fixtures = [("A", "A"), ("A", "T"), ("AU", "TA"), ("AA", "T"), ("A", "TT"), ("AC", "TA"), ("AA", "TTT")]
        fixtures += [("".join(g), "".join(t)) for ng in range(1, 4) for nt in range(1, 4)
                     for g in itertools.product("AU", repeat=ng) for t in itertools.product("AT", repeat=nt)]
        for guide, target in fixtures:
            with self.subTest(guide=guide, target=target):
                expected_score, expected_paths = exhaustive_oracle(guide, target)
                result = duplex.analyze_duplex(request(guide, target))
                actual_paths = set()
                for candidate in result["candidates"]:
                    actual_paths.add(tuple((
                        "paired" if col["operation"] == "paired_column" else col["operation"],
                        col["guide_position_5_to_3"], col["target_position_5_to_3"]
                    ) for col in candidate["alignment_columns"]))
                self.assertEqual(result["candidates"][0]["alignment_score"], expected_score)
                self.assertEqual(actual_paths, expected_paths)

    def test_raw_characters_are_not_overwritten_in_columns(self):
        value = request("a u", "g c a t")
        value["target"]["interval"]["end"] = 4
        result = duplex.analyze_duplex(value)
        columns = [c for c in result["candidates"][0]["alignment_columns"] if c["operation"] == "paired_column"]
        self.assertEqual([c["guide_base_raw"] for c in columns], list("au"))
        self.assertEqual([c["guide_base_normalized"] for c in columns], list("AU"))
        self.assertEqual([c["target_base_raw"] for c in columns], list("ta"))
        self.assertEqual([c["target_base_normalized"] for c in columns], list("TA"))

    def test_no_direct_gap_switching_in_paths(self):
        result = duplex.analyze_duplex(request("AA", "TTT"))
        for candidate in result["candidates"]:
            ops = [c["operation"] for c in candidate["alignment_columns"]]
            for left, right in zip(ops, ops[1:]):
                self.assertNotIn((left, right), (("guide_only_gap", "target_only_gap"), ("target_only_gap", "guide_only_gap")))

    def test_pam_is_unknown_and_source_evidence_not_upgraded(self):
        result = duplex.analyze_duplex(request("AU", "AT"))
        self.assertEqual(result["pam_annotation"], {"status": "unknown", "pam_proximal_position": None, "pam_distal_position": None})
        self.assertEqual(result["guide"]["source_sequence_status"], "not_assessed")
        self.assertEqual(result["target"]["source_sequence_status"], "not_assessed")
        self.assertEqual(result["analysis_evidence_source"], "user_supplied")

    def test_candidate_budget_overflow_returns_no_partial_paths(self):
        with patch.object(duplex, "MAX_OPTIMAL_TRACEBACKS", 1):
            with self.assertRaises(duplex.DuplexTracebackOverflow) as caught:
                duplex.analyze_duplex(request("AA", "T"))
        self.assertTrue(caught.exception.details["overflow"])
        self.assertFalse(caught.exception.details["returned_candidates_complete"])

    def test_candidate_budget_inclusive_boundary_and_first_overflow(self):
        with patch.object(duplex, "MAX_OPTIMAL_TRACEBACKS", 4):
            result = duplex.analyze_duplex(request("AAAA", "AAA"))
        self.assertEqual(result["optimal_candidate_count"], 4)
        with patch.object(duplex, "MAX_OPTIMAL_TRACEBACKS", 3):
            with self.assertRaises(duplex.DuplexTracebackOverflow):
                duplex.analyze_duplex(request("AAAA", "AAA"))


if __name__ == "__main__":
    unittest.main()

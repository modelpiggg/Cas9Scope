export type DuplexCompleteness = 'complete' | 'partial' | 'unknown';
export type DuplexPairRelation = 'wc_compatible' | 'definite_mismatch' | 'ambiguous_pair' | 'no_canonical_pair_possible' | 'unpaired';
export type DuplexPairedRelation = Exclude<DuplexPairRelation, 'unpaired'>;
export type DuplexOperation = 'paired_column' | 'guide_only_gap' | 'target_only_gap';
export type DuplexCoverageStatus = 'all_positions_have_two_sided_columns' | 'some_positions_without_two_sided_column';
export type DuplexInterval = { start: number; end: number; coordinate_system: 'target_ts_5_to_3_1_based_inclusive' };
export type DuplexSourceReference = { source_id?: string | null; title?: string | null; url?: string | null; location?: string | null; [key: string]: unknown };
export type GuideTargetDuplexRequest = {
  duplex_schema_version: '1.0'; request_id: string;
  guide: { sequence_raw: string; molecule_type: 'RNA'; orientation: '5_to_3'; source: 'user_supplied'; completeness: DuplexCompleteness; source_reference?: DuplexSourceReference | null };
  target: { sequence_raw: string; molecule_type: 'DNA'; orientation: '5_to_3'; strand_role: 'TS'; source: 'user_supplied'; completeness: DuplexCompleteness; interval: DuplexInterval; source_reference?: DuplexSourceReference | null };
  scoring_profile_id: 'guide_target_global'; scoring_profile_version: '1.0.0'; max_optimal_tracebacks: 10000;
};
export type DuplexGuideSummary = {
  sequence_raw: string; sequence_normalized: string; molecule_type: 'RNA'; source: 'user_supplied'; source_reference: DuplexSourceReference | null;
  source_completeness: 'complete'; completeness_basis: 'user_declared'; source_sequence_status: 'not_assessed'; orientation: '5_to_3'; orientation_evidence: 'user_declared';
};
export type DuplexTargetSummary = {
  sequence_raw: string; sequence_normalized: string; molecule_type: 'DNA'; source: 'user_supplied'; source_reference: DuplexSourceReference | null;
  source_completeness: DuplexCompleteness; completeness_basis: 'user_declared'; source_sequence_status: 'not_assessed'; orientation: '5_to_3'; orientation_evidence: 'user_declared'; strand_role: 'TS';
  interval: { start: number; end: number; coordinate_system: DuplexInterval['coordinate_system']; status: 'explicit_user_declared'; length: number };
};
export type DuplexAlignmentColumnIdentity = {
  alignment_column: number; operation: DuplexOperation;
  guide_position_5_to_3: number | null; guide_base_raw: string | null; guide_base_normalized: string | null;
  target_position_5_to_3: number | null; target_base_raw: string | null; target_base_normalized: string | null;
  target_interval_local_position: number | null; pair_relation: DuplexPairRelation; base_certainty: 'definite' | 'ambiguous' | 'not_applicable'; pam_proximal_position: null;
};
export type DuplexPositionMapRow = { position_5_to_3: number; alignment_column: number; operation: DuplexOperation; interval_local_position?: number | null };
export type DuplexPositionMappings = { guide: DuplexPositionMapRow[]; target: DuplexPositionMapRow[] };
export type DuplexAnchor = { alignment_column: number; guide_position_5_to_3: number; target_position_5_to_3: number; pair_relation: DuplexPairedRelation };
export type DuplexMismatchRun = { guide_positions_5_to_3: number[]; target_positions_5_to_3: number[]; alignment_columns: number[] };
export type DuplexGapRun = {
  gap_run_id: string; gap_side: 'guide' | 'target'; alignment_columns: number[]; guide_positions_5_to_3: number[]; target_positions_5_to_3: number[];
  terminal_status: 'terminal' | 'internal'; bulge_candidate: boolean; candidate_type: 'putative_rna_bulge' | 'putative_dna_bulge' | null; anchors: DuplexAnchor[];
};
export type DuplexBulgeCandidate = { event_id: string; candidate_type: 'putative_rna_bulge' | 'putative_dna_bulge'; gap_run_id: string; anchors: DuplexAnchor[] };
export type DuplexCandidateSummary = {
  input_guide_length: number; input_target_interval_length: number; two_sided_alignment_column_count: number; guide_positions_in_two_sided_columns: number;
  target_positions_in_two_sided_columns: number; two_sided_alignment_coverage_status: DuplexCoverageStatus; alignment_consumption_status: 'all_interval_positions_consumed';
  pair_relation_counts: Record<DuplexPairedRelation, number>; definite_mismatch_count: number; algorithmic_gap_run_count: number; putative_bulge_candidate_count: number;
};
export type DuplexAlignmentColumn = DuplexAlignmentColumnIdentity;
export type DuplexCandidateIdentity = { candidate_id: string; optimal_traceback_signature: string };
export type DuplexCandidate = DuplexCandidateIdentity & {
  alignment_score: number; alignment_columns: DuplexAlignmentColumn[]; position_mappings: DuplexPositionMappings; mismatch_runs: DuplexMismatchRun[];
  gap_runs: DuplexGapRun[]; bulge_candidates: DuplexBulgeCandidate[]; summary: DuplexCandidateSummary;
};
export type GuideTargetDuplexResponse = {
  duplex_schema_version: '1.0'; request_id: string; analysis_id: string; algorithm_version: string;
  scoring_profile: { profile_id: 'guide_target_global'; profile_version: '1.0.0'; parameters: { match: number; definite_mismatch: number; gap_open: number; gap_extend: number }; gap_formula: 'gap_open + (k - 1) * gap_extend'; terminal_policy: 'global_affine_penalty_no_free_ends'; note: string };
  guide: DuplexGuideSummary; target: DuplexTargetSummary; analysis_evidence_source: 'user_supplied'; analysis_conclusion_scope: 'sequence_level_only_no_experimental_activity_or_structural_claim';
  pam_annotation: { status: 'unknown'; pam_proximal_position: null; pam_distal_position: null };
  alignment_consumption_status: 'all_interval_positions_consumed'; optimal_candidate_count: number; candidates: DuplexCandidate[]; warnings: string[];
};
export type DuplexApiErrorCode = 'invalid_input' | 'unsupported_version' | 'unsupported_parameter' | 'candidate_limit_exceeded' | 'internal_error';
export type DuplexApiError = { duplex_schema_version: '1.0'; request_id?: string | null; error_code: DuplexApiErrorCode; message_zh: string; details: Record<string, unknown> };

export class DuplexRequestError extends Error {
  constructor(public readonly problem: DuplexApiError, status: number) {
    super(problem.message_zh || `Duplex 分析失败（${status}）`);
    this.name = 'DuplexRequestError';
  }
}

export async function analyzeGuideTarget(request: GuideTargetDuplexRequest, signal?: AbortSignal): Promise<GuideTargetDuplexResponse> {
  const response = await fetch('/api/analysis/guide-target', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(request), signal });
  const payload = await response.json().catch(() => null) as GuideTargetDuplexResponse | DuplexApiError | null;
  if (!response.ok) {
    if (payload && 'error_code' in payload && 'message_zh' in payload) throw new DuplexRequestError(payload, response.status);
    throw new Error(`Duplex 分析服务暂不可用（${response.status}）`);
  }
  if (!payload || !('candidates' in payload)) throw new Error('Duplex 分析响应结构无效。');
  return payload;
}

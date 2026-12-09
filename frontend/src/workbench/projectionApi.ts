import type { GuideTargetDuplexRequest } from './duplexApi';

export type ProjectionSource = 'experimental_oligo' | 'pdb_deposited' | 'user_supplied';
export type ProjectionStatus = 'projected_unique' | 'projected_unique_no_coordinate' | 'projected_partial' | 'ambiguous' | 'unresolved' | 'unsupported';
export type ProjectionSelectionStatus = 'available' | 'partial_available' | 'no_coordinate' | 'blocked_ambiguous' | 'blocked_unresolved' | 'user_preview_only' | 'not_requested';
export type ProjectionSideRequest = {
  source: ProjectionSource; pdb_id: string; label_asym_id?: string | null; oligo_id?: string | null;
  alignment_method: 'exact' | 'global' | 'semi_global'; allow_reverse_complement: boolean;
};
export type GuideTargetProjectionRequest = {
  projection_schema_version: '1.0'; request_id: string; duplex_request_snapshot: GuideTargetDuplexRequest;
  expected_analysis_id: string; candidate_id: string; guide_mapping: ProjectionSideRequest; target_mapping: ProjectionSideRequest; preview_partial: boolean;
};
export type ProjectionErrorCode = 'invalid_input' | 'unsupported_version' | 'unsupported_parameter' | 'structure_not_found' | 'chain_not_found' | 'no_sequence_match' | 'ambiguous' | 'candidate_limit_exceeded' | 'data_integrity_error' | 'internal_error';
export type ProjectionError = { projection_schema_version: '1.0'; request_id: string | null; error_code: ProjectionErrorCode; message_zh: string; details: Record<string, unknown> };
export type ProjectionPhysicalResidue = {
  pdb_id: string; model_id: string; label_asym_id: string; label_seq_id: string; auth_asym_id: string; auth_seq_id: string | null;
  insertion_code: string | null; component_id: string; component_kind: 'standard_nucleotide' | 'special_component'; coordinate_status: 'observed' | 'unobserved' | 'not_assessed';
};
export type ProjectionPosition = {
  projection_position_id: string; side: 'guide' | 'target'; original_position: number; interval_local_position: number | null; raw_base: string; normalized_base: string;
  source: ProjectionSource; source_sequence_status: 'verified' | 'partially_verified' | 'unresolved' | 'disputed' | 'not_assessed'; mapping_candidate_id: string;
  mapping_method: string; mapping_orientation: string; mapping_block_id: string | null; mapping_status: string; coordinate_status: 'observed' | 'unobserved' | 'not_assessed';
  physical_residue_identity: ProjectionPhysicalResidue | null; reference_base: string | null; reference_sequence_concordance: string;
};
export type ProjectedAlignmentColumn = {
  alignment_column: number; operation: 'paired_column' | 'guide_only_gap' | 'target_only_gap'; pair_relation: 'wc_compatible' | 'definite_mismatch' | 'ambiguous_pair' | 'no_canonical_pair_possible' | 'unpaired';
  base_certainty: 'definite' | 'ambiguous' | 'not_applicable'; guide_projection_ref: string | null; target_projection_ref: string | null;
  guide_physical_residue: ProjectionPhysicalResidue | null; target_physical_residue: ProjectionPhysicalResidue | null;
  reference_sequence_concordance: { guide: string; target: string }; selection_availability: { guide: boolean; target: boolean };
  molstar_selections: (ProjectionPhysicalResidue & { model_index: number; coordinate_presence: true })[]; structural_claim_scope: 'sequence_reference_position_projection_only';
};
export type ProjectionCandidate = {
  projection_candidate_id: string; guide_mapping_candidate_id: string; target_mapping_candidate_id: string; projection_status: ProjectionStatus;
  selection_status: ProjectionSelectionStatus; physical_topology: 'single_physical_chain' | 'multiple_physical_chain_blocks' | 'not_assessed';
  pdb_id: string; model_id: string; guide_position_refs: string[]; target_position_refs: string[]; alignment_columns: ProjectedAlignmentColumn[];
  molstar_selections: (ProjectionPhysicalResidue & { model_index: number; coordinate_presence: true })[]; highlight_ranges: never[]; unresolved: { side: string; position: number; mapping_status: string }[];
};
export type ProjectionMappingCandidate = {
  candidate_id: string; mapping_status: string; pdb_id: string; model_id: string; label_asym_ids: string[]; positions: ProjectionPosition[];
  source: ProjectionSource; source_sequence_status: 'verified' | 'partially_verified' | 'unresolved' | 'disputed' | 'not_assessed'; source_completeness?: string | null;
  source_reference?: Record<string, unknown> | null; oligo_id?: string | null; physical_topology?: 'single_physical_chain' | 'multiple_physical_chain_blocks' | null;
  mapping_orientation?: string | null; role_evidence_status?: string | null; unresolved?: string[];
};
export type GuideTargetProjectionResponse = {
  projection_schema_version: '1.0'; request_id: string; projection_id: string; duplex_analysis_id: string; duplex_candidate_id: string;
  projection_status: ProjectionStatus; selection_status: ProjectionSelectionStatus; physical_topology: 'single_physical_chain' | 'multiple_physical_chain_blocks' | 'not_assessed';
  pdb_id: string | null; model_id: string | null; mapping_provenance: { guide: Record<string, unknown>; target: Record<string, unknown>; adapter: Record<string, unknown> };
  mapping_candidates: { guide: ProjectionMappingCandidate[]; target: ProjectionMappingCandidate[] }; projection_candidates: ProjectionCandidate[];
  side_positions: ProjectionPosition[]; alignment_columns: ProjectedAlignmentColumn[];
  molstar_selections: (ProjectionPhysicalResidue & { model_index: number; coordinate_presence: true })[]; highlight_ranges: unknown[];
  warnings: string[]; unresolved: { side: string; position: number; mapping_status: string }[]; source_hashes: Record<string, string>;
};

export class ProjectionRequestError extends Error {
  constructor(public readonly problem: ProjectionError, status: number) { super(problem.message_zh || `结构投影失败（${status}）`); this.name = 'ProjectionRequestError'; }
}

export async function projectGuideTarget(request: GuideTargetProjectionRequest, signal?: AbortSignal): Promise<GuideTargetProjectionResponse> {
  const response = await fetch('/api/projections/guide-target', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(request), signal });
  const payload = await response.json().catch(() => null) as GuideTargetProjectionResponse | ProjectionError | null;
  if (!response.ok) {
    if (payload && 'error_code' in payload && 'message_zh' in payload) throw new ProjectionRequestError(payload, response.status);
    throw new Error(`Projection 服务暂不可用（${response.status}）`);
  }
  if (!payload || !('projection_candidates' in payload) || payload.projection_schema_version !== '1.0') throw new Error('Projection 响应契约无效。');
  return payload;
}

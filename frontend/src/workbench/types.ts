export type CoordinateStatus = 'observed' | 'unobserved' | 'not_assessed';
export type ComponentKind = 'standard_nucleotide' | 'special_component';
export type Role = 'protein' | 'gRNA' | 'TS' | 'NTS' | 'unknown';
export type SequenceSource = 'custom' | 'experimental_oligo' | 'pdb_polymer';
export type SequenceOrientation = '5_to_3' | '3_to_5' | 'unknown';
export type MappingStatus = 'exact_unique' | 'partial' | 'ambiguous' | 'unresolved' | 'no_sequence_match' | 'not_assessed';

export interface SourceReference {
  source_id?: string;
  title?: string;
  url?: string;
  source_type?: string;
  location?: string;
  oligo_id?: string;
  label_asym_id?: string;
  [key: string]: unknown;
}

export interface AnalysisRequest {
  request_id: string;
  sequence_source: SequenceSource;
  sequence_raw: string;
  molecule_type: 'DNA' | 'RNA';
  sequence_orientation: SequenceOrientation;
  role: Exclude<Role, 'protein'> | null;
  pdb_id: string;
  label_asym_id: string | null;
  alignment_method: 'auto' | 'exact' | 'global' | 'local';
  reverse_complement: boolean;
  pairing_mode: 'same_type' | 'rna_dna_pairing';
  experimental_condition: string | null;
  source_reference: SourceReference | null;
}

export interface ApiError {
  schema_version: '1.1';
  request_id: string | null;
  error_code: 'invalid_input' | 'unsupported_parameter' | 'structure_not_found' | 'chain_not_found' | 'no_sequence_match' | 'ambiguous' | 'candidate_limit_exceeded' | 'data_integrity_error' | 'internal_error';
  message_zh: string;
  details: Record<string, unknown>;
}

export interface Residue {
  label_seq_id: string;
  auth_seq_id: string | null;
  insertion_code: string | null;
  mon_id: string;
  auth_mon_id: string | null;
  canonical: string | null;
  component_id: string;
  chemical_component_class?: 'standard_nucleotide' | 'special_chemical_component' | 'nonstandard_or_unclassified' | 'not_applicable' | 'unknown';
  component_kind?: ComponentKind;
  atom_count_by_model: Record<string, number>;
  coordinate_status: CoordinateStatus;
  coordinate_presence: boolean;
}

export interface Chain {
  label_asym_id: string;
  auth_asym_id: string;
  entity_id: string;
  polymer_type: 'protein' | 'RNA' | 'DNA' | 'other_polymer' | (string & {});
  role: Role;
  logical_strand_id: string | null;
  segment_id: string | null;
  sequence_5_to_3: string | null;
  sequence_raw?: string;
  sequence_normalized?: string;
  sequence_orientation?: { raw_direction: SequenceOrientation; standard_direction: SequenceOrientation; status: string; source_reference: unknown[] };
  sequence_length: number;
  coordinate_residue_count: number;
  coordinate_coverage: number;
  residues: Residue[];
}

export interface StructureInfo {
  pdb_id: string;
  title: string;
  experimental_method: string[];
  resolution_angstrom: number | null;
  model_count: number;
  source_url: string;
  download_url: string;
  file_size_bytes: number;
  file_sha256: string;
  chains: Chain[];
}

export interface MappingPosition {
  query_id?: string | null;
  molecule_type?: 'DNA' | 'RNA';
  sequence_orientation?: SequenceOrientation;
  orientation_status?: 'verified' | 'unknown' | 'unresolved';
  analysis_evidence_source?: 'experimental' | 'pdb_deposited' | 'user_supplied';
  source_sequence_status?: 'verified' | 'partially_verified' | 'unresolved' | 'disputed' | 'not_assessed';
  query_position_original?: number;
  query_position_oriented?: number;
  input_position: number | null;
  alignment_id?: string | null;
  alignment_score?: number;
  alignment_column: number | null;
  reference_position: number | null;
  pdb_id?: string | null;
  model_id?: string | null;
  label_asym_id?: string | null;
  label_seq_id: string | null;
  auth_asym_id?: string | null;
  auth_seq_id: string | null;
  insertion_code?: string | null;
  component_id?: string | null;
  component_kind?: ComponentKind | null;
  mapping_status: string;
  coordinate_status: CoordinateStatus;
  mapping_orientation: string;
  mapping_method: string;
  mapping_block_id: string | null;
  source_reference: string | Record<string, unknown> | null;
  operation?: 'aligned_pair' | 'substitution' | 'ambiguous_pair' | 'query_insertion' | 'reference_deletion' | 'reference_left_overhang' | 'reference_right_overhang';
  base_certainty?: 'definite' | 'ambiguous' | 'not_applicable';
  raw_base?: string | null;
  normalized_base?: string | null;
  oriented_base?: string | null;
  comparison_base?: string | null;
  physical_residue_identity?: PhysicalResidueIdentity | null;
}

export interface ViewerSelection {
  pdb_id: string;
  model_id: string;
  model_index: number;
  label_asym_id: string;
  label_seq_id: string;
  auth_asym_id: string;
  auth_seq_id: string | null;
  insertion_code: string;
  component_id: string;
  component_kind?: ComponentKind;
  residue_selection: boolean;
  atom_names: string[];
  coordinate_status: CoordinateStatus;
  coordinate_presence: boolean;
}

export interface MappingSegment {
  pdb_id: string;
  label_asym_id: string;
  auth_asym_id: string;
  entity_id: string;
  role: Role;
  logical_strand_id: string | null;
  segment_id: string | null;
  mapping_block_id: string | null;
  mapping_status: string;
  mapping_orientation: string;
  positions: MappingPosition[];
  viewer_selections: ViewerSelection[];
  highlight_ranges: { model_id: string; label_asym_id: string; label_seq_id_start: string; label_seq_id_end: string }[];
}

export interface MappingResult {
  schema_version: '1.1' | string;
  request_id?: string;
  sequence_raw?: string;
  normalized_sequence?: string;
  molecule_type?: 'DNA' | 'RNA';
  input_orientation?: SequenceOrientation;
  normalized_orientation?: '5_to_3' | 'unknown';
  normalization_steps?: string[];
  sequence_source?: SequenceSource;
  source_reference?: SourceReference | null;
  provenance?: Record<string, unknown>;
  alignment_parameters?: Record<string, unknown>;
  alignment_candidates?: Record<string, unknown>[];
  alignment_columns?: (Record<string, unknown> & { operation: string })[];
  position_mappings?: (MappingPosition & { candidate_id?: string; physical_residue_identity?: PhysicalResidueIdentity })[];
  coordinate_status?: Record<string, number>;
  physical_residue_identity?: PhysicalResidueIdentity[];
  molstar_selections?: ViewerSelection[];
  highlight_ranges?: MappingSegment['highlight_ranges'];
  warnings?: string[];
  unresolved?: unknown[];
  confidence_factors?: Record<string, unknown>[];
  viewer_selection_policy?: 'automatic_exact_unique' | 'user_choice_required' | 'not_selectable';
  mapping_status: MappingStatus | string;
  mapping_source?: string;
  pdb_id?: string;
  oligo?: { oligo_id: string; sequence_length: number; verification_status: string };
  segments?: MappingSegment[];
  candidates?: {
    mapping_id?: string;
    mapping_status: string;
    reference: { pdb_id: string; label_asym_id: string; auth_asym_id: string; role: Role; sequence_source: string };
    positions: MappingPosition[];
    viewer_selections: ViewerSelection[];
    viewer_selection_policy?: 'automatic_exact_unique' | 'user_choice_required' | 'not_selectable';
    preview_residue_identities?: PhysicalResidueIdentity[];
    highlight_ranges: MappingSegment['highlight_ranges'];
  }[];
}

export interface PhysicalResidueIdentity {
  pdb_id: string;
  model_id: string;
  label_asym_id: string;
  label_seq_id: string;
  auth_asym_id: string;
  auth_seq_id: string | null;
  insertion_code?: string | null;
  coordinate_status?: CoordinateStatus;
  coordinate_presence?: boolean;
}

export interface Oligo {
  oligo_id: string;
  condition: string;
  strand_role: Role;
  molecule_type?: 'DNA' | 'RNA' | null;
  molecule_type_status?: 'verified' | 'unknown' | string;
  molecule_type_evidence?: {
    source_row?: string;
    evidence_source_id?: string;
    evidence_location?: string;
    sequence_match_status?: 'exact' | 'mismatch' | string;
    sequence_discrepancy_note?: string | null;
    [key: string]: unknown;
  } | null;
  raw_sequence: string | null;
  normalized_sequence: string | null;
  sequence_length: number | null;
  verification_status: string;
  completeness: string;
  sequence_kind?: 'experimental_oligo';
  normalization_steps?: string[];
  paper_mismatch_positions?: string | null;
  sequence_orientation?: SequenceOrientation | null;
  sequence_orientation_status?: string;
  notes?: string[];
  source_reference?: SourceReference;
}

export interface SelectedResidue {
  pdb_id: string;
  model_id: string;
  label_asym_id: string;
  auth_asym_id: string;
  label_seq_id: string;
  auth_seq_id: string | null;
  role: Role;
  mon_id: string;
  component_id: string;
  coordinate_status: CoordinateStatus;
  coordinate_presence: boolean;
  input_position?: number | null;
  mapping_status?: string;
  oligo_position?: number | null;
  candidate_residues?: {
    pdb_id: string;
    model_id: string;
    label_asym_id: string;
    auth_asym_id: string;
    label_seq_id: string;
    auth_seq_id: string | null;
  }[];
}

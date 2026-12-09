"""Versioned API contract models for Cas9Scope phase 6.0."""
from __future__ import annotations

from typing import Any, Literal
from uuid import uuid4

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, StrictInt, model_validator


class SourceReference(BaseModel):
    model_config = ConfigDict(extra="allow")
    source_id: str | None = None
    title: str | None = None
    url: str | None = None
    source_type: str | None = None
    location: str | None = None
    oligo_id: str | None = None
    label_asym_id: str | None = None


class AnalysisRequest(BaseModel):
    """Request for the existing mapping engine; aliases preserve the 5.x API."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    request_id: str = Field(default_factory=lambda: str(uuid4()), min_length=1, max_length=128)
    sequence_source: Literal["custom", "experimental_oligo", "pdb_polymer"] = "custom"
    sequence_raw: str = Field(validation_alias=AliasChoices("sequence_raw", "sequence"), min_length=1, max_length=5000)
    molecule_type: Literal["DNA", "RNA"]
    sequence_orientation: Literal["5_to_3", "3_to_5", "unknown"] = Field(
        default="5_to_3", validation_alias=AliasChoices("sequence_orientation", "direction")
    )
    role: Literal["gRNA", "TS", "NTS", "unknown"] | None = None
    pdb_id: str
    label_asym_id: str | None = None
    alignment_method: Literal["auto", "exact", "global", "local"] = Field(
        default="auto", validation_alias=AliasChoices("alignment_method", "method")
    )
    reverse_complement: bool = Field(
        default=True, validation_alias=AliasChoices("reverse_complement", "allow_reverse_complement")
    )
    pairing_mode: Literal["same_type", "rna_dna_pairing"] = "same_type"
    experimental_condition: str | None = None
    source_reference: SourceReference | None = None

    @model_validator(mode="after")
    def validate_source_reference(self):
        if self.sequence_source == "experimental_oligo" and not (self.source_reference and self.source_reference.oligo_id):
            raise ValueError("experimental_oligo 来源必须提供 source_reference.oligo_id")
        if self.sequence_source == "pdb_polymer" and not (self.label_asym_id or (self.source_reference and self.source_reference.label_asym_id)):
            raise ValueError("pdb_polymer 来源必须提供 label_asym_id")
        return self


class AnalysisRequestV12(BaseModel):
    """Explicit opt-in request contract for the new, isolated mapping engine."""
    model_config = ConfigDict(extra="forbid")
    schema_version: Literal["1.2"]
    request_id: str = Field(default_factory=lambda: str(uuid4()), min_length=1, max_length=128)
    sequence_source: Literal["custom", "experimental_oligo", "pdb_polymer"] = "custom"
    sequence_raw: str = Field(min_length=1, max_length=5000)
    molecule_type: Literal["DNA", "RNA"]
    sequence_orientation: Literal["5_to_3", "3_to_5", "unknown"]
    role: Literal["gRNA", "TS", "NTS", "unknown"] | None = None
    pdb_id: str
    pdb_ids: list[str] | None = Field(default=None, min_length=1, max_length=4)
    label_asym_id: str | None = None
    alignment_method: Literal["exact", "global", "semi_global"] = "semi_global"
    reverse_complement: bool = True
    pairing_mode: Literal["same_type", "rna_dna_pairing"] = "same_type"
    alignment_config_version: Literal["semi_global_v1", "legacy_v1_1"] = "semi_global_v1"
    source_reference: SourceReference | None = None
    experimental_condition: str | None = None

    @model_validator(mode="after")
    def validate_source_reference(self):
        if self.sequence_source == "experimental_oligo" and not (self.source_reference and self.source_reference.oligo_id):
            raise ValueError("experimental_oligo 来源必须提供 source_reference.oligo_id")
        if self.sequence_source == "pdb_polymer" and not (self.label_asym_id or (self.source_reference and self.source_reference.label_asym_id)):
            raise ValueError("pdb_polymer 来源必须提供 label_asym_id")
        return self


class ApiError(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: Literal["1.1"] = "1.1"
    request_id: str | None = None
    error_code: Literal[
        "invalid_input", "unsupported_parameter", "structure_not_found", "chain_not_found",
        "no_sequence_match", "ambiguous", "candidate_limit_exceeded", "data_integrity_error", "internal_error"
    ]
    message_zh: str
    details: dict[str, Any] = Field(default_factory=dict)


class ApiErrorV12(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: Literal["1.2"] = "1.2"
    request_id: str | None = None
    error_code: Literal[
        "invalid_input", "unsupported_version", "unsupported_parameter", "structure_not_found", "chain_not_found",
        "no_sequence_match", "ambiguous", "candidate_limit_exceeded", "data_integrity_error", "internal_error"
    ]
    message_zh: str
    details: dict[str, Any] = Field(default_factory=dict)


class AnalysisResponseV12(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: Literal["1.2"] = "1.2"
    request_id: str
    sequence_raw: str
    normalized_sequence: str
    oriented_sequence_5_to_3: str
    molecule_type: Literal["DNA", "RNA"]
    sequence_orientation: Literal["5_to_3", "3_to_5", "unknown"]
    orientation_status: Literal["verified", "unknown", "unresolved"]
    analysis_evidence_source: Literal["experimental", "pdb_deposited", "user_supplied"]
    source_sequence_status: Literal["verified", "partially_verified", "unresolved", "disputed", "not_assessed"]
    source_reference: dict[str, Any] | None = None
    provenance: dict[str, Any] = Field(default_factory=dict)
    alignment_parameters: dict[str, Any] = Field(default_factory=dict)
    alignment_candidates: list[dict[str, Any]] = Field(default_factory=list)
    alignment_columns: list["AlignmentColumnV12"] = Field(default_factory=list)
    position_mappings: list["PositionMappingV12"] = Field(default_factory=list)
    mapping_status: Literal["exact_unique", "partial", "ambiguous", "unresolved", "no_sequence_match", "not_assessed"]
    viewer_selection_policy: Literal["automatic_exact_unique", "user_choice_required", "not_selectable"] = "not_selectable"
    candidate_ambiguity: str | list[str] = "none"
    molstar_selections: list[dict[str, Any]] = Field(default_factory=list)
    highlight_ranges: list[dict[str, Any]] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    unresolved: list[dict[str, Any]] = Field(default_factory=list)
    confidence_factors: list[dict[str, Any]] = Field(default_factory=list)


class AlignmentColumnV12(BaseModel):
    """One explicit query/reference consumption event in a v1.2 traceback."""
    model_config = ConfigDict(extra="allow")
    query_id: str | None = None
    molecule_type: Literal["DNA", "RNA"] | None = None
    sequence_orientation: Literal["5_to_3", "3_to_5", "unknown"] | None = None
    orientation_status: Literal["verified", "unknown", "unresolved"] | None = None
    analysis_evidence_source: Literal["experimental", "pdb_deposited", "user_supplied"] | None = None
    source_sequence_status: Literal["verified", "partially_verified", "unresolved", "disputed", "not_assessed"] | None = None
    query_position_original: int | None = None
    query_position_oriented: int | None = None
    input_position: int | None = None
    alignment_id: str | None = None
    alignment_score: float | None = None
    alignment_column: int
    operation: Literal[
        "aligned_pair", "substitution", "ambiguous_pair", "query_insertion",
        "reference_deletion", "reference_left_overhang", "reference_right_overhang"
    ]
    raw_base: str | None = None
    normalized_base: str | None = None
    oriented_base: str | None = None
    comparison_base: str | None = None
    reference_base: str | None = None
    reference_position: int | None = None
    pdb_id: str | None = None
    model_id: str | None = None
    model_index: int | None = None
    label_asym_id: str | None = None
    label_seq_id: str | None = None
    auth_asym_id: str | None = None
    auth_seq_id: str | None = None
    insertion_code: str | None = None
    component_id: str | None = None
    component_kind: Literal["standard_nucleotide", "special_component"] | None = None
    coordinate_status: Literal["observed", "unobserved", "not_assessed"]
    physical_residue_identity: dict[str, Any] | None = None
    mapping_status: str | None = None
    mapping_orientation: str | None = None
    mapping_method: str | None = None
    mapping_block_id: str | None = None
    alignment_config_version: str | None = None
    optimal_traceback_signature: str | None = None
    base_certainty: Literal["definite", "ambiguous", "not_applicable"] | None = None
    base_relation: str | None = None
    source_reference: dict[str, Any] | None = None


class PositionMappingV12(BaseModel):
    """Query-indexed mapping row; unmapped insertions keep a null reference identity."""
    model_config = ConfigDict(extra="allow")
    query_id: str | None = None
    molecule_type: Literal["DNA", "RNA"]
    sequence_orientation: Literal["5_to_3", "3_to_5", "unknown"]
    orientation_status: Literal["verified", "unknown", "unresolved"]
    analysis_evidence_source: Literal["experimental", "pdb_deposited", "user_supplied"]
    source_sequence_status: Literal["verified", "partially_verified", "unresolved", "disputed", "not_assessed"]
    alignment_score: float
    query_position_original: int
    query_position_oriented: int
    input_position: int
    alignment_id: str
    alignment_column: int
    reference_position: int | None = None
    pdb_id: str | None = None
    model_id: str | None = None
    label_asym_id: str | None = None
    label_seq_id: str | None = None
    auth_asym_id: str | None = None
    auth_seq_id: str | None = None
    insertion_code: str | None = None
    component_id: str | None = None
    component_kind: Literal["standard_nucleotide", "special_component"] | None = None
    mapping_status: str
    coordinate_status: Literal["observed", "unobserved", "not_assessed"]
    mapping_orientation: str
    mapping_method: str
    mapping_block_id: str | None = None
    source_reference: Any = None
    physical_residue_identity: dict[str, Any] | None = None
    operation: str
    base_certainty: str
    raw_base: str | None = None
    normalized_base: str | None = None
    oriented_base: str | None = None
    comparison_base: str | None = None


class AlignmentColumn(BaseModel):
    model_config = ConfigDict(extra="allow")
    input_position: int | None = None
    reference_position: int | None = None
    alignment_column: int | None = None
    operation: str
    input_symbol: str | None = None
    reference_symbol: str | None = None
    base_relation: str | None = None


class PositionMapping(BaseModel):
    model_config = ConfigDict(extra="allow")
    input_position: int | None = None
    alignment_column: int | None = None
    reference_position: int | None = None
    label_seq_id: str | None = None
    auth_seq_id: str | None = None
    mapping_status: str
    coordinate_status: str
    mapping_orientation: str
    mapping_method: str
    mapping_block_id: str | None = None
    source_reference: Any = None
    physical_residue_identity: dict[str, Any] | None = None


class PhysicalResidueIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid")
    pdb_id: str
    model_id: str
    label_asym_id: str
    label_seq_id: str
    auth_asym_id: str
    auth_seq_id: str | None = None


class DuplexSequenceInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sequence_raw: str = Field(min_length=1, max_length=5000)
    molecule_type: Literal["RNA", "DNA"]
    orientation: Literal["5_to_3"]
    source: Literal["user_supplied"]
    completeness: Literal["complete", "partial", "unknown"]
    source_reference: dict[str, Any] | None = None


class DuplexTargetInterval(BaseModel):
    model_config = ConfigDict(extra="forbid")
    # JSON booleans are Python ints, and Pydantic's lax int accepts strings/floats.
    # StrictInt preserves the API's 1-based integer coordinate contract.
    start: StrictInt = Field(ge=1)
    end: StrictInt = Field(ge=1)
    coordinate_system: Literal["target_ts_5_to_3_1_based_inclusive"]


class DuplexTargetInput(DuplexSequenceInput):
    molecule_type: Literal["DNA"]
    strand_role: Literal["TS"]
    interval: DuplexTargetInterval


class GuideTargetDuplexRequest(BaseModel):
    """Independent pure-sequence duplex contract; does not alter mapping v1.1/v1.2."""
    model_config = ConfigDict(extra="forbid")
    duplex_schema_version: Literal["1.0"]
    request_id: str = Field(min_length=1, max_length=128)
    guide: DuplexSequenceInput
    target: DuplexTargetInput
    scoring_profile_id: Literal["guide_target_global"] = "guide_target_global"
    scoring_profile_version: Literal["1.0.0"] = "1.0.0"
    max_optimal_tracebacks: Literal[10000] = 10000


class GuideTargetDuplexResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    duplex_schema_version: Literal["1.0"] = "1.0"
    request_id: str
    analysis_id: str
    algorithm_version: str
    scoring_profile: "DuplexScoringProfile"
    guide: "DuplexGuideSummary"
    target: "DuplexTargetSummary"
    analysis_evidence_source: Literal["user_supplied"]
    analysis_conclusion_scope: str
    pam_annotation: "DuplexPamAnnotation"
    alignment_consumption_status: Literal["all_interval_positions_consumed"]
    optimal_candidate_count: int
    candidates: list["DuplexCandidate"]
    warnings: list[str]


class DuplexScoringProfile(BaseModel):
    model_config = ConfigDict(extra="forbid")
    profile_id: Literal["guide_target_global"]
    profile_version: Literal["1.0.0"]
    parameters: dict[str, int]
    gap_formula: Literal["gap_open + (k - 1) * gap_extend"]
    terminal_policy: Literal["global_affine_penalty_no_free_ends"]
    note: str


class DuplexPamAnnotation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["unknown"]
    pam_proximal_position: None
    pam_distal_position: None


class DuplexGuideSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sequence_raw: str
    sequence_normalized: str
    molecule_type: Literal["RNA"]
    source: Literal["user_supplied"]
    source_reference: dict[str, Any] | None
    source_completeness: Literal["complete"]
    completeness_basis: Literal["user_declared"]
    source_sequence_status: Literal["not_assessed"]
    orientation: Literal["5_to_3"]
    orientation_evidence: Literal["user_declared"]


class DuplexTargetIntervalSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")
    start: int
    end: int
    coordinate_system: Literal["target_ts_5_to_3_1_based_inclusive"]
    status: Literal["explicit_user_declared"]
    length: int


class DuplexTargetSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sequence_raw: str
    sequence_normalized: str
    molecule_type: Literal["DNA"]
    source: Literal["user_supplied"]
    source_reference: dict[str, Any] | None
    source_completeness: Literal["complete", "partial", "unknown"]
    completeness_basis: Literal["user_declared"]
    source_sequence_status: Literal["not_assessed"]
    orientation: Literal["5_to_3"]
    orientation_evidence: Literal["user_declared"]
    strand_role: Literal["TS"]
    interval: DuplexTargetIntervalSummary


class DuplexAlignmentColumn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    alignment_column: int = Field(ge=1)
    operation: Literal["paired_column", "guide_only_gap", "target_only_gap"]
    guide_position_5_to_3: int | None
    guide_base_raw: str | None
    guide_base_normalized: str | None
    target_position_5_to_3: int | None
    target_base_raw: str | None
    target_base_normalized: str | None
    target_interval_local_position: int | None
    pair_relation: Literal["wc_compatible", "definite_mismatch", "ambiguous_pair", "no_canonical_pair_possible", "unpaired"]
    base_certainty: Literal["definite", "ambiguous", "not_applicable"]
    pam_proximal_position: None


class DuplexPositionMapRow(BaseModel):
    model_config = ConfigDict(extra="forbid")
    position_5_to_3: int = Field(ge=1)
    alignment_column: int = Field(ge=1)
    operation: Literal["paired_column", "guide_only_gap", "target_only_gap"]
    interval_local_position: int | None = None


class DuplexAnchor(BaseModel):
    model_config = ConfigDict(extra="forbid")
    alignment_column: int = Field(ge=1)
    guide_position_5_to_3: int = Field(ge=1)
    target_position_5_to_3: int = Field(ge=1)
    pair_relation: Literal["wc_compatible", "definite_mismatch", "ambiguous_pair", "no_canonical_pair_possible"]


class DuplexGapRun(BaseModel):
    model_config = ConfigDict(extra="forbid")
    gap_run_id: str
    gap_side: Literal["guide", "target"]
    alignment_columns: list[int]
    guide_positions_5_to_3: list[int]
    target_positions_5_to_3: list[int]
    terminal_status: Literal["terminal", "internal"]
    bulge_candidate: bool
    candidate_type: Literal["putative_rna_bulge", "putative_dna_bulge"] | None
    anchors: list[DuplexAnchor]


class DuplexMismatchRun(BaseModel):
    model_config = ConfigDict(extra="forbid")
    guide_positions_5_to_3: list[int]
    target_positions_5_to_3: list[int]
    alignment_columns: list[int]


class DuplexCandidateSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")
    input_guide_length: int
    input_target_interval_length: int
    two_sided_alignment_column_count: int
    guide_positions_in_two_sided_columns: int
    target_positions_in_two_sided_columns: int
    two_sided_alignment_coverage_status: Literal["all_positions_have_two_sided_columns", "some_positions_without_two_sided_column"]
    alignment_consumption_status: Literal["all_interval_positions_consumed"]
    pair_relation_counts: dict[str, int]
    definite_mismatch_count: int
    algorithmic_gap_run_count: int
    putative_bulge_candidate_count: int


class DuplexBulgeCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    event_id: str
    candidate_type: Literal["putative_rna_bulge", "putative_dna_bulge"]
    gap_run_id: str
    anchors: list[DuplexAnchor]


class DuplexCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    candidate_id: str
    alignment_score: int
    optimal_traceback_signature: str
    alignment_columns: list[DuplexAlignmentColumn]
    position_mappings: "DuplexPositionMappings"
    mismatch_runs: list[DuplexMismatchRun]
    gap_runs: list[DuplexGapRun]
    bulge_candidates: list[DuplexBulgeCandidate]
    summary: DuplexCandidateSummary


class DuplexPositionMappings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    guide: list[DuplexPositionMapRow]
    target: list[DuplexPositionMapRow]


class GuideTargetDuplexError(BaseModel):
    model_config = ConfigDict(extra="forbid")
    duplex_schema_version: Literal["1.0"] = "1.0"
    request_id: str | None = None
    error_code: Literal["invalid_input", "unsupported_version", "unsupported_parameter", "candidate_limit_exceeded", "internal_error"]
    message_zh: str
    details: dict[str, Any] = Field(default_factory=dict)


GuideTargetDuplexResponse.model_rebuild()
DuplexCandidate.model_rebuild()


class MolstarSelection(BaseModel):
    model_config = ConfigDict(extra="allow")
    pdb_id: str
    model_id: str
    model_index: int
    label_asym_id: str
    label_seq_id: str
    auth_asym_id: str
    auth_seq_id: str | None = None
    coordinate_status: Literal["observed", "unobserved", "not_assessed"]
    coordinate_presence: bool
    component_id: str | None = None
    component_kind: Literal["standard_nucleotide", "special_component"] | None = None


class MappingCandidateV11(BaseModel):
    """Additive v1.1 candidate fields for safe default selection/preview policy."""
    model_config = ConfigDict(extra="allow")
    mapping_id: str | None = None
    mapping_status: str = "unresolved"
    reference: dict[str, Any] = Field(default_factory=dict)
    positions: list[dict[str, Any]] = Field(default_factory=list)
    viewer_selection_policy: Literal["automatic_exact_unique", "user_choice_required", "not_selectable"] = "not_selectable"
    preview_residue_identities: list[dict[str, Any]] = Field(default_factory=list)
    viewer_selections: list[MolstarSelection] = Field(default_factory=list)
    highlight_ranges: list[dict[str, Any]] = Field(default_factory=list)


class AnalysisResponse(BaseModel):
    """Stable envelope; legacy mapper fields remain during frontend migration."""
    model_config = ConfigDict(extra="allow")
    schema_version: Literal["1.1"] = "1.1"
    request_id: str
    sequence_raw: str
    normalized_sequence: str
    molecule_type: Literal["DNA", "RNA"]
    input_orientation: Literal["5_to_3", "3_to_5", "unknown"]
    normalized_orientation: Literal["5_to_3", "unknown"]
    normalization_steps: list[str] = Field(default_factory=list)
    sequence_source: Literal["custom", "experimental_oligo", "pdb_polymer"]
    source_reference: SourceReference | None = None
    provenance: dict[str, Any] = Field(default_factory=dict)
    alignment_parameters: dict[str, Any] = Field(default_factory=dict)
    alignment_candidates: list[dict[str, Any]] = Field(default_factory=list)
    alignment_columns: list[AlignmentColumn] = Field(default_factory=list)
    position_mappings: list[PositionMapping] = Field(default_factory=list)
    mapping_status: str
    viewer_selection_policy: Literal["automatic_exact_unique", "user_choice_required", "not_selectable"] = "not_selectable"
    candidates: list[MappingCandidateV11] = Field(default_factory=list)
    coordinate_status: dict[str, int] = Field(default_factory=dict)
    physical_residue_identity: list[PhysicalResidueIdentity] = Field(default_factory=list)
    molstar_selections: list[MolstarSelection] = Field(default_factory=list)
    highlight_ranges: list[dict[str, Any]] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    unresolved: list[dict[str, Any]] = Field(default_factory=list)
    confidence_factors: list[dict[str, Any]] = Field(default_factory=list)


class ApiHealth(BaseModel):
    status: Literal["ok"]
    pdb_ids: list[str]


# Projection v1.0 is deliberately separate from Mapping v1.1/v1.2 and Duplex v1.0.
class ProjectionSideMappingRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source: Literal["experimental_oligo", "pdb_deposited", "user_supplied"]
    pdb_id: str
    label_asym_id: str | None = None
    oligo_id: str | None = None
    alignment_method: Literal["exact", "global", "semi_global"] = "semi_global"
    allow_reverse_complement: bool = True

    @model_validator(mode="after")
    def source_reference_required(self):
        if self.source == "experimental_oligo" and not self.oligo_id:
            raise ValueError("experimental_oligo 来源必须提供可信 oligo_id")
        if self.source == "pdb_deposited" and not self.label_asym_id:
            raise ValueError("pdb_deposited 来源必须提供 label_asym_id")
        return self


class GuideTargetProjectionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    projection_schema_version: Literal["1.0"]
    request_id: str = Field(min_length=1, max_length=128)
    duplex_request_snapshot: GuideTargetDuplexRequest
    expected_analysis_id: str
    candidate_id: str
    guide_mapping: ProjectionSideMappingRequest
    target_mapping: ProjectionSideMappingRequest
    preview_partial: bool = False


class ProjectionError(BaseModel):
    model_config = ConfigDict(extra="forbid")
    projection_schema_version: Literal["1.0"] = "1.0"
    request_id: str | None = None
    error_code: Literal[
        "invalid_input", "unsupported_version", "unsupported_parameter", "structure_not_found",
        "chain_not_found", "no_sequence_match", "ambiguous", "candidate_limit_exceeded",
        "data_integrity_error", "internal_error"
    ]
    message_zh: str
    details: dict[str, Any] = Field(default_factory=dict)


class ProjectionPhysicalResidue(BaseModel):
    model_config = ConfigDict(extra="forbid")
    pdb_id: str
    model_id: str
    label_asym_id: str
    label_seq_id: str
    auth_asym_id: str
    auth_seq_id: str | None
    insertion_code: str | None
    component_id: str
    component_kind: Literal["standard_nucleotide", "special_component"]
    coordinate_status: Literal["observed", "unobserved", "not_assessed"]


class ProjectionMolstarSelection(ProjectionPhysicalResidue):
    model_index: int
    coordinate_presence: Literal[True]


class ProjectionSidePosition(BaseModel):
    model_config = ConfigDict(extra="forbid")
    projection_position_id: str
    side: Literal["guide", "target"]
    original_position: int
    interval_local_position: int | None
    raw_base: str
    normalized_base: str
    source: Literal["experimental_oligo", "pdb_deposited", "user_supplied"]
    source_sequence_status: Literal["verified", "partially_verified", "unresolved", "disputed", "not_assessed"]
    mapping_candidate_id: str
    mapping_method: str
    mapping_orientation: str
    mapping_block_id: str | None
    mapping_status: str
    coordinate_status: Literal["observed", "unobserved", "not_assessed"]
    physical_residue_identity: ProjectionPhysicalResidue | None
    reference_base: str | None
    reference_sequence_concordance: str


class ProjectionAlignmentColumn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    alignment_column: int
    operation: Literal["paired_column", "guide_only_gap", "target_only_gap"]
    pair_relation: Literal["wc_compatible", "definite_mismatch", "ambiguous_pair", "no_canonical_pair_possible", "unpaired"]
    base_certainty: Literal["definite", "ambiguous", "not_applicable"]
    guide_projection_ref: str | None
    target_projection_ref: str | None
    guide_physical_residue: ProjectionPhysicalResidue | None
    target_physical_residue: ProjectionPhysicalResidue | None
    reference_sequence_concordance: dict[str, str]
    selection_availability: dict[str, bool]
    molstar_selections: list[ProjectionMolstarSelection]
    structural_claim_scope: Literal["sequence_reference_position_projection_only"]


class ProjectionCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    projection_candidate_id: str
    guide_mapping_candidate_id: str
    target_mapping_candidate_id: str
    projection_status: Literal["projected_unique", "projected_unique_no_coordinate", "projected_partial", "ambiguous", "unresolved", "unsupported"]
    selection_status: Literal["available", "partial_available", "no_coordinate", "blocked_ambiguous", "blocked_unresolved", "user_preview_only", "not_requested"]
    physical_topology: Literal["single_physical_chain", "multiple_physical_chain_blocks", "not_assessed"]
    pdb_id: str
    model_id: str
    guide_position_refs: list[str]
    target_position_refs: list[str]
    alignment_columns: list[ProjectionAlignmentColumn]
    molstar_selections: list[ProjectionMolstarSelection]
    highlight_ranges: list[dict[str, Any]]
    unresolved: list[dict[str, Any]]


class ProjectionMappingCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    candidate_id: str
    mapping_status: str
    pdb_id: str
    model_id: str
    label_asym_ids: list[str]
    positions: list[ProjectionSidePosition]
    source: Literal["experimental_oligo", "pdb_deposited", "user_supplied"]
    source_sequence_status: Literal["verified", "partially_verified", "unresolved", "disputed", "not_assessed"]
    source_completeness: str | None = None
    source_reference: dict[str, Any] | None = None
    oligo_id: str | None = None
    physical_topology: Literal["single_physical_chain", "multiple_physical_chain_blocks"] | None = None
    mapping_orientation: str | None = None
    role_evidence_status: str | None = None
    unresolved: list[str] = Field(default_factory=list)


class GuideTargetProjectionResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    projection_schema_version: Literal["1.0"] = "1.0"
    request_id: str
    projection_id: str
    duplex_analysis_id: str
    duplex_candidate_id: str
    projection_status: Literal["projected_unique", "projected_unique_no_coordinate", "projected_partial", "ambiguous", "unresolved", "unsupported"]
    selection_status: Literal["available", "partial_available", "no_coordinate", "blocked_ambiguous", "blocked_unresolved", "user_preview_only", "not_requested"]
    physical_topology: Literal["single_physical_chain", "multiple_physical_chain_blocks", "not_assessed"]
    pdb_id: str | None = None
    model_id: str | None = None
    mapping_provenance: dict[str, Any]
    mapping_candidates: dict[Literal["guide", "target"], list[ProjectionMappingCandidate]]
    projection_candidates: list[ProjectionCandidate]
    side_positions: list[ProjectionSidePosition]
    alignment_columns: list[ProjectionAlignmentColumn]
    molstar_selections: list[ProjectionMolstarSelection]
    highlight_ranges: list[dict[str, Any]]
    warnings: list[str] = Field(default_factory=list)
    unresolved: list[dict[str, Any]] = Field(default_factory=list)
    source_hashes: dict[str, str] = Field(default_factory=dict)


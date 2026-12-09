import type { MappingPosition, MappingResult, SelectedResidue } from './types';

export interface LocatedMappingPosition {
  position: MappingPosition;
  pdb_id: string;
  model_id: string;
  label_asym_id: string;
  auth_asym_id: string;
  candidate_status: string;
}

export function locatedPositions(result: MappingResult | null): LocatedMappingPosition[] {
  if (!result) return [];
  const fromBlock = (block: {
    pdb_id: string;
    label_asym_id: string;
    auth_asym_id: string;
    positions: MappingPosition[];
    viewer_selections?: { model_id: string; label_asym_id: string; label_seq_id: string }[];
    mapping_status: string;
  }) => block.positions.map(position => {
    const selection = block.viewer_selections?.find(item => item.label_asym_id === block.label_asym_id && item.label_seq_id === position.label_seq_id);
    return {
      position,
      pdb_id: block.pdb_id,
      model_id: selection?.model_id ?? '1',
      label_asym_id: block.label_asym_id,
      auth_asym_id: block.auth_asym_id,
      candidate_status: block.mapping_status,
    };
  });
  return [
    ...(result.segments ?? []).flatMap(fromBlock),
    ...(result.candidates ?? []).flatMap(candidate => fromBlock({
      pdb_id: candidate.reference.pdb_id,
      label_asym_id: candidate.reference.label_asym_id,
      auth_asym_id: candidate.reference.auth_asym_id,
      positions: candidate.positions,
      viewer_selections: candidate.viewer_selections,
      mapping_status: candidate.mapping_status,
    })),
  ];
}

export function physicalResidueKey(item: Pick<LocatedMappingPosition, 'pdb_id' | 'model_id' | 'label_asym_id' | 'position'>): string {
  return [item.pdb_id, item.model_id, item.label_asym_id, item.position.label_seq_id ?? ''].join('|');
}

export function uniqueLocatedResidues(items: LocatedMappingPosition[]): LocatedMappingPosition[] {
  return [...new Map(items.map(item => [physicalResidueKey(item), item])).values()];
}

export function positionsForInput(result: MappingResult | null, inputPosition: number): LocatedMappingPosition[] {
  return uniqueLocatedResidues(locatedPositions(result).filter(item =>
    item.position.input_position === inputPosition && item.position.reference_position !== null && item.position.label_seq_id !== null,
  ));
}

export function inputPositionsForResidue(result: MappingResult | null, residue: SelectedResidue): LocatedMappingPosition[] {
  const matches = locatedPositions(result).filter(item =>
    item.pdb_id === residue.pdb_id && item.model_id === residue.model_id &&
    item.label_asym_id === residue.label_asym_id && item.position.label_seq_id === residue.label_seq_id &&
    item.position.input_position !== null,
  );
  return [...new Map(matches.map(item => [`${physicalResidueKey(item)}|${item.position.input_position}`, item])).values()];
}

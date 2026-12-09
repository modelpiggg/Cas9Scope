import { lazy, Suspense, useCallback, useEffect, useMemo, useRef, useState } from 'react';
const molstarViewerModule = import('./MolstarViewer');
const MolstarViewer = lazy(() => molstarViewerModule);
import DuplexAnalysisPanel from './DuplexAnalysisPanel';
import { loadOligos, loadStructures, mapInput } from './api';
import type { AnalysisRequest, Chain, MappingResult, Oligo, PhysicalResidueIdentity, Role, SelectedResidue, SequenceOrientation, StructureInfo } from './types';
import { inputPositionsForResidue, positionsForInput } from './linkage';

type SourceMode = 'polymer' | 'oligo' | 'custom';
type AlignmentMethod = 'auto' | 'exact' | 'global' | 'local';
type PairingMode = 'same_type' | 'rna_dna_pairing';
type RoleFilter = Exclude<Role, 'protein'> | 'all';
const ROLE_LABEL: Record<Role, string> = { protein: 'Cas9 蛋白', gRNA: 'gRNA', TS: '目标链 TS', NTS: '非目标链 NTS', unknown: '待核验核酸链' };
const ROLE_CLASS: Record<Role, string> = { protein: 'protein', gRNA: 'grna', TS: 'ts', NTS: 'nts', unknown: 'unknown' };
const STATUS_LABEL: Record<string, string> = {
  exact_unique: '唯一精确映射', partial: '部分映射', ambiguous: '存在多个候选', unresolved: '待核验',
  no_sequence_match: '未找到序列匹配', no_coordinate: '无原子坐标', not_assessed: '尚未评估',
};
const VERIFIED_OLIGO_ORIENTATION_STATES = new Set([
  'sequence listed 5_to_3 in primary table',
  'disclosed spacer is 5_to_3',
]);
const VERIFIED_POLYMER_ORIENTATION_STATES = new Set(['declared_in_chain_manifest']);

function mappingForChain(result: MappingResult | null, chain: Chain): MappingResult | null {
  if (!result) return null;
  if (result.mapping_source === 'experimental_oligo') return result;
  const candidates = result.candidates?.filter(item => item.reference.label_asym_id === chain.label_asym_id) ?? [];
  if (candidates.length === 0) return null;
  return { ...result, mapping_status: candidates.length > 1 ? 'ambiguous' : candidates[0].mapping_status, candidates };
}

function mappingPosition(result: MappingResult | null, inputPosition: number, labelAsymId: string) {
  const positions = positionsForInput(result, inputPosition).filter(item => item.label_asym_id === labelAsymId);
  if (result?.mapping_status === 'ambiguous' || positions.some(item => item.candidate_status === 'ambiguous' || item.position.mapping_status === 'ambiguous')) return undefined;
  return positions.length === 1 ? positions[0] : undefined;
}

function initialRole(structure: StructureInfo) {
  return structure.chains.find(chain => chain.polymer_type === 'DNA' || chain.polymer_type === 'RNA')?.role ?? 'TS';
}

function normalizeOnly(raw: string) { return raw.replace(/\s/g, '').toUpperCase(); }
function isNucleicPolymer(type: string): type is 'DNA' | 'RNA' { return type === 'DNA' || type === 'RNA'; }
function hasVerifiedOligoOrientation(oligo: Oligo | undefined) {
  const status = oligo?.sequence_orientation_status ?? '';
  return oligo?.sequence_orientation === '5_to_3' && VERIFIED_OLIGO_ORIENTATION_STATES.has(status);
}
function hasVerifiedPolymerSequence(chain: Chain | undefined) {
  if (!chain || !isNucleicPolymer(chain.polymer_type) || !chain.sequence_5_to_3 || !chain.sequence_normalized) return false;
  const orientation = chain.sequence_orientation;
  return orientation?.raw_direction === '5_to_3'
    && orientation.standard_direction === '5_to_3'
    && VERIFIED_POLYMER_ORIENTATION_STATES.has(orientation.status)
    && Array.isArray(orientation.source_reference) && orientation.source_reference.length > 0
    && chain.sequence_5_to_3 === chain.sequence_normalized
    && chain.sequence_5_to_3.length === chain.sequence_length;
}
function validateSequence(raw: string, type: 'DNA' | 'RNA' | null) {
  const normalized = normalizeOnly(raw);
  const allowed = type === 'DNA' ? 'ACGTRYSWKMBDHVN' : type === 'RNA' ? 'ACGURYSWKMBDHVN' : 'ACGTURYSWKMBDHVN';
  const bad: { symbol: string; position: number }[] = [];
  let position = 0;
  for (const char of raw) if (!/\s/.test(char)) { position += 1; if (!allowed.includes(char.toUpperCase())) bad.push({ symbol: char, position }); }
  return { normalized, bad, empty: normalized.length === 0, tooLong: raw.length > 5000, ambiguous: [...normalized].some(base => !'ACGTU'.includes(base)) };
}

export default function App() {
  const [structures, setStructures] = useState<StructureInfo[]>([]);
  const [oligos, setOligos] = useState<Oligo[]>([]);
  const [pdbId, setPdbId] = useState('7S4U');
  const [role, setRole] = useState<Role>('TS');
  const [labelChain, setLabelChain] = useState<string | null>(null);
  const [sourceMode, setSourceMode] = useState<SourceMode>('custom');
  const [oligoId, setOligoId] = useState('');
  const [customSequence, setCustomSequence] = useState('');
  const [customType, setCustomType] = useState<'DNA' | 'RNA'>('DNA');
  const [customOrientation, setCustomOrientation] = useState<SequenceOrientation>('unknown');
  const [roleFilter, setRoleFilter] = useState<RoleFilter>('all');
  const [alignmentMethod, setAlignmentMethod] = useState<AlignmentMethod>('auto');
  const [reverseComplement, setReverseComplement] = useState(true);
  const [pairingMode, setPairingMode] = useState<PairingMode>('same_type');
  const [polymerLabelChain, setPolymerLabelChain] = useState('');
  const [customSourceDescription, setCustomSourceDescription] = useState('');
  const [submittedRequest, setSubmittedRequest] = useState<{ key: string; request: AnalysisRequest } | null>(null);
  const [mappingState, setMappingState] = useState<{ key: string; result: MappingResult } | null>(null);
  const [selected, setSelected] = useState<SelectedResidue | null>(null);
  const [selectedPosition, setSelectedPosition] = useState<number | null>(null);
  const [selectionEnabled, setSelectionEnabled] = useState(false);
  const [candidatePreview, setCandidatePreview] = useState<{ candidateId: string; identities: PhysicalResidueIdentity[] } | null>(null);
  const [pendingReverseSelection, setPendingReverseSelection] = useState<SelectedResidue | null>(null);
  const [projectionClickedResidue, setProjectionClickedResidue] = useState<SelectedResidue | null>(null);
  const [viewerState, setViewerState] = useState<{ status: 'loading' | 'ready' | 'error'; message?: string }>({ status: 'loading' });
  const [pageError, setPageError] = useState<string | null>(null);
  const [isMapping, setIsMapping] = useState(false);
  const preserveViewerResidueRef = useRef(false);

  useEffect(() => {
    const controller = new AbortController();
    Promise.all([loadStructures(controller.signal), loadOligos(controller.signal)])
      .then(([items, sourceOligos]) => { setStructures(items); setOligos(sourceOligos); })
      .catch(error => { if (!controller.signal.aborted) setPageError(error instanceof Error ? error.message : '无法读取结构数据'); });
    return () => controller.abort();
  }, []);

  const structure = structures.find(item => item.pdb_id === pdbId);
  const roleChains = useMemo(() => structure?.chains.filter(chain => chain.role === role && isNucleicPolymer(chain.polymer_type)) ?? [], [structure, role]);
  const activeChain = roleChains.find(chain => chain.label_asym_id === labelChain) ?? roleChains[0];
  const availableOligos = useMemo(() => oligos.filter(item => item.normalized_sequence), [oligos]);
  const sourceChain = structure?.chains.find(chain => chain.label_asym_id === polymerLabelChain && isNucleicPolymer(chain.polymer_type));
  const selectedOligo = oligos.find(item => item.oligo_id === oligoId);
  const effectiveSequence = sourceMode === 'custom' ? customSequence : sourceMode === 'oligo' ? (selectedOligo?.normalized_sequence ?? '') : (sourceChain?.sequence_5_to_3 ?? '');
  const effectiveType: 'DNA' | 'RNA' | null = sourceMode === 'oligo' ? (isNucleicPolymer(selectedOligo?.molecule_type ?? '') ? selectedOligo!.molecule_type! : null) : sourceMode === 'polymer' ? (isNucleicPolymer(sourceChain?.polymer_type ?? '') ? sourceChain!.polymer_type as 'DNA' | 'RNA' : null) : customType;
  const effectiveOrientation: SequenceOrientation = sourceMode === 'custom'
    ? customOrientation
    : sourceMode === 'oligo'
      ? (hasVerifiedOligoOrientation(selectedOligo) ? '5_to_3' : 'unknown')
      : (hasVerifiedPolymerSequence(sourceChain) ? '5_to_3' : 'unknown');
  const validation = validateSequence(effectiveSequence, effectiveType);
  const rawSourceSequence = sourceMode === 'custom' ? customSequence : sourceMode === 'oligo' ? (selectedOligo?.raw_sequence ?? '') : (sourceChain?.sequence_raw ?? '');
  const mappingKey = JSON.stringify([structure?.pdb_id, role, activeChain?.label_asym_id, sourceMode, oligoId, customSequence, customType, effectiveOrientation, roleFilter, alignmentMethod, reverseComplement, pairingMode, polymerLabelChain, customSourceDescription]);
  const mapping = mappingState?.key === mappingKey ? mappingState.result : null;

  useEffect(() => {
    if (!structure) return;
    const nextRole = initialRole(structure);
    setRole(nextRole);
    const nextChain = structure.chains.find(chain => chain.role === nextRole);
    setLabelChain(nextChain?.label_asym_id ?? null);
    setSelected(null);
    setSelectionEnabled(false);
    setCandidatePreview(null);
    setSelectedPosition(null);
    const defaultOligo = oligos.find(item => item.strand_role === nextRole && item.normalized_sequence && item.condition.includes(pdbId === '7S4X' ? '18-20' : '12-14'));
    setOligoId(defaultOligo?.oligo_id ?? '');
    setSourceMode('custom');
    setMappingState(null);
    setSubmittedRequest(null);
    const firstNucleic = structure.chains.find(chain => isNucleicPolymer(chain.polymer_type));
    setPolymerLabelChain(firstNucleic?.label_asym_id ?? '');
  }, [pdbId, structure?.pdb_id, oligos]);

  useEffect(() => {
    if (!submittedRequest || submittedRequest.key !== mappingKey) { setIsMapping(false); return; }
    const controller = new AbortController();
    setIsMapping(true);
    mapInput(submittedRequest.request, controller.signal)
      .then(result => { if (!controller.signal.aborted) setMappingState({ key: mappingKey, result }); })
      .catch(error => { if (!controller.signal.aborted) setPageError(error instanceof Error ? error.message : '分析请求失败，请稍后重试。'); })
      .finally(() => { if (!controller.signal.aborted) setIsMapping(false); });
    return () => controller.abort();
  }, [submittedRequest, mappingKey]);

  useEffect(() => {
    if (submittedRequest?.key !== mappingKey) {
      setMappingState(null);
      if (submittedRequest) setSubmittedRequest(null);
    }
    setPageError(null);
    const preserveViewerResidue = preserveViewerResidueRef.current;
    if (!preserveViewerResidue) setSelected(null);
    preserveViewerResidueRef.current = false;
    setSelectedPosition(null);
    setSelectionEnabled(preserveViewerResidue);
    setCandidatePreview(null);
  }, [mappingKey]);

  const formErrors = [
    validation.empty ? '请输入核酸序列。' : '',
    validation.tooLong ? '输入内容超过 5000 个字符。' : '',
    ...validation.bad.slice(0, 8).map(item => `第 ${item.position} 位字符“${item.symbol}”不符合 ${effectiveType ?? '可识别 DNA/RNA'} 字母表。`),
    sourceMode === 'oligo' && !selectedOligo ? '请选择有序列记录的实验 oligo。' : '',
    sourceMode === 'oligo' && selectedOligo && (!selectedOligo.molecule_type || selectedOligo.molecule_type_status !== 'verified') ? '来源记录缺少已核验的 DNA/RNA 分子类型证据；不能根据链角色或序列字母猜测，因此该 Oligo 不可提交。' : '',
    sourceMode !== 'custom' && !effectiveType ? '当前来源缺少经过核验的 DNA/RNA 分子类型，不能提交。' : '',
    sourceMode === 'oligo' && selectedOligo && !hasVerifiedOligoOrientation(selectedOligo) ? '该 Oligo 的 5′→3′方向缺少可用的方向核验记录，不能提交。' : '',
    sourceMode === 'polymer' && !sourceChain ? '请选择实际存在的核酸聚合物链。' : '',
    sourceMode === 'polymer' && sourceChain && !hasVerifiedPolymerSequence(sourceChain) ? '所选 PDB 链缺少一致且已核验的 5′→3′序列/方向信息，不能提交。' : '',
    sourceMode === 'oligo' && (alignmentMethod !== 'auto' || !reverseComplement || pairingMode !== 'same_type') ? '实验 oligo 来源映射目前仅支持 auto、启用反向互补、same_type；请恢复这些参数。' : '',
    sourceMode === 'oligo' && roleFilter !== 'all' && roleFilter !== selectedOligo?.strand_role ? '所选实验 oligo 的角色与分析角色筛选不一致。' : '',
  ].filter(Boolean);
  const normalizedPreview = effectiveOrientation === '3_to_5' ? validation.normalized.split('').reverse().join('') : validation.normalized;
  const submitAnalysis = () => {
    if (formErrors.length || !structure) return;
    const sequenceSource = sourceMode === 'custom' ? 'custom' : sourceMode === 'oligo' ? 'experimental_oligo' : 'pdb_polymer';
    const sourceReference = sourceMode === 'custom'
      ? (customSourceDescription.trim() ? { title: customSourceDescription.trim(), source_type: 'user_description' } : null)
      : sourceMode === 'oligo'
        ? { oligo_id: selectedOligo!.oligo_id, source_id: selectedOligo!.oligo_id, source_type: 'experimental_oligo', title: selectedOligo!.condition, url: selectedOligo!.source_reference?.url ?? undefined, location: selectedOligo!.source_reference?.location ?? undefined }
        : { source_id: `rcsb_${pdbId}_${sourceChain!.label_asym_id}`, source_type: 'PDB_deposited_polymer', label_asym_id: sourceChain!.label_asym_id, url: structure.source_url };
    const request: AnalysisRequest = {
      request_id: crypto.randomUUID(), sequence_source: sequenceSource, sequence_raw: effectiveSequence,
      molecule_type: effectiveType!, sequence_orientation: effectiveOrientation,
      role: roleFilter === 'all' ? null : roleFilter, pdb_id: pdbId,
      label_asym_id: sourceMode === 'polymer' ? sourceChain!.label_asym_id : null,
      alignment_method: alignmentMethod, reverse_complement: reverseComplement, pairing_mode: pairingMode,
      experimental_condition: null, source_reference: sourceReference,
    };
    setPageError(null);
    setMappingState(null);
    setSubmittedRequest({ key: mappingKey, request });
  };
  const changeSequenceRole = (nextRole: Role) => {
    setRole(nextRole);
    setSelectedPosition(null);
    setSelected(null);
    setSelectionEnabled(false);
    setCandidatePreview(null);
    setPendingReverseSelection(null);
    const chain = structure?.chains.find(item => item.role === nextRole && isNucleicPolymer(item.polymer_type));
    setLabelChain(chain?.label_asym_id ?? null);
    if (chain) setPolymerLabelChain(chain.label_asym_id);
    if (sourceMode === 'oligo') {
      const match = oligos.find(item => item.strand_role === nextRole && item.normalized_sequence && item.condition.includes(pdbId === '7S4X' ? '18-20' : '12-14'))
        ?? oligos.find(item => item.strand_role === nextRole && item.normalized_sequence);
      setOligoId(match?.oligo_id ?? '');
    }
  };

  const onViewerStatus = useCallback((status: 'loading' | 'ready' | 'error', message?: string) => setViewerState({ status, message }), []);
  const onResidueClick = useCallback((residue: SelectedResidue) => {
    setProjectionClickedResidue(residue);
    preserveViewerResidueRef.current = true;
    setCandidatePreview(null);
    setSelectionEnabled(true);
    setSelected({ ...residue, mapping_status: 'not_assessed' });
    setSelectedPosition(null);
    if (residue.role === 'protein' || residue.role === 'unknown') {
      preserveViewerResidueRef.current = false;
      setPendingReverseSelection(null);
      return;
    }
    setRole(residue.role);
    setLabelChain(residue.label_asym_id);
    if (sourceMode === 'oligo') {
      setSourceMode('polymer');
      setPolymerLabelChain(residue.label_asym_id);
    } else if (sourceMode === 'polymer') {
      setPolymerLabelChain(residue.label_asym_id);
    }
    setPendingReverseSelection(residue);
  }, [sourceMode]);

  useEffect(() => {
    const residue = pendingReverseSelection;
    if (!residue || isMapping || role !== residue.role || activeChain?.label_asym_id !== residue.label_asym_id) return;
    if (!mapping) {
      if (!submittedRequest && sourceMode === 'polymer') submitAnalysis();
      return;
    }
    const matches = inputPositionsForResidue(mapping, residue);
    const inputPositions = [...new Set(matches.map(item => item.position.input_position).filter((position): position is number => position !== null))];
    const ambiguous = mapping.mapping_status === 'ambiguous' || matches.some(item => item.candidate_status === 'ambiguous' || item.position.mapping_status === 'ambiguous');
    if (!ambiguous && inputPositions.length === 1 && matches.length === 1) {
      const inputPosition = inputPositions[0];
      setSelectedPosition(inputPosition);
      setSelected(previous => previous && previous.label_asym_id === residue.label_asym_id && previous.label_seq_id === residue.label_seq_id
        ? { ...previous, input_position: mapping.mapping_source === 'experimental_oligo' ? null : inputPosition, oligo_position: mapping.mapping_source === 'experimental_oligo' ? inputPosition : null, mapping_status: matches[0].position.mapping_status }
        : previous);
    } else {
      setSelected(previous => previous && previous.label_asym_id === residue.label_asym_id && previous.label_seq_id === residue.label_seq_id
        ? { ...previous, mapping_status: ambiguous || inputPositions.length > 1 ? 'ambiguous' : 'no_sequence_match' }
        : previous);
    }
    setPendingReverseSelection(null);
    preserveViewerResidueRef.current = false;
  }, [pendingReverseSelection, mapping, isMapping, role, activeChain?.label_asym_id, submittedRequest, sourceMode]);

  useEffect(() => {
    if (selectedPosition === null) return;
    const button = document.querySelector<HTMLButtonElement>(`[data-testid="sequence-grid"] [data-position="${selectedPosition}"]`);
    button?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  }, [selectedPosition, role, sourceMode]);

  const selectSequencePosition = (inputPosition: number) => {
    setCandidatePreview(null);
    setSelectedPosition(inputPosition);
    setPendingReverseSelection(null);
    const matches = positionsForInput(mapping, inputPosition);
    const ambiguous = mapping?.mapping_status === 'ambiguous' || matches.some(item => item.candidate_status === 'ambiguous' || item.position.mapping_status === 'ambiguous');
    if (matches.length > 1 || ambiguous) {
      setSelectionEnabled(false);
      setSelected({
        pdb_id: pdbId, model_id: '', label_asym_id: '', auth_asym_id: '', label_seq_id: '', auth_seq_id: null,
        role, mon_id: '候选位置不唯一', component_id: '', coordinate_status: 'not_assessed', coordinate_presence: false,
        input_position: inputPosition, mapping_status: 'ambiguous',
        candidate_residues: matches.map(item => ({
          pdb_id: item.pdb_id, model_id: item.model_id, label_asym_id: item.label_asym_id, auth_asym_id: item.auth_asym_id,
          label_seq_id: item.position.label_seq_id!, auth_seq_id: item.position.auth_seq_id,
        })),
      });
      return;
    }
    const located = matches[0];
    const targetChain = structure?.chains.find(chain => chain.label_asym_id === located?.label_asym_id);
    const position = located?.position;
    const residue = position?.label_seq_id ? targetChain?.residues.find(item => item.label_seq_id === position.label_seq_id) : undefined;
    if (!position || !residue || !targetChain) {
      setSelectionEnabled(false);
      setSelected({ pdb_id: pdbId, model_id: '', label_asym_id: activeChain?.label_asym_id ?? '', auth_asym_id: activeChain?.auth_asym_id ?? '', label_seq_id: '', auth_seq_id: null, role, mon_id: '无已确认结构位置', component_id: '', coordinate_status: 'not_assessed', coordinate_presence: false, input_position: inputPosition, mapping_status: 'unresolved' });
      return;
    }
    setSelected({
      pdb_id: pdbId, model_id: located.model_id, label_asym_id: targetChain.label_asym_id, auth_asym_id: targetChain.auth_asym_id,
      label_seq_id: residue.label_seq_id, auth_seq_id: residue.auth_seq_id, role,
      mon_id: residue.mon_id, component_id: residue.component_id, coordinate_status: residue.coordinate_status,
      coordinate_presence: residue.coordinate_presence,
      input_position: mapping?.mapping_source === 'experimental_oligo' ? null : position.input_position,
      oligo_position: mapping?.mapping_source === 'experimental_oligo' ? inputPosition : null,
      mapping_status: position.mapping_status,
    });
    setSelectionEnabled(position.mapping_status === 'exact_unique' && residue.coordinate_presence);
  };

  const previewCandidate = useCallback((candidateId: string, identities: PhysicalResidueIdentity[]) => {
    const observed = identities.filter(identity => {
      if (identity.pdb_id !== pdbId || (identity.coordinate_status && identity.coordinate_status !== 'observed')) return false;
      const chain = structure?.chains.find(item => item.label_asym_id === identity.label_asym_id);
      const residue = chain?.residues.find(item => item.label_seq_id === identity.label_seq_id);
      return Boolean(residue?.coordinate_presence && residue.coordinate_status === 'observed');
    });
    setSelected(null);
    setSelectedPosition(null);
    setSelectionEnabled(false);
    setCandidatePreview(observed.length ? { candidateId, identities: observed } : null);
  }, [pdbId, structure]);
  const handleProjectionSelectionChange = useCallback((identities: PhysicalResidueIdentity[], candidateId: string | null) => {
    if (candidateId && identities.length) previewCandidate(candidateId, identities);
    else previewCandidate('', []);
  }, [previewCandidate]);

  if (!structure) return <main className="boot-screen"><span className="brand-mark">C</span><h1>序列与三维结构联动核验</h1><p role={pageError ? 'alert' : 'status'}>{pageError ?? '正在读取本地 mmCIF 与核验数据…'}</p></main>;
  const displayedSequence = normalizedPreview;
  const alignmentDifferences = new Set((mapping?.candidates ?? []).flatMap(candidate => {
    const columns = (candidate as typeof candidate & { alignment?: { columns?: { input_position: number | null; operation: string }[] } }).alignment?.columns ?? [];
    return columns.filter(column => column.operation === 'substitution' && column.input_position !== null).map(column => column.input_position as number);
  }));
  const selectedMapStatus = selected?.mapping_status ?? mappingForChain(mapping, activeChain ?? ({} as Chain))?.mapping_status ?? mapping?.mapping_status ?? 'not_assessed';

  return <main className="app-shell">
    <header className="topbar">
      <a className="brand" href="/"><span className="brand-mark">C</span><span><strong>Cas9Scope</strong><small>结构联动核验台</small></span></a>
      <div className="phase-badge"><i />真实实验结构 · 开发验证</div>
      <div className="topbar-meta">本地 RCSB mmCIF <span>·</span> 映射引擎 v0.1.0</div>
    </header>

    <section className="structure-header">
      <div className="structure-heading">
        <div className="eyebrow">结构工作台 <span>/</span> 分子识别可视化</div>
        <h1>序列与三维结构联动核验</h1>
        <p>基于实验沉积坐标与已核验映射结果的交互式结构检查</p>
      </div>
      <label className="structure-picker"><span>当前结构</span>
        <select aria-label="选择 PDB 结构" value={pdbId} onChange={event => setPdbId(event.target.value)}>
          {['7S4U', '7S4V', '7S4X', '5F9R'].map(id => <option value={id} key={id}>{id}</option>)}
        </select>
      </label>
    </section>

    <section className="metadata-strip" aria-label="结构元数据">
      <div className="meta-main"><span className="pdb-pill">{structure.pdb_id}</span><strong>{structure.title}</strong></div>
      <div className="meta-cell"><small>结构组成</small><span>{structure.model_count} 个模型 · {structure.chains.length} 条聚合物链</span></div>
      <div className="meta-cell"><small>方法 / 分辨率</small><span>{structure.experimental_method.join('、')} · {structure.resolution_angstrom ? `${structure.resolution_angstrom.toFixed(2)} Å` : '分辨率未报告'}</span></div>
      <a className="source-link" href={structure.source_url} target="_blank" rel="noreferrer">RCSB 条目 ↗</a>
    </section>

    {pageError && <div className="page-alert" role="alert">{pageError}<button onClick={() => setPageError(null)} aria-label="关闭提示">×</button></div>}
    <form className="panel analysis-input-panel" onSubmit={event => { event.preventDefault(); submitAnalysis(); }} aria-label="序列分析输入">
      <div className="analysis-form-heading"><div><span className="section-index">分析设置</span><h2>定义待分析序列与参考条件</h2><p>来源、方向和分子类型会随请求提交；实验记录和 PDB 登记序列保持各自来源标识。</p></div><span className="step-label">01 序列来源　→　02 参数　→　03 提交</span></div>
      <div className="analysis-form-grid">
        <section className="analysis-form-section">
          <label htmlFor="sequence-source">序列来源</label>
          <select id="sequence-source" value={sourceMode} onChange={event => { const mode = event.target.value as SourceMode; setSourceMode(mode); if (mode === 'oligo') { const expected = pdbId === '7S4X' ? '18-20' : '12-14'; const match = oligos.find(item => item.strand_role === role && item.normalized_sequence && item.condition.includes(expected)) ?? oligos.find(item => item.strand_role === role && item.normalized_sequence); setOligoId(match?.oligo_id ?? ''); } if (mode === 'polymer') { const chain = structure.chains.find(candidate => candidate.role === role && isNucleicPolymer(candidate.polymer_type)) ?? structure.chains.find(candidate => isNucleicPolymer(candidate.polymer_type)); if (chain) { setPolymerLabelChain(chain.label_asym_id); setLabelChain(chain.label_asym_id); } } setPageError(null); }}>
            <option value="custom">自定义序列</option><option value="oligo">实验 Oligo</option><option value="polymer">PDB 登记序列</option>
          </select>
          {sourceMode === 'custom' && <>
            <div className="form-two-columns"><label>分子类型<select aria-label="输入序列类型" value={customType} onChange={event => setCustomType(event.target.value as 'DNA' | 'RNA')}><option>DNA</option><option>RNA</option></select></label>
              <label>输入方向<select aria-label="序列方向" value={customOrientation} onChange={event => setCustomOrientation(event.target.value as SequenceOrientation)}><option value="unknown">未知（默认，尚未确认）</option><option value="5_to_3">5′→3′</option><option value="3_to_5">3′→5′</option></select></label></div>
            <label htmlFor="custom-sequence">核酸序列</label><textarea id="custom-sequence" data-testid="custom-sequence" placeholder="粘贴 DNA 或 RNA 序列；空格和换行会被移除，碱基不会自动替换" value={customSequence} onChange={event => setCustomSequence(event.target.value)} />
            <label htmlFor="source-description">来源说明（可选）</label><input id="source-description" value={customSourceDescription} onChange={event => setCustomSourceDescription(event.target.value)} placeholder="例如：实验批次、样本名称或自有记录编号" />
            <div className="provenance-note">自定义序列来源未验证。仅执行去空白与大写规范化；方向未知时不会推断 5′→3′。</div>
          </>}
          {sourceMode === 'oligo' && <>
            <label htmlFor="oligo-picker">实验寡核苷酸</label><select id="oligo-picker" data-testid="oligo-picker" value={oligoId} onChange={event => { setOligoId(event.target.value); const item = oligos.find(candidate => candidate.oligo_id === event.target.value); if (item) setRole(item.strand_role); }}>
              <option value="">请选择已有实验 Oligo</option>{availableOligos.map(item => <option key={item.oligo_id} value={item.oligo_id}>{item.oligo_id} · {item.condition} · {item.strand_role} · {item.completeness === 'partial' ? '部分序列' : item.completeness === 'unknown' ? '完整度待核验' : '完整度已记录'}</option>)}
            </select>
            {selectedOligo && <div className="source-record" data-testid="oligo-record"><div><b>{selectedOligo.oligo_id}</b><span>{selectedOligo.completeness === 'partial' ? '部分序列' : selectedOligo.completeness === 'unknown' ? '完整度待核验' : `完整度：${selectedOligo.completeness}`}</span></div><p><small>分子类型</small>{selectedOligo.molecule_type && selectedOligo.molecule_type_status === 'verified' ? `${selectedOligo.molecule_type} · 文献已核验` : '来源未提供；不可按角色或碱基推断'}</p>{selectedOligo.molecule_type_evidence && <><p><small>类型证据</small>{selectedOligo.molecule_type_evidence.evidence_location ?? '证据位置待核验'} · {selectedOligo.molecule_type_evidence.evidence_source_id ?? '来源 ID 缺失'}</p>{selectedOligo.molecule_type_evidence.sequence_match_status === 'mismatch' && <p className="source-caveat">{String(selectedOligo.molecule_type_evidence.sequence_discrepancy_note ?? '论文序列与原始记录存在差异；原序列保留，逐字对应待复核。')}</p>}</>}<p><small>序列方向</small>{selectedOligo.sequence_orientation ?? '未知'} · {selectedOligo.sequence_orientation_status ?? '方向核验状态缺失'}</p><p><small>原始记录</small><code>{selectedOligo.raw_sequence ?? '未提供'}</code></p><p><small>规范化序列 · {selectedOligo.sequence_length ?? validation.normalized.length} nt</small><code>{selectedOligo.normalized_sequence}</code></p><p><small>核验状态</small>{selectedOligo.verification_status}</p><p><small>实验条件</small>{selectedOligo.condition}（来源记录，不作为筛选条件）</p><p><small>文献来源</small>{selectedOligo.source_reference?.location ?? '来源位置待核验'} · {selectedOligo.source_reference?.url ?? 'URL 未提供'}</p>{selectedOligo.notes?.map(note => <p className="source-caveat" key={note}>{note}</p>)}</div>}
          </>}
          {sourceMode === 'polymer' && <>
            <label htmlFor="polymer-chain-picker">物理核酸链</label><select id="polymer-chain-picker" data-testid="polymer-chain-picker" value={polymerLabelChain} onChange={event => { setPolymerLabelChain(event.target.value); setLabelChain(event.target.value); const chain = structure.chains.find(candidate => candidate.label_asym_id === event.target.value); if (chain && chain.role !== 'unknown') setRole(chain.role); }}>
              <option value="">请选择核酸链</option>{structure.chains.filter(chain => isNucleicPolymer(chain.polymer_type)).map(chain => <option value={chain.label_asym_id} key={chain.label_asym_id}>label {chain.label_asym_id} / auth {chain.auth_asym_id} · {chain.role} · {chain.polymer_type} · entity {chain.entity_id}</option>)}
            </select>
            {sourceChain && <div className="source-record" data-testid="polymer-record"><div><b>label {sourceChain.label_asym_id} / auth {sourceChain.auth_asym_id}</b><span>{ROLE_LABEL[sourceChain.role]} · entity {sourceChain.entity_id}</span></div><p><small>分子类型</small>{sourceChain.polymer_type}</p><p><small>登记序列方向</small>{hasVerifiedPolymerSequence(sourceChain) ? '已核验为 5′→3′' : '方向或序列一致性待核验'}</p><p><small>PDB 登记聚合物 · {sourceChain.sequence_length} nt</small><code>{sourceChain.sequence_5_to_3 ?? '5′→3′方向待核验'}</code></p><p><small>坐标覆盖</small>{sourceChain.coordinate_residue_count}/{sourceChain.sequence_length} · {((sourceChain.coordinate_coverage ?? 0) * 100).toFixed(1)}%</p><p className="source-caveat">这是 PDB deposited polymer，不是原始实验 oligo。{pdbId === '5F9R' && sourceChain.label_asym_id === 'B' ? ' 首位 GTP 保留特殊化学身份；登记 117–118 位无坐标。' : ''}</p></div>}
            <div className="provenance-note">7S4X 的 C、D 作为两个独立物理链选择；5F9R 只提供 PDB 登记序列来源。</div>
          </>}
        </section>
        <section className="analysis-form-section parameter-section">
          <label htmlFor="analysis-role">链角色约束</label><select id="analysis-role" data-testid="analysis-role" value={roleFilter} onChange={event => setRoleFilter(event.target.value as RoleFilter)}><option value="all">不限定角色（不作角色筛选）</option><option value="unknown">生物学角色未知（仅筛选 unknown）</option><option value="gRNA">gRNA</option><option value="TS">TS</option><option value="NTS">NTS</option></select>
          <div className="form-two-columns"><label>比对方法<select aria-label="比对方法" value={alignmentMethod} onChange={event => setAlignmentMethod(event.target.value as AlignmentMethod)}><option value="auto">自动（auto）</option><option value="exact">精确（exact）</option><option value="global">全局（global）</option><option value="local">局部（local）</option></select></label><label>配对模式<select aria-label="配对模式" value={pairingMode} onChange={event => setPairingMode(event.target.value as PairingMode)}><option value="same_type">同类型字母（same_type）</option><option value="rna_dna_pairing">RNA–DNA 配对等价（显式启用）</option></select></label></div>
          <label className="checkbox-row"><input type="checkbox" checked={reverseComplement} onChange={event => setReverseComplement(event.target.checked)} />同时尝试反向互补序列</label>
          {sourceMode === 'oligo' && <p className="parameter-note">实验 oligo 仅支持 5′→3′、auto、反向互补开启及 same_type；其他组合会被阻止并说明原因。</p>}
          <div className="reference-choice"><span>参考结构</span><b>{pdbId}</b><small>使用上方结构选择器；实验条件当前不支持作为筛选参数。</small></div>
        </section>
        <section className="analysis-preview" aria-live="polite">
          <div className="preview-heading"><span>输入核验预览</span><strong>{validation.normalized.length} nt</strong></div>
          <p><small>规范化序列（仅去空白、大写{effectiveOrientation === '3_to_5' ? '，并按方向反转用于 5′→3′分析' : ''}）</small><code>{normalizedPreview || '等待输入'}</code></p>
          <p className="normalization-detail">来源原文 {rawSourceSequence.length} 字符 → 序列 {validation.normalized.length} nt。{sourceMode === 'custom' && validation.normalized !== customSequence ? '已移除空白并统一大写；未替换任何碱基。' : sourceMode === 'oligo' ? '原始序列保留在来源记录中；分析使用清单所载规范化序列。' : sourceMode === 'polymer' ? '分析使用所选 PDB 登记聚合物序列。' : '尚未发生规范化改写。'}</p>
          {validation.bad.length > 0 && <ul className="validation-errors" role="alert">{formErrors.slice(0, 8).map(error => <li key={error}>{error}</li>)}</ul>}
          {formErrors.length > 0 && validation.bad.length === 0 && <ul className="validation-errors" role="alert">{formErrors.map(error => <li key={error}>{error}</li>)}</ul>}
          {validation.ambiguous && <p className="validation-warning">检测到 IUPAC 模糊碱基；将原样保留，不替换为确定碱基。</p>}
          {sourceMode === 'custom' && effectiveType === 'DNA' && /U/i.test(validation.normalized) && <p className="validation-warning">DNA 输入含 U，与分子类型不匹配；不会自动转换为 T。</p>}
          {sourceMode === 'custom' && effectiveType === 'RNA' && /T/i.test(validation.normalized) && <p className="validation-warning">RNA 输入含 T，与分子类型不匹配；不会自动转换为 U。</p>}
          {effectiveOrientation === 'unknown' && <p className="validation-warning">输入方向尚未确认；提交时按 unknown 传递，不推断序列方向。</p>}
          <button className="submit-analysis" type="submit" disabled={Boolean(formErrors.length) || isMapping}>{isMapping ? '正在提交并分析…' : mapping ? '重新提交分析' : '确认参数并运行分析'}</button>
          {mapping && <div className="submit-success" role="status">分析已完成 · {STATUS_LABEL[mapping.mapping_status] ?? mapping.mapping_status}</div>}
        </section>
      </div>
    </form>
    <DuplexAnalysisPanel
      structures={structures}
      oligos={oligos}
      clickedProjectionResidue={projectionClickedResidue}
      onProjectionStructureChange={nextPdbId => setPdbId(nextPdbId)}
      onProjectionSelectionChange={handleProjectionSelectionChange}
    />
    <section className="workspace-grid">
      <aside className="panel sequence-panel">
        <div className="panel-title"><div><span className="section-index">01</span><h2>序列面板</h2></div><span className="subtle-tag">点击位置以定位</span></div>
        <div className="role-switch" role="tablist" aria-label="核酸链角色">
          {(['gRNA', 'TS', 'NTS'] as Role[]).map(item => {
            const exists = structure.chains.some(chain => chain.role === item);
            if (!exists) return null;
            return <button role="tab" aria-selected={role === item} className={`${ROLE_CLASS[item]} ${role === item ? 'active' : ''}`} key={item} onClick={() => changeSequenceRole(item)}>
              <span className="role-dot" />{item}
            </button>;
          })}
        </div>
        {roleChains.length > 1 && <div className="chain-segment-picker" aria-label="选择结构链片段">
          {roleChains.map(chain => <button key={chain.label_asym_id} className={activeChain?.label_asym_id === chain.label_asym_id ? 'chosen' : ''} onClick={() => { setLabelChain(chain.label_asym_id); setSelected(null); setSelectedPosition(null); setPendingReverseSelection(null); }}>
            片段 {chain.segment_id ?? chain.label_asym_id}<small>label {chain.label_asym_id} / auth {chain.auth_asym_id}</small>
          </button>)}
        </div>}
        <div className="sequence-provenance">当前输入来源：{sourceMode === 'custom' ? '自定义序列（来源未验证）' : sourceMode === 'oligo' ? `实验 Oligo · ${selectedOligo?.oligo_id ?? '尚未选择'}` : `PDB 登记聚合物 · label ${sourceChain?.label_asym_id ?? '尚未选择'}`}。修改输入或参数后，既有分析结果立即失效。</div>
        <div className="sequence-summary"><span>{ROLE_LABEL[role]} {activeChain && roleChains.length > 1 ? `· 片段 ${activeChain.segment_id ?? activeChain.label_asym_id}` : ''}</span><strong>{displayedSequence.length} nt</strong></div>
        <div className="sequence-ruler"><span>5′</span><span>点击碱基查看编号与坐标状态</span><span>3′</span></div>
        <div className="nucleotide-grid" data-testid="sequence-grid" aria-label={`${ROLE_LABEL[role]}核苷酸序列`}>
          {displayedSequence.split('').map((base, index) => {
            const pos = index + 1;
            const mapped = activeChain ? mappingPosition(mapping, pos, activeChain.label_asym_id) : undefined;
            const residueInfo = mapped ? activeChain?.residues.find(residue => residue.label_seq_id === mapped.position.label_seq_id) : undefined;
            const coordinate = residueInfo?.coordinate_presence ?? false;
            const hasTarget = Boolean(mapped?.position.label_seq_id);
            const isSelected = selectedPosition === pos;
            return <button key={pos} data-position={pos} className={`nucleotide ${ROLE_CLASS[role]} ${isSelected ? 'selected' : ''} ${!hasTarget ? 'unmapped' : ''} ${hasTarget && !coordinate ? 'no-coordinate' : ''} ${alignmentDifferences.has(pos) ? 'alignment-difference' : ''} ${residueInfo?.component_id === 'GTP' ? 'special-component' : ''}`} title={`${ROLE_LABEL[role]} 位置 ${pos}${alignmentDifferences.has(pos) ? ' · 输入与参考序列比对差异' : ''}${hasTarget ? ` → label ${mapped?.position.label_seq_id}${residueInfo?.component_id === 'GTP' ? ' · GTP 特殊组分' : coordinate ? '' : ' · 无坐标'}` : ' · 未映射'}`} onClick={() => selectSequencePosition(pos)}>
              <span className="base-index">{pos % 5 === 1 ? pos : ''}</span>{base}
            </button>;
          })}
          {!displayedSequence && <div className="sequence-empty">输入序列后可运行映射。</div>}
        </div>
        <div className="sequence-legend"><span><i className="legend-coordinate" />有坐标</span><span><i className="legend-missing" />无坐标</span><span><i className="legend-unmapped" />未映射</span></div>
        <div className="mapping-state-line"><span className={`status-badge status-${selectedMapStatus}`}>{STATUS_LABEL[selectedMapStatus] ?? selectedMapStatus}</span><span>{isMapping ? '正在计算映射…' : mapping?.mapping_source === 'experimental_oligo' ? '实验 oligo 来源映射' : 'PDB / 用户序列映射'}</span></div>
        {mapping?.mapping_status === 'partial' && mapping.candidates?.filter(candidate => candidate.mapping_status === 'partial' && candidate.preview_residue_identities?.length).map((candidate, index) => {
          const candidateId = candidate.mapping_id ?? `partial-${candidate.reference.pdb_id}-${candidate.reference.label_asym_id}-${index + 1}`;
          const active = candidatePreview?.candidateId === candidateId;
          return <div className="candidate-preview" key={candidateId} data-testid="candidate-preview">
            <div><strong>部分映射候选 · label {candidate.reference.label_asym_id} / auth {candidate.reference.auth_asym_id}</strong><span>{candidate.preview_residue_identities!.length} 个有坐标残基可预览</span></div>
            <button type="button" data-testid="preview-partial-candidate" onClick={() => previewCandidate(candidateId, candidate.preview_residue_identities!)}>{active ? '正在预览此候选' : '预览此算法候选'}</button>
            {active && <p role="note" data-testid="partial-preview-warning">当前显示的是算法候选位置，尚未获得实验来源核验，不代表已确认的生物学映射。</p>}
          </div>;
        })}
      </aside>

      <section className="panel viewer-panel">
        <div className="viewer-topline"><div className="panel-title"><div><span className="section-index">02</span><h2>三维结构</h2></div><span className="viewer-structure-tag">{pdbId} · mmCIF</span></div>
          <span className={`viewer-status ${viewerState.status}`}><i />{viewerState.status === 'ready' ? '结构已加载' : viewerState.status === 'loading' ? viewerState.message ?? '加载中' : '加载失败'}</span>
        </div>
        <div className="viewer-stage">
          <Suspense fallback={<div className="molstar-loading" role="status">正在初始化 Mol* 三维视口…</div>}>
            <MolstarViewer structure={structure} onResidueClick={onResidueClick} onStatus={onViewerStatus} selected={selected} selectionEnabled={selectionEnabled} previewIdentities={candidatePreview?.identities ?? null} previewCandidateId={candidatePreview?.candidateId ?? null} />
          </Suspense>
          <div className="model-legend" aria-label="结构链配色说明">
            <span><i className="protein" />Cas9 蛋白</span><span><i className="grna" />gRNA</span><span><i className="ts" />TS</span><span><i className="nts" />NTS</span>
          </div>
        </div>
        <div className="viewer-caption"><span>交互提示：拖动旋转 · 滚轮缩放 · 右键平移 · 点击残基查看编号</span><span>模型 1 / {structure.model_count}</span></div>
      </section>

      <aside className="panel detail-panel">
        <div className="panel-title"><div><span className="section-index">03</span><h2>残基详情</h2></div></div>
        {selected ? <>
          <div className="residue-identity"><span className={`role-chip ${ROLE_CLASS[selected.role]}`}>{ROLE_LABEL[selected.role]}</span><div><strong>{selected.mon_id}</strong><small>{selected.component_id && selected.component_id !== selected.mon_id ? `化学组分 ${selected.component_id}` : selected.role === 'protein' ? '氨基酸残基' : '核苷酸残基'}</small></div></div>
          <dl className="detail-list">
            <div><dt>PDB / 模型</dt><dd>{selected.pdb_id} <span>·</span> {selected.model_id}</dd></div>
            <div><dt>label_asym_id</dt><dd>{selected.label_asym_id}</dd></div>
            <div><dt>auth_asym_id</dt><dd>{selected.auth_asym_id}</dd></div>
            <div><dt>label_seq_id</dt><dd>{selected.label_seq_id || '—'}</dd></div>
            <div><dt>auth_seq_id</dt><dd>{selected.auth_seq_id ?? '—'}</dd></div>
            <div><dt>输入 / oligo 位置</dt><dd>{selected.input_position ?? selected.oligo_position ?? '无已确认对应'}</dd></div>
            <div><dt>映射状态</dt><dd><span className={`status-badge status-${selected.mapping_status ?? selectedMapStatus}`}>{STATUS_LABEL[selected.mapping_status ?? selectedMapStatus] ?? selectedMapStatus}</span></dd></div>
            <div><dt>原子坐标</dt><dd className={selected.coordinate_presence ? 'coordinate-yes' : 'coordinate-no'}>{selected.coordinate_presence ? '存在 · 已观测' : selected.coordinate_status === 'unobserved' ? '该残基未观测到原子坐标' : '无可选结构坐标'}</dd></div>
          </dl>
          {selected.component_id === 'GTP' && <div className="special-note"><strong>特殊组分保留</strong><span>该位置的 component_id 为 GTP。保留其原始化学身份，不将其转换为普通 G。</span></div>}
          {selected.role === 'protein' && <div className="plain-note">该残基没有当前输入核酸序列位置对应；仅展示 PDB 结构身份。</div>}
          {selected.mapping_status === 'ambiguous' && <div className="plain-note">存在多个候选残基，未自动创建三维选择。</div>}
          {selected.mapping_status === 'ambiguous' && selected.candidate_residues?.map(candidate => <div className="plain-note" key={`${candidate.pdb_id}:${candidate.model_id}:${candidate.label_asym_id}:${candidate.label_seq_id}`}>候选：{candidate.pdb_id} / 模型 {candidate.model_id} / label {candidate.label_asym_id}:{candidate.label_seq_id}（auth {candidate.auth_asym_id}:{candidate.auth_seq_id ?? '—'}）</div>)}
          {selected.mapping_status === 'unresolved' && <div className="plain-note">当前序列位置没有已核验的 PDB 残基对应。</div>}
        </> : <div className="detail-empty"><div className="empty-symbol">⌖</div><strong>尚未选择残基</strong><span>点击左侧序列或三维结构中的原子/残基查看编号与映射状态。</span></div>}
        <div className="detail-source"><span>结构来源</span><a href={structure.download_url} target="_blank" rel="noreferrer">RCSB 官方 mmCIF ↗</a><small>SHA-256 · {structure.file_sha256.slice(0, 18)}…</small></div>
      </aside>
    </section>

    <footer className="page-footer"><span>结构坐标：RCSB PDB 原始实验数据</span><span>缺失坐标、特殊组分与未知映射均独立保留</span><span>开发验证工作台 · 非最终产品界面</span></footer>
  </main>;
}

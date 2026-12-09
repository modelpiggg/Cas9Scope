import { useEffect, useMemo, useRef, useState } from 'react';
import { analyzeGuideTarget, DuplexRequestError, type DuplexCompleteness, type GuideTargetDuplexRequest, type GuideTargetDuplexResponse } from './duplexApi';
import { projectGuideTarget, ProjectionRequestError, type GuideTargetProjectionRequest, type GuideTargetProjectionResponse, type ProjectionPhysicalResidue, type ProjectionSideRequest } from './projectionApi';
import type { Oligo, PhysicalResidueIdentity, SelectedResidue, StructureInfo } from './types';
import './duplex.css';

const DNA = 'ACGTRYSWKMBDHVN';
const RNA = 'ACGURYSWKMBDHVN';
function normalize(raw: string) { return raw.replace(/\s/g, '').toUpperCase(); }
function issues(raw: string, alphabet: string) {
  const out: string[] = []; let pos = 0;
  for (const char of raw) { if (/\s/.test(char)) continue; pos += 1; if (!alphabet.includes(char.toUpperCase())) out.push(`第 ${pos} 位“${char}”不符合字母表`); }
  if (!normalize(raw)) out.push('序列不能为空或仅含空白字符');
  return out;
}
function completenessLabel(value: DuplexCompleteness) { return value === 'complete' ? '完整（用户声明）' : value === 'partial' ? '部分序列' : '完整度待核验'; }
function relationLabel(value: string) {
  return ({ wc_compatible: '确定 Watson–Crick 兼容', definite_mismatch: '确定非互补', ambiguous_pair: '模糊碱基：存在配对可能', no_canonical_pair_possible: '模糊碱基：无 canonical 配对可能', unpaired: '未配对列' } as Record<string, string>)[value] ?? value;
}

interface Props {
  structures: StructureInfo[];
  oligos: Oligo[];
  onProjectionStructureChange: (pdbId: string) => void;
  onProjectionSelectionChange: (identities: PhysicalResidueIdentity[], candidateId: string | null) => void;
  clickedProjectionResidue: SelectedResidue | null;
}

const PHYSICAL_KEY = (value: { pdb_id: string; model_id: string; label_asym_id: string; label_seq_id: string }) => `${value.pdb_id}|${value.model_id}|${value.label_asym_id}|${value.label_seq_id}`;

export default function DuplexAnalysisPanel({ structures, oligos, onProjectionStructureChange, onProjectionSelectionChange, clickedProjectionResidue }: Props) {
  const [open, setOpen] = useState(false);
  const [guideRaw, setGuideRaw] = useState('');
  const [targetRaw, setTargetRaw] = useState('');
  const [targetStart, setTargetStart] = useState('1');
  const [targetEnd, setTargetEnd] = useState('');
  const [guideCompleteness, setGuideCompleteness] = useState<DuplexCompleteness>('complete');
  const [targetCompleteness, setTargetCompleteness] = useState<DuplexCompleteness>('unknown');
  const [guideOrientationConfirmed, setGuideOrientationConfirmed] = useState(false);
  const [targetOrientationConfirmed, setTargetOrientationConfirmed] = useState(false);
  const [targetRoleConfirmed, setTargetRoleConfirmed] = useState(false);
  const [result, setResult] = useState<GuideTargetDuplexResponse | null>(null);
  const [selectedCandidateId, setSelectedCandidateId] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [selectedColumn, setSelectedColumn] = useState<number | null>(null);
  const [projectionPdb, setProjectionPdb] = useState('7S4U');
  const [guideProjectionSource, setGuideProjectionSource] = useState<'user_supplied' | 'pdb_deposited' | 'experimental_oligo'>('user_supplied');
  const [targetProjectionSource, setTargetProjectionSource] = useState<'user_supplied' | 'pdb_deposited' | 'experimental_oligo'>('user_supplied');
  const [guideProjectionChain, setGuideProjectionChain] = useState('');
  const [targetProjectionChain, setTargetProjectionChain] = useState('');
  const [guideProjectionOligo, setGuideProjectionOligo] = useState('');
  const [targetProjectionOligo, setTargetProjectionOligo] = useState('');
  const [previewPartial, setPreviewPartial] = useState(false);
  const [projection, setProjection] = useState<GuideTargetProjectionResponse | null>(null);
  const [projectionCandidateId, setProjectionCandidateId] = useState('');
  const [projectionError, setProjectionError] = useState<string | null>(null);
  const [projectionBusy, setProjectionBusy] = useState(false);
  const [projectionNotice, setProjectionNotice] = useState<string | null>(null);
  const [lastDuplexRequest, setLastDuplexRequest] = useState<GuideTargetDuplexRequest | null>(null);
  const projectionController = useRef<AbortController | null>(null);
  const requestController = useRef<AbortController | null>(null);
  const guide = normalize(guideRaw), target = normalize(targetRaw);
  const guideIssues = issues(guideRaw, RNA), targetIssues = issues(targetRaw, DNA);
  if (guideRaw.length > 5000) guideIssues.push('原始输入超过 5000 个字符');
  if (targetRaw.length > 5000) targetIssues.push('原始输入超过 5000 个字符');
  const start = Number(targetStart), end = Number(targetEnd || target.length);
  const intervalValid = Number.isInteger(start) && Number.isInteger(end) && start >= 1 && end >= start && end <= target.length;
  const validation = useMemo(() => [
    ...guideIssues.map(item => `Guide：${item}`), ...targetIssues.map(item => `Target：${item}`),
    guideCompleteness !== 'complete' ? '本版要求完整 Guide spacer；部分或完整度待核验的 Guide 不会提交。' : '',
    !guideOrientationConfirmed ? '请确认 Guide 按 5′→3′方向输入。' : '',
    !targetOrientationConfirmed ? '请确认 Target TS 按原始 5′→3′方向输入。' : '',
    !targetRoleConfirmed ? '请确认 DNA 序列的生物学角色为 Target Strand（TS）。' : '',
    !intervalValid ? 'Target interval 必须是完整 Target TS 序列上的有效 1-based inclusive 区间。' : '',
  ].filter(Boolean), [guideRaw, targetRaw, guideCompleteness, intervalValid, guideOrientationConfirmed, targetOrientationConfirmed, targetRoleConfirmed]);
  const active = result?.candidates.find(candidate => candidate.candidate_id === selectedCandidateId) ?? result?.candidates[0] ?? null;
  const selected = active?.alignment_columns.find(column => column.alignment_column === selectedColumn) ?? null;
  const projectionStructure = structures.find(item => item.pdb_id === projectionPdb);
  const guideProjectionChains = projectionStructure?.chains.filter(chain => chain.role === 'gRNA' && chain.polymer_type === 'RNA') ?? [];
  const targetProjectionChains = projectionStructure?.chains.filter(chain => chain.role === 'TS' && chain.polymer_type === 'DNA') ?? [];
  const guideProjectionOligos = oligos.filter(item => item.strand_role === 'gRNA');
  const targetProjectionOligos = oligos.filter(item => item.strand_role === 'TS');
  const activeProjection = projection?.projection_candidates.find(candidate => candidate.projection_candidate_id === projectionCandidateId) ?? (projection?.projection_candidates.length === 1 ? projection.projection_candidates[0] : null);
  const activeProjectedColumn = activeProjection?.alignment_columns.find(column => column.alignment_column === selectedColumn) ?? null;

  useEffect(() => () => { requestController.current?.abort(); projectionController.current?.abort(); }, []);
  useEffect(() => {
    setGuideProjectionChain(current => guideProjectionChains.some(chain => chain.label_asym_id === current) ? current : guideProjectionChains[0]?.label_asym_id ?? '');
    setTargetProjectionChain(current => targetProjectionChains.some(chain => chain.label_asym_id === current) ? current : targetProjectionChains[0]?.label_asym_id ?? '');
  }, [projectionPdb, structures]);
  const clearProjection = () => {
    projectionController.current?.abort(); setProjection(null); setProjectionCandidateId(''); setProjectionError(null); setProjectionNotice(null);
    onProjectionSelectionChange([], null);
  };
  const invalidate = () => { setResult(null); setSelectedCandidateId(''); setSelectedColumn(null); setError(null); requestController.current?.abort(); setBusy(false); setLastDuplexRequest(null); clearProjection(); };
  const submit = async () => {
    if (validation.length) return;
    requestController.current?.abort();
    const controller = new AbortController(); requestController.current = controller;
    const requestId = crypto.randomUUID();
    const payload: GuideTargetDuplexRequest = {
      duplex_schema_version: '1.0', request_id: requestId,
      guide: { sequence_raw: guideRaw, molecule_type: 'RNA', orientation: '5_to_3', source: 'user_supplied', completeness: guideCompleteness },
      target: { sequence_raw: targetRaw, molecule_type: 'DNA', orientation: '5_to_3', strand_role: 'TS', source: 'user_supplied', completeness: targetCompleteness, interval: { start, end, coordinate_system: 'target_ts_5_to_3_1_based_inclusive' } },
      scoring_profile_id: 'guide_target_global', scoring_profile_version: '1.0.0', max_optimal_tracebacks: 10000,
    };
    setBusy(true); setError(null); setResult(null); setSelectedCandidateId('');
    setLastDuplexRequest(payload); clearProjection();
    try {
      const next = await analyzeGuideTarget(payload, controller.signal);
      if (!controller.signal.aborted && requestController.current === controller) { setResult(next); setSelectedCandidateId(next.candidates[0]?.candidate_id ?? ''); setSelectedColumn(null); }
    } catch (cause) {
      if (!controller.signal.aborted && requestController.current === controller) setError(cause instanceof DuplexRequestError ? `${cause.problem.message_zh}${cause.problem.error_code === 'candidate_limit_exceeded' ? '（未返回部分路径）' : ''}` : cause instanceof Error ? cause.message : 'Duplex 分析失败。');
    } finally { if (!controller.signal.aborted && requestController.current === controller) setBusy(false); }
  };

  const makeSideMapping = (side: 'guide' | 'target'): ProjectionSideRequest => {
    const source = side === 'guide' ? guideProjectionSource : targetProjectionSource;
    const base = { source, pdb_id: projectionPdb, alignment_method: 'semi_global' as const, allow_reverse_complement: true };
    if (source === 'pdb_deposited') return { ...base, label_asym_id: side === 'guide' ? guideProjectionChain : targetProjectionChain };
    if (source === 'experimental_oligo') return { ...base, oligo_id: side === 'guide' ? guideProjectionOligo : targetProjectionOligo };
    return { ...base, label_asym_id: side === 'guide' ? guideProjectionChain || null : targetProjectionChain || null };
  };
  const runProjection = async () => {
    if (!result || !active || !lastDuplexRequest) return;
    projectionController.current?.abort();
    const controller = new AbortController(); projectionController.current = controller;
    const payload: GuideTargetProjectionRequest = {
      projection_schema_version: '1.0', request_id: crypto.randomUUID(), duplex_request_snapshot: lastDuplexRequest,
      expected_analysis_id: result.analysis_id, candidate_id: active.candidate_id,
      guide_mapping: makeSideMapping('guide'), target_mapping: makeSideMapping('target'), preview_partial: previewPartial,
    };
    setProjectionBusy(true); setProjectionError(null); setProjectionNotice(null); setProjection(null); setProjectionCandidateId('');
    onProjectionSelectionChange([], null);
    try {
      const next = await projectGuideTarget(payload, controller.signal);
      if (controller.signal.aborted || projectionController.current !== controller) return;
      setProjection(next); setProjectionCandidateId(next.projection_candidates.length === 1 ? next.projection_candidates[0].projection_candidate_id : '');
      if (next.pdb_id) onProjectionStructureChange(next.pdb_id);
      setSelectedColumn(null);
      if (next.projection_candidates.length > 1) setProjectionNotice('存在多个联合投影假设；请选择候选后再查看 alignment column。未自动选择三维位置。');
    } catch (cause) {
      if (!controller.signal.aborted && projectionController.current === controller) setProjectionError(cause instanceof ProjectionRequestError ? `${cause.problem.message_zh}${cause.problem.error_code === 'candidate_limit_exceeded' ? '（未返回部分候选）' : ''}` : cause instanceof Error ? cause.message : '结构投影失败。');
    } finally { if (!controller.signal.aborted && projectionController.current === controller) setProjectionBusy(false); }
  };
  const selectProjectedColumn = (columnNumber: number) => {
    setSelectedColumn(columnNumber);
    const column = activeProjection?.alignment_columns.find(item => item.alignment_column === columnNumber);
    if (!column || !activeProjection) { onProjectionSelectionChange([], null); return; }
    const identities: PhysicalResidueIdentity[] = column.molstar_selections.map((identity: ProjectionPhysicalResidue) => ({ ...identity, coordinate_presence: true }));
    onProjectionSelectionChange(identities, activeProjection.projection_candidate_id);
    setProjectionNotice(identities.length === 2 ? '已定位该列两侧的 observed 参考残基。该投影只表示序列位置对应，不证明输入分子存在于实验结构。' : identities.length === 1 ? '仅一侧有可用坐标；已执行单侧选择，另一侧未生成虚假残基。' : '该列没有可选择的 observed 物理残基。');
  };

  useEffect(() => {
    if (!projection || !clickedProjectionResidue) return;
    const clickedKey = PHYSICAL_KEY(clickedProjectionResidue);
    const matches = projection.projection_candidates.flatMap(candidate => candidate.alignment_columns
      .filter(column => [column.guide_physical_residue, column.target_physical_residue].some(identity => identity && PHYSICAL_KEY(identity) === clickedKey))
      .map(column => ({ candidateId: candidate.projection_candidate_id, column: column.alignment_column })));
    const unique = [...new Map(matches.map(item => [`${item.candidateId}:${item.column}`, item])).values()];
    if (unique.length === 1) {
      setProjectionCandidateId(unique[0].candidateId); setSelectedColumn(unique[0].column);
      setProjectionNotice(`结构残基已反查到 alignment column ${unique[0].column}。`);
      const candidate = projection.projection_candidates.find(item => item.projection_candidate_id === unique[0].candidateId);
      const column = candidate?.alignment_columns.find(item => item.alignment_column === unique[0].column);
      if (candidate && column && ['available', 'user_preview_only'].includes(candidate.selection_status)) {
        onProjectionSelectionChange(column.molstar_selections.map(identity => ({ ...identity, coordinate_presence: true })), candidate.projection_candidate_id);
      }
    } else if (unique.length > 1) setProjectionNotice(`该物理残基对应 ${unique.length} 个投影列/候选；保留歧义，未自动选择。`);
  }, [clickedProjectionResidue, projection, onProjectionSelectionChange]);

  return <section className="duplex-panel" data-testid="duplex-panel">
    <div className="duplex-panel-heading">
      <div><span className="section-index">04</span><div><h2>Guide–Target 反平行分析</h2><p>纯序列 Global Alignment · 不依赖 PDB，不推断 PAM 或实验活性</p></div></div>
      <button type="button" className="duplex-toggle" onClick={() => setOpen(value => !value)} aria-expanded={open}>{open ? '收起分析区' : '打开分析区'}</button>
    </div>
    {open && <>
      <div className="duplex-input-grid">
        <div className="duplex-input-card guide-card">
          <div className="duplex-card-title"><span>Guide RNA spacer</span><b>5′→3′</b></div>
          <label htmlFor="duplex-guide">完整 spacer 序列</label>
          <textarea id="duplex-guide" data-testid="duplex-guide" value={guideRaw} onChange={event => { setGuideRaw(event.target.value); invalidate(); }} placeholder="输入完整 RNA spacer，例如 AUGC…" />
          <div className="duplex-field-meta"><span>{guide.length} nt · RNA</span><label>来源完整度<select data-testid="duplex-guide-completeness" value={guideCompleteness} onChange={event => { setGuideCompleteness(event.target.value as DuplexCompleteness); invalidate(); }}><option value="complete">完整</option><option value="partial">部分序列</option><option value="unknown">待核验</option></select></label></div>
          <label className="duplex-confirm"><input type="checkbox" data-testid="duplex-guide-direction" checked={guideOrientationConfirmed} onChange={event => { setGuideOrientationConfirmed(event.target.checked); invalidate(); }} />我确认该 Guide spacer 按 5′→3′方向输入</label>
          <p className="duplex-note">本版不会自动补 scaffold、猜测方向或把用户输入标为实验核验。</p>
        </div>
        <div className="duplex-input-card target-card">
          <div className="duplex-card-title"><span>Target DNA · TS</span><b>5′→3′ 原始方向</b></div>
          <label htmlFor="duplex-target">完整 Target TS 序列</label>
          <textarea id="duplex-target" data-testid="duplex-target" value={targetRaw} onChange={event => { setTargetRaw(event.target.value); invalidate(); }} placeholder="输入 DNA Target Strand…" />
          <div className="duplex-field-meta"><span>{target.length} nt · DNA · 角色 TS</span><label>来源完整度<select data-testid="duplex-target-completeness" value={targetCompleteness} onChange={event => { setTargetCompleteness(event.target.value as DuplexCompleteness); invalidate(); }}><option value="complete">完整</option><option value="partial">部分序列</option><option value="unknown">待核验</option></select></label></div>
          <div className="duplex-interval"><span>分析区间（完整 TS 序列坐标）</span><label>起始<input aria-label="Target interval start" data-testid="duplex-start" inputMode="numeric" value={targetStart} onChange={event => { setTargetStart(event.target.value); invalidate(); }} /></label><label>结束<input aria-label="Target interval end" data-testid="duplex-end" inputMode="numeric" placeholder={String(target.length)} value={targetEnd} onChange={event => { setTargetEnd(event.target.value); invalidate(); }} /></label><small>1-based inclusive；实际使用 sequence[start−1:end]。对齐遍历 TS 原位置 end → start。</small></div>
          <label className="duplex-confirm"><input type="checkbox" data-testid="duplex-target-direction" checked={targetOrientationConfirmed} onChange={event => { setTargetOrientationConfirmed(event.target.checked); invalidate(); }} />我确认该 Target TS 按原始 5′→3′方向输入</label>
          <label className="duplex-confirm"><input type="checkbox" data-testid="duplex-target-role" checked={targetRoleConfirmed} onChange={event => { setTargetRoleConfirmed(event.target.checked); invalidate(); }} />我确认该 DNA 序列是 Target Strand（TS）</label>
        </div>
        <aside className="duplex-run-card">
          <span className="eyebrow">分析设置</span><h3>全局反平行对齐</h3>
          <dl><div><dt>算法</dt><dd>guide_target_duplex_dp_v1</dd></div><div><dt>工程评分</dt><dd>+2 / −3 / −5 / −1</dd></div><div><dt>最优路径预算</dt><dd>10,000 条</dd></div><div><dt>PAM</dt><dd>未知 · 不编号</dd></div></dl>
          <p>评分参数用于可复现的工程比对，不是生物学概率或最优活性模型。</p>
          {validation.length > 0 && <ul className="duplex-errors" role="alert">{validation.slice(0, 5).map(item => <li key={item}>{item}</li>)}</ul>}
          {error && <p className="duplex-error" role="alert">{error}</p>}
          <button type="button" data-testid="duplex-submit" disabled={busy || validation.length > 0} onClick={submit}>{busy ? '正在分析…' : '运行 Duplex 分析'}</button>
        </aside>
      </div>
      {(guide || target) && <div className="duplex-preview" data-testid="duplex-preview"><span>规范化预览</span><p><b>Guide</b><code>{guide || '—'}</code><small>{completenessLabel(guideCompleteness)} · 原始字符保留，分析视图仅去空白并大写</small></p><p><b>Target TS</b><code>{target || '—'}</code><small>{completenessLabel(targetCompleteness)} · 未转换 T/U</small></p></div>}
      {result && active && <div className="duplex-results" data-testid="duplex-results">
        <header><div><span className="eyebrow">序列级分析结果</span><h3>最优路径 · 得分 {active.alignment_score}</h3><p>候选路径不代表实验靶位点或 cleavage 活性。来源状态：未评估。</p></div>
          {result.optimal_candidate_count > 1 && <label>同分最优路径<select aria-label="同分最优路径" data-testid="duplex-candidate-picker" value={active.candidate_id} onChange={event => { setSelectedCandidateId(event.target.value); setSelectedColumn(null); clearProjection(); }}><option value="" disabled>选择路径</option>{result.candidates.map((candidate, index) => <option value={candidate.candidate_id} key={candidate.candidate_id}>路径 {index + 1} · {candidate.bulge_candidates.length} 个候选 bulge</option>)}</select></label>}
        </header>
        <div className="duplex-result-summary"><span>双侧 alignment columns <b>{active.summary.two_sided_alignment_column_count}</b></span><span>确定 WC 兼容 <b>{active.summary.pair_relation_counts.wc_compatible}</b></span><span>确定错配 <b>{active.summary.definite_mismatch_count}</b></span><span>模糊列 <b>{active.summary.pair_relation_counts.ambiguous_pair + active.summary.pair_relation_counts.no_canonical_pair_possible}</b></span><span>候选 bulge <b>{active.summary.putative_bulge_candidate_count}</b></span></div>
        <p className="duplex-coverage-note">两侧 alignment column 表示算法列对应，不等同于真实物理碱基配对。完整消费：{active.summary.alignment_consumption_status === 'all_interval_positions_consumed' ? '是' : '否'}；双侧覆盖：{active.summary.two_sided_alignment_coverage_status === 'all_positions_have_two_sided_columns' ? '全部' : '部分'}。{active.summary.pair_relation_counts.definite_mismatch > 0 ? 'Mismatch 列仍计入双侧列覆盖。' : ''}</p>
        <div className="duplex-track-scroll" data-testid="duplex-track-scroll"><div className="duplex-tracks">
          <div className="duplex-track-label">Guide<br/><small>5′→3′</small></div><div className="duplex-track-label">Target TS<br/><small>沿列反向遍历</small></div>
          {active.alignment_columns.map(column => <button type="button" key={column.alignment_column} data-testid="duplex-column" data-column={column.alignment_column} data-operation={column.operation} data-guide-position={column.guide_position_5_to_3 ?? ''} data-target-position={column.target_position_5_to_3 ?? ''} className={`duplex-column relation-${column.pair_relation} ${column.operation !== 'paired_column' ? 'gap-column' : ''} ${selectedColumn === column.alignment_column ? 'chosen' : ''}`} title={`列 ${column.alignment_column} · ${relationLabel(column.pair_relation)}`} onClick={() => projection ? selectProjectedColumn(column.alignment_column) : setSelectedColumn(column.alignment_column)}>
            <span className="duplex-col-index">{column.alignment_column}</span><b>{column.guide_base_raw ?? '·'}</b><small>{column.guide_position_5_to_3 === null ? '—' : `g${column.guide_position_5_to_3}`}</small><i>{column.operation === 'paired_column' ? '│' : '⋮'}</i><b>{column.target_base_raw ?? '·'}</b><small>{column.target_position_5_to_3 === null ? '—' : `t${column.target_position_5_to_3}`}</small>
          </button>)}
        </div></div>
        {selected && <div className="duplex-column-detail" data-testid="duplex-column-detail"><strong>Alignment column {selected.alignment_column}</strong><span>{relationLabel(selected.pair_relation)} · certainty：{selected.base_certainty}</span><span>Guide：{selected.guide_base_raw ?? '无碱基'} · 5′→3′位置 {selected.guide_position_5_to_3 ?? '—'}</span><span>Target TS：{selected.target_base_raw ?? '无碱基'} · 完整序列位置 {selected.target_position_5_to_3 ?? '—'} · 局部位置 {selected.target_interval_local_position ?? '—'}</span></div>}
        <div className="duplex-events"><section><h4>连续确定错配区间</h4>{active.mismatch_runs.length ? active.mismatch_runs.map((run, i) => <p key={i}>Guide {run.guide_positions_5_to_3.join(', ')} ↔ Target {run.target_positions_5_to_3.join(', ')}</p>) : <p>该候选没有确定 mismatch run。</p>}</section><section><h4>Gap 与 putative bulge 候选</h4>{active.gap_runs.length ? active.gap_runs.map(run => <p key={run.gap_run_id}><b>{run.gap_side === 'guide' ? 'Guide-only gap' : 'Target-only gap'} · {run.terminal_status === 'terminal' ? '末端未配对区' : '内部 gap'}</b>{run.bulge_candidate ? ` · ${run.candidate_type} · 两侧 anchor relation：${run.anchors.map(anchor => anchor.pair_relation).join(' / ')}` : ' · 不构成 bulge candidate'}</p>) : <p>没有 gap。</p>}</section></div>
        <div className="duplex-warning"><strong>证据边界</strong><span>输入来源为 user_supplied，来源序列状态为 not_assessed。PAM 未分析，近端/远端位置保持 null。Putative bulge 只是内部对齐 gap 候选，不是结构支持的 bulge。</span></div>
        <section className="projection-workbench" data-testid="projection-workbench">
          <header><div><span className="eyebrow">Sequence Reference Position Projection</span><h3>映射至真实 PDB 残基</h3><p>Guide 与 Target 两侧独立映射，再按 Duplex 原始位置关联；不推断实验活性或结构 mismatch。</p></div></header>
          <div className="projection-controls">
            <label>参考结构<select data-testid="projection-pdb" value={projectionPdb} onChange={event => { setProjectionPdb(event.target.value); clearProjection(); }}>
              {structures.map(item => <option key={item.pdb_id} value={item.pdb_id}>{item.pdb_id} · {item.title}</option>)}
            </select></label>
            <div className="projection-side-config"><strong>Guide 侧来源</strong><select aria-label="Guide 投影来源" data-testid="projection-guide-source" value={guideProjectionSource} onChange={event => { setGuideProjectionSource(event.target.value as typeof guideProjectionSource); clearProjection(); }}><option value="user_supplied">用户输入序列</option><option value="pdb_deposited">PDB 登记聚合物</option><option value="experimental_oligo">实验 Oligo</option></select>
              {guideProjectionSource === 'pdb_deposited' && <label>物理链<select data-testid="projection-guide-chain" value={guideProjectionChain} onChange={event => { setGuideProjectionChain(event.target.value); clearProjection(); }}>{guideProjectionChains.map(chain => <option value={chain.label_asym_id} key={chain.label_asym_id}>label {chain.label_asym_id} / auth {chain.auth_asym_id}</option>)}</select></label>}
              {guideProjectionSource === 'experimental_oligo' && <label>来源记录<select data-testid="projection-guide-oligo" value={guideProjectionOligo} onChange={event => { setGuideProjectionOligo(event.target.value); clearProjection(); }}><option value="">选择实验 guide 记录</option>{guideProjectionOligos.map(item => <option key={item.oligo_id} value={item.oligo_id}>{item.oligo_id} · {item.completeness}</option>)}</select><small>部分 guide/scaffold 不会补齐；服务端不满足完整性条件时拒绝投影。</small></label>}
            </div>
            <div className="projection-side-config"><strong>Target TS 侧来源</strong><select aria-label="Target 投影来源" data-testid="projection-target-source" value={targetProjectionSource} onChange={event => { setTargetProjectionSource(event.target.value as typeof targetProjectionSource); clearProjection(); }}><option value="user_supplied">用户输入序列</option><option value="pdb_deposited">PDB 登记聚合物</option><option value="experimental_oligo">实验 Oligo</option></select>
              {targetProjectionSource === 'pdb_deposited' && <label>物理链<select data-testid="projection-target-chain" value={targetProjectionChain} onChange={event => { setTargetProjectionChain(event.target.value); clearProjection(); }}>{targetProjectionChains.map(chain => <option value={chain.label_asym_id} key={chain.label_asym_id}>label {chain.label_asym_id} / auth {chain.auth_asym_id}{chain.segment_id ? ` · ${chain.segment_id}` : ''}</option>)}</select></label>}
              {targetProjectionSource === 'experimental_oligo' && <label>来源记录<select data-testid="projection-target-oligo" value={targetProjectionOligo} onChange={event => { setTargetProjectionOligo(event.target.value); clearProjection(); }}><option value="">选择实验 TS 记录</option>{targetProjectionOligos.map(item => <option key={item.oligo_id} value={item.oligo_id}>{item.oligo_id} · {item.completeness}</option>)}</select></label>}
            </div>
          </div>
          <label className="projection-preview-confirm"><input type="checkbox" data-testid="projection-preview-partial" checked={previewPartial} onChange={event => { setPreviewPartial(event.target.checked); clearProjection(); }} />允许显式预览部分算法候选（不会改变来源核验状态）</label>
          <button type="button" data-testid="projection-submit" disabled={projectionBusy || !active || !lastDuplexRequest} onClick={runProjection}>{projectionBusy ? '正在建立两侧映射…' : '建立 Duplex 结构投影'}</button>
          {projectionError && <p role="alert" className="duplex-error" data-testid="projection-error">{projectionError}</p>}
          {projection && <div className="projection-result" data-testid="projection-result">
            <p><b>投影状态：</b>{projection.projection_status} · <b>选择状态：</b>{projection.selection_status} · <b>物理拓扑：</b>{projection.physical_topology}</p>
            <p>结构 {projection.pdb_id} / model {projection.model_id} · analysis {projection.duplex_analysis_id.slice(0, 12)} · candidate {projection.duplex_candidate_id.slice(0, 12)}</p>
            {projection.projection_candidates.length > 1 && <label>联合映射候选<select data-testid="projection-candidate-picker" value={activeProjection?.projection_candidate_id ?? ''} onChange={event => { setProjectionCandidateId(event.target.value); setSelectedColumn(null); onProjectionSelectionChange([], null); }}>
              <option value="">请选择一个投影候选</option>
              {projection.projection_candidates.map((candidate, index) => <option key={candidate.projection_candidate_id} value={candidate.projection_candidate_id}>候选 {index + 1} · {candidate.projection_status} · {candidate.physical_topology}</option>)}
            </select></label>}
            {activeProjection && <div className="projection-column-list" data-testid="projection-columns"><span>选择 alignment column 以定位该列中有坐标的物理残基</span>{activeProjection.alignment_columns.map(column => <button type="button" key={column.alignment_column} data-testid="projection-column" data-column={column.alignment_column} aria-pressed={selectedColumn === column.alignment_column} onClick={() => selectProjectedColumn(column.alignment_column)}>
              列 {column.alignment_column} · {column.pair_relation} · Guide {column.guide_projection_ref ? column.guide_physical_residue ? `label ${column.guide_physical_residue.label_asym_id}:${column.guide_physical_residue.label_seq_id}` : '映射无坐标/未决' : '—'} · Target {column.target_projection_ref ? column.target_physical_residue ? `label ${column.target_physical_residue.label_asym_id}:${column.target_physical_residue.label_seq_id}` : '映射无坐标/未决' : '—'}
            </button>)}</div>}
            {activeProjectedColumn && <div className="duplex-column-detail" data-testid="projection-column-detail"><strong>列 {activeProjectedColumn.alignment_column} · {activeProjectedColumn.pair_relation}</strong><span>Guide physical residue：{activeProjectedColumn.guide_physical_residue ? `${activeProjectedColumn.guide_physical_residue.pdb_id} model ${activeProjectedColumn.guide_physical_residue.model_id}, label ${activeProjectedColumn.guide_physical_residue.label_asym_id}:${activeProjectedColumn.guide_physical_residue.label_seq_id}, auth ${activeProjectedColumn.guide_physical_residue.auth_asym_id}:${activeProjectedColumn.guide_physical_residue.auth_seq_id ?? '—'}, ${activeProjectedColumn.guide_physical_residue.component_id}, ${activeProjectedColumn.guide_physical_residue.coordinate_status}` : '无物理残基'}</span><span>Target physical residue：{activeProjectedColumn.target_physical_residue ? `${activeProjectedColumn.target_physical_residue.pdb_id} model ${activeProjectedColumn.target_physical_residue.model_id}, label ${activeProjectedColumn.target_physical_residue.label_asym_id}:${activeProjectedColumn.target_physical_residue.label_seq_id}, auth ${activeProjectedColumn.target_physical_residue.auth_asym_id}:${activeProjectedColumn.target_physical_residue.auth_seq_id ?? '—'}, ${activeProjectedColumn.target_physical_residue.component_id}, ${activeProjectedColumn.target_physical_residue.coordinate_status}` : '无物理残基'}</span></div>}
            {projectionNotice && <p role="status" data-testid="projection-notice">{projectionNotice}</p>}
            {projection.warnings.map((warning, index) => <p key={index} className="projection-warning">{warning}</p>)}
          </div>}
        </section>
      </div>}
    </>}
  </section>;
}

import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import MolstarViewer from '../workbench/MolstarViewer';
import type { Chain, Residue, SelectedResidue, StructureInfo } from '../workbench/types';
import './home.css';

const demoFile = '/demo/rna-hairpin-1jwc.cif';
const demoId = 'RNA-1JWC-DEMO';
const demoSequence = 'GGCCAAAGGCCCUUUUCAGGGCCACCCA';
const observedCoreSequence = 'GGCCCUUUUCAGGGCC';
const demoSha256 = '747ED135D1EB1D5CC05A15EE8AA88C407A71AE293A3D2B549E77F32CD33A06C5';
const bases = [...demoSequence];
const observedAtomCounts = [31, 34, 31, 31, 31, 30, 30, 30, 31, 33, 34, 34, 34, 31, 31, 31];
const monomer = { A: 'A', C: 'C', G: 'G', U: 'U' } as const;

function makeDemoChain(): Chain {
  const residues: Residue[] = bases.map((base, index): Residue => {
    const labelSeqId = index + 1;
    const observed = labelSeqId >= 8 && labelSeqId <= 23;
    const atomCount = observedAtomCounts[labelSeqId - 8];
    const atomCountByModel: Record<string, number> = observed ? { '1': atomCount } : {};
    return {
    label_seq_id: String(labelSeqId), auth_seq_id: observed ? String(labelSeqId - 7) : null, insertion_code: null,
    mon_id: monomer[base as keyof typeof monomer], auth_mon_id: monomer[base as keyof typeof monomer], canonical: base,
    component_id: monomer[base as keyof typeof monomer], component_kind: 'standard_nucleotide',
    atom_count_by_model: atomCountByModel,
    coordinate_status: observed ? 'observed' : 'unobserved', coordinate_presence: observed,
  }; });
  return {
    label_asym_id: 'A', auth_asym_id: 'A', entity_id: '1', polymer_type: 'RNA', role: 'unknown',
    logical_strand_id: null, segment_id: null, sequence_5_to_3: demoSequence, sequence_raw: demoSequence,
    sequence_normalized: demoSequence, sequence_length: demoSequence.length, coordinate_residue_count: 16,
    coordinate_coverage: 16 / 28,
    sequence_orientation: { raw_direction: '5_to_3', standard_direction: '5_to_3', status: 'verified', source_reference: ['RCSB PDB 1JWC entity 1'] },
    residues,
  };
}

const demoStructure: StructureInfo = {
  pdb_id: '1JWC', title: 'NMR solution structure of the RNA hairpin binding site for the histone stem-loop binding protein',
  experimental_method: ['SOLUTION NMR'], resolution_angstrom: null, model_count: 1,
  source_url: 'https://www.rcsb.org/structure/1JWC', download_url: 'https://files.rcsb.org/download/1JWC.cif',
  file_size_bytes: 78771, file_sha256: demoSha256, chains: [makeDemoChain()],
};

type LocalStructure = { id: string; name: string; format: 'pdb' | 'mmcif'; data: string; demo: boolean };

function hasStructureRecords(data: string, format: 'pdb' | 'mmcif') {
  if (format === 'pdb') return /^(?:ATOM  |HETATM)/m.test(data);
  return /^data_\S*/mi.test(data) && /_atom_site\./i.test(data);
}

export default function StructureBrowserPage() {
  const [demo, setDemo] = useState<LocalStructure | null>(null);
  const [uploaded, setUploaded] = useState<LocalStructure | null>(null);
  const [selected, setSelected] = useState<SelectedResidue | null>(null);
  const [viewerStatus, setViewerStatus] = useState<{ status: 'loading' | 'ready' | 'error'; message?: string }>({ status: 'loading', message: '正在读取本地 1JWC 示例结构…' });
  const [fileError, setFileError] = useState('');
  const inputRef = useRef<HTMLInputElement>(null);
  const uploadSequence = useRef(0);

  useEffect(() => {
    const controller = new AbortController();
    fetch(demoFile, { signal: controller.signal })
      .then(response => { if (!response.ok) throw new Error(`无法读取本地 1JWC Demo（${response.status}）`); return response.text(); })
      .then(data => {
        if (!hasStructureRecords(data, 'mmcif')) throw new Error('内置 mmCIF 缺少有效的 _atom_site 坐标数据。');
        setDemo({ id: demoId, name: '1JWC · histone RNA hairpin', format: 'mmcif', data, demo: true });
      })
      .catch(error => { if (!controller.signal.aborted) setViewerStatus({ status: 'error', message: error instanceof Error ? error.message : '本地 Demo 读取失败' }); });
    return () => { controller.abort(); uploadSequence.current += 1; };
  }, []);

  const active = uploaded ?? demo;
  const structure = useMemo<StructureInfo | null>(() => {
    if (!active) return null;
    if (!active.demo) return { ...demoStructure, pdb_id: active.id, title: active.name, chains: [], file_sha256: '', file_size_bytes: new Blob([active.data]).size };
    return { ...demoStructure, file_size_bytes: new Blob([active.data]).size };
  }, [active]);
  const onStatus = useCallback((status: 'loading' | 'ready' | 'error', message?: string) => setViewerStatus({ status, message }), []);
  const onResidueClick = useCallback((residue: SelectedResidue) => setSelected(residue), []);

  const loadFile = async (file?: File) => {
    const request = ++uploadSequence.current;
    setFileError(''); setSelected(null);
    if (!file) return;
    const suffix = file.name.toLowerCase().split('.').pop();
    const format = suffix === 'pdb' || suffix === 'ent' ? 'pdb' : suffix === 'cif' || suffix === 'mmcif' ? 'mmcif' : null;
    if (!format) { setFileError('文件格式不支持。请选择 .pdb、.ent、.cif 或 .mmcif 文件。'); if (inputRef.current) inputRef.current.value = ''; return; }
    try {
      const data = await file.text();
      if (request !== uploadSequence.current) return;
      if (!data.trim()) throw new Error('文件内容为空。');
      if (!hasStructureRecords(data, format)) throw new Error('文件内容中未找到有效的 PDB 原子记录或 mmCIF _atom_site 数据。');
      const id = `UPLOAD-${request}-${file.name}`;
      setUploaded({ id, name: file.name, format, data, demo: false });
      setViewerStatus({ status: 'loading', message: '正在解析用户选择的结构文件…' });
    } catch (error) { setFileError(error instanceof Error ? error.message : '读取文件失败。'); }
    if (inputRef.current) inputRef.current.value = '';
  };

  const restoreDemo = () => { uploadSequence.current += 1; setSelected(null); setFileError(''); setUploaded(null); setViewerStatus({ status: 'loading', message: '正在恢复 1JWC 演示结构…' }); };

  return <div className="structure-browser-page">
    <header className="browser-header"><a href="/">← Cas9Scope 首页</a><a href="/dev/molstar">序列分析工作台 ↗</a></header>
    <section className="browser-heading">
      <div><span className="home-section-index">STRUCTURE BROWSER · MOL* 5.13.1</span><h1>结构浏览</h1><p>先浏览一份本地实验 RNA 结构，也可以随时打开自己的 PDB / mmCIF。</p></div>
      <div className="browser-status" data-testid="structure-browser-status" role="status">{viewerStatus.status === 'ready' ? '● 结构已就绪' : viewerStatus.status === 'loading' ? `◌ ${viewerStatus.message ?? '结构加载中'}` : `! ${viewerStatus.message ?? '结构加载失败'}`}</div>
    </section>

    {structure && active ? <main className="browser-layout">
      <section className="browser-viewer-card" aria-label="三维结构视口">
        <div className="viewer-stage">
          <MolstarViewer structure={structure} localStructure={{ id: active.id, format: active.format, data: active.data }} onResidueClick={onResidueClick} onStatus={onStatus} selected={selected} selectionEnabled={Boolean(selected)} previewIdentities={null} previewCandidateId={null} showNucleicFocus={active.demo} />
          <div className="browser-viewer-tag">{active.demo ? '演示结构 · 实验解析 RNA · 1JWC' : `本地文件 · ${active.name}`}</div>
        </div>
      </section>
      <aside className="browser-info-card">
        <span className="home-section-index">CURRENT STRUCTURE</span>
        <h2>{active.demo ? 'Histone RNA hairpin core' : active.name}</h2>
        {active.demo && <div className="browser-demo-note" data-testid="demo-science-boundary"><b>演示结构 · 真实实验解析</b>RCSB PDB 1JWC 的 RNA 溶液 NMR 结构。视口仅显示有坐标的发卡核心；它不是 Cas9 实验数据，也不代表用户样本或分析结果。</div>}
        <dl>
          <div><dt>PDB ID · RNA 链</dt><dd>{active.demo ? '1JWC · entity 1 · label A / auth A' : '用户本地文件'}</dd></div>
          <div><dt>实验方法</dt><dd>{active.demo ? 'Solution NMR · 1 个提交模型' : '本地结构文件'}</dd></div>
          {active.demo && <><div><dt>登记聚合物序列 · 28 nt</dt><dd>{demoSequence}</dd></div><div><dt>有坐标的发卡核心 · 16 nt</dt><dd>{observedCoreSequence}</dd></div><div><dt>实际坐标覆盖</dt><dd>label 8–23 · 16/28 · auth 1–16</dd></div><div><dt>未观测登记位置</dt><dd>label 1–7、24–28（无原子坐标）</dd></div><div><dt>分辨率</dt><dd>不适用（溶液 NMR）</dd></div><div><dt>来源文献</dt><dd><a href="https://doi.org/10.1017/s1355838202013869" target="_blank" rel="noreferrer">DeJong et al. · RNA 2002 ↗</a></dd></div></>}
          <div><dt>数据来源</dt><dd>{active.demo ? <a href="https://www.rcsb.org/structure/1JWC" target="_blank" rel="noreferrer">RCSB Protein Data Bank ↗</a> : '用户本地文件'}</dd></div>
          {active.demo && <div><dt>来源边界</dt><dd>RCSB entity 为 28 nt；论文描述 26 nt 构建，本 Demo 保留该差异，不作序列映射。</dd></div>}
        </dl>
        <label className="browser-file-input"><span>选择本地结构文件</span><input ref={inputRef} data-testid="structure-file-input" type="file" accept=".pdb,.ent,.cif,.mmcif,chemical/x-pdb,chemical/x-mmcif" onChange={event => void loadFile(event.currentTarget.files?.[0])} /><small className="browser-file-help">文件仅在当前浏览器本地读取，不会上传。演示结构不会进入 Mapping、Duplex 或 Projection。</small></label>
        <div className="browser-file-actions"><button type="button" onClick={() => inputRef.current?.click()}>打开结构</button><button type="button" onClick={restoreDemo} disabled={!uploaded}>恢复 Demo</button></div>
        {fileError && <p className="browser-file-error" role="alert">{fileError}</p>}
        {viewerStatus.status === 'error' && <p className="browser-file-error" role="alert">结构未能解析。请确认文件是有效的 PDB 或 mmCIF。</p>}
        {selected && <div className="browser-residue-card" data-testid="browser-residue-detail"><b>已选残基 · 坐标存在</b><code>model {selected.model_id} · label {selected.label_asym_id}:{selected.label_seq_id}<br />auth {selected.auth_asym_id}:{selected.auth_seq_id ?? '—'} · {selected.component_id}</code>{!active.demo && <p>此为结构身份展示；未建立与实验序列的映射。</p>}</div>}
        <p className="browser-rotate-note">拖动旋转 · 滚轮缩放 · 右键平移。1JWC 坐标来自 RCSB；仅 label 8–23 具备坐标，示例用途不构成 Cas9 结构映射或实验结论。</p>
      </aside>
    </main> : <div className="browser-loading" role="status">{viewerStatus.status === 'error' ? '内置示例无法读取，请刷新页面重试。' : '正在准备本地 RNA 结构…'}</div>}
  </div>;
}

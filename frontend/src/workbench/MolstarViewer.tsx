import { useEffect, useRef, useState } from 'react';
import { createRoot, type Root } from 'react-dom/client';
import { createPluginUI } from 'molstar/lib/mol-plugin-ui';
import type { PluginUIContext } from 'molstar/lib/mol-plugin-ui/context';
import { DefaultPluginUISpec } from 'molstar/lib/mol-plugin-ui/spec';
import { PluginConfig } from 'molstar/lib/mol-plugin/config';
import { StructureElement, StructureProperties } from 'molstar/lib/mol-model/structure';
import { OrderedSet } from 'molstar/lib/mol-data/int';
import { Color } from 'molstar/lib/mol-util/color';
import type { Structure as MolStructure } from 'molstar/lib/mol-model/structure';
import type { PhysicalResidueIdentity, SelectedResidue, StructureInfo, Chain } from './types';
import './molstar.scss';

// createPluginUI resolves only after the Plugin UI has mounted. Serialize UI
// creation for a reused host so a cancelled initialization cannot race a retry.
const pendingPluginUiByHost = new WeakMap<Element, Promise<PluginUIContext>>();
let pluginContextSequence = 0;
const exposeMolstarTestHooks = import.meta.env.DEV || import.meta.env.VITE_CAS9SCOPE_TEST_HOOKS === '1';

function viewerDiagnostic(pdbId: string, phase: string, event: 'start' | 'end' | 'failed' | 'instant', startedAt?: number, details?: Record<string, unknown>) {
  if (import.meta.env.VITE_CAS9SCOPE_DIAGNOSTICS !== '1') return;
  const now = performance.now();
  console.info('[cas9scope-molstar-diagnostic]', JSON.stringify({
    timestamp_ms: performance.timeOrigin + now,
    performance_now_ms: now,
    pdb_id: pdbId,
    phase,
    event,
    elapsed_ms: startedAt === undefined ? null : now - startedAt,
    ...details,
  }));
}

async function withViewerDiagnostic<T>(pdbId: string, phase: string, action: () => Promise<T> | T): Promise<T> {
  if (import.meta.env.VITE_CAS9SCOPE_DIAGNOSTICS !== '1') return action();
  const startedAt = performance.now();
  viewerDiagnostic(pdbId, phase, 'start', startedAt);
  try {
    const result = await action();
    viewerDiagnostic(pdbId, phase, 'end', startedAt);
    return result;
  } catch (error) {
    viewerDiagnostic(pdbId, phase, 'failed', startedAt, { error: error instanceof Error ? error.message : String(error) });
    throw error;
  }
}

function withSyncViewerDiagnostic<T>(pdbId: string, phase: string, action: () => T): T {
  if (import.meta.env.VITE_CAS9SCOPE_DIAGNOSTICS !== '1') return action();
  const startedAt = performance.now();
  viewerDiagnostic(pdbId, phase, 'start', startedAt);
  try {
    const result = action();
    viewerDiagnostic(pdbId, phase, 'end', startedAt);
    return result;
  } catch (error) {
    viewerDiagnostic(pdbId, phase, 'failed', startedAt, { error: error instanceof Error ? error.message : String(error) });
    throw error;
  }
}

declare global {
  interface Window {
    __cas9scopeClickResidue?: (labelAsymId: string, labelSeqId: number) => void;
  }
}

interface Props {
  structure: StructureInfo;
  localStructure?: { id: string; format: 'pdb' | 'mmcif'; data: string } | null;
  onResidueClick: (residue: SelectedResidue) => void;
  onStatus: (status: 'loading' | 'ready' | 'error', message?: string) => void;
  selected: SelectedResidue | null;
  selectionEnabled: boolean;
  previewIdentities: PhysicalResidueIdentity[] | null;
  previewCandidateId: string | null;
  showNucleicFocus?: boolean;
}

function chainsForLabel(structure: StructureInfo, label: string): Chain | undefined {
  return structure.chains.find(chain => chain.label_asym_id === label);
}

function lociForIdentity(model: MolStructure, identity: Pick<PhysicalResidueIdentity, 'model_id' | 'label_asym_id' | 'label_seq_id'>) {
  const allModels = StructureElement.Loci.fromSchema(model, {
    label_asym_id: identity.label_asym_id,
    label_seq_id: Number(identity.label_seq_id),
  });
  const elements = allModels.elements.filter(item => String(item.unit.model.modelNum) === identity.model_id);
  return StructureElement.Loci(model, elements);
}

function lociForChain(model: MolStructure, labelAsymId: string) {
  const allModels = StructureElement.Loci.fromSchema(model, { label_asym_id: labelAsymId });
  const modelId = String(model.models[0]?.modelNum ?? '1');
  const elements = allModels.elements.filter(item => String(item.unit.model.modelNum) === modelId);
  return StructureElement.Loci(model, elements);
}

function colorForRole(role: string) {
  const colors: Record<string, string> = {
    protein: '#C1CAD2', gRNA: '#8F7EAC', TS: '#6D8DA5', NTS: '#BE8196', unknown: '#AAA29A',
  };
  return Color.fromHexStyle(colors[role] ?? colors.unknown);
}

function selectedResidueFromLoci(loci: any, structure: StructureInfo): SelectedResidue | null {
  if (!StructureElement.Loci.is(loci) || loci.elements.length === 0) return null;
  const { unit, indices } = loci.elements[0];
  if (!unit || !indices || OrderedSet.size(indices) === 0) return null;
  const element = unit.elements[OrderedSet.getAt(indices, 0)];
  const location = StructureElement.Location.create(loci.structure, unit, element);
  const label_asym_id = StructurePropertiesFor.chain(location);
  const label_seq_id = String(StructurePropertiesFor.seq(location));
  const chain = chainsForLabel(structure, label_asym_id);
  const residue = chain?.residues.find(item => item.label_seq_id === label_seq_id);
  if (!chain || !residue) {
    const componentId = StructureProperties.residue.label_comp_id(location) || 'UNK';
    return {
      pdb_id: structure.pdb_id,
      model_id: String(unit.model.modelNum),
      label_asym_id,
      auth_asym_id: StructureProperties.chain.auth_asym_id(location) || label_asym_id,
      label_seq_id,
      auth_seq_id: String(StructureProperties.residue.auth_seq_id(location) ?? '') || null,
      role: 'unknown',
      mon_id: componentId,
      component_id: componentId,
      coordinate_status: 'observed',
      coordinate_presence: true,
      mapping_status: 'not_assessed',
    };
  }
  return {
    pdb_id: structure.pdb_id,
    model_id: String(unit.model.modelNum),
    label_asym_id,
    auth_asym_id: chain.auth_asym_id,
    label_seq_id,
    auth_seq_id: residue.auth_seq_id,
    role: chain.role,
    mon_id: residue.mon_id,
    component_id: residue.component_id,
    coordinate_status: residue.coordinate_status,
    coordinate_presence: residue.coordinate_presence,
  };
}

const StructurePropertiesFor = {
  chain: (location: any) => StructureProperties.chain.label_asym_id(location),
  seq: (location: any) => StructureProperties.residue.label_seq_id(location),
};

export default function MolstarViewer({ structure, localStructure = null, onResidueClick, onStatus, selected, selectionEnabled, previewIdentities, previewCandidateId, showNucleicFocus = true }: Props) {
  const hostRef = useRef<HTMLDivElement>(null);
  const pluginRef = useRef<PluginUIContext | null>(null);
  const generation = useRef(0);
  const [reloadToken, setReloadToken] = useState(0);
  const [plugin, setPlugin] = useState<PluginUIContext | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [viewerSelectionKey, setViewerSelectionKey] = useState<string | null>(null);
  const [molstarSelectionEmpty, setMolstarSelectionEmpty] = useState(true);
  const [cameraMode, setCameraMode] = useState<'overall' | 'nucleic' | 'position'>('overall');
  const clickSubscription = useRef<any>(null);
  const residueClickRef = useRef(onResidueClick);
  const structureRef = useRef(structure);
  const loadGeneration = useRef(0);
  const pendingStructureLoad = useRef<Promise<void>>(Promise.resolve());

  useEffect(() => { residueClickRef.current = onResidueClick; }, [onResidueClick]);
  structureRef.current = structure;

  useEffect(() => {
    let cancelled = false;
    let debugResidueClick: Window['__cas9scopeClickResidue'];
    let rendererRoot: Root | null = null;
    const scheduleRendererRootUnmount = () => {
      const root = rendererRoot;
      rendererRoot = null;
      if (!root) return;
      queueMicrotask(() => withSyncViewerDiagnostic(structureRef.current.pdb_id, 'react_root_unmount', () => root.unmount()));
    };
    const requestId = ++generation.current;
    const initialize = async () => {
      setError(null);
      onStatus('loading', '正在初始化三维视口…');
      if (!hostRef.current) return;
      try {
        if (!window.WebGLRenderingContext) throw new Error('当前浏览器未提供 WebGL，无法显示分子结构。');
        const spec = DefaultPluginUISpec();
        // The workbench uses local mmCIF and does not expose Mol* remote snapshots.
        // Disable their default external list request to avoid an unrelated network
        // dependency and failure noise in offline/restricted environments.
        spec.components = { ...spec.components, remoteState: 'none' };
        spec.config = [...(spec.config ?? []), [PluginConfig.Viewport.ShowExpand, false]];
        const target = hostRef.current;
        if (!target) return;
        const pendingHostInitialization = pendingPluginUiByHost.get(target);
        if (pendingHostInitialization) {
          await pendingHostInitialization.catch(() => undefined);
          await new Promise<void>(resolve => queueMicrotask(resolve));
        }
        if (cancelled || requestId !== generation.current) return;
        const creation = withViewerDiagnostic(structureRef.current.pdb_id, 'plugin_initialization', () => createPluginUI({
          target,
          spec,
          render: (component, container) => {
            rendererRoot = createRoot(container);
            rendererRoot.render(component);
          },
        }));
        pendingPluginUiByHost.set(target, creation);
        let instance: PluginUIContext;
        try {
          instance = await creation;
        } finally {
          if (pendingPluginUiByHost.get(target) === creation) pendingPluginUiByHost.delete(target);
        }
        if (cancelled || requestId !== generation.current) {
          instance.dispose();
          scheduleRendererRootUnmount();
          return;
        }
        pluginRef.current = instance;
        setPlugin(instance);
        if (exposeMolstarTestHooks) (window as any).__cas9scopeMolstarPluginContextId = ++pluginContextSequence;
        const subscription = withSyncViewerDiagnostic(structureRef.current.pdb_id, 'click_subscription', () => instance.behaviors.interaction.click.subscribe(event => {
          const selected = selectedResidueFromLoci((event as any).current?.loci ?? (event as any).current, structureRef.current);
          if (selected) residueClickRef.current(selected);
        }));
        clickSubscription.current = subscription;
        if (exposeMolstarTestHooks) {
          debugResidueClick = (labelAsymId, labelSeqId) => {
            const model = instance.managers.structure.hierarchy.current.structures[0]?.cell.obj?.data as MolStructure | undefined;
            if (!model) return;
            const loci = StructureElement.Loci.fromSchema(model, { label_asym_id: labelAsymId, label_seq_id: labelSeqId });
            if (StructureElement.Loci.isEmpty(loci)) return;
            instance.behaviors.interaction.click.next({ current: { loci, repr: undefined }, buttons: 0, button: 0, modifiers: {} } as any);
          };
          window.__cas9scopeClickResidue = debugResidueClick;
          (window as any).__cas9scopeMolstarMarking = () => {
            const canvas = instance.canvas3d;
            if (!canvas) return null;
            return {
              selectColor: canvas.props.renderer.selectColor,
              selectStrength: canvas.props.renderer.selectStrength,
              highlightColor: canvas.props.renderer.highlightColor,
              highlightStrength: canvas.props.renderer.highlightStrength,
              colorMarker: canvas.props.renderer.colorMarker,
              markingEnabled: canvas.props.marking.enabled,
              selectEdgeColor: canvas.props.marking.selectEdgeColor,
              highlightEdgeColor: canvas.props.marking.highlightEdgeColor,
            };
          };
        }
        viewerDiagnostic(structureRef.current.pdb_id, 'plugin_ready', 'instant', undefined, { generation: requestId });
      } catch (cause) {
        if (cancelled || requestId !== generation.current) return;
        const message = cause instanceof Error ? cause.message : 'Mol* 初始化失败';
        scheduleRendererRootUnmount();
        setError(message);
        onStatus('error', message);
      }
    };
    // React StrictMode replays effects in development. Starting initialization
    // in a microtask lets the replay cleanup cancel its first, not-yet-started
    // effect instead of constructing a second Mol* context and React root.
    queueMicrotask(() => {
      if (!cancelled) void initialize();
    });
    return () => {
      viewerDiagnostic(structureRef.current.pdb_id, 'cleanup', 'instant', undefined, { event_detail: 'start' });
      cancelled = true;
      loadGeneration.current += 1;
      const instance = pluginRef.current;
      pluginRef.current = null;
      if (exposeMolstarTestHooks && window.__cas9scopeClickResidue === debugResidueClick) delete window.__cas9scopeClickResidue;
      if (exposeMolstarTestHooks && (window as any).__cas9scopeMolstarMarking) delete (window as any).__cas9scopeMolstarMarking;
      if (instance) {
        if (clickSubscription.current) {
          const unsubscribeStartedAt = performance.now();
          viewerDiagnostic(structureRef.current.pdb_id, 'click_unsubscribe', 'start', unsubscribeStartedAt);
          clickSubscription.current.unsubscribe();
          viewerDiagnostic(structureRef.current.pdb_id, 'click_unsubscribe', 'end', unsubscribeStartedAt);
        }
        clickSubscription.current = null;
        const disposeStartedAt = performance.now();
        viewerDiagnostic(structureRef.current.pdb_id, 'plugin_dispose_call', 'start', disposeStartedAt);
        try {
          instance.dispose();
        } finally {
          viewerDiagnostic(structureRef.current.pdb_id, 'plugin_dispose_call', 'end', disposeStartedAt, { note: '调用返回耗时，不代表浏览器 GPU 资源已经回收' });
          scheduleRendererRootUnmount();
        }
      }
      setPlugin(null);
    };
  }, [onStatus, reloadToken]);

  useEffect(() => {
    if (!plugin) return;
    let cancelled = false;
    const requestId = ++loadGeneration.current;
    const pdbId = localStructure?.id ?? structure.pdb_id;
    const trajectoryFormat = localStructure?.format ?? 'mmcif';
    const controller = new AbortController();
    const previousLoad = pendingStructureLoad.current;
    const loadStartedAt = performance.now();
    onStatus('loading', `正在解析 ${pdbId} ${trajectoryFormat === 'pdb' ? 'PDB' : 'mmCIF'}…`);
    setError(null);
    setViewerSelectionKey(null);
    setMolstarSelectionEmpty(true);
    setCameraMode('overall');
    const currentLoad = (async () => {
      await previousLoad.catch(() => undefined);
      if (cancelled || requestId !== loadGeneration.current) return;
      plugin.managers.interactivity.lociSelects.deselectAll();
      await withViewerDiagnostic(pdbId, 'clear_previous_structure', () => plugin.clear(false));
      let structureText: string;
      if (localStructure) {
        structureText = localStructure.data;
      } else {
        const response = await withViewerDiagnostic(pdbId, 'cif_fetch', () => fetch(`/api/structures/${pdbId}/cif`, { signal: controller.signal }));
        if (!response.ok) throw new Error(`本地结构接口返回 ${response.status}`);
        structureText = await withViewerDiagnostic(pdbId, 'response_text_read', () => response.text());
      }
      if (cancelled || requestId !== loadGeneration.current) return;
      const extension = trajectoryFormat === 'pdb' ? 'pdb' : 'cif';
      const data = await withViewerDiagnostic(pdbId, 'rawData', () => plugin.builders.data.rawData({ data: structureText, label: `${pdbId}.${extension}` }));
      const trajectory = await withViewerDiagnostic(pdbId, 'parseTrajectory', () => plugin.builders.structure.parseTrajectory(data, trajectoryFormat));
      const isRnaHairpinDemo = localStructure?.id === 'RNA-1JWC-DEMO';
      const roleColors = isRnaHairpinDemo
        ? [Color.fromHexStyle('#8293AA')]
        : structure.chains.length ? structure.chains.map(chain => colorForRole(chain.role)) : [colorForRole('unknown')];
      await withViewerDiagnostic(pdbId, 'hierarchy_applyPreset', () => plugin.builders.structure.hierarchy.applyPreset(trajectory, 'default', {
        representationPreset: isRnaHairpinDemo ? 'polymer-cartoon' : undefined,
        representationPresetParams: {
          ignoreHydrogens: true,
          quality: isRnaHairpinDemo ? 'high' : 'auto',
          theme: {
            globalName: 'chain-id',
            globalColorParams: {
              asymId: 'label',
              palette: { name: 'colors', params: { list: { kind: 'set', colors: roleColors } } },
            },
          },
        },
      }));
      if (cancelled || requestId !== loadGeneration.current) return;
      const loadedStructure = plugin.managers.structure.hierarchy.current.structures[0]?.cell.obj?.data as MolStructure | undefined;
      const observedAtomCount = loadedStructure?.units.reduce((count, unit) => count + unit.elements.length, 0) ?? 0;
      if (!loadedStructure || observedAtomCount === 0) {
        throw new Error('结构文件已解析，但没有可显示的原子坐标。请检查 PDB/mmCIF 文件内容。');
      }
      // Explicitly enable the Mol* marking pass and set its fill and outline
      // colors after the hierarchy preset; the stock select edge is green.
      plugin.canvas3d?.setProps({
        renderer: {
          backgroundColor: Color.fromHexStyle('#FBFCFD'),
          colorMarker: true,
          selectColor: Color.fromHexStyle('#D9A06F'),
          selectStrength: 0.42,
          highlightColor: Color.fromHexStyle('#C98B9D'),
          highlightStrength: 0.32,
        },
        marking: {
          enabled: true,
          selectEdgeColor: Color.fromHexStyle('#B96F84'),
          selectEdgeStrength: 0.85,
          highlightEdgeColor: Color.fromHexStyle('#C98B9D'),
          highlightEdgeStrength: 0.55,
        },
      });
      plugin.managers.camera.reset(undefined, 0);
      if (isRnaHairpinDemo && loadedStructure) {
        const demoLoci = lociForChain(loadedStructure, 'A');
        if (!StructureElement.Loci.isEmpty(demoLoci)) {
          plugin.managers.camera.focusLoci(demoLoci, { minRadius: 8, extraRadius: 5, durationMs: 0 });
        }
      }
      setCameraMode('overall');
      viewerDiagnostic(pdbId, 'viewer_ready', 'instant', undefined, { generation: requestId, total_elapsed_ms: performance.now() - loadStartedAt });
      onStatus('ready');
    })().catch(cause => {
      if (cancelled || requestId !== loadGeneration.current || (cause instanceof DOMException && cause.name === 'AbortError')) return;
      const message = cause instanceof Error ? cause.message : '结构加载失败';
      setError(message);
      onStatus('error', message);
    });
    pendingStructureLoad.current = currentLoad;
    return () => {
      cancelled = true;
      controller.abort();
    };
  }, [plugin, structure.pdb_id, localStructure?.id, localStructure?.format, localStructure?.data, onStatus]);

  useEffect(() => {
    if (!plugin) {
      setViewerSelectionKey(null);
      setMolstarSelectionEmpty(true);
      return;
    }
    const clearSelection = () => {
      plugin.managers.interactivity.lociSelects.deselectAll();
      const currentStructure = plugin.managers.structure.hierarchy.current.structures[0]?.cell.obj?.data as MolStructure | undefined;
      const currentSelection = currentStructure ? plugin.managers.structure.selection.getLoci(currentStructure) : undefined;
      const empty = !currentSelection || !StructureElement.Loci.is(currentSelection) || StructureElement.Loci.isEmpty(currentSelection);
      setViewerSelectionKey(null);
      setMolstarSelectionEmpty(empty);
    };
    if (previewIdentities) {
      const model = plugin.managers.structure.hierarchy.current.structures[0]?.cell.obj?.data as MolStructure | undefined;
      if (!model || previewIdentities.length === 0) { clearSelection(); return; }
      let previewLoci: ReturnType<typeof StructureElement.Loci.fromSchema> | null = null;
      const selectedKeys: string[] = [];
      for (const identity of previewIdentities) {
        if (identity.pdb_id !== structure.pdb_id || identity.coordinate_status !== 'observed') continue;
        const chain = chainsForLabel(structure, identity.label_asym_id);
        const residue = chain?.residues.find(item => item.label_seq_id === identity.label_seq_id);
        if (!residue?.coordinate_presence || residue.coordinate_status !== 'observed') continue;
        const loci = lociForIdentity(model, identity);
        if (StructureElement.Loci.isEmpty(loci)) continue;
        previewLoci = previewLoci ? StructureElement.Loci.union(previewLoci, loci) : loci;
        selectedKeys.push(`${identity.pdb_id}:${identity.label_asym_id}:${identity.label_seq_id}`);
      }
      if (!previewLoci || StructureElement.Loci.isEmpty(previewLoci)) { clearSelection(); return; }
      plugin.managers.interactivity.lociSelects.deselectAll();
      plugin.managers.interactivity.lociSelects.select({ loci: previewLoci });
      const actualPreview = plugin.managers.structure.selection.getLoci(model);
      const empty = !StructureElement.Loci.is(actualPreview) || StructureElement.Loci.isEmpty(actualPreview);
      setMolstarSelectionEmpty(empty);
      if (empty) { setViewerSelectionKey(null); return; }
      plugin.managers.camera.focusLoci(previewLoci, { minRadius: 44, extraRadius: 30, durationMs: 420 });
      setCameraMode('position');
      setViewerSelectionKey(`preview:${previewCandidateId ?? 'candidate'}:${selectedKeys.join(',')}`);
      return;
    }
    if (!selectionEnabled || !selected || selected.pdb_id !== structure.pdb_id || !selected.coordinate_presence || selected.mapping_status === 'ambiguous' || selected.mapping_status === 'unresolved' || (selected.mapping_status === 'partial' && !selectionEnabled)) {
      clearSelection();
      return;
    }
    const model = plugin.managers.structure.hierarchy.current.structures[0]?.cell.obj?.data as MolStructure | undefined;
    if (!model) { clearSelection(); return; }
    const loci = lociForIdentity(model, selected);
    if (StructureElement.Loci.isEmpty(loci)) { clearSelection(); return; }
    plugin.managers.interactivity.lociSelects.deselectAll();
    plugin.managers.interactivity.lociSelects.select({ loci });
    const actualSelection = plugin.managers.structure.selection.getLoci(model);
    const empty = !StructureElement.Loci.is(actualSelection) || StructureElement.Loci.isEmpty(actualSelection);
    setMolstarSelectionEmpty(empty);
    if (empty) { setViewerSelectionKey(null); return; }
    plugin.managers.camera.focusLoci(loci, { minRadius: 44, extraRadius: 30, durationMs: 420 });
    setCameraMode('position');
    setViewerSelectionKey(`${selected.pdb_id}:${selected.label_asym_id}:${selected.label_seq_id}`);
  }, [plugin, selected, selectionEnabled, previewIdentities, previewCandidateId, structure.pdb_id]);

  const focusOverall = () => {
    if (!plugin?.canvas3d) return;
    plugin.managers.camera.reset(undefined, 420);
    setCameraMode('overall');
  };

  const focusNucleicAcids = () => {
    if (!plugin?.canvas3d) return;
    const model = plugin.managers.structure.hierarchy.current.structures[0]?.cell.obj?.data as MolStructure | undefined;
    if (!model) return;
    // Center the view on the target strand region, where Guide–Target context
    // is inspected. Keep every chain as a separate loci; this only combines
    // camera bounds and never changes chain identity or creates a bond.
    const targetChains = structure.chains.filter(chain => chain.role === 'TS' || chain.role === 'NTS');
    const guideChains = structure.chains.filter(chain => chain.role === 'gRNA');
    const nucleicChains = structure.chains.filter(chain => chain.polymer_type === 'RNA' || chain.polymer_type === 'DNA');
    const focusChains = targetChains.length > 0 ? targetChains : guideChains.length > 0 ? guideChains : nucleicChains;
    const loci = focusChains
      .map(chain => lociForChain(model, chain.label_asym_id))
      .filter(chainLoci => !StructureElement.Loci.isEmpty(chainLoci));
    if (loci.length === 0) return;
    const demoCameraPadding = localStructure?.id === 'RNA-1JWC-DEMO' ? { minRadius: 8, extraRadius: 5 } : { minRadius: 22, extraRadius: 14 };
    plugin.managers.camera.focusLoci(loci, { ...demoCameraPadding, durationMs: 420 });
    setCameraMode('nucleic');
  };

  return <div className="molstar-shell" data-testid="molstar-shell" data-camera-mode={cameraMode} data-selected-residue={viewerSelectionKey ?? ''} data-molstar-selection-empty={molstarSelectionEmpty}>
    <div ref={hostRef} className="molstar-host" />
    <div className="molstar-camera-presets" role="group" aria-label="结构视角">
      <button type="button" data-testid="camera-overall" aria-pressed={cameraMode === 'overall'} disabled={!plugin} onClick={focusOverall}>整体结构</button>
      {showNucleicFocus && <button type="button" data-testid="camera-nucleic" aria-pressed={cameraMode === 'nucleic'} disabled={!plugin} onClick={focusNucleicAcids}>核酸聚焦</button>}
    </div>
    {error && <div className="viewer-error" role="alert"><strong>结构无法显示</strong><span>{error}</span><button onClick={() => { setError(null); setPlugin(null); setReloadToken(value => value + 1); }}>重新加载</button></div>}
    {!error && !plugin && <div className="viewer-loading" aria-live="polite"><span className="loading-dot" />正在准备结构视口…</div>}
  </div>;
}

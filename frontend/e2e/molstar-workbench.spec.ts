import { appendFileSync, mkdirSync } from 'node:fs';
import { resolve } from 'node:path';
import { performance } from 'node:perf_hooks';
import { expect, test } from './fixtures/worker-telemetry';
import type { Page, TestInfo } from '@playwright/test';

async function submitAnalysis(page: import('@playwright/test').Page) {
  await page.locator('.submit-analysis').click();
  await expect(page.locator('.submit-success')).toBeVisible({ timeout: 90_000 });
}

test('工作台品牌标识可以返回 Cas9Scope 首页', async ({ page }) => {
  await page.goto('/dev/molstar');
  await expect(page.getByRole('heading', { name: '序列与三维结构联动核验' })).toBeVisible();
  await expect(page.locator('.brand')).toHaveAttribute('href', '/');
  await page.locator('.brand').click();
  await expect(page).toHaveURL(/\/$/);
  await expect(page.getByRole('heading', { name: /让核酸序列/ })).toBeVisible();
});

type WorkflowDiagnostic = {
  pdb: string | null;
  chain: string | null;
  operation: string;
  captureResources?: boolean;
  inspectNucleotide16?: boolean;
};

function createWorkflowRecorder(page: Page, testInfo: TestInfo) {
  const hostStart = performance.now();
  const file = testInfo.outputPath('workflow-timings.jsonl');
  const errors: string[] = [];
  const failedRequests: string[] = [];
  const httpErrorResponses: string[] = [];
  const resourceEvents: Array<{ phase: string; url: string; elapsed_ms?: number; status?: number; content_length?: string; content_encoding?: string }> = [];
  const requestStartedAt = new WeakMap<import('@playwright/test').Request, number>();
  const mappingRequestStarts = new WeakMap<import('@playwright/test').Request, number>();
  page.on('console', message => {
    const text = message.text();
    if (message.type() === 'error') errors.push(`${text} @ ${JSON.stringify(message.location())}`);
    if (text.startsWith('[cas9scope-molstar-diagnostic] ')) {
      const raw = text.slice('[cas9scope-molstar-diagnostic] '.length);
      try {
        appendFileSync(file, `${JSON.stringify({ event: 'molstar_phase', ...JSON.parse(raw) })}\n`, 'utf8');
      } catch (error) {
        appendFileSync(file, `${JSON.stringify({ event: 'molstar_phase_parse_error', text, error: String(error) })}\n`, 'utf8');
      }
    }
  });
  page.on('pageerror', error => errors.push(error.message));
  page.on('requestfailed', request => failedRequests.push(`${request.method()} ${request.url()}: ${request.failure()?.errorText ?? 'unknown'}`));
  page.on('request', request => {
    if (/\.(?:tsx?|jsx?)(?:\?|$)|\/assets\/.*\.js(?:\?|$)|\/node_modules\/\.vite\/deps\/|\/api\//.test(request.url())) {
      requestStartedAt.set(request, performance.now());
      resourceEvents.push({ phase: 'start', url: request.url() });
    }
  });
  page.on('response', response => {
    const started = requestStartedAt.get(response.request());
    if (started !== undefined) {
      const headers = response.headers();
      resourceEvents.push({ phase: 'response', url: response.url(), elapsed_ms: performance.now() - started, status: response.status(), content_length: headers['content-length'], content_encoding: headers['content-encoding'] });
    }
    if (response.status() >= 400) httpErrorResponses.push(`${response.status()} ${response.request().method()} ${response.url()}`);
  });
  page.on('request', request => {
    if (request.url().endsWith('/api/mappings/sequence')) mappingRequestStarts.set(request, performance.now());
  });
  page.on('response', response => {
    if (!response.url().endsWith('/api/mappings/sequence')) return;
    const ended = performance.now();
    const started = mappingRequestStarts.get(response.request()) ?? ended;
    const entry = {
      event: 'mapping_api_response',
      host_performance_now_ms: ended,
      host_elapsed_since_test_start_ms: ended - hostStart,
      method: response.request().method(),
      status: response.status(),
      request_elapsed_ms: ended - started,
    };
    appendFileSync(file, `${JSON.stringify(entry)}\n`, 'utf8');
    console.info(`[cas9scope-e2e-diagnostic] ${JSON.stringify(entry)}`);
  });

  const capture = async (spec: WorkflowDiagnostic, event: string, extra: Record<string, unknown> = {}) => {
    // Keep operation instrumentation out of the browser's critical path. Mol* phase
    // timings are recorded from its opt-in console events; this recorder only adds
    // host-side timestamps unless a resource snapshot was explicitly requested.
    let browser: Record<string, unknown> = {};
    if (spec.captureResources) {
      try {
        browser = await page.evaluate(() => {
          const w = window as any;
          return {
            performance_timestamp_ms: performance.timeOrigin + performance.now(),
            performance_now_ms: performance.now(),
            elapsed_since_test_start_ms: w.__cas9scopeDiagStart == null ? null : performance.now() - w.__cas9scopeDiagStart,
            webgl_context_lost_events: w.__cas9scopeDiag?.webglLost ?? 0,
            webgl_context_restored_events: w.__cas9scopeDiag?.webglRestored ?? 0,
            canvas_count: document.querySelectorAll('canvas').length,
            script_resources: performance.getEntriesByType('resource')
              .filter((entry: PerformanceResourceTiming) => /(?:\.tsx?(?:\?|$)|\/assets\/[^/]+\.js(?:\?|$)|\/node_modules\/\.vite\/deps\/)/.test(entry.name))
              .map((entry: PerformanceResourceTiming) => ({ name: entry.name, duration_ms: entry.duration, transfer_size: entry.transferSize }))
              .slice(-40),
          };
        });
      } catch {
        browser = { browser_metrics_unavailable: true };
      }
    }
    let cdp: Record<string, number> = {};
    if (spec.captureResources) {
      try {
        const session = await page.context().newCDPSession(page);
        await session.send('Performance.enable');
        const metrics = await session.send('Performance.getMetrics');
        cdp = Object.fromEntries(metrics.metrics
          .filter((metric: { name: string }) => ['JSHeapUsedSize', 'Nodes', 'Documents', 'Frames'].includes(metric.name))
          .map((metric: { name: string; value: number }) => [metric.name, metric.value]));
        await session.detach();
        // CDP Nodes already includes DOM nodes; a Locator count over the full
        // 2k+ node Mol* workbench adds a costly synchronous round trip.
      } catch (error) {
        cdp.metrics_error = String(error) as unknown as number;
      }
    }
    const entry = {
      event,
      host_performance_now_ms: performance.now(),
      host_elapsed_since_test_start_ms: performance.now() - hostStart,
      pdb_id: spec.pdb,
      chain: spec.chain,
      operation: spec.operation,
      ...browser,
      cdp_metrics: cdp,
      page_error_count: errors.length,
      recent_page_errors: errors.slice(-5),
      failed_request_count: failedRequests.length,
      recent_failed_requests: failedRequests.slice(-5),
      http_error_response_count: httpErrorResponses.length,
      recent_http_error_responses: httpErrorResponses.slice(-5),
      // Earlier operation records already persist the preceding requests; keep
      // each snapshot compact so diagnostic serialization does not slow the
      // long Mol* workflow it is observing.
      recent_resource_events: resourceEvents.slice(-12),
      ...extra,
    };
    const serialized = JSON.stringify(entry);
    appendFileSync(file, `${serialized}\n`, 'utf8');
  };

  return {
    capture,
    async step<T>(spec: WorkflowDiagnostic, action: () => Promise<T>): Promise<T> {
      const actionStart = performance.now();
      await capture(spec, 'operation_start');
      const heartbeat = setInterval(() => {
        const entry = {
          event: 'operation_heartbeat', host_performance_now_ms: performance.now(),
          host_elapsed_since_test_start_ms: performance.now() - hostStart,
          action_elapsed_ms: performance.now() - actionStart,
          pdb_id: spec.pdb, chain: spec.chain, operation: spec.operation,
        };
        appendFileSync(file, `${JSON.stringify(entry)}\n`, 'utf8');
      }, 5000);
      try {
        const result = await action();
        await capture(spec, 'operation_end', { action_elapsed_ms: performance.now() - actionStart, outcome: 'success' });
        return result;
      } catch (error) {
        let target: Record<string, unknown> = {};
        if (spec.inspectNucleotide16) {
          try {
            const locator = page.locator('[data-testid="sequence-grid"] .nucleotide').nth(15);
            target = {
              count: await page.locator('[data-testid="sequence-grid"] .nucleotide').count(),
              visible: await locator.isVisible().catch(() => false),
              enabled: await locator.isEnabled().catch(() => false),
              bounding_box: await locator.boundingBox().catch(() => null),
              selected_residue: await page.locator('[data-testid="molstar-shell"]').getAttribute('data-selected-residue').catch(() => null),
              viewer_status: await page.locator('.viewer-status').innerText().catch(() => null),
              click_target: await locator.evaluate(element => {
                const rect = element.getBoundingClientRect();
                const hit = document.elementFromPoint(rect.x + rect.width / 2, rect.y + rect.height / 2);
                return { tag: element.tagName, disabled: (element as HTMLButtonElement).disabled, ariaDisabled: element.getAttribute('aria-disabled'), hitTag: hit?.tagName ?? null, hitClass: (hit as HTMLElement | null)?.className ?? null, hitIsTarget: hit === element || element.contains(hit) };
              }).catch(cause => ({ inspection_error: String(cause) })),
            };
          } catch (cause) { target = { inspection_error: String(cause) }; }
        }
        await capture(spec, 'operation_failed', { action_elapsed_ms: performance.now() - actionStart, outcome: 'failed', error: String(error), target_state: target });
        throw error;
      } finally {
        clearInterval(heartbeat);
      }
    },
  };
}

async function captureClosureViewer(page: Page, name: string) {
  const closureDir = resolve(process.cwd(), '../artifacts/molstar-c1-2/closure-verified-structure');
  mkdirSync(closureDir, { recursive: true });
  await page.waitForTimeout(500);
  await page.locator('.molstar-host').scrollIntoViewIfNeeded();
  await page.screenshot({ path: resolve(closureDir, name), fullPage: false });
}

test('结构加载与序列选择：7S4U、7S4V', async ({ page }, testInfo) => {
  const consoleErrors: string[] = [];
  const reactRootWarnings: string[] = [];
  page.on('pageerror', error => consoleErrors.push(error.message));
  page.on('console', message => {
    if (message.type() === 'error' && /(createRoot\(\).*already been passed to createRoot|synchronously unmount a root while React was already rendering)/.test(message.text())) {
      reactRootWarnings.push(message.text());
    }
  });
  await page.addInitScript(() => {
    const w = window as any;
    w.__cas9scopeDiagStart = performance.now();
    w.__cas9scopeDiag = { webglLost: 0, webglRestored: 0 };
    document.addEventListener('webglcontextlost', () => { w.__cas9scopeDiag.webglLost += 1; }, true);
    document.addEventListener('webglcontextrestored', () => { w.__cas9scopeDiag.webglRestored += 1; }, true);
  });
  const diag = createWorkflowRecorder(page, testInfo);
  await diag.capture({ pdb: null, chain: null, operation: 'test_started', captureResources: true }, 'test_started');
  await diag.step({ pdb: null, chain: null, operation: 'navigate_workbench', captureResources: true }, () => page.goto('/dev/molstar').then(() => undefined));
  try {
    await expect(page.getByRole('heading', { name: '序列与三维结构联动核验' })).toBeVisible();
  } finally {
    await diag.capture({ pdb: null, chain: null, operation: 'workbench_heading_wait_end', captureResources: true }, 'workbench_heading_wait_end');
  }

  for (const pdbId of ['7S4U', '7S4V']) {
    await diag.step({ pdb: pdbId, chain: null, operation: 'select_structure_and_wait_ready' }, async () => {
      await page.getByLabel('选择 PDB 结构').selectOption(pdbId);
      await expect(page.locator('.viewer-status')).toContainText('结构已加载', { timeout: 90_000 });
      await expect(page.locator('.molstar-host canvas')).toBeVisible();
    });
    if (pdbId === '7S4U') {
      await diag.step({ pdb: pdbId, chain: 'C', operation: 'analyze_TS_and_select_residue' }, async () => {
        await page.getByRole('tab', { name: 'TS', exact: true }).click();
        await page.getByLabel('序列来源').selectOption('polymer');
        await submitAnalysis(page);
        await page.locator('[data-testid="sequence-grid"] .nucleotide').nth(10).click();
        await expect(page.locator('[data-testid="molstar-shell"]')).toHaveAttribute('data-selected-residue', /^7S4U:C:/);
      });
      await diag.step({ pdb: pdbId, chain: 'D', operation: 'analyze_NTS_and_select_residue' }, async () => {
        await page.getByRole('tab', { name: 'NTS', exact: true }).click();
        await submitAnalysis(page);
        await page.locator('[data-testid="sequence-grid"] .nucleotide').nth(10).click();
        await expect(page.locator('[data-testid="molstar-shell"]')).toHaveAttribute('data-selected-residue', /^7S4U:D:/);
      });
    }
    if (pdbId === '7S4V') {
      await diag.step({ pdb: pdbId, chain: 'C', operation: 'analyze_TS_and_select_residues' }, async () => {
        await page.getByRole('tab', { name: 'TS', exact: true }).click();
        await page.getByLabel('序列来源').selectOption('polymer');
        await submitAnalysis(page);
        await page.locator('[data-testid="sequence-grid"] .nucleotide').nth(20).click();
        await expect(page.locator('[data-testid="molstar-shell"]')).toHaveAttribute('data-selected-residue', /^7S4V:C:/);
        await page.locator('[data-testid="sequence-grid"] .nucleotide').first().click();
        await expect(page.locator('[data-testid="molstar-shell"]')).toHaveAttribute('data-selected-residue', /^7S4V:C:/);
      });
    }
  }
  expect(consoleErrors).toEqual([]);
  expect(reactRootWarnings).toEqual([]);
});

test('7S4X C/D 链选择、结构切换与双向联动', async ({ page }, testInfo) => {
  const consoleErrors: string[] = [];
  const reactRootWarnings: string[] = [];
  page.on('pageerror', error => consoleErrors.push(error.message));
  page.on('console', message => {
    if (message.type() === 'error' && /(createRoot\(\).*already been passed to createRoot|synchronously unmount a root while React was already rendering)/.test(message.text())) {
      reactRootWarnings.push(message.text());
    }
  });
  await page.addInitScript(() => {
    const w = window as any;
    w.__cas9scopeDiagStart = performance.now();
    w.__cas9scopeDiag = { webglLost: 0, webglRestored: 0 };
    document.addEventListener('webglcontextlost', () => { w.__cas9scopeDiag.webglLost += 1; }, true);
    document.addEventListener('webglcontextrestored', () => { w.__cas9scopeDiag.webglRestored += 1; }, true);
  });
  const diag = createWorkflowRecorder(page, testInfo);
  const structureInventory = page.waitForResponse(response => response.url().endsWith('/api/structures') && response.request().method() === 'GET' && response.ok()).then(response => response.json());
  await diag.capture({ pdb: null, chain: null, operation: 'test_started', captureResources: true }, 'test_started');
  await diag.step({ pdb: null, chain: null, operation: 'navigate_workbench', captureResources: true }, () => page.goto('/dev/molstar').then(() => undefined));
  try {
    await expect(page.getByRole('heading', { name: '序列与三维结构联动核验' })).toBeVisible();
  } finally {
    await diag.capture({ pdb: null, chain: null, operation: 'workbench_heading_wait_end', captureResources: true }, 'workbench_heading_wait_end');
  }

  for (const pdbId of ['7S4X', '5F9R']) {
    await diag.step({ pdb: pdbId, chain: null, operation: 'select_structure_and_wait_ready' }, async () => {
      await page.getByLabel('选择 PDB 结构').selectOption(pdbId);
      await expect(page.locator('.viewer-status')).toContainText('结构已加载', { timeout: 90_000 });
      await expect(page.locator('.molstar-host canvas')).toBeVisible();
    });
    if (pdbId === '7S4X') {
      await diag.step({ pdb: pdbId, chain: null, operation: 'prepare_polymer_and_chain_candidates' }, async () => {
        await page.getByRole('tab', { name: 'TS', exact: true }).click();
        await page.getByLabel('序列来源').selectOption('polymer');
        await submitAnalysis(page);
        await expect(page.getByTestId('polymer-chain-picker').locator('option')).toContainText(['label C / auth C', 'label D / auth c']);
      });
      await diag.step({ pdb: pdbId, chain: 'C', operation: 'analyze_and_select_TS_C' }, async () => {
        await page.getByTestId('polymer-chain-picker').selectOption('C');
        await submitAnalysis(page);
        await expect(page.locator('[data-testid="sequence-grid"] .nucleotide')).toHaveCount(16);
        await page.locator('[data-testid="sequence-grid"] .nucleotide').last().click();
        await expect(page.locator('[data-testid="molstar-shell"]')).toHaveAttribute('data-selected-residue', '7S4X:C:16');
        await expect(page.locator('[data-testid="molstar-shell"]')).toHaveAttribute('data-camera-mode', 'position');
      });
      await diag.step({ pdb: pdbId, chain: 'D', operation: 'switch_to_TS_D_chain' }, async () => {
        await page.getByTestId('polymer-chain-picker').selectOption('D');
      });
      const dAnalysisResponse = page.waitForResponse(response => response.url().endsWith('/api/mappings/sequence') && response.request().method() === 'POST');
      await diag.step({ pdb: pdbId, chain: 'D', operation: 'click_D_chain_analysis_submit' }, async () => {
        await page.locator('.submit-analysis').click();
      });
      await diag.step({ pdb: pdbId, chain: 'D', operation: 'wait_for_D_chain_analysis_API' }, async () => {
        const response = await dAnalysisResponse;
        if (!response.ok()) throw new Error(`7S4X D 链分析 API 返回 ${response.status()}`);
      });
      await diag.step({ pdb: pdbId, chain: 'D', operation: 'wait_for_D_chain_candidates_and_sequence' }, async () => {
        await expect(page.locator('.submit-success')).toBeVisible({ timeout: 90_000 });
        await expect(page.locator('[data-testid="sequence-grid"] .nucleotide')).toHaveCount(20);
      });
      let lastObserved = -1;
      await diag.step({ pdb: pdbId, chain: 'D', operation: 'read_D_chain_sequence_and_coordinate_inventory' }, async () => {
        const structures = await structureInventory.then((body: any) => body.structures);
        const dChain = structures.find((item: any) => item.pdb_id === '7S4X').chains.find((item: any) => item.label_asym_id === 'D');
        lastObserved = dChain.residues.findLastIndex((residue: any) => residue.coordinate_presence);
      });
      await diag.step({ pdb: pdbId, chain: 'D', operation: 'click_D_chain_last_observed_nucleotide_and_wait_selection' }, async () => {
        await page.locator('[data-testid="sequence-grid"] .nucleotide').nth(lastObserved).click();
        await expect(page.locator('[data-testid="molstar-shell"]')).toHaveAttribute('data-selected-residue', `7S4X:D:${lastObserved + 1}`);
      });
    }
  }

  await diag.step({ pdb: '7S4X', chain: 'C', operation: 'switch_back_to_7S4X_and_wait_ready' }, async () => {
    await page.getByLabel('选择 PDB 结构').selectOption('7S4X');
    await expect(page.locator('.viewer-status')).toContainText('结构已加载');
  });
  await diag.step({ pdb: '7S4X', chain: 'C', operation: 'load_TS_C_16nt_sequence' }, async () => {
    await page.getByRole('tab', { name: 'TS', exact: true }).click();
    await page.getByLabel('序列来源').selectOption('polymer');
    await submitAnalysis(page);
    await expect(page.locator('[data-testid="sequence-grid"] .nucleotide')).toHaveCount(16);
  });
  const nucleotide16 = page.locator('[data-testid="sequence-grid"] .nucleotide').nth(15);
  await diag.capture({ pdb: '7S4X', chain: 'C', operation: 'nucleotide_16_pre_click', captureResources: true }, 'locator_snapshot', {
    nucleotide_count: await page.locator('[data-testid="sequence-grid"] .nucleotide').count(),
    visible: await nucleotide16.isVisible().catch(() => false),
    enabled: await nucleotide16.isEnabled().catch(() => false),
    bounding_box: await nucleotide16.boundingBox().catch(() => null),
    target_hit_test: await nucleotide16.evaluate(element => {
      const rect = element.getBoundingClientRect();
      const hit = document.elementFromPoint(rect.x + rect.width / 2, rect.y + rect.height / 2);
      return { hit_tag: hit?.tagName ?? null, hit_class: (hit as HTMLElement | null)?.className ?? null, hit_is_target: hit === element || element.contains(hit) };
    }).catch(error => ({ error: String(error) })),
  });
  await diag.step({ pdb: '7S4X', chain: 'C', operation: 'click_nucleotide_16', inspectNucleotide16: true }, () => nucleotide16.click());
  await diag.step({ pdb: '7S4X', chain: 'C', operation: 'wait_for_Molstar_selection_C16' }, () =>
    expect(page.locator('[data-testid="molstar-shell"]')).toHaveAttribute('data-selected-residue', '7S4X:C:16'));
  await diag.step({ pdb: '7S4X', chain: 'D', operation: 'analyze_D_and_check_reverse_link' }, async () => {
    await page.getByTestId('polymer-chain-picker').selectOption('D');
    await submitAnalysis(page);
    await page.locator('[data-testid="sequence-grid"] .nucleotide').first().click();
    await expect(page.locator('.detail-list')).toContainText('D');
    await expect(page.locator('.detail-list')).toContainText('1');
    await expect(page.locator('.detail-list')).toContainText('label');
    await expect(page.locator('[data-testid="molstar-shell"]')).toHaveAttribute('data-selected-residue', '7S4X:D:1');
  });
  await diag.step({ pdb: '7S4X', chain: 'B', operation: 'Molstar_click_reverse_link_and_final_assertions' }, async () => {
    await page.evaluate(() => (window as any).__cas9scopeClickResidue?.('B', 40));
    await expect(page.locator('.detail-list').locator('div').nth(3)).toContainText('40');
    await expect(page.getByRole('tab', { name: 'gRNA' })).toHaveAttribute('aria-selected', 'true');
  });
  expect(consoleErrors).toEqual([]);
  expect(reactRootWarnings).toEqual([]);
});

test('5F9R GTP、DNA 选择与缺坐标聚合物位置处理正确', async ({ page }) => {
  await page.goto('/dev/molstar');
  await page.getByLabel('选择 PDB 结构').selectOption('5F9R');
  await expect(page.locator('.viewer-status')).toContainText('结构已加载', { timeout: 90_000 });
  await page.getByRole('tab', { name: 'gRNA' }).click();
  await page.getByLabel('序列来源').selectOption('polymer');
  await submitAnalysis(page);
  await page.locator('[data-testid="sequence-grid"] .nucleotide').first().click();
  await expect(page.locator('.detail-panel')).toContainText('GTP');
  await expect(page.locator('[data-testid="molstar-shell"]')).toHaveAttribute('data-selected-residue', '5F9R:B:1');
  await expect(page.locator('[data-testid="molstar-shell"]')).toHaveAttribute('data-camera-mode', 'position');
  await expect(page.locator('[data-testid="molstar-shell"]')).toHaveAttribute('data-molstar-selection-empty', 'false');
  await captureClosureViewer(page, '5F9R-gRNA-GTP-selected.png');
  const lastBase = page.locator('[data-testid="sequence-grid"] .nucleotide').last();
  await lastBase.click();
  await expect(page.locator('.detail-panel')).toContainText(/未观测到原子坐标|无可选结构坐标/);
  await expect(page.locator('[data-testid="molstar-shell"]')).toHaveAttribute('data-selected-residue', '');
  await expect(page.locator('[data-testid="molstar-shell"]')).toHaveAttribute('data-camera-mode', 'position');
  await expect(page.locator('[data-testid="molstar-shell"]')).toHaveAttribute('data-molstar-selection-empty', 'true');
  await captureClosureViewer(page, '5F9R-selection-cleared.png');
  await page.locator('[data-testid="sequence-grid"] .nucleotide').nth(10).click();
  await expect(page.locator('[data-testid="molstar-shell"]')).toHaveAttribute('data-selected-residue', '5F9R:B:11');
  await expect(page.locator('[data-testid="molstar-shell"]')).toHaveAttribute('data-molstar-selection-empty', 'false');
  await page.getByRole('tab', { name: 'TS', exact: true }).click();
  await submitAnalysis(page);
  await expect(page.locator('[data-testid="molstar-shell"]')).toHaveAttribute('data-molstar-selection-empty', 'true');

  await page.getByLabel('序列来源').selectOption('polymer');
  await submitAnalysis(page);
  await page.locator('[data-testid="sequence-grid"] .nucleotide').nth(15).click();
  await expect(page.locator('[data-testid="molstar-shell"]')).toHaveAttribute('data-selected-residue', '5F9R:C:16');
  await page.getByRole('tab', { name: 'NTS', exact: true }).click();
  await submitAnalysis(page);
  await page.locator('[data-testid="sequence-grid"] .nucleotide').nth(15).click();
  await expect(page.locator('[data-testid="molstar-shell"]')).toHaveAttribute('data-selected-residue', '5F9R:D:16');
});

test('相同局部编号的跨物理链候选保持 ambiguous 且不选择结构残基', async ({ page }) => {
  await page.route('**/api/mappings/sequence', async route => {
    const request = route.request().postDataJSON() as { pdb_id: string };
    const response = await route.fetch();
    const body = await response.json();
    if (request.pdb_id === '7S4X') {
      const units = body.candidates ?? body.segments ?? [];
      const source = units.find((segment: any) => (segment.reference?.label_asym_id ?? segment.label_asym_id) === 'C');
      const target = source?.positions.find((position: any) => position.input_position === 16);
      if (target && source) {
        const duplicate = { ...source, mapping_status: 'exact_unique', reference: { ...(source.reference ?? {}), pdb_id: '7S4X', label_asym_id: 'D', auth_asym_id: 'c' }, label_asym_id: 'D', auth_asym_id: 'c', positions: [{ ...target, label_seq_id: '16', auth_seq_id: '16', reference_position: 16 }], viewer_selections: [{ ...source.viewer_selections?.find((item: any) => item.label_seq_id === '16'), label_asym_id: 'D', auth_asym_id: 'c', label_seq_id: '16' }] };
        if (body.candidates) body.candidates.push(duplicate); else body.segments.push(duplicate);
      }
    }
    await route.fulfill({ response, body: JSON.stringify(body) });
  });
  await page.goto('/dev/molstar');
  await page.getByLabel('选择 PDB 结构').selectOption('7S4X');
  await expect(page.locator('.viewer-status')).toContainText('结构已加载', { timeout: 90_000 });
  await page.getByRole('tab', { name: 'TS', exact: true }).click();
  await page.getByLabel('序列来源').selectOption('polymer');
  await submitAnalysis(page);
  await page.getByTestId('polymer-chain-picker').selectOption('C');
  await expect(page.locator('.mapping-state-line')).toContainText('PDB / 用户序列映射');
  await page.locator('[data-testid="sequence-grid"] .nucleotide').last().click();
  await expect(page.locator('.detail-panel')).toContainText('存在多个候选');
  await expect(page.locator('.detail-panel')).toContainText('label C:16');
  await expect(page.locator('.detail-panel')).toContainText('label D:16');
  await expect(page.locator('[data-testid="molstar-shell"]')).toHaveAttribute('data-selected-residue', '');
  await expect(page.locator('[data-testid="molstar-shell"]')).toHaveAttribute('data-molstar-selection-empty', 'true');
});

test('跨角色点击更新序列，蛋白点击保留核酸面板', async ({ page }) => {
  await page.goto('/dev/molstar');
  await page.getByLabel('选择 PDB 结构').selectOption('7S4X');
  await expect(page.locator('.viewer-status')).toContainText('结构已加载', { timeout: 90_000 });
  await page.getByRole('tab', { name: 'TS', exact: true }).click();
  await page.getByLabel('序列来源').selectOption('polymer');
  await submitAnalysis(page);
  await expect(page.locator('.sequence-provenance')).toContainText('PDB 登记聚合物');
  await page.evaluate(() => (window as any).__cas9scopeClickResidue?.('A', 100));
  await expect(page.locator('.role-chip')).toContainText('Cas9 蛋白');
  await expect(page.getByRole('tab', { name: 'TS', exact: true })).toHaveAttribute('aria-selected', 'true');
  await expect(page.locator('[data-testid="sequence-grid"] .nucleotide')).toHaveCount(16);
  await expect(page.locator('.detail-list')).toContainText('无已确认对应');
  await expect(page.locator('.detail-list')).toContainText('尚未评估');

  await page.evaluate(() => (window as any).__cas9scopeClickResidue?.('B', 40));
  await expect(page.getByRole('tab', { name: 'gRNA' })).toHaveAttribute('aria-selected', 'true');
  await expect(page.locator('.sequence-provenance')).toContainText('PDB 登记聚合物');
  await expect(page.locator('.detail-list')).toContainText('40');
  const selectedPosition = page.locator('[data-testid="sequence-grid"] .nucleotide.selected');
  await expect(selectedPosition).toHaveAttribute('data-position', '40');
  const visible = await selectedPosition.evaluate(element => {
    const viewport = element.closest('[data-testid="sequence-grid"]')!.getBoundingClientRect();
    const bounds = element.getBoundingClientRect();
    return bounds.top >= viewport.top && bounds.bottom <= viewport.bottom;
  });
  expect(visible).toBe(true);
});

test('WebGL 不可用时显示明确错误状态', async ({ page }) => {
  await page.addInitScript(() => {
    Object.defineProperty(window, 'WebGLRenderingContext', { configurable: true, value: undefined });
  });
  await page.goto('/dev/molstar');
  await expect(page.locator('.viewer-error')).toContainText('未提供 WebGL');
});

test('自定义序列分析提交 canonical v1.1 参数并展示即时校验', async ({ page }) => {
  await page.goto('/dev/molstar');
  await expect(page.getByTestId('custom-sequence')).toBeVisible();
  const structures = await page.evaluate(async () => (await (await fetch('/api/structures')).json()).structures);
  const ts = structures.find((item: any) => item.pdb_id === '7S4U').chains.find((chain: any) => chain.label_asym_id === 'C');
  const input = ts.sequence_5_to_3.slice(0, 14).toLowerCase();
  await page.getByRole('tab', { name: 'TS', exact: true }).click();
  await page.getByTestId('analysis-role').selectOption('TS');
  await page.getByLabel('序列方向').selectOption('5_to_3');
  await page.getByLabel('比对方法').selectOption('exact');
  await page.getByLabel('配对模式').selectOption('rna_dna_pairing');
  await page.getByLabel('同时尝试反向互补序列').uncheck();
  await page.getByTestId('custom-sequence').fill(` ${input.slice(0, 7)}\n${input.slice(7)} `);
  await expect(page.locator('.analysis-preview code')).toContainText(input.toUpperCase());
  const requestPromise = page.waitForRequest(request => request.url().endsWith('/api/mappings/sequence') && request.method() === 'POST');
  await page.locator('.submit-analysis').click();
  const request = await requestPromise;
  const payload = request.postDataJSON();
  expect(payload).toMatchObject({
    sequence_source: 'custom', sequence_raw: ` ${input.slice(0, 7)}\n${input.slice(7)} `,
    molecule_type: 'DNA', sequence_orientation: '5_to_3', role: 'TS', pdb_id: '7S4U',
    alignment_method: 'exact', reverse_complement: false, pairing_mode: 'rna_dna_pairing',
    experimental_condition: null,
  });
  expect(payload.request_id).toBeTruthy();
  await expect(page.locator('.submit-success')).toBeVisible({ timeout: 90_000 });

  await page.getByLabel('序列方向').selectOption('3_to_5');
  await expect(page.locator('.analysis-preview code')).toContainText(input.toUpperCase().split('').reverse().join(''));
  await page.getByLabel('序列方向').selectOption('unknown');
  await expect(page.locator('.validation-warning')).toContainText('方向尚未确认');
  await page.getByLabel('输入序列类型').selectOption('RNA');
  await page.getByTestId('custom-sequence').fill('ACGT');
  await expect(page.getByRole('alert').filter({ hasText: '字符“T”' })).toBeVisible();
  await page.getByLabel('输入序列类型').selectOption('DNA');
  await page.getByTestId('custom-sequence').fill('ACGU');
  await expect(page.getByRole('alert').filter({ hasText: '字符“U”' })).toBeVisible();
  await page.getByTestId('custom-sequence').fill('A'.repeat(5001));
  await expect(page.getByRole('alert').filter({ hasText: '超过 5000 个字符' })).toBeVisible();
  await expect(page.locator('.submit-analysis')).toBeDisabled();

  await page.getByTestId('custom-sequence').fill('ACGT?N');
  await expect(page.getByRole('alert').filter({ hasText: '字符“?”' })).toBeVisible();
  await expect(page.locator('.submit-analysis')).toBeDisabled();
  await page.getByTestId('custom-sequence').fill('  \n ');
  await expect(page.getByRole('alert').filter({ hasText: '请输入核酸序列' })).toBeVisible();
  await expect(page.locator('.submit-analysis')).toBeDisabled();
  await page.getByTestId('custom-sequence').fill('ACGTRYN');
  await expect(page.locator('.validation-warning').filter({ hasText: 'IUPAC' })).toBeVisible();
  await expect(page.locator('.submit-analysis')).toBeEnabled();
  await page.getByTestId('analysis-role').selectOption('unknown');
  const unknownRoleRequest = page.waitForRequest(request => request.url().endsWith('/api/mappings/sequence') && request.method() === 'POST');
  await page.locator('.submit-analysis').click();
  expect((await unknownRoleRequest).postDataJSON().role).toBe('unknown');
  await expect(page.locator('.submit-success')).toBeVisible({ timeout: 90_000 });
});

test('实验 Oligo 保留 completeness，PDB 来源逐物理链，5F9R 不伪造实验序列', async ({ page }) => {
  await page.goto('/dev/molstar');
  await page.getByLabel('序列来源').selectOption('oligo');
  const options = await page.getByTestId('oligo-picker').locator('option').allTextContents();
  expect(options.some(text => text.includes('部分序列'))).toBe(true);
  expect(options.some(text => text.includes('完整度待核验'))).toBe(true);
  await page.getByTestId('oligo-picker').selectOption('Bravo2022_12-14MM_TS');
  await expect(page.getByTestId('oligo-record')).toContainText('Bravo2022_12-14MM_TS');
  await expect(page.getByTestId('oligo-record')).toContainText('Nature Extended Data Table 1');
  await expect(page.getByTestId('oligo-record')).toContainText('DNA · 文献已核验');
  await expect(page.getByTestId('oligo-record')).toContainText('Methods > Nucleic acid preparation');
  await expect(page.getByTestId('oligo-record')).toContainText('5_to_3');
  await expect(page.locator('.submit-analysis')).toBeEnabled();
  const oligoResponse = page.waitForResponse(response => response.url().endsWith('/api/mappings/sequence') && response.request().method() === 'POST');
  await page.locator('.submit-analysis').click();
  const oligoBody = await (await oligoResponse).json();
  expect(oligoBody.sequence_source).toBe('experimental_oligo');
  expect(oligoBody.molecule_type).toBe('DNA');
  expect(oligoBody.provenance.molecule_type_evidence.verification_status).toBe('verified');
  await expect(page.locator('.submit-success')).toBeVisible({ timeout: 90_000 });
  await page.getByTestId('oligo-picker').selectOption('Bravo2022_sgRNA_construct');
  await expect(page.getByTestId('oligo-record')).toContainText('RNA · 文献已核验');
  await expect(page.getByTestId('oligo-record')).toContainText('部分序列');
  await expect(page.getByTestId('oligo-record')).toContainText('论文列出的 spacer 与 manifest spacer 不一致');
  await expect(page.getByTestId('oligo-record')).toContainText('full scaffold bases not printed');
  await expect(page.locator('.submit-analysis')).toBeEnabled();
  await page.getByLabel('比对方法').selectOption('global');
  await expect(page.getByRole('alert').filter({ hasText: '实验 oligo 来源映射目前仅支持' })).toBeVisible();
  await expect(page.locator('.submit-analysis')).toBeDisabled();
  await page.getByLabel('比对方法').selectOption('auto');

  await page.getByLabel('选择 PDB 结构').selectOption('7S4X');
  await page.getByLabel('序列来源').selectOption('polymer');
  const chainOptions = await page.getByTestId('polymer-chain-picker').locator('option').allTextContents();
  expect(chainOptions.some(text => text.includes('label C / auth C'))).toBe(true);
  expect(chainOptions.some(text => text.includes('label D / auth c'))).toBe(true);
  await page.getByTestId('polymer-chain-picker').selectOption('D');
  await expect(page.getByTestId('polymer-record')).toContainText('label D / auth c');

  await page.getByLabel('选择 PDB 结构').selectOption('5F9R');
  await page.getByLabel('序列来源').selectOption('实验 Oligo');
  const ids = await page.getByTestId('oligo-picker').locator('option').allTextContents();
  expect(ids.some(text => /Jiang|5F9R/i.test(text))).toBe(false);
  await page.getByLabel('序列来源').selectOption('polymer');
  await page.getByTestId('polymer-chain-picker').selectOption('B');
  await expect(page.getByTestId('polymer-record')).toContainText('GTP');
});

test('API 错误按中文错误契约展示，变更输入后旧结果失效', async ({ page }) => {
  let shouldFail = false;
  await page.route('**/api/mappings/sequence', async route => {
    if (!shouldFail) { await route.continue(); return; }
    await route.fulfill({ status: 422, contentType: 'application/json', body: JSON.stringify({
      schema_version: '1.1', request_id: 'test-request', error_code: 'unsupported_parameter',
      message_zh: '当前参数组合暂不支持。', details: { parameter: 'pairing_mode' },
    }) });
  });
  await page.goto('/dev/molstar');
  await page.getByLabel('序列方向').selectOption('5_to_3');
  const structures = await page.evaluate(async () => (await (await fetch('/api/structures')).json()).structures);
  const sequence = structures.find((item: any) => item.pdb_id === '7S4U').chains.find((chain: any) => chain.label_asym_id === 'C').sequence_5_to_3.slice(0, 12);
  await page.getByTestId('custom-sequence').fill(sequence);
  await page.locator('.submit-analysis').click();
  await expect(page.locator('.submit-success')).toBeVisible({ timeout: 90_000 });
  await page.getByTestId('custom-sequence').fill(`${sequence}A`);
  await expect(page.locator('.submit-success')).toHaveCount(0);
  shouldFail = true;
  await page.locator('.submit-analysis').click();
  await expect(page.getByRole('alert')).toContainText('当前参数组合暂不支持');
  await expect(page.locator('.submit-success')).toHaveCount(0);
});

test('快速连续提交时只呈现最新序列对应的分析结果', async ({ page }) => {
  let requests = 0;
  await page.route('**/api/mappings/sequence', async route => {
    requests += 1;
    if (requests === 1) await new Promise(resolve => setTimeout(resolve, 900));
    try { await route.continue(); } catch { /* aborted stale request is expected */ }
  });
  await page.goto('/dev/molstar');
  await page.getByLabel('序列方向').selectOption('5_to_3');
  const structures = await page.evaluate(async () => (await (await fetch('/api/structures')).json()).structures);
  const sequence = structures.find((item: any) => item.pdb_id === '7S4U').chains.find((chain: any) => chain.label_asym_id === 'C').sequence_5_to_3;
  const first = sequence.slice(0, 14);
  const second = sequence.slice(10, 24);
  const input = page.getByTestId('custom-sequence');
  await input.fill(first);
  const firstRequest = page.waitForRequest(request => request.url().endsWith('/api/mappings/sequence') && request.method() === 'POST');
  await page.locator('.submit-analysis').click();
  await firstRequest;
  await input.fill(second);
  await expect(page.locator('.submit-analysis')).toBeEnabled();
  await page.locator('.submit-analysis').click();
  await expect(page.locator('.submit-success')).toBeVisible({ timeout: 90_000 });
  expect(requests).toBe(2);
  await expect(page.locator('.analysis-preview code')).toContainText(second);
});

test('来源切换分别保留三种自定义方向', async ({ page }) => {
  await page.goto('/dev/molstar');
  for (const direction of ['unknown', '5_to_3', '3_to_5']) {
    await page.getByLabel('序列来源').selectOption('custom');
    await page.getByLabel('序列方向').selectOption(direction);
    await page.getByLabel('序列来源').selectOption('oligo');
    await expect(page.getByTestId('oligo-record')).toBeVisible();
    await page.getByLabel('序列来源').selectOption('polymer');
    await expect(page.getByTestId('polymer-record')).toBeVisible();
    await page.getByLabel('序列来源').selectOption('custom');
    await expect(page.getByLabel('序列方向')).toHaveValue(direction);
  }
});

test('PDB 来源只列出 DNA/RNA 物理链，不暴露蛋白或 other_polymer', async ({ page }) => {
  await page.route('**/api/structures', async route => {
    const response = await route.fetch();
    const data = await response.json();
    const structure = data.structures.find((item: any) => item.pdb_id === '7S4X');
    const dna = structure.chains.find((chain: any) => chain.label_asym_id === 'C');
    dna.sequence_orientation = { ...dna.sequence_orientation, status: 'unresolved' };
    structure.chains.push({ ...dna, label_asym_id: 'TEST_PROTEIN', auth_asym_id: 'P', polymer_type: 'protein' });
    structure.chains.push({ ...dna, label_asym_id: 'TEST_OTHER', auth_asym_id: 'O', polymer_type: 'other_polymer' });
    await route.fulfill({ response, body: JSON.stringify(data) });
  });
  await page.goto('/dev/molstar');
  await page.getByLabel('选择 PDB 结构').selectOption('7S4X');
  await page.getByLabel('序列来源').selectOption('polymer');
  const options = await page.getByTestId('polymer-chain-picker').locator('option').allTextContents();
  expect(options.some(text => text.includes('label C / auth C'))).toBe(true);
  expect(options.some(text => text.includes('label D / auth c'))).toBe(true);
  expect(options.some(text => text.includes('TEST_PROTEIN') || text.includes('TEST_OTHER'))).toBe(false);
  await page.getByTestId('polymer-chain-picker').selectOption('C');
  await expect(page.locator('.submit-analysis')).toBeDisabled();
  await expect(page.getByRole('alert')).toContainText('方向信息，不能提交');
  await page.getByTestId('polymer-chain-picker').selectOption('D');
  await expect(page.locator('.submit-analysis')).toBeEnabled();
});

test('真实 DNA 链方向转换只发生一次且映射到同一 PDB 残基', async ({ page }) => {
  await page.goto('/dev/molstar');
  const structures = await page.evaluate(async () => (await (await fetch('/api/structures')).json()).structures);
  const chain = structures.find((item: any) => item.pdb_id === '7S4U').chains.find((item: any) => item.label_asym_id === 'C');
  const referenceStart = chain.residues.findIndex((residue: any) => residue.coordinate_presence);
  const forward = chain.sequence_5_to_3.slice(referenceStart, referenceStart + 12);
  const expectedResidue = `7S4U:C:${referenceStart + 1}`;
  await page.getByRole('tab', { name: 'TS', exact: true }).click();
  await page.getByLabel('序列方向').selectOption('3_to_5');
  await page.getByLabel('比对方法').selectOption('exact');
  await page.getByLabel('同时尝试反向互补序列').uncheck();
  await page.getByTestId('custom-sequence').fill(forward.split('').reverse().join(''));
  await expect(page.locator('.analysis-preview code')).toContainText(forward);
  const responsePromise = page.waitForResponse(response => response.url().endsWith('/api/mappings/sequence') && response.request().method() === 'POST');
  await page.locator('.submit-analysis').click();
  const response = await responsePromise;
  const body = await response.json();
  expect(response.status()).toBe(200);
  expect(body.input_orientation).toBe('3_to_5');
  expect(body.normalized_sequence).toBe(forward);
  expect(body.normalization_steps).toContain('reverse_to_5_to_3');
  await expect(page.locator('.submit-success')).toBeVisible({ timeout: 90_000 });
  await page.locator('[data-testid="sequence-grid"] .nucleotide').first().click();
  await expect(page.locator('[data-testid="molstar-shell"]')).toHaveAttribute('data-selected-residue', expectedResidue);

  await page.getByLabel('序列方向').selectOption('unknown');
  await page.getByTestId('custom-sequence').fill(forward);
  const unknownResponsePromise = page.waitForResponse(response => response.url().endsWith('/api/mappings/sequence') && response.request().method() === 'POST');
  await page.locator('.submit-analysis').click();
  const unknownBody = await (await unknownResponsePromise).json();
  expect(unknownBody.input_orientation).toBe('unknown');
  expect(unknownBody.normalized_orientation).toBe('unknown');
  expect(unknownBody.normalized_sequence).toBe(forward);
  await expect(page.locator('.submit-success')).toBeVisible({ timeout: 90_000 });
  await page.locator('[data-testid="sequence-grid"] .nucleotide').first().click();
  await expect(page.locator('[data-testid="molstar-shell"]')).toHaveAttribute('data-selected-residue', expectedResidue);
});

test('partial 候选默认不选择，用户预览只选候选中 observed 的真实物理残基', async ({ page }) => {
  await page.goto('/dev/molstar');
  const structures = await page.evaluate(async () => (await (await fetch('/api/structures')).json()).structures);
  const chain = structures.find((item: any) => item.pdb_id === '7S4U').chains.find((item: any) => item.label_asym_id === 'C');
  const observed = chain.residues.filter((residue: any) => residue.coordinate_status === 'observed' && residue.coordinate_presence).slice(0, 2);
  expect(observed).toHaveLength(2);
  await page.route('**/api/mappings/sequence', route => route.fulfill({
    status: 200,
    contentType: 'application/json',
    body: JSON.stringify({
      schema_version: '1.1', request_id: 'synthetic-partial-preview', mapping_status: 'partial',
      sequence_raw: 'AA', normalized_sequence: 'AA', molecule_type: 'DNA', input_orientation: '5_to_3',
      sequence_source: 'custom', provenance: { sequence_source: 'user_supplied' },
      viewer_selection_policy: 'user_choice_required', molstar_selections: [], highlight_ranges: [],
      candidates: [{
        mapping_id: 'synthetic-AA-to-CC', mapping_status: 'partial',
        reference: { pdb_id: '7S4U', label_asym_id: 'C', auth_asym_id: 'C', role: 'TS', sequence_source: 'PDB_deposited_polymer' },
        positions: observed.map((residue: any, index: number) => ({
          input_position: index + 1, alignment_column: index + 1, reference_position: Number(residue.label_seq_id),
          label_seq_id: residue.label_seq_id, auth_seq_id: residue.auth_seq_id, mapping_status: 'partial',
          coordinate_status: 'observed', mapping_orientation: 'forward_5_to_3', mapping_method: 'global',
          source_reference: { kind: 'synthetic_fixture' },
        })),
        viewer_selection_policy: 'user_choice_required',
        preview_residue_identities: observed.map((residue: any) => ({
          pdb_id: '7S4U', model_id: '1', label_asym_id: 'C', label_seq_id: residue.label_seq_id,
          auth_asym_id: 'C', auth_seq_id: residue.auth_seq_id, insertion_code: residue.insertion_code ?? '',
          coordinate_status: 'observed', coordinate_presence: true,
        })),
        viewer_selections: [], highlight_ranges: [],
      }],
    }),
  }));
  await page.getByRole('tab', { name: 'TS', exact: true }).click();
  await page.getByLabel('序列来源').selectOption('custom');
  await page.getByTestId('custom-sequence').fill('AA');
  await page.locator('.submit-analysis').click();
  await expect(page.locator('.candidate-preview')).toBeVisible({ timeout: 90_000 });
  const shell = page.locator('[data-testid="molstar-shell"]');
  await expect(shell).toHaveAttribute('data-selected-residue', '');
  await expect(shell).toHaveAttribute('data-molstar-selection-empty', 'true');
  await page.getByTestId('preview-partial-candidate').click();
  await expect(page.getByTestId('partial-preview-warning')).toHaveText('当前显示的是算法候选位置，尚未获得实验来源核验，不代表已确认的生物学映射。');
  await expect(shell).toHaveAttribute('data-molstar-selection-empty', 'false');
  const selected = await shell.getAttribute('data-selected-residue');
  expect(selected).toContain('preview:synthetic-AA-to-CC:');
  for (const residue of observed) expect(selected).toContain(`7S4U:C:${residue.label_seq_id}`);
  expect(selected).not.toContain('7S4U:D:');
  await captureClosureViewer(page, '7S4U-partial-preview-selected.png');
});

test('纯序列 Duplex 工作流保留反平行原始位置并展示关系与证据边界', async ({ page }, testInfo) => {
  await page.goto('/dev/molstar');
  await page.getByRole('button', { name: '打开分析区' }).click();
  await page.getByTestId('duplex-guide').fill('AUGC');
  await page.getByTestId('duplex-target').fill('GCAT');
  await page.getByTestId('duplex-start').fill('1');
  await page.getByTestId('duplex-end').fill('4');
  await page.getByTestId('duplex-guide-direction').check();
  await page.getByTestId('duplex-target-direction').check();
  await page.getByTestId('duplex-target-role').check();
  const responsePromise = page.waitForResponse(response => response.url().endsWith('/api/analysis/guide-target') && response.request().method() === 'POST');
  await page.getByTestId('duplex-submit').click();
  const response = await responsePromise;
  expect(response.status()).toBe(200);
  const body = await response.json();
  expect(body.target.interval).toMatchObject({ start: 1, end: 4, coordinate_system: 'target_ts_5_to_3_1_based_inclusive' });
  expect(body.pam_annotation).toMatchObject({ status: 'unknown', pam_proximal_position: null, pam_distal_position: null });
  expect(body.candidates[0].alignment_columns.map((column: any) => column.target_position_5_to_3)).toEqual([4, 3, 2, 1]);
  expect(body.candidates[0].alignment_columns.map((column: any) => column.pair_relation)).toEqual(Array(4).fill('wc_compatible'));
  await expect(page.getByTestId('duplex-results')).toBeVisible();
  await expect(page.getByTestId('duplex-column')).toHaveCount(4);
  await page.getByTestId('duplex-column').nth(2).click();
  await expect(page.getByTestId('duplex-column-detail')).toContainText('Target TS：C');
  await expect(page.getByTestId('duplex-column-detail')).toContainText('完整序列位置 2');
  await expect(page.locator('.duplex-warning')).toContainText('PAM 未分析');

  await page.getByTestId('duplex-guide-completeness').selectOption('partial');
  await expect(page.getByTestId('duplex-submit')).toBeDisabled();
  await expect(page.getByTestId('duplex-panel').getByRole('alert')).toContainText('本版要求完整 Guide spacer');
  await page.screenshot({ path: testInfo.outputPath('guide-target-duplex-workflow.png'), fullPage: true });
});

test('Duplex 同分候选选择器可稳定往返并同步 alignment 详情', async ({ page }) => {
  await page.goto('/dev/molstar');
  await page.getByRole('button', { name: '打开分析区' }).click();
  await page.getByTestId('duplex-guide').fill('AAAA');
  await page.getByTestId('duplex-target').fill('TTT');
  await page.getByTestId('duplex-start').fill('1');
  await page.getByTestId('duplex-end').fill('3');
  await page.getByTestId('duplex-guide-direction').check();
  await page.getByTestId('duplex-target-direction').check();
  await page.getByTestId('duplex-target-role').check();
  const responsePromise = page.waitForResponse(response => response.url().endsWith('/api/analysis/guide-target') && response.request().method() === 'POST');
  await page.getByTestId('duplex-submit').click();
  const response = await responsePromise;
  expect(response.status()).toBe(200);
  const body = await response.json();
  expect(body.optimal_candidate_count).toBeGreaterThanOrEqual(2);

  const picker = page.getByTestId('duplex-candidate-picker');
  const candidates = body.candidates;
  const firstId = candidates[0].candidate_id;
  const secondId = candidates[1].candidate_id;
  await expect(picker).toHaveValue(firstId);
  const firstSignature = candidates[0].alignment_columns.map((column: any) => `${column.operation}:${column.guide_position_5_to_3}:${column.target_position_5_to_3}`).join('|');
  await expect.poll(async () => (await page.getByTestId('duplex-column').evaluateAll(nodes => nodes.map(node => `${node.getAttribute('data-operation')}:${node.getAttribute('data-guide-position') || 'null'}:${node.getAttribute('data-target-position') || 'null'}`).join('|')))).toBe(firstSignature);

  await picker.selectOption(secondId);
  await expect(picker).toHaveValue(secondId);
  const secondSignature = candidates[1].alignment_columns.map((column: any) => `${column.operation}:${column.guide_position_5_to_3}:${column.target_position_5_to_3}`).join('|');
  expect(secondSignature).not.toBe(firstSignature);
  await expect.poll(async () => (await page.getByTestId('duplex-column').evaluateAll(nodes => nodes.map(node => `${node.getAttribute('data-operation')}:${node.getAttribute('data-guide-position') || 'null'}:${node.getAttribute('data-target-position') || 'null'}`).join('|')))).toBe(secondSignature);

  await page.getByTestId('duplex-column').first().click();
  await expect(page.getByTestId('duplex-column-detail')).toContainText('Guide：A · 5′→3′位置 1');
  await picker.selectOption(firstId);
  await expect(picker).toHaveValue(firstId);
  await expect.poll(async () => (await page.getByTestId('duplex-column').evaluateAll(nodes => nodes.map(node => `${node.getAttribute('data-operation')}:${node.getAttribute('data-guide-position') || 'null'}:${node.getAttribute('data-target-position') || 'null'}`).join('|')))).toBe(firstSignature);
  await page.getByTestId('duplex-column').first().click();
  await expect(page.getByTestId('duplex-column-detail')).toContainText('Target TS：T · 完整序列位置 3');
});

async function runProjectionCases(page: Page, testInfo: TestInfo, cases: { pdb: string; targetLabel?: string }[]) {
  const workflowStart = performance.now();
  const phase = (name: string, started: number) => console.info(`[projection-e2e-timing] ${JSON.stringify({ phase: name, elapsed_ms: Math.round(performance.now() - started), workflow_elapsed_ms: Math.round(performance.now() - workflowStart) })}`);
  await page.goto('/dev/molstar');
  await page.getByRole('button', { name: '打开分析区' }).click();
  phase('workbench_ready', workflowStart);
  const structuresStarted = performance.now();
  const structures = await page.evaluate(async () => (await (await fetch('/api/structures')).json()).structures);
  phase('structure_inventory_api', structuresStarted);
  for (const item of cases) {
    const caseStarted = performance.now();
    const structure = structures.find((entry: any) => entry.pdb_id === item.pdb);
    const guideChain = structure.chains.find((chain: any) => chain.role === 'gRNA' && chain.polymer_type === 'RNA');
    const tsChains = structure.chains.filter((chain: any) => chain.role === 'TS' && chain.polymer_type === 'DNA');
    const targetChain = tsChains.find((chain: any) => chain.label_asym_id === item.targetLabel) ?? tsChains[0];
    expect(guideChain).toBeTruthy();
    expect(targetChain).toBeTruthy();
    await page.getByLabel('选择 PDB 结构').selectOption(item.pdb);
    await expect(page.locator('.viewer-structure-tag')).toContainText(item.pdb);
    await expect(page.locator('.viewer-status')).toContainText('结构已加载', { timeout: 90_000 });
    phase(`${item.pdb}_${item.targetLabel ?? 'default'}_structure_ready`, caseStarted);

    const duplexStarted = performance.now();
    await page.getByTestId('duplex-guide').fill(guideChain.sequence_5_to_3);
    await page.getByTestId('duplex-target').fill(targetChain.sequence_5_to_3);
    await page.getByTestId('duplex-start').fill('1');
    await page.getByTestId('duplex-end').fill(String(targetChain.sequence_length));
    await page.getByTestId('duplex-guide-direction').check();
    await page.getByTestId('duplex-target-direction').check();
    await page.getByTestId('duplex-target-role').check();
    const duplexResponsePromise = page.waitForResponse(response => response.url().endsWith('/api/analysis/guide-target') && response.request().method() === 'POST');
    const duplexRequestStarted = performance.now();
    await page.getByTestId('duplex-submit').click();
    const duplexResponse = await duplexResponsePromise;
    phase(`${item.pdb}_${item.targetLabel ?? 'default'}_duplex_http_response`, duplexRequestStarted);
    expect(duplexResponse.status()).toBe(200);
    const duplexBody = await duplexResponse.json();
    await expect(page.getByTestId('duplex-results')).toBeVisible();
    phase(`${item.pdb}_${item.targetLabel ?? 'default'}_duplex_analysis`, duplexStarted);

    const projectionStarted = performance.now();
    await page.getByTestId('projection-pdb').selectOption(item.pdb);
    await page.getByTestId('projection-guide-source').selectOption('pdb_deposited');
    await page.getByTestId('projection-guide-chain').selectOption(guideChain.label_asym_id);
    await page.getByTestId('projection-target-source').selectOption('pdb_deposited');
    await page.getByTestId('projection-target-chain').selectOption(targetChain.label_asym_id);
    const projectionResponsePromise = page.waitForResponse(response => response.url().endsWith('/api/projections/guide-target') && response.request().method() === 'POST');
    const projectionRequestStarted = performance.now();
    await page.getByTestId('projection-submit').click();
    const projectionResponse = await projectionResponsePromise;
    phase(`${item.pdb}_${item.targetLabel ?? 'default'}_projection_http_response`, projectionRequestStarted);
    expect(projectionResponse.status(), await projectionResponse.text()).toBe(200);
    const projectionBody = await projectionResponse.json();
    expect(projectionBody.duplex_analysis_id).toBe(duplexBody.analysis_id);
    expect(projectionBody.projection_candidates).toHaveLength(1);
    await expect(page.getByTestId('projection-result')).toBeVisible();
    await expect(page.locator('.viewer-status')).toContainText('结构已加载', { timeout: 90_000 });
    phase(`${item.pdb}_${item.targetLabel ?? 'default'}_projection_api_and_render`, projectionStarted);

    const interactionStarted = performance.now();
    const candidate = projectionBody.projection_candidates[0];
    const selectedColumn = candidate.alignment_columns.find((column: any) => column.molstar_selections.length === 2);
    expect(selectedColumn, `${item.pdb}/${targetChain.label_asym_id} should have at least one two-sided observed column`).toBeTruthy();
    let interactionStep = performance.now();
    await page.locator(`[data-testid="projection-column"][data-column="${selectedColumn.alignment_column}"]`).click();
    await expect(page.locator('[data-testid="molstar-shell"]')).toHaveAttribute('data-molstar-selection-empty', 'false');
    const selectionKey = await page.locator('[data-testid="molstar-shell"]').getAttribute('data-selected-residue');
    expect(selectionKey).toContain(`${item.pdb}:${guideChain.label_asym_id}:`);
    expect(selectionKey).toContain(`${item.pdb}:${targetChain.label_asym_id}:`);
    await expect(page.getByTestId('projection-column-detail')).toContainText(`label ${guideChain.label_asym_id}:`);
    await expect(page.getByTestId('projection-column-detail')).toContainText(`label ${targetChain.label_asym_id}:`);
    phase(`${item.pdb}_${targetChain.label_asym_id}_alignment_column_selection`, interactionStep);
    if (item.pdb === '7S4U') await captureClosureViewer(page, '7S4U-duplex-bilateral-selection.png');

    const guideIdentity = selectedColumn.molstar_selections.find((identity: any) => identity.label_asym_id === guideChain.label_asym_id);
    interactionStep = performance.now();
    await page.evaluate(({ label, seq }: { label: string; seq: number }) => (window as any).__cas9scopeClickResidue?.(label, seq), { label: guideIdentity.label_asym_id, seq: Number(guideIdentity.label_seq_id) });
    await expect(page.getByTestId('projection-notice')).toContainText('结构残基已反查到 alignment column');
    await expect(page.locator('[data-testid="projection-column"][aria-pressed="true"]')).toHaveCount(1);
    phase(`${item.pdb}_${targetChain.label_asym_id}_structure_reverse_lookup`, interactionStep);
    interactionStep = performance.now();
    await page.screenshot({ path: testInfo.outputPath(`projection-${item.pdb}-${targetChain.label_asym_id}.png`), fullPage: false });
    phase(`${item.pdb}_${targetChain.label_asym_id}_screenshot`, interactionStep);
    phase(`${item.pdb}_${targetChain.label_asym_id}_bilateral_selection_reverse_click_screenshot`, interactionStarted);
    phase(`${item.pdb}_${targetChain.label_asym_id}_case_total`, caseStarted);
  }
  phase('workflow_total', workflowStart);
}

test('真实结构 Projection 双向联动：7S4U 与 7S4V', async ({ page }, testInfo) => {
  test.setTimeout(240_000);
  await runProjectionCases(page, testInfo, [{ pdb: '7S4U' }, { pdb: '7S4V' }]);
});

test('真实结构 Projection 双向联动：7S4X C/D 独立物理链', async ({ page }, testInfo) => {
  test.setTimeout(240_000);
  await runProjectionCases(page, testInfo, [{ pdb: '7S4X', targetLabel: 'C' }, { pdb: '7S4X', targetLabel: 'D' }]);
});

test('真实结构 Projection 双向联动：5F9R', async ({ page }, testInfo) => {
  test.setTimeout(240_000);
  await runProjectionCases(page, testInfo, [{ pdb: '5F9R' }]);
});

async function runCameraViewCases(page: Page, testInfo: TestInfo, pdbIds: string[]) {
  const diag = createWorkflowRecorder(page, testInfo);
  await page.addInitScript(() => {
    (window as any).__cas9scopeDiagStart = performance.now();
    (window as any).__cas9scopeDiag = { webglLost: 0, webglRestored: 0 };
    document.addEventListener('webglcontextlost', () => { (window as any).__cas9scopeDiag.webglLost += 1; }, true);
    document.addEventListener('webglcontextrestored', () => { (window as any).__cas9scopeDiag.webglRestored += 1; }, true);
  });
  await page.goto('/dev/molstar');
  await diag.capture({ pdb: null, chain: null, operation: 'test_started', captureResources: true }, 'test_started');
  const shell = page.getByTestId('molstar-shell');
  const overall = page.getByTestId('camera-overall');
  const nucleic = page.getByTestId('camera-nucleic');
  let pluginContextId: number | null = null;
  let canvasHandle: unknown = null;

  for (const pdbId of pdbIds) {
    await diag.step({ pdb: pdbId, chain: null, operation: 'select_structure_and_wait_ready', captureResources: true }, async () => {
      await page.getByLabel('选择 PDB 结构').selectOption(pdbId);
      await expect(page.locator('.viewer-status')).toContainText('结构已加载', { timeout: 90_000 });
      await expect(page.locator('.molstar-host canvas')).toBeVisible();
    });
    const runtime = await page.evaluate(() => ({
      pluginContextId: (window as any).__cas9scopeMolstarPluginContextId as number | undefined,
      canvas: document.querySelector('.molstar-host canvas'),
      marking: (window as any).__cas9scopeMolstarMarking?.(),
    }));
    expect(runtime.pluginContextId).toBeDefined();
    if (pluginContextId === null) pluginContextId = runtime.pluginContextId ?? null;
    expect(runtime.pluginContextId).toBe(pluginContextId);
    if (canvasHandle === null) canvasHandle = runtime.canvas;
    expect(runtime.canvas).toBe(canvasHandle);
    expect(runtime.marking).toMatchObject({ colorMarker: true, markingEnabled: true });
    const hexColor = (value: number) => value.toString(16).padStart(6, '0').slice(-6).toLowerCase();
    expect(hexColor(runtime.marking.selectColor)).toBe('d9a06f');
    expect(hexColor(runtime.marking.selectEdgeColor)).toBe('b96f84');
    expect(hexColor(runtime.marking.highlightColor)).toBe('c98b9d');

    await overall.click();
    await expect(overall).toHaveAttribute('aria-pressed', 'true');
    await expect(shell).toHaveAttribute('data-camera-mode', 'overall');
    await captureClosureViewer(page, `${pdbId}-overall.png`);

    await nucleic.click();
    await expect(nucleic).toHaveAttribute('aria-pressed', 'true');
    await expect(shell).toHaveAttribute('data-camera-mode', 'nucleic');
    await captureClosureViewer(page, `${pdbId}-nucleic-focus.png`);
  }
  const lastPdbId = pdbIds[pdbIds.length - 1] ?? null;
  await diag.capture({ pdb: lastPdbId, chain: null, operation: 'test_completed', captureResources: true }, 'test_completed');
}

test('C1.1 整体/核酸视角与配色：7S4U、7S4V', async ({ page }, testInfo) => {
  await runCameraViewCases(page, testInfo, ['7S4U', '7S4V']);
});

test('C1.1 整体/核酸视角与配色：7S4X、5F9R', async ({ page }, testInfo) => {
  await runCameraViewCases(page, testInfo, ['7S4X', '5F9R']);
});

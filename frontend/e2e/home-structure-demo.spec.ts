import { mkdirSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { resolve } from 'node:path';
import { expect, test } from './fixtures/worker-telemetry';

const artifactDir = resolve(process.cwd(), process.env.CAS9SCOPE_ARTIFACT_DIR ?? '../artifacts/cas9scope-c1-3-1');
mkdirSync(artifactDir, { recursive: true });

test('首页展示可交互 RNA Hairpin 并适配 reduced motion 与移动端', async ({ page }) => {
  const molstarRequests: string[] = [];
  page.on('request', request => { if (/molstar|workbench\/MolstarViewer|workbench\/App/.test(request.url())) molstarRequests.push(request.url()); });
  await page.setViewportSize({ width: 1440, height: 960 });
  await page.goto('/');
  await expect(page.getByRole('heading', { name: /让核酸序列/ })).toBeVisible();
  const visual = page.getByTestId('rna-hairpin-visual');
  await expect(visual).toBeVisible();
  await expect(page.getByText('Stem · 6 bp')).toBeVisible();
  await expect(page.getByText('UUUC tetraloop')).toBeVisible();
  await expect(page.getByText('((((((....))))))')).toBeVisible();
  await expect(page.getByText(/非原子坐标复现/)).toBeVisible();
  expect(molstarRequests).toEqual([]);

  await page.setViewportSize({ width: 768, height: 1024 });
  const tabletDimensions = await page.evaluate(() => ({ width: document.documentElement.scrollWidth, viewport: window.innerWidth }));
  expect(tabletDimensions.width).toBeLessThanOrEqual(tabletDimensions.viewport);

  await page.setViewportSize({ width: 1440, height: 960 });
  await page.screenshot({ path: resolve(artifactDir, 'home-desktop.png'), fullPage: true });
  await page.locator('.home-hero-art').screenshot({ path: resolve(artifactDir, 'home-rna-hero-detail.png') });

  const before = await visual.getAttribute('data-angle');
  const box = await visual.boundingBox();
  if (!box) throw new Error('RNA SVG has no browser bounding box');
  await page.mouse.move(box.x + box.width * 0.48, box.y + box.height * 0.48);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width * 0.62, box.y + box.height * 0.53, { steps: 5 });
  await page.mouse.up();
  await expect.poll(() => visual.getAttribute('data-angle')).not.toBe(before);

  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.goto('/');
  await page.waitForTimeout(450);
  const reducedBefore = await page.getByTestId('rna-hairpin-visual').getAttribute('data-angle');
  await page.waitForTimeout(450);
  await expect(page.getByTestId('rna-hairpin-visual')).toHaveAttribute('data-angle', reducedBefore ?? '');

  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/');
  await expect(page.getByTestId('rna-hairpin-visual')).toBeVisible();
  const dimensions = await page.evaluate(() => ({ width: document.documentElement.scrollWidth, viewport: window.innerWidth }));
  expect(dimensions.width).toBeLessThanOrEqual(dimensions.viewport);
  await page.screenshot({ path: resolve(artifactDir, 'home-mobile.png'), fullPage: true });
});

test('首页 RNA Hairpin 支持浏览器触摸拖动旋转', async ({ browser }) => {
  const context = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
  const page = await context.newPage();
  await page.goto('/');
  const visual = page.getByTestId('rna-hairpin-visual');
  await expect(visual).toBeVisible();
  const before = await visual.getAttribute('data-angle');
  const box = await visual.boundingBox();
  if (!box) throw new Error('RNA SVG has no touch target');
  const client = await context.newCDPSession(page);
  const x = box.x + box.width * 0.5;
  const y = box.y + box.height * 0.5;
  await client.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x, y, id: 1, radiusX: 2, radiusY: 2, force: 1 }] });
  await client.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: x + 42, y: y + 14, id: 1, radiusX: 2, radiusY: 2, force: 1 }] });
  await client.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
  await expect.poll(() => visual.getAttribute('data-angle')).not.toBe(before);
  await client.detach();
  await context.close();
});

test('1JWC 默认初始 Camera 在未操作视角控件时完成 fit 并保存截图', async ({ page }) => {
  await page.goto('/structure-browser');
  await expect(page.getByTestId('structure-browser-status')).toContainText('结构已就绪', { timeout: 60_000 });
  await expect(page.locator('.molstar-host canvas').first()).toBeVisible();
  await expect(page.getByTestId('demo-science-boundary')).toContainText('RCSB PDB 1JWC');
  await expect(page.locator('[data-testid="molstar-shell"]')).toHaveAttribute('data-camera-mode', 'overall');
  await expect(page.getByTestId('camera-overall')).toHaveAttribute('aria-pressed', 'true');
  await expect(page.getByTestId('camera-nucleic')).toHaveAttribute('aria-pressed', 'false');
  await expect(page.getByText('1JWC · entity 1 · label A / auth A')).toBeVisible();
  await page.evaluate(() => new Promise<void>(resolve => requestAnimationFrame(() => requestAnimationFrame(() => resolve()))));
  const box = await page.locator('.molstar-host canvas').first().boundingBox();
  if (!box || box.width < 300 || box.height < 300) throw new Error('Initial Mol* viewport has invalid dimensions');
  const initialCameraArtifact = resolve(process.cwd(), process.env.CAS9SCOPE_INITIAL_CAMERA_ARTIFACT ?? '../artifacts/cas9scope-c1-3-1/structure-browser-1jwc-initial-camera.png');
  await page.screenshot({ path: initialCameraArtifact, fullPage: true });
});

test('结构浏览默认载入 RCSB 1JWC 实验 RNA，真实 CIF 替换后可恢复且不进入分析 API', async ({ page }) => {
  const analysisRequests: string[] = [];
  const externalStructureRequests: string[] = [];
  page.on('request', request => {
    if (/\/api\/(mappings|projections)|\/api\/analysis\//.test(request.url())) analysisRequests.push(request.url());
    if (/rcsb\.org|pdbe\.org/i.test(request.url())) externalStructureRequests.push(request.url());
  });
  await page.goto('/structure-browser');
  await expect(page.getByTestId('demo-science-boundary')).toContainText('RCSB PDB 1JWC');
  await expect(page.getByTestId('structure-browser-status')).toContainText('结构已就绪', { timeout: 60_000 });
  await expect(page.locator('.molstar-host canvas').first()).toBeVisible();
  await expect(page.getByText('1JWC · entity 1 · label A / auth A')).toBeVisible();
  await expect(page.getByText('GGCCAAAGGCCCUUUUCAGGGCCACCCA')).toBeVisible();
  await expect(page.getByText('GGCCCUUUUCAGGGCC', { exact: true })).toBeVisible();
  await expect(page.getByText('label 8–23 · 16/28 · auth 1–16')).toBeVisible();
  await expect(page.getByText('label 1–7、24–28（无原子坐标）')).toBeVisible();
  await expect(page.getByTestId('camera-overall')).toBeEnabled();
  await expect(page.getByTestId('camera-nucleic')).toBeEnabled();
  await expect(page.getByRole('link', { name: /RCSB Protein Data Bank/ })).toHaveAttribute('href', 'https://www.rcsb.org/structure/1JWC');
  await page.getByTestId('camera-nucleic').click();
  await expect(page.locator('[data-testid="molstar-shell"]')).toHaveAttribute('data-camera-mode', 'nucleic');
  await page.screenshot({ path: resolve(artifactDir, 'structure-browser-1jwc-nucleic-focus.png'), fullPage: true });
  const canvas = page.locator('.molstar-host canvas').first();
  const canvasBox = await canvas.boundingBox();
  if (!canvasBox) throw new Error('Mol* canvas is not available for a real pointer drag');
  const beforeRotation = await canvas.screenshot();
  await page.mouse.move(canvasBox.x + canvasBox.width * 0.45, canvasBox.y + canvasBox.height * 0.5);
  await page.mouse.down();
  await page.mouse.move(canvasBox.x + canvasBox.width * 0.76, canvasBox.y + canvasBox.height * 0.5, { steps: 12 });
  await page.mouse.up();
  const rotated90 = await canvas.screenshot();
  expect(createHash('sha256').update(rotated90).digest('hex')).not.toBe(createHash('sha256').update(beforeRotation).digest('hex'));
  await page.screenshot({ path: resolve(artifactDir, 'structure-browser-1jwc-rotated-90.png'), fullPage: true });
  const boxAfterFirstRotation = await canvas.boundingBox();
  if (!boxAfterFirstRotation) throw new Error('Mol* canvas disappeared after rotation');
  await page.mouse.move(boxAfterFirstRotation.x + boxAfterFirstRotation.width * 0.42, boxAfterFirstRotation.y + boxAfterFirstRotation.height * 0.5);
  await page.mouse.down();
  await page.mouse.move(boxAfterFirstRotation.x + boxAfterFirstRotation.width * 0.75, boxAfterFirstRotation.y + boxAfterFirstRotation.height * 0.5, { steps: 12 });
  await page.mouse.up();
  const rotated180 = await canvas.screenshot();
  expect(createHash('sha256').update(rotated180).digest('hex')).not.toBe(createHash('sha256').update(rotated90).digest('hex'));
  await page.screenshot({ path: resolve(artifactDir, 'structure-browser-1jwc-rotated-180.png'), fullPage: true });
  const cifPath = resolve(process.cwd(), '../data/structures/7S4U.cif');
  await page.getByTestId('structure-file-input').setInputFiles(cifPath);
  await expect(page.getByText('本地文件 · 7S4U.cif')).toBeVisible();
  await expect(page.getByTestId('structure-browser-status')).toContainText('结构已就绪', { timeout: 90_000 });
  await expect(page.getByTestId('demo-science-boundary')).toHaveCount(0);
  await page.screenshot({ path: resolve(artifactDir, 'structure-browser-7s4u-local-cif.png'), fullPage: true });
  await page.getByRole('button', { name: '恢复 Demo' }).click();
  await expect(page.getByTestId('demo-science-boundary')).toBeVisible();
  await expect(page.getByTestId('structure-browser-status')).toContainText('结构已就绪', { timeout: 60_000 });
  expect(externalStructureRequests).toEqual([]);
  expect(analysisRequests).toEqual([]);
});

test('结构浏览拒绝不支持的扩展和无效结构内容', async ({ page }) => {
  await page.goto('/structure-browser');
  await expect(page.getByTestId('structure-browser-status')).toContainText('结构已就绪', { timeout: 60_000 });
  await page.getByTestId('structure-file-input').setInputFiles({ name: 'notes.txt', mimeType: 'text/plain', buffer: Buffer.from('not a structure') });
  await expect(page.getByRole('alert')).toContainText('文件格式不支持');
  await expect(page.getByTestId('demo-science-boundary')).toBeVisible();
  await page.getByTestId('structure-file-input').setInputFiles({ name: 'invalid.cif', mimeType: 'chemical/x-mmcif', buffer: Buffer.from('not mmCIF data') });
  await expect(page.getByRole('alert')).toContainText('未找到有效的 PDB 原子记录或 mmCIF _atom_site 数据');
  await expect(page.getByTestId('demo-science-boundary')).toBeVisible();
  await expect(page.getByTestId('structure-browser-status')).toContainText('结构已就绪', { timeout: 60_000 });
});

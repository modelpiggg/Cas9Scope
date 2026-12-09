import { mkdirSync } from 'node:fs';
import { resolve } from 'node:path';
import { inflateSync } from 'node:zlib';
import { expect, test } from './fixtures/worker-telemetry';

function renderedPixels(png: Buffer): number {
  let offset = 8;
  let width = 0;
  let height = 0;
  let bitDepth = 0;
  let colorType = 0;
  let interlace = 0;
  const imageData: Buffer[] = [];
  while (offset < png.length) {
    const length = png.readUInt32BE(offset);
    const type = png.toString('ascii', offset + 4, offset + 8);
    const data = png.subarray(offset + 8, offset + 8 + length);
    offset += length + 12;
    if (type === 'IHDR') {
      width = data.readUInt32BE(0);
      height = data.readUInt32BE(4);
      bitDepth = data[8];
      colorType = data[9];
      interlace = data[12];
    } else if (type === 'IDAT') imageData.push(data);
    else if (type === 'IEND') break;
  }
  const channels = colorType === 6 ? 4 : colorType === 2 ? 3 : 0;
  if (!width || !height || bitDepth !== 8 || !channels || interlace !== 0) return 0;
  const stride = width * channels;
  const decoded = inflateSync(Buffer.concat(imageData));
  const pixels = Buffer.alloc(height * stride);
  let input = 0;
  for (let y = 0; y < height; y += 1) {
    const filter = decoded[input++];
    for (let x = 0; x < stride; x += 1) {
      let value = decoded[input++];
      const left = x >= channels ? pixels[y * stride + x - channels] : 0;
      const above = y > 0 ? pixels[(y - 1) * stride + x] : 0;
      const upperLeft = y > 0 && x >= channels ? pixels[(y - 1) * stride + x - channels] : 0;
      if (filter === 1) value = (value + left) & 255;
      else if (filter === 2) value = (value + above) & 255;
      else if (filter === 3) value = (value + Math.floor((left + above) / 2)) & 255;
      else if (filter === 4) {
        const predictor = left + above - upperLeft;
        const leftDistance = Math.abs(predictor - left);
        const aboveDistance = Math.abs(predictor - above);
        const upperLeftDistance = Math.abs(predictor - upperLeft);
        value = (value + (leftDistance <= aboveDistance && leftDistance <= upperLeftDistance ? left : aboveDistance <= upperLeftDistance ? above : upperLeft)) & 255;
      }
      pixels[y * stride + x] = value;
    }
  }
  const histogram = new Map<number, number>();
  for (let y = Math.floor(height * 0.2); y < Math.floor(height * 0.85); y += 1) {
    for (let x = Math.floor(width * 0.2); x < Math.floor(width * 0.8); x += 1) {
      const i = y * stride + x * channels;
      const key = (pixels[i] << 16) | (pixels[i + 1] << 8) | pixels[i + 2];
      histogram.set(key, (histogram.get(key) ?? 0) + 1);
    }
  }
  const backgroundColor = [...histogram.entries()].sort((a, b) => b[1] - a[1])[0]?.[0] ?? 0xffffff;
  const background = [(backgroundColor >> 16) & 255, (backgroundColor >> 8) & 255, backgroundColor & 255];
  let nonBackground = 0;
  for (let y = Math.floor(height * 0.2); y < Math.floor(height * 0.85); y += 1) {
    for (let x = Math.floor(width * 0.2); x < Math.floor(width * 0.8); x += 1) {
      const i = y * stride + x * channels;
      if (Math.abs(pixels[i] - background[0]) + Math.abs(pixels[i + 1] - background[1]) + Math.abs(pixels[i + 2] - background[2]) > 35) nonBackground += 1;
    }
  }
  return nonBackground;
}

const screenshotRoot = resolve(
  process.cwd(),
  process.env.CAS9SCOPE_STRUCTURE_SCREENSHOT_DIR ?? '../artifacts/release-quality-final-20261206/structures',
);

for (const pdb of ['7S4U', '7S4V', '7S4X', '5F9R']) {
  test(`真实 ${pdb} Mol* 结构视口可见并保存局部截图`, async ({ page }) => {
    mkdirSync(screenshotRoot, { recursive: true });
    await page.setViewportSize({ width: 1600, height: 1050 });
    await page.goto('/dev/molstar');
    await expect(page.getByRole('heading', { name: '序列与三维结构联动核验' })).toBeVisible();
    const selector = page.getByLabel('选择 PDB 结构');
    const initialPdb = await selector.inputValue();
    if (initialPdb !== pdb) {
      await page.evaluate(() => {
        const w = window as typeof window & { __statusTransitions?: string[]; __statusObserver?: MutationObserver };
        const status = document.querySelector('.viewer-status');
        w.__statusTransitions = [];
        if (!status) return;
        w.__statusObserver = new MutationObserver(() => {
          w.__statusTransitions?.push(`${status.className} ${status.textContent ?? ''}`);
        });
        w.__statusObserver.observe(status, { attributes: true, childList: true, characterData: true, subtree: true });
      });
    }
    if (initialPdb !== pdb) {
      const response = page.waitForResponse(r => r.url().endsWith(`/api/structures/${pdb}/cif`) && r.ok());
      await selector.selectOption(pdb);
      await response;
      await expect.poll(() => page.evaluate(() => {
        const w = window as typeof window & { __statusTransitions?: string[] };
        const events = w.__statusTransitions ?? [];
        const loading = events.findIndex(value => /loading|正在解析|正在加载/.test(value));
        return loading >= 0 && events.slice(loading + 1).some(value => /结构已加载/.test(value));
      })).toBe(true);
      await page.evaluate(() => (window as typeof window & { __statusObserver?: MutationObserver }).__statusObserver?.disconnect());
    }
    await expect(selector).toHaveValue(pdb);
    await expect(page.locator('.viewer-status')).toContainText('结构已加载', { timeout: 90_000 });

    const shell = page.locator('.molstar-shell');
    await shell.scrollIntoViewIfNeeded();
    const canvas = page.locator('.molstar-host canvas');
    await expect(canvas).toBeVisible();
    await expect.poll(async () => canvas.evaluate(el => {
      const rect = el.getBoundingClientRect();
      return rect.width > 300 && rect.height > 300 && rect.bottom > 0 && rect.top < innerHeight;
    })).toBe(true);
    await page.evaluate(() => new Promise<void>(resolve => requestAnimationFrame(() => requestAnimationFrame(() => resolve()))));

    const render = await canvas.evaluate(el => {
      const gl = (el.getContext('webgl2') || el.getContext('webgl')) as WebGLRenderingContext | null;
      return {
        ok: !!gl && !gl.isContextLost() && el.width >= 300 && el.height >= 300,
        contextLost: gl?.isContextLost() ?? true,
        version: gl?.getParameter(gl.VERSION) ?? null,
        width: el.width,
        height: el.height,
      };
    });
    expect(render, `${pdb} must have a live WebGL viewport`).toMatchObject({ ok: true, contextLost: false });
    let screenshot = Buffer.alloc(0);
    let renderedPixelCount = 0;
    await expect.poll(async () => {
      screenshot = await shell.screenshot({ animations: 'disabled' });
      renderedPixelCount = renderedPixels(screenshot);
      return renderedPixelCount;
    }, { timeout: 30_000, message: `${pdb} screenshot must contain rendered molecular structure pixels` }).toBeGreaterThan(1000);
    const output = resolve(screenshotRoot, `${pdb}.png`);
    await import('node:fs/promises').then(({ writeFile }) => writeFile(output, screenshot));
    console.log(JSON.stringify({ event: 'verified_structure_screenshot', pdb, output, render, renderedPixelCount }));
  });
}

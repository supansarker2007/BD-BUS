import { chromium } from 'playwright';
import { gunzipSync } from 'node:zlib';

const base = 'http://127.0.0.1:4173';
const tileChecks = [
  { name: 'roads', path: '/map-data/476_1808.json.gz' },
  { name: 'buildings', path: '/map-data/buildings/476_1808.json.gz' }
];

// Verify the built Dhaka tile files directly; this does not depend on a full map render.
const tileResults = {};
for (const tile of tileChecks) {
  const response = await fetch(base + tile.path, { signal: AbortSignal.timeout(20000) });
  if (!response.ok) throw new Error(`Dhaka ${tile.name} tile HTTP ${response.status}`);
  const compressed = Buffer.from(await response.arrayBuffer());
  const parsed = JSON.parse(gunzipSync(compressed).toString('utf8'));
  if (!Array.isArray(parsed) || parsed.length === 0) {
    throw new Error(`Dhaka ${tile.name} tile is empty or invalid JSON`);
  }
  tileResults[tile.name] = { status: response.status, features: parsed.length, compressedBytes: compressed.length };
}

const browser = await chromium.launch({
  headless: true,
  args: ['--no-sandbox', '--use-gl=angle', '--use-angle=swiftshader', '--enable-webgl']
});
const page = await browser.newPage({
  viewport: { width: 869, height: 400 },
  deviceScaleFactor: 1,
  isMobile: true,
  hasTouch: true
});
const pageErrors = [];
page.on('pageerror', error => pageErrors.push(error.message));
try {
  await page.goto(base + '/', { waitUntil: 'domcontentloaded', timeout: 30000 });
  await page.locator('#go').click();
  await page.waitForFunction(() => {
    const el = document.querySelector('#mapArea');
    return el && /drawn road sections/i.test(el.textContent || '');
  }, { timeout: 90000 });
  if (pageErrors.length) throw new Error('Browser page errors: ' + pageErrors.join(' | '));
  const result = await page.locator('#mapArea').textContent();
  const diagnostics = await page.evaluate(() => window.__BD_MAP_DIAGNOSTICS || null);
  if (!diagnostics || diagnostics.terrainSamples < 2 || diagnostics.roadSegments < 1) {
    throw new Error('Terrain-draped road geometry diagnostics missing: ' + JSON.stringify(diagnostics));
  }
  console.log(JSON.stringify({
    viewport: '869x400 landscape mobile',
    orientationOverlay: await page.locator('#rotate').evaluate(el => getComputedStyle(el).display),
    directTileChecks: tileResults,
    mapStatus: result,
    terrainDraping: { sampledVertices: diagnostics.terrainSamples, roadSegments: diagnostics.roadSegments },
    bridges: { spans: diagnostics.bridgeCount, supports: diagnostics.bridgeSupportCount },
    pageErrors
  }));
} finally {
  await browser.close();
}

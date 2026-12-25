import { chromium } from 'playwright';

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
const tileResponses = {};
page.on('pageerror', error => pageErrors.push(error.message));
page.on('response', response => {
  const url = response.url();
  if (url.includes('/map-data/476_1808.json.gz')) tileResponses.roads = response.status();
  if (url.includes('/map-data/buildings/476_1808.json.gz')) tileResponses.buildings = response.status();
});
try {
  await page.goto('http://127.0.0.1:4173/', { waitUntil: 'domcontentloaded', timeout: 30000 });
  await page.locator('#go').click();
  await page.waitForFunction(() => {
    const el = document.querySelector('#mapArea');
    return el && el.textContent.includes('Loaded ');
  }, { timeout: 90000 });
  await page.waitForFunction(() => {
    const el = document.querySelector('#mapArea');
    return el && /nearby buildings/.test(el.textContent);
  }, { timeout: 10000 }).catch(() => {});
  if (tileResponses.roads !== 200) throw new Error('Dhaka road tile did not return HTTP 200: ' + tileResponses.roads);
  if (tileResponses.buildings !== 200) throw new Error('Dhaka building tile did not return HTTP 200: ' + tileResponses.buildings);
  if (pageErrors.length) throw new Error('Browser page errors: ' + pageErrors.join(' | '));
  const result = await page.locator('#mapArea').textContent();
  const diagnostics = await page.evaluate(() => window.__BD_MAP_DIAGNOSTICS || null);
  if (!diagnostics || diagnostics.terrainSamples < 2 || diagnostics.roadSegments < 1) {
    throw new Error('Terrain-draped road geometry diagnostics missing: ' + JSON.stringify(diagnostics));
  }
  console.log(JSON.stringify({
    viewport: '869x400 landscape mobile',
    orientationOverlay: await page.locator('#rotate').evaluate(el => getComputedStyle(el).display),
    roadTileStatus: tileResponses.roads,
    buildingTileStatus: tileResponses.buildings,
    mapStatus: result,
    terrainDraping: { sampledVertices: diagnostics.terrainSamples, roadSegments: diagnostics.roadSegments },
    bridges: { spans: diagnostics.bridgeCount, supports: diagnostics.bridgeSupportCount },
    pageErrors
  }));
} finally {
  await browser.close();
}
